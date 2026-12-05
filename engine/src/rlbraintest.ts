/**
 * RlBrain (bot/rlbrain.ts), with no browser and no worker.
 *
 *  * a manifest for another schema, engine, shape or delay is refused;
 *  * on adventure 1, the observation RlBrain sends for each decision is the one
 *    the env server encodes (OP_ENCODE) for the same frames, byte for byte, and
 *    every frame runs with the joint keys the env runs with, for several
 *    (action_repeat, delay) pairs: the delay queue, the repeat and the first
 *    frame line up exactly;
 *  * an answer that is not back in time is covered by the fallback and counted;
 *  * reset forgets every pending answer;
 *  * onnxruntime-web (the browser's WASM runtime, here in Node) gives the
 *    logits bot/export.py's numpy_forward gives for the test model. Skipped,
 *    loudly, if onnxruntime-web is not installed.
 *
 * The env side below is envserver.ts's Env.reset / step / encoded, line for
 * line, over the same frame.ts functions: envserver.ts itself owns stdin.
 */
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { getClock, setClock } from "./game/game.js";
import { ACTIONS, FIREBOY, WATERGIRL, toJoint, type BotBrain, type Side } from "./bot/brain.js";
import { type Built, buildLevel, firstFrame, frame } from "./bot/frame.js";
import { encode } from "./bot/encode.js";
import { PartnerHistory, ROWS, COLS, STATE_FLOATS, pushPartner, readDyn, readState } from "./bot/state.js";
import { RlBrain, type PolicyAnswer, type PolicyClient, type PolicyManifest } from "./bot/rlbrain.js";
import type { Ported } from "./ported.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
let failures = 0;
function check(what: string, got: unknown, want: unknown): void {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  if (!ok) failures++;
  console.log(`  ${ok ? "ok  " : "FAIL"} ${what}: ${JSON.stringify(got)}` + (ok ? "" : ` (expected ${JSON.stringify(want)})`));
}

const fixture = JSON.parse(readFileSync(join(ROOT, "engine/test/rlparity.json"), "utf8"));
const MANIFEST: PolicyManifest = JSON.parse(readFileSync(join(ROOT, "app/public/models", fixture.manifest), "utf8"));
const withRepeat = (k: number): PolicyManifest => ({ ...MANIFEST, action_repeat: k });
const frameOf = (id: number): number => id % 2 ** 24;

/** Answers at once (or `lag` frames after the request): action index policy(frame of the observation). */
class FakeClient implements PolicyClient {
  now = 0;
  cleared = 0;
  sent = new Map<number, { grid: Float32Array; vec: Float32Array; at: number }>();
  ids: number[] = [];
  constructor(private policy: (frame: number) => number, private lag = 0) {}
  request(id: number, grid: Float32Array, vec: Float32Array): void { this.sent.set(id, { grid, vec, at: this.now }); this.ids.push(id); }
  poll(id: number): PolicyAnswer | null {
    const s = this.sent.get(id);
    return s && this.now >= s.at + this.lag ? { action: this.policy(frameOf(id)), ms: this.lag } : null;
  }
  clear(): void { this.cleared++; this.sent.clear(); }
}

class Const implements BotBrain {
  resets = 0;
  constructor(private bits: number) {}
  reset(): void { this.resets++; }
  decide(): number { return this.bits; }
}

/** envserver.ts Env, for one level, Python partner (partner byte 0), no prefix. */
class Env {
  hist = new PartnerHistory();
  state = new Float32Array(STATE_FLOATS);
  dyn = new Uint8Array(ROWS * COLS);
  keys = 0;
  clock = 0;
  queue: number[] = [];
  mine = 7;
  constructor(readonly c: Built, readonly side: number) {}
  reset(delay: number, first: number): void {
    this.c.snap.restore();
    this.mine = this.side ? 56 : 7;
    this.hist.clear();
    this.keys = first & ~this.mine;
    firstFrame(this.c, this.keys);
    pushPartner(this.hist, this.c.lv, this.side, this.keys);
    this.clock = getClock();
    this.queue = new Array<number>(delay).fill(0);
  }
  step(bits: number): void {
    setClock(this.clock);
    this.queue.push(bits & this.mine);
    const partner = bits & ~this.mine & 63;
    this.keys = this.queue.shift()! | partner;
    frame(this.c.lv, this.keys);
    pushPartner(this.hist, this.c.lv, this.side, this.keys);
    this.clock = getClock();
  }
  encoded(): { grid: Float32Array; vec: Float32Array } {
    const { lv, host, table, bfs, prepared } = this.c;
    readState(lv, host, table, this.keys, this.hist, bfs, this.state);
    readDyn(lv, this.dyn);
    return encode(prepared, this.dyn, this.state, this.side);
  }
}

const same = (a: Float32Array, b: Float32Array): boolean =>
  a.length === b.length && Buffer.compare(Buffer.from(a.buffer, a.byteOffset, a.byteLength), Buffer.from(b.buffer, b.byteOffset, b.byteLength)) === 0;

/** The player's keys on frame f: walk right, then left, hopping now and then. */
const human = (f: number): number => (f % 60 < 35 ? 2 : 1) | (f % 23 === 0 ? 4 : 0);
/** The fake policy: walk and jump, mostly right. */
const policy = (t: number): number => [2, 2, 5, 0, 2, 1, 5, 2][(t * 5 >> 1) % 8];

console.log("manifest refusal");
{
  const refused = (m: Partial<PolicyManifest>, delay = 1): string => {
    try { new RlBrain(new FakeClient(policy), new Const(0), { ...MANIFEST, ...m } as PolicyManifest, delay); return "accepted"; }
    catch (e) { return (e as Error).message.split(":")[1]?.trim().split(" ")[0] ?? "?"; }
  };
  check("the test model's manifest is accepted", refused({}), "accepted");
  check("another observation schema", refused({ obs_schema: 8 }), "obs_schema");
  check("no observation schema", refused({ obs_schema: undefined }), "obs_schema");
  check("another engine", refused({ engine_version: "temple-0" }), "engine_version");
  check("another manifest format", refused({ schema_version: 2 }), "manifest");
  check("another grid shape", refused({ inputs: { grid: [18, 29, 39], vec: MANIFEST.inputs.vec } }), "inputs.grid");
  check("a delay it was not trained on", refused({ delays_trained: [0, 2] }), "delay");
  check("a bad action repeat", refused({ action_repeat: 0 }), "action_repeat");
}

console.log("\nparity with the env server on adventure 1");
const envLevel = { [FIREBOY]: buildLevel("adventure", 1), [WATERGIRL]: buildLevel("adventure", 1) };
const playLevel = buildLevel("adventure", 1);
for (const [side, k, delay] of [[FIREBOY, 1, 0], [FIREBOY, 1, 1], [WATERGIRL, 3, 1], [FIREBOY, 2, 2], [WATERGIRL, 4, 0]] as [Side, number, number][]) {
  const env = new Env(envLevel[side], side);
  const client = new FakeClient(policy);
  const brain = new RlBrain(client, new Const(0), withRepeat(k), delay);
  const h = (1 - side) as Side;
  // The browser: SoloBot.beforeStep over a just-built level.
  playLevel.snap.restore();
  const lv: Ported = playLevel.lv;
  brain.reset(lv, side);
  firstFrame(playLevel, toJoint(h, human(1)));
  let last = toJoint(h, human(1)), clock = getClock();
  env.reset(delay, toJoint(h, human(1)));
  let obsOk = 0, obsBad = 0, keysBad = 0, frames = 1, action = 0;
  for (let f = 2; f <= 200 && !lv.pause; f++) {
    setClock(clock);
    const own = brain.decide(lv, last);
    last = toJoint(h, human(f)) | toJoint(side, own);
    frame(lv, last);
    clock = getClock();
    // Python: observe every k frames, act, step one frame at a time (the partner's keys change every frame).
    if ((f - 2) % k === 0) {
      const o = env.encoded();
      const sent = [...client.sent.entries()].find(([id]) => frameOf(id) === f - 1)?.[1];
      if (sent && same(sent.grid, o.grid) && same(sent.vec, o.vec)) obsOk++; else obsBad++;
      action = policy(f - 1);
    }
    env.step(toJoint(side, ACTIONS[action]) | toJoint(h, human(f)));
    if (env.keys !== last) keysBad++;
    frames = f;
  }
  const tag = `${side ? "Watergirl" : "Fireboy"}, repeat ${k}, delay ${delay}`;
  // A death pauses the level (the brain is not asked again), so a run may end early.
  check(`${tag}: ran 100+ frames (${frames})`, frames >= 100, true);
  check(`${tag}: observations equal the env's`, [obsOk > 0, obsBad], [true, 0]);
  check(`${tag}: every frame ran with the env's keys`, keysBad, 0);
  check(`${tag}: frames played idle (the env's delay queue starts empty) / late`, [brain.idle, brain.late], [delay, 0]);
}

console.log("\nlate answers fall back");
{
  const lv: Ported = playLevel.lv;
  const run = (k: number, delay: number, lag: number): { late: number[]; bits: number[]; brain: RlBrain } => {
    playLevel.snap.restore();
    const client = new FakeClient(() => 2, lag);
    const brain = new RlBrain(client, new Const(1), withRepeat(k), delay);
    brain.reset(lv, FIREBOY);
    firstFrame(playLevel, 0);
    const late: number[] = [], bits: number[] = [];
    for (let f = 2; f <= 13; f++) {
      client.now = f;
      const b = brain.decide(lv, 0);
      bits.push(b);
      if (b === 1) late.push(f);
      frame(lv, 0);
    }
    return { late, bits, brain };
  };
  {
    const { late, brain } = run(1, 1, 1);
    check("repeat 1, delay 1, answers one frame later: never late", [late, brain.late], [[], 0]);
  }
  {
    const { late, brain, bits } = run(1, 1, 2);
    check("answers two frames later: every frame after the idle one is late", [late.length, brain.late, bits[0]], [11, 11, 0]);
  }
  {
    const { late, brain } = run(3, 1, 2);
    check("repeat 3, answers two frames later: only each block's first frame is late", late, [3, 6, 9, 12]);
    check("and counted", [brain.late, brain.policyFrames, brain.idle], [4, 7, 1]);
    check("latency samples are kept", [brain.p50, brain.p95], [2, 2]);
  }
}

console.log("\nreset forgets pending answers");
{
  const lv: Ported = playLevel.lv;
  const client = new FakeClient(() => 2);
  const fallback = new Const(1);
  const brain = new RlBrain(client, fallback, withRepeat(1), 1);
  playLevel.snap.restore();
  brain.reset(lv, FIREBOY);
  firstFrame(playLevel, 0);
  for (let f = 2; f <= 6; f++) { brain.decide(lv, 0); frame(lv, 0); }
  const before = client.ids.slice();
  playLevel.snap.restore();
  brain.reset(lv, FIREBOY);
  firstFrame(playLevel, 0);
  const first = brain.decide(lv, 0);
  const after = client.ids.slice(before.length);
  check("the client is cleared and the fallback reset", [client.cleared, fallback.resets], [2, 2]);
  check("the first decision after a reset is idle, not a stale answer", first, 0);
  check("new ids restart at frame 1 and never collide with old ones", [after.map(frameOf), Math.min(...after) > Math.max(...before)], [[1], true]);
}

console.log("\nonnxruntime-web (WASM, in Node) vs numpy_forward on the test model");
{
  let ort: Ported = null;
  try { ort = createRequire(join(ROOT, "app", "package.json"))("onnxruntime-web"); } catch { /* not installed */ }
  if (!ort) {
    console.log("  SKIP onnxruntime-web is not installed (npm --prefix app install)");
  } else {
    ort.env.wasm.numThreads = 1;
    const session = await ort.InferenceSession.create(readFileSync(join(ROOT, "app/public/models", fixture.model)), { executionProviders: ["wasm"] });
    const [, c, hh, w] = [1, ...MANIFEST.inputs.grid];
    const n = MANIFEST.inputs.vec[0];
    for (const cs of fixture.cases) {
      const grid = Float32Array.from({ length: c * hh * w }, (_, i) => ((i * 7919 + cs.seed * 104729) % 1000) / 1000);
      const vec = Float32Array.from({ length: n }, (_, j) => ((j * 31 + cs.seed * 17) % 200) / 100 - 1);
      const out = await session.run({ grid: new ort.Tensor("float32", grid, [1, c, hh, w]), vec: new ort.Tensor("float32", vec, [1, n]) });
      const logits: number[] = Array.from(out.logits.data);
      const diff = Math.max(...logits.map((v, i) => Math.abs(v - cs.logits[i])));
      const top = logits.indexOf(Math.max(...logits));
      check(`case ${cs.seed}: same argmax, logits within 1e-4 (max diff ${diff.toExponential(1)})`, [top, diff < 1e-4], [cs.argmax, true]);
    }
  }
}

console.log("\n" + (failures === 0 ? "RL BRAIN TEST PASSED" : `RL BRAIN TEST FAILED (${failures})`));
process.exit(failures === 0 ? 0 : 1);
