/**
 * The training env server: many copies of the real game, driven over a pipe.
 *
 * Python starts `node engine/dist/bot/envserver.js <N> [cache]` and owns its
 * stdin and stdout. Every request and reply is `u32 length` + that many bytes,
 * little-endian throughout; the first request byte is the op. The messages,
 * every field, and what the policy may not see are in bot/contract.md.
 *
 *   OP_HELLO   -> JSON {schema, engine, state, channels, scale, offset, angles, ...}
 *   OP_RESET   u16 env, u8 modeLen, mode, u8 num, u8 delay, u8 side, u8 first,
 *              u8 partner, u8 bot, u8 shadow, u32 seed, u16 prefixLen,
 *              prefixLen x u8 joint bits                             -> 1 record
 *   OP_STEP    u8 repeat, N x u8 joint bits                          -> N records
 *   OP_STEP_BOTH  as OP_STEP -> 2N records: per env the bot side's, then the
 *              other side's (with its own partner history); repeat 0 reads only
 *   OP_INFO    u16 env -> u32 jsonLen, JSON, int8 grid, u8 obstacles, f32 planes
 *   OP_ENCODE  u16 env [, u8 side] -> f32 grid, f32 vec: encode.ts's observation
 *              for the bot's side, or for `side` (the partner's, with its own history)
 *   OP_BRAIN   (nothing) -> N x u8: per env, the three bits the bot-side brain
 *              (shadow, else bot brain) decided for the last frame; 0 if none
 *   OP_TRACE   u16 env -> JSON {bot, partner}: each server brain's FSM state,
 *              state trace and plan (scripted brains; null otherwise), for logs
 *
 * A record is STATE_FLOATS x f32 (state.ts STATE_NAMES), u32 hashLevel, and
 * ROWS*COLS x u8 dyn bits.
 *
 * Behaviour the first env paid for, all kept: the snapshot is taken before
 * the level's first frame and every reset restores it and runs that frame
 * with the partner's keys only (frame.ts); only the bot's bits wait out the
 * delay; the key fields are the bits each frame ran with; each env saves the
 * global clock around its own frames; each env keeps an LRU of `cache` built
 * levels (a level plus its snapshot is ~7.5 MB).
 *
 * Route checkpoints, on when FBWG_ROUTE_CHECKPOINTS=1 (selfplay.py --demos sets
 * it): a reset with a recorded prefix (the backward curriculum
 * replays up to ~1,700 frames of a route, ~150 ms) snapshots the world every
 * CHECKPOINT frames along it, and a later reset of the same built level whose
 * prefix starts with a checkpoint's restores that and replays only the rest.
 * Same records either way (bot/tests/test_contract.py): a checkpoint holds the
 * world snapshot plus what no snapshot reaches -- the clock, both partner
 * histories and the keys -- and matches only the same first-frame keys.
 */
import { getClock, setClock } from "../game/game.js";
import { Snapshot } from "../net/snapshot.js";
import { SoundBus } from "../flash/flash.js";
import { hashLevel } from "../net/hash.js";
import { ENGINE_VERSION } from "../version.js";
import type { BotBrain } from "./brain.js";
import { toJoint } from "./brain.js";
import { BRAIN_IDS, brainById } from "./brains.js";
import { ScriptedBrain } from "./scripted.js";
import { type Built, buildLevel, firstFrame, frame } from "./frame.js";
import {
  COLS, ENTITY_FIELDS, ENTITY_SLOTS, FAN_FIELDS, FAN_SLOTS, HISTORY, HISTORY_FIELDS, KIND, LEVER_SLOTS,
  PartnerHistory, PUSHER_SLOTS, ROWS, SCHEMA_VERSION, STATE_FLOATS, STATE_NAMES, pushPartner, readDyn, readState,
} from "./state.js";
import { ANGLES, CHANNELS, OFFSET, SCALE, STATIC_CHANNELS, TIME_INDEX, VEC_FLOATS, encode } from "./encode.js";
import { useFileStore } from "./navstore.js";

export const STATE_BYTES = STATE_FLOATS * 4 + 4 + ROWS * COLS;
export const OP_RESET = 1;
export const OP_STEP = 2;
export const OP_INFO = 3;
export const OP_HELLO = 4;
export const OP_ENCODE = 5;
export const OP_TRACE = 6;
export const OP_BRAIN = 7;
export const OP_STEP_BOTH = 8;

// Finished distance fields come from (and go to) the shared file store: one build per machine, not per process.
useFileStore();

const CACHE = Number(process.argv[3] ?? 4);
if (!(CACHE >= 1)) throw new Error(`cache must be at least 1, got ${process.argv[3]}`);
if (new Uint8Array(new Float32Array([1]).buffer)[3] !== 0x3f) throw new Error("records are little-endian");

/**
 * Frames between route checkpoints, and how many one built level keeps (oldest dropped first). A checkpoint is
 * ~1.15 MB of typed arrays, so 16 cap a built level at ~18 MB; a reset replays at most 127 frames past one.
 * Off unless asked for: Go-Explore resets along many branching prefixes and would mostly churn them.
 */
const CHECKPOINTS_ON = process.env.FBWG_ROUTE_CHECKPOINTS === "1";
const CHECKPOINT = 128;
const CHECKPOINTS = 16;

interface Checkpoint {
  first: number;
  prefix: Uint8Array;
  snap: Snapshot;
  clock: number;
  hists: { buf: Float64Array; n: number }[];
  keys: number;
}

/** Per built level: its route checkpoints, oldest first. */
const checkpoints = new WeakMap<Built, Checkpoint[]>();

/** The checkpoint with the longest prefix that `prefix` starts with, after the same first-frame keys. */
function bestCheckpoint(c: Built, first: number, prefix: Uint8Array): Checkpoint | null {
  let best: Checkpoint | null = null;
  for (const k of checkpoints.get(c) ?? []) {
    if (k.first !== first || k.prefix.length > prefix.length || (best && k.prefix.length <= best.prefix.length)) continue;
    if (Buffer.compare(k.prefix, prefix.subarray(0, k.prefix.length)) === 0) best = k;
  }
  return best;
}

class Env {
  /** "mode-num" -> built level, least recently reset first. */
  private cache = new Map<string, Built>();
  private cur: Built | null = null;
  private clock = 0;
  private queue: number[] = [];
  private side = 0;
  /** The bot's three bits in the joint word: 7 Fireboy, 56 Watergirl. */
  private mine = 7;
  /** The bits the last frame ran with, for the key fields. */
  private keys = 0;
  /** The server brain playing the partner, and the one playing the bot (null: Python sends those bits). */
  private brain: BotBrain | null = null;
  private bot: BotBrain | null = null;
  /** A shadow brain on the bot side: decides every frame, its bits reported (OP_BRAIN), Python's applied. */
  private shadow: BotBrain | null = null;
  private brainBits = 0;
  /** Per side, the history of that side's partner: hists[s] is what side s's observation carries. */
  private hists = [new PartnerHistory(), new PartnerHistory()];
  private get hist(): PartnerHistory { return this.hists[this.side]; }
  private state = new Float32Array(STATE_FLOATS);
  private dyn = new Uint8Array(ROWS * COLS);

  reset(mode: string, num: number, delay: number, side: number, first: number, partner: number, bot: number,
    shadow: number, seed: number, prefix: Uint8Array): void {
    if (side !== 0 && side !== 1) throw new Error(`side must be 0 or 1, got ${side}`);
    if (first > 63) throw new Error(`first must be 6-bit, got ${first}`);
    for (const id of [partner, bot, shadow]) if (id && !BRAIN_IDS[id - 1]) throw new Error(`no brain ${id}`);
    if (bot && shadow) throw new Error("a bot brain and a shadow brain both on the bot side");
    const key = `${mode}-${num}`;
    let c = this.cache.get(key);
    if (c) {
      this.cache.delete(key);
      c.snap.restore();
    } else {
      c = buildLevel(mode, num);
    }
    this.cache.set(key, c);
    if (this.cache.size > CACHE) this.cache.delete(this.cache.keys().next().value!);
    this.cur = c;
    this.side = side;
    this.mine = side ? 56 : 7;
    for (const h of this.hists) h.clear();
    this.brainBits = 0;
    this.brain = brainById(partner, seed);
    this.brain?.reset(c.lv, (1 - side) as 0 | 1);
    // The bot's brain is reset before the first frame too, and asked nothing in it (runtime.ts SoloBot).
    this.bot = brainById(bot, (seed ^ 0x5bd1e995) >>> 0);
    this.bot?.reset(c.lv, side as 0 | 1);
    // A shadow is seeded as a bot brain would be, so it decides exactly as one would from the same frames.
    this.shadow = brainById(shadow, (seed ^ 0x5bd1e995) >>> 0);
    this.shadow?.reset(c.lv, side as 0 | 1);
    // The bot sends nothing in the first frame; the partner's keys count.
    this.keys = this.brain ? toJoint((1 - side) as 0 | 1, this.brain.decide(c.lv, 0)) : first & ~this.mine;
    firstFrame(c, this.keys);
    this.pushHistories();
    // A recorded start (curriculum): joint bits as they ran, no delay, no brain. From the nearest checkpoint.
    const firstKeys = this.keys;
    let from = 0;
    const ck = CHECKPOINTS_ON && prefix.length >= CHECKPOINT ? bestCheckpoint(c, firstKeys, prefix) : null;
    if (ck) {
      ck.snap.restore();
      setClock(ck.clock);
      ck.hists.forEach((h, s) => this.hists[s].load(h));
      this.keys = ck.keys;
      from = ck.prefix.length;
    }
    for (let i = from; i < prefix.length; i++) {
      this.keys = prefix[i] & 63;
      frame(c.lv, this.keys);
      this.pushHistories();
      if (CHECKPOINTS_ON && (i + 1) % CHECKPOINT === 0) this.checkpoint(c, firstKeys, prefix.subarray(0, i + 1));
    }
    this.clock = getClock();
    // Rebuilt, not emptied: presses from the last episode must not leak.
    this.queue = new Array<number>(delay).fill(0);
  }

  /** Keep the world as it stands after `prefix` (unless already kept), for later resets along the same route. */
  private checkpoint(c: Built, first: number, prefix: Uint8Array): void {
    const list = checkpoints.get(c) ?? [];
    if (list.some((k) => k.first === first && Buffer.compare(k.prefix, prefix) === 0)) return;
    list.push({ first, prefix: prefix.slice(), snap: new Snapshot().capture([c.host]), clock: getClock(),
                hists: this.hists.map((h) => h.save()), keys: this.keys });
    if (list.length > CHECKPOINTS) list.shift();
    checkpoints.set(c, list);
  }

  private get level(): Built {
    if (!this.cur) throw new Error("step or read before the first reset");
    return this.cur;
  }

  /**
   * Run `repeat` frames: the bot's bits (Python's, or the bot brain's) go
   * through the delay queue, the partner's (Python's, or the partner brain's)
   * apply at once.
   */
  step(bits: number, repeat: number): void {
    const { lv } = this.level;
    setClock(this.clock);
    for (let i = 0; i < repeat; i++) {
      const brain = this.bot ?? this.shadow;
      if (brain) this.brainBits = brain.decide(lv, this.keys) & 7;
      this.queue.push(this.bot ? toJoint(this.side as 0 | 1, this.brainBits) : bits & this.mine);
      const partner = this.brain
        ? toJoint((1 - this.side) as 0 | 1, this.brain.decide(lv, this.keys))
        : bits & ~this.mine & 63;
      this.keys = this.queue.shift()! | partner;
      frame(lv, this.keys);
      this.pushHistories();
    }
    this.clock = getClock();
  }

  /** After a frame: each side's history of its partner. */
  private pushHistories(): void {
    const { lv } = this.level;
    pushPartner(this.hists[0], lv, 0, this.keys);
    pushPartner(this.hists[1], lv, 1, this.keys);
  }

  get botSide(): number { return this.side; }

  /** The bot-side brain's bits for the last frame (OP_BRAIN). */
  get lastBrainBits(): number { return this.brainBits; }

  private read(side = this.side): void {
    const { lv, host, table, nav } = this.level;
    readState(lv, host, table, this.keys, this.hists[side], nav, this.state);
    readDyn(lv, this.dyn);
  }

  /** Write one record at `off` in `out`: the bot side's, or `side`'s (its own partner history). */
  writeState(out: Uint8Array, off: number, side = this.side): void {
    this.read(side);
    out.set(new Uint8Array(this.state.buffer), off);
    new DataView(out.buffer, out.byteOffset).setUint32(off + STATE_FLOATS * 4, parseInt(hashLevel(this.level.lv), 16), true);
    out.set(this.dyn, off + STATE_FLOATS * 4 + 4);
  }

  info(): Uint8Array {
    const { lv, table, info, prepared, key } = this.level;
    const json = Buffer.from(JSON.stringify({
      key,
      fireDoor: info.fireDoor, waterDoor: info.waterDoor,
      spawns: { fire: [lv.StartPosFire.x, lv.StartPosFire.y], water: [lv.StartPosWater.x, lv.StartPosWater.y] },
      kinds: table.ents.map((e) => e.kind),
      leverLinks: table.leverLinks.slice(0, lv.myLevers.length),
      pusherLinks: table.pusherLinks.slice(0, lv.myPushers.length),
      fans: lv.myWinds.length, RDcount: lv.RDcount, BDcount: lv.BDcount,
    }));
    const planes = new Uint8Array(prepared.planes.buffer, prepared.planes.byteOffset, prepared.planes.byteLength);
    const out = new Uint8Array(4 + json.length + 2 * ROWS * COLS + planes.length);
    new DataView(out.buffer).setUint32(0, json.length, true);
    out.set(json, 4);
    out.set(new Uint8Array(info.grid.buffer), 4 + json.length);
    out.set(info.obstacles, 4 + json.length + ROWS * COLS);
    out.set(planes, 4 + json.length + 2 * ROWS * COLS);
    return out;
  }

  /** The server brains' FSM traces (scripted brains only). */
  traces(): Uint8Array {
    const one = (b: BotBrain | null) => (b instanceof ScriptedBrain
      ? { state: b.state, trace: b.trace, steps: b.steps, reaction: b.reaction } : null);
    return Buffer.from(JSON.stringify({ bot: one(this.bot), partner: one(this.brain) }));
  }

  /** encode.ts's observation for `side` (default the bot's), with that side's own partner history. */
  encoded(side = this.side): Uint8Array {
    if (side !== 0 && side !== 1) throw new Error(`side must be 0 or 1, got ${side}`);
    this.read(side);
    const { grid, vec } = encode(this.level.prepared, this.dyn, this.state, side);
    const out = new Uint8Array(grid.byteLength + vec.byteLength);
    out.set(new Uint8Array(grid.buffer));
    out.set(new Uint8Array(vec.buffer), grid.byteLength);
    return out;
  }
}

const envs: Env[] = Array.from({ length: Number(process.argv[2] ?? 1) }, () => new Env());

function envAt(i: number): Env {
  const e = envs[i];
  if (!e) throw new Error(`env ${i} out of range (have ${envs.length})`);
  return e;
}

const HELLO = Buffer.from(JSON.stringify({
  schema: SCHEMA_VERSION, engine: ENGINE_VERSION, state: STATE_NAMES,
  rows: ROWS, cols: COLS, channels: CHANNELS, staticChannels: STATIC_CHANNELS,
  scale: SCALE, offset: OFFSET, angles: ANGLES, time: TIME_INDEX, vec: VEC_FLOATS,
  slots: { lever: LEVER_SLOTS, pusher: PUSHER_SLOTS, entity: ENTITY_SLOTS, fan: FAN_SLOTS, history: HISTORY },
  fields: { entity: ENTITY_FIELDS, fan: FAN_FIELDS, history: HISTORY_FIELDS },
  kinds: KIND, brains: BRAIN_IDS,
}));

/** Decode one request payload and return the reply payload. */
function handle(req: Buffer): Uint8Array {
  const op = req[0];
  switch (op) {
    case OP_RESET: {
      const env = envAt(req.readUInt16LE(1));
      const len = req[3];
      const mode = req.toString("ascii", 4, 4 + len);
      const at = 4 + len;
      const n = req.readUInt16LE(at + 11);
      if (req.length !== at + 13 + n) throw new Error(`reset is ${req.length} bytes, want ${at + 13 + n}`);
      env.reset(mode, req[at], req[at + 1], req[at + 2], req[at + 3], req[at + 4], req[at + 5], req[at + 6],
        req.readUInt32LE(at + 7), req.subarray(at + 13));
      const out = new Uint8Array(STATE_BYTES);
      env.writeState(out, 0);
      return out;
    }
    case OP_STEP:
    case OP_STEP_BOTH: {
      const repeat = req[1];
      if (req.length !== 2 + envs.length) throw new Error(`step carries ${req.length - 2} inputs for ${envs.length} envs`);
      const both = op === OP_STEP_BOTH ? 2 : 1;
      const out = new Uint8Array(STATE_BYTES * envs.length * both);
      envs.forEach((e, i) => {
        e.step(req[2 + i], repeat);
        e.writeState(out, i * both * STATE_BYTES);
        if (both === 2) e.writeState(out, (2 * i + 1) * STATE_BYTES, 1 - e.botSide);
      });
      // Nothing queues while frames replay, but keep it empty for the life of the process.
      SoundBus.queue.length = 0;
      return out;
    }
    case OP_INFO:
      return envAt(req.readUInt16LE(1)).info();
    case OP_ENCODE:
      return req.length > 3 ? envAt(req.readUInt16LE(1)).encoded(req[3]) : envAt(req.readUInt16LE(1)).encoded();
    case OP_BRAIN:
      return Uint8Array.from(envs, (e) => e.lastBrainBits);
    case OP_TRACE:
      return envAt(req.readUInt16LE(1)).traces();
    case OP_HELLO:
      return HELLO;
    default:
      throw new Error(`unknown op ${op}`);
  }
}

// ---- framing: u32 length + payload, both directions ------------------------

let pending: Buffer = Buffer.alloc(0);
process.stdin.on("data", (chunk: Buffer) => {
  pending = pending.length ? Buffer.concat([pending, chunk]) : chunk;
  while (pending.length >= 4) {
    const len = pending.readUInt32LE(0);
    if (pending.length < 4 + len) break;
    const reply = handle(pending.subarray(4, 4 + len));
    pending = pending.subarray(4 + len);
    const head = Buffer.alloc(4);
    head.writeUInt32LE(reply.byteLength, 0);
    process.stdout.write(Buffer.concat([head, reply]));
  }
});
