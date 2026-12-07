/**
 * The trained policy as a BotBrain: Local Play -> Solo + AI with policy "rl".
 *
 * `decide` is synchronous and runs once per 1/26 s step, but the network runs
 * in a Web Worker (app/src/bot/), so an observation's answer arrives some
 * milliseconds after it is sent. The brain therefore plays every frame with
 * an answer to an observation sent `delay` frames earlier, which is exactly
 * what the env's delay queue trains (envserver.ts step). No Node APIs here,
 * and nothing of onnxruntime: the engine only knows `PolicyClient`.
 *
 * Frames. Frame 1 is the level's first frame: SoloBot runs it with the
 * player's keys alone and does not ask the brain. `decide` for frame f
 * (f >= 2) sees S(f-1), the state after frame f-1, and returns the bot's
 * bits for frame f. o(t) is the observation of S(t).
 *
 * What the env trains, with repeat k and delay d: Python reads o(1), o(1+k),
 * o(1+2k), ... and its action for o(1+jk) is pushed onto the delay queue on
 * each of frames 2+jk .. 1+(j+1)k; the queue starts with d idle entries. So
 * the bot's bits on frame f are A(f-d), where A(g) is the answer to
 * o(1 + k*floor((g-2)/k)), and idle when f-d < 2.
 *
 * What this brain does: the same, with d = `delay` (default 1). On frame f it
 * sends o(f-1) when f-2 is a multiple of k, and plays A(f-delay). With
 * delay 1 and k = 1 the answer to o(f-1) must be back before the decide for
 * frame f+1, one 38 ms frame later. A frame whose answer is not back yet is
 * played by `fallback` (the scripted bot) and counted in `late`; the next
 * frame tries again. `delay` must be one of the manifest's delays_trained.
 */
import { ENGINE_VERSION } from "../version.js";
import type { Ported } from "../ported.js";
import { ACTIONS, type BotBrain, type Side } from "./brain.js";
import { CHANNELS, VEC_FLOATS, encode, prepare, type Prepared } from "./encode.js";
import { NavDistance } from "./navdist.js";
import {
  COLS, PartnerHistory, ROWS, SCHEMA_VERSION, STATE_FLOATS, type Table, buildTable, levelStatic, pushPartner,
  readDyn, readState,
} from "./state.js";

/** A policy answer: the action index (0-5, into ACTIONS) and how long it took, request to arrival. */
export interface PolicyAnswer { action: number; ms: number }

/** The network, wherever it runs. The engine never imports onnxruntime. */
export interface PolicyClient {
  /** Start inference on one observation. The arrays are the caller's to give away (transferable). */
  request(id: number, grid: Float32Array, vec: Float32Array): void;
  /** The answer to `id` if it has arrived, else null. Ids are polled in nondecreasing order per level. */
  poll(id: number): PolicyAnswer | null;
  /** Forget every answer, arrived or in flight. */
  clear(): void;
}

/** bot/export.py's manifest, plus `obs_schema`: the observation schema (state.ts SCHEMA_VERSION) it was trained on. */
export interface PolicyManifest {
  schema_version: number;
  obs_schema?: number;
  engine_version: string;
  action_repeat: number;
  delays_trained: number[];
  n_actions: number;
  inputs: { grid?: number[]; vec: number[] };
  file: string;
  sha256: string;
  bytes: number;
  [k: string]: unknown;
}

/** export.py's manifest format. */
export const MANIFEST_SCHEMA = 1;
/** Request ids are generation * FRAME_SPAN + frame, so a late answer from a previous level never matches. */
const FRAME_SPAN = 2 ** 24;
const LATENCY_SAMPLES = 512;
/** A level with no host above it reads 0 for complete and game_over; the brain is not asked once either fires. */
const NO_HOST = { recuents: 0, gameOvers: 0 };

/** Why a manifest cannot drive this build, or null if it can. */
export function manifestProblem(m: PolicyManifest, delay: number): string | null {
  const want = (what: string, got: unknown, need: unknown): string | null =>
    JSON.stringify(got) === JSON.stringify(need) ? null : `${what} is ${JSON.stringify(got)}, this build needs ${JSON.stringify(need)}`;
  return want("manifest schema_version", m.schema_version, MANIFEST_SCHEMA)
    ?? want("obs_schema", m.obs_schema, SCHEMA_VERSION)
    ?? want("engine_version", m.engine_version, ENGINE_VERSION)
    ?? want("n_actions", m.n_actions, ACTIONS.length)
    ?? want("inputs.grid", m.inputs?.grid, [CHANNELS.length, ROWS, COLS])
    ?? want("inputs.vec", m.inputs?.vec, [VEC_FLOATS])
    ?? (Number.isInteger(m.action_repeat) && m.action_repeat >= 1 ? null : `action_repeat ${m.action_repeat}`)
    ?? (m.delays_trained?.includes(delay) ? null : `delay ${delay} is not in delays_trained ${JSON.stringify(m.delays_trained)}`);
}

export class RlBrain implements BotBrain {
  /** Frames between the observation an action answers and the first frame it plays. */
  readonly delay: number;
  readonly repeat: number;
  /** Observations sent. */
  requests = 0;
  /** Frames played with the policy's answer. */
  policyFrames = 0;
  /** Frames played by the fallback because the answer was not back in time. */
  late = 0;
  /** Frames played idle because the env's delay queue starts idle (f - delay < 2). */
  idle = 0;

  private side: Side = 0;
  private prepared: Prepared | null = null;
  private table: Table | null = null;
  private nav: NavDistance | null = null;
  private hist = new PartnerHistory();
  private state = new Float32Array(STATE_FLOATS);
  private dyn = new Uint8Array(ROWS * COLS);
  private frame = 1;
  private generation = 0;
  private lastSampled = -1;
  private samples = new Float64Array(LATENCY_SAMPLES);
  private sampleCount = 0;

  /** Throws if the manifest does not match this build; the caller then plays the scripted bot instead. */
  constructor(private readonly policy: PolicyClient, private readonly fallback: BotBrain, manifest: PolicyManifest,
    delay = 1) {
    const problem = manifestProblem(manifest, delay);
    if (problem) throw new Error(`policy refused: ${problem}`);
    this.delay = delay;
    this.repeat = manifest.action_repeat;
  }

  reset(lv: Ported, side: Side): void {
    this.side = side;
    // A just-built level, before its first frame: what buildLevel builds the table from in the env. The distances
    // wait for the first frame (frame.ts buildLevel), so the first decide builds them.
    this.table = buildTable(lv);
    this.prepared = null;
    this.nav = null;
    this.hist.clear();
    this.frame = 1;
    this.generation++;
    this.lastSampled = -1;
    this.policy.clear();
    this.fallback.reset(lv, side);
  }

  decide(lv: Ported, lastJoint: number): number {
    const f = ++this.frame;
    // S(f-1) is the state after the frame that ran with lastJoint: the env pushes right after each frame.
    pushPartner(this.hist, lv, this.side, lastJoint);
    const base = this.generation * FRAME_SPAN;
    if (!this.nav) {
      this.nav = new NavDistance(lv);
      this.prepared = prepare(levelStatic(lv), [this.nav.plane(lv, 0), this.nav.plane(lv, 1)]);
    }
    if ((f - 2) % this.repeat === 0) {
      readState(lv, NO_HOST, this.table, lastJoint, this.hist, this.nav, this.state);
      readDyn(lv, this.dyn);
      const { grid, vec } = encode(this.prepared, this.dyn, this.state, this.side);
      this.policy.request(base + f - 1, grid, vec);
      this.requests++;
    }
    // Asked every frame so its own state follows the level, used only when the answer is late.
    const backup = this.fallback.decide(lv, lastJoint);
    const g = f - this.delay;
    if (g < 2) { this.idle++; return 0; }
    const id = base + 1 + this.repeat * Math.floor((g - 2) / this.repeat);
    const answer = this.policy.poll(id);
    if (!answer) { this.late++; return backup; }
    if (id !== this.lastSampled) { this.lastSampled = id; this.samples[this.sampleCount++ % LATENCY_SAMPLES] = answer.ms; }
    this.policyFrames++;
    return ACTIONS[answer.action] ?? 0;
  }

  /** Latency quantile (0-1) over the last LATENCY_SAMPLES answers, request to arrival, in ms; NaN with none. */
  latency(q: number): number {
    const n = Math.min(this.sampleCount, LATENCY_SAMPLES);
    if (!n) return NaN;
    const s = Array.from(this.samples.subarray(0, n)).sort((a, b) => a - b);
    return s[Math.min(n - 1, Math.floor(q * n))];
  }
  get p50(): number { return this.latency(0.5); }
  get p95(): number { return this.latency(0.95); }
}

