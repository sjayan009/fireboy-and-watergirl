/**
 * M1c, the controller spike (plan v2): can a small learned controller carry out one engine-compiled move from varied
 * starts nearly as well as re-planning that move by search, at under 1 ms a decision?
 *
 * Everything engine-side lives here, so the spike touches neither macrosearch.ts nor navcompile.ts (M1 owns those):
 *   moves     per level and character, navcompile's procedure (stand on each place of the first arrangement, run every
 *             macro, partner idle), keeping per (from, to) the fastest macro: the canonical move and its frames.
 *   starts    a move's start, perturbed: x jittered within the place, settled, then a horizontal speed set. Kept only
 *             if the mover still stands on the place.
 *   expert    the one-move re-plan: every macro run open-loop from the current state; the fastest that reaches the
 *             target wins. From a start it is the open-loop re-plan the gate compares with; mid-move it labels DAgger.
 *   success   navcompile's test: the mover grounded, landing() the target place, the lever and button bits those of
 *             the canonical move's landing, nobody dead, within 2x the canonical frames.
 *   control   a small MLP over features(): the mover's speed and grounding, the target relative to it, the frames
 *             gone, and an 11x9 patch of the mover's own cell kinds (nav.ts codes, per character and arrangement).
 *             Six actions: left / none / right, with or without up. Plain TS forward pass (weights from bot/m1c.py).
 *
 *   node engine/dist/bot/movectl.js gen   <levels> <out prefix> <perturbed starts per move> <seed> [moves per character]
 *   node engine/dist/bot/movectl.js dagger <levels> <weights.json> <out prefix> <starts per move> <seed> <label prob> [moves]
 *   node engine/dist/bot/movectl.js eval  <levels> <weights.json|-> <starts per level> <seed>  -> JSON on stdout
 *
 * gen/dagger write <out>.f32 (FEATS floats a frame), <out>.u8 (PATCH cell codes, then the label), <out>.json (counts,
 * and per frame the level index, so Python can split by level).
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { ENGINE_VERSION } from "../version.js";
import { b2Vec2 } from "../box2d/box2d.js";
import { getClock, setClock } from "../game/game.js";
import { Snapshot } from "../net/snapshot.js";
import type { Ported } from "../ported.js";
import { type Built, buildLevel, firstFrame, frame } from "./frame.js";
import { WALL, type NavGraph } from "./nav.js";
import { landing } from "./navdist.js";
import { MACROS, type Macro } from "./navcompile.js";
import { COLS, ROWS } from "./state.js";

const HORIZON = 70;
const SETTLE = 4;
const WHO = ["fire", "water"] as const;
export const FEATS = 9;
const PW = 11, PH = 9;
export const PATCH = PW * PH;
/** Action a: horizontal [-1, 0, 1][a % 3], up when a >= 3. */
export const ACTIONS = 6;

/** navcompile's key for frame t of a macro: horizontal and up. */
function macroKey(mac: Macro, t: number): [number, boolean] {
  const [a, k, then] = mac.pattern;
  const h = t < mac.pre ? (mac.idle ? 0 : 1) : t - mac.pre < k ? a : then;
  return [h * mac.d, mac.jump && t === mac.pre];
}
const toAction = (h: number, up: boolean): number => h + 1 + (up ? 3 : 0);
function bits(who: 0 | 1, a: number): number {
  const h = (a % 3) - 1;
  const b = (h < 0 ? 1 : 0) | (h > 0 ? 2 : 0) | (a >= 3 ? 4 : 0);
  return who ? b << 3 : b;
}

/** One level and character in its first arrangement: everything the rollouts share. */
class Mover {
  readonly g: NavGraph;
  readonly me: Ported;
  readonly base: Snapshot;
  readonly clock0: number;

  constructor(readonly b: Built, readonly who: 0 | 1) {
    this.g = b.nav.field(who, `${b.nav.arrangement(b.lv)}|0`).g;
    this.me = who ? b.lv.pers2 : b.lv.pers1;
    this.base = new Snapshot().capture([b.host]);
    this.clock0 = getClock();
  }

  // Read straight from the bodies, as state.ts readState does (it computes the whole observation: ~10x the cost).
  /** state.ts grounded(): the game's jump check, the most negative contact normal y under -0.2. */
  get grounded(): boolean {
    const cl = this.b.lv.myContactListener;
    for (const n of this.who ? cl.contactStack2 : cl.contactStack1) if (n.y < -0.2) return true;
    return false;
  }
  get dead(): boolean { const cl = this.b.lv.myContactListener; return !!(cl.deadFire || cl.deadWater); }
  /** The lever and button bits (state.ts: a lever on its `onis` side is on; a button sunk past 0.25 is down). */
  sig(): string {
    let out = "";
    for (const j of this.b.lv.myLevers as Ported[]) {
      const side = j.GetUserData().GetUserData().onis === "l" ? 1 : -1;
      out += side * j.GetJointAngle() > 0 ? "1" : "0";
    }
    for (const q of this.b.lv.myPushers as Ported[]) {
      const body: Ported = q.GetUserData();
      out += body && body.GetPosition().y - body.GetUserData().originy > 0.25 ? "1" : "0";
    }
    return out;
  }
  place(): number { const p = this.me.GetPosition(); return landing(this.g, p.x, p.y); }
  at(m: number, sig: string): boolean { return this.grounded && !this.dead && this.place() === m && this.sig() === sig; }

  /** Stand on place n (x offset dx), settle, then set speed vx. False if it doesn't stand on n after. */
  stand(n: number, dx = 0, vx = 0): boolean {
    this.base.restore();
    setClock(this.clock0);
    const o = this.g.nodes[n];
    this.me.SetXForm(new b2Vec2(o.c + dx, o.y - 0.05), 0);
    this.me.SetLinearVelocity(new b2Vec2(0, 0));
    this.me.SetAngularVelocity(0);
    this.me.WakeUp();
    for (let i = 0; i < SETTLE; i++) frame(this.b.lv, 0);
    if (!this.grounded || this.dead || this.place() !== n) return false;
    if (vx) { this.me.SetLinearVelocity(new b2Vec2(vx, this.me.GetLinearVelocity().y)); this.me.WakeUp(); }
    return true;
  }

  step(a: number): void { frame(this.b.lv, bits(this.who, a)); }

  /**
   * The one-move re-plan from the current state: each macro open-loop, the fastest to stand on m with bits sig
   * within `left` frames. Returns its index and frames, or null. Leaves the state as it found it.
   */
  expert(m: number, sig: string, left: number, first = -1): { mac: number; frames: number; idle?: true } | null {
    const at = new Snapshot().capture([this.b.host]);
    const clock = getClock();
    let best: { mac: number; frames: number; idle?: true } | null = null;
    const ms = MACROS;
    // -1: no keys at all (mid-air, letting go can be the move). `first` (the canonical macro) goes first: once
    // something reaches m, every later try is cut at that many frames, so a good first guess saves most of the work.
    const order = first >= 0 ? [first, -1, ...ms.keys()].filter((i, k) => k < 2 || i !== first) : [-1, ...ms.keys()];
    for (const i of order) {
      at.restore();
      setClock(clock);
      const lim = Math.min(left, HORIZON, best ? best.frames - 1 : Infinity);
      const pre = i < 0 ? 0 : ms[i].pre;
      let air = !this.grounded;
      for (let t = 0; t < lim; t++) {
        const [h, up] = i < 0 ? [0, false] : macroKey(ms[i], t);
        this.step(toAction(h, up));
        if (this.dead) break;
        if (this.at(m, sig)) { best = i < 0 ? { mac: -1, frames: t + 1, idle: true } : { mac: i, frames: t + 1 }; break; }
        // The move is over once it lands somewhere else, or stands still past its run-up (compileMoves' end rule):
        // without this, every miss ran its full `lim` frames, and off-course DAgger states are mostly misses.
        if (!this.grounded) { air = true; continue; }
        if (t >= pre && (air || (t > 3 && Math.abs(this.me.GetLinearVelocity().x) < 0.05))) break;
      }
    }
    at.restore();
    setClock(clock);
    return best;
  }

  /** The controller's input: mover state and target relative to it, frames gone, then its cell-kind patch. */
  features(target: number, t: number, f: Float32Array, patch: Uint8Array): void {
    const p = this.me.GetPosition(), v = this.me.GetLinearVelocity();
    const x = p.x, y = p.y;
    const o = this.g.nodes[target];
    const cx = Math.round(x), cy = Math.round(y);
    f[0] = (o.c - x) / 8; f[1] = (o.y - y) / 8;
    f[2] = v.x / 8; f[3] = v.y / 14;
    f[4] = this.grounded ? 1 : 0; f[5] = t / HORIZON;
    f[6] = x - cx; f[7] = y - cy; f[8] = (this.who ? this.b.lv.prohibjump2 : this.b.lv.prohibjump1) ? 1 : 0;
    let k = 0;
    for (let dr = -(PH >> 1); dr <= PH >> 1; dr++) {
      for (let dc = -(PW >> 1); dc <= PW >> 1; dc++) {
        const r = cy + dr, c = cx + dc;
        patch[k++] = r < 0 || r >= ROWS || c < 0 || c >= COLS ? WALL : this.g.g[r * COLS + c];
      }
    }
  }
}

/** The fastest macro per (from, to): the canonical moves, with the landing's bits. */
interface Move { n: number; m: number; mac: number; frames: number; sig: string }
const CACHE = process.env.FBWG_M1C_MOVES ?? "bot/runs/m1c/moves";
function canonical(mv: Mover): Move[] {
  const path = `${CACHE}/${mv.b.key}.${WHO[mv.who]}.${ENGINE_VERSION}.json`;
  if (existsSync(path)) return JSON.parse(readFileSync(path, "utf8"));
  const out = compileMoves(mv);
  mkdirSync(CACHE, { recursive: true });
  writeFileSync(path, JSON.stringify(out));
  return out;
}
function compileMoves(mv: Mover): Move[] {
  const best = new Map<string, Move>();
  const ms = MACROS;
  for (let n = 0; n < mv.g.nodes.length; n++) {
    if (!mv.stand(n)) continue;
    const at = new Snapshot().capture([mv.b.host]);
    const clock = getClock();
    for (let i = 0; i < ms.length; i++) {
      at.restore();
      setClock(clock);
      let air = false;
      for (let t = 0; t < HORIZON; t++) {
        const [h, up] = macroKey(ms[i], t);
        mv.step(toAction(h, up));
        if (mv.dead) break;
        if (t < ms[i].pre) { if (!mv.grounded) break; continue; }
        if (!mv.grounded) { air = true; continue; }
        const m = mv.place();
        const done = air || ms[i].jump;
        if (done && t <= ms[i].pre) continue;
        if (m >= 0 && m !== n) {
          const key = `${n},${m}`, old = best.get(key);
          if (!old || t + 1 < old.frames) best.set(key, { n, m, mac: i, frames: t + 1, sig: mv.sig() });
        }
        if (done) break;
        if (Math.abs(mv.me.GetLinearVelocity().x) < 0.05 && t > 3) break;
      }
    }
  }
  return [...best.values()];
}

/** xorshift32, so a seed gives the same starts in every run. */
function rng(seed: number): () => number {
  let s = seed >>> 0 || 1;
  return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
}

/** A perturbed start of move mv: x within +-0.35 of the place, speed +-3. False if it doesn't stand on the place. */
function perturbed(m: Mover, mv: Move, r: () => number): boolean {
  return m.stand(mv.n, (r() * 2 - 1) * 0.35, (r() * 2 - 1) * 3);
}

/** The MLP (bot/m1c.py's export): ReLU layers, argmax over ACTIONS. */
interface Net { mean: number[]; std: number[]; layers: { W: number[][]; b: number[] }[] }
function makePolicy(net: Net): (f: Float32Array, patch: Uint8Array) => number {
  const nin = FEATS + PATCH * 8;
  const x = new Float32Array(nin);
  const Ws = net.layers.map((l) => l.W.map((row) => Float32Array.from(row)));
  const bs = net.layers.map((l) => Float32Array.from(l.b));
  const bufs = net.layers.map((l) => new Float32Array(l.b.length));
  return (f, patch) => {
    x.fill(0);
    for (let i = 0; i < FEATS; i++) x[i] = (f[i] - net.mean[i]) / net.std[i];
    for (let k = 0; k < PATCH; k++) x[FEATS + k * 8 + patch[k]] = 1;
    let inp: Float32Array = x;
    for (let l = 0; l < Ws.length; l++) {
      const out = bufs[l], W = Ws[l], b = bs[l], last = l === Ws.length - 1;
      for (let o = 0; o < out.length; o++) {
        const row = W[o];
        let v = b[o];
        for (let i = 0; i < inp.length; i++) v += row[i] * inp[i];
        out[o] = last || v > 0 ? v : 0;
      }
      inp = out;
    }
    let a = 0;
    for (let i = 1; i < inp.length; i++) if (inp[i] > inp[a]) a = i;
    return a;
  };
}

/** Frames written for training: features, patch, label, level index. */
class Sink {
  f: number[] = []; u: number[] = []; lvl: number[] = []; frames = 0;
  add(f: Float32Array, patch: Uint8Array, label: number, li: number): void {
    for (const v of f) this.f.push(v);
    for (const v of patch) this.u.push(v);
    this.u.push(label);
    this.lvl.push(li);
    this.frames++;
  }
  write(out: string, meta: object): void {
    writeFileSync(`${out}.f32`, Buffer.from(Float32Array.from(this.f).buffer));
    writeFileSync(`${out}.u8`, Buffer.from(Uint8Array.from(this.u).buffer));
    writeFileSync(`${out}.json`, JSON.stringify({ ...meta, frames: this.frames, feats: FEATS, patch: PATCH, level: this.lvl }));
  }
}

function load(name: string): Built {
  const [m, num] = name.split("-");
  const b = buildLevel(m, Number(num));
  firstFrame(b, 0);
  return b;
}

/** Roll the controller from the current state toward mv; DAgger labels with probability p. Returns success. */
function rollout(m: Mover, mv: Move, policy: (f: Float32Array, p: Uint8Array) => number, sink: Sink | null,
  li: number, p: number, r: () => number, timing?: { n: number; ms: number }): boolean {
  const f = new Float32Array(FEATS), patch = new Uint8Array(PATCH);
  const lim = 2 * mv.frames;
  for (let t = 0; t < lim; t++) {
    m.features(mv.m, t, f, patch);
    if (sink && r() < p) {
      const e = m.expert(mv.m, mv.sig, lim - t, mv.mac);
      if (e) sink.add(f, patch, e.idle ? 1 : toAction(...macroKey(MACROS[e.mac], 0)), li);
    }
    const t0 = timing ? performance.now() : 0;
    const a = policy(f, patch);
    if (timing) { timing.ms += performance.now() - t0; timing.n++; }
    m.step(a);
    if (m.dead) return false;
    if (m.at(mv.m, mv.sig)) return true;
  }
  return false;
}

function main(): void {
  const [cmd, lvArg] = process.argv.slice(2, 4);
  const names = lvArg.split(",");
  const t0 = performance.now();
  if (cmd === "gen" || cmd === "dagger") {
    const daggerArgs = cmd === "dagger";
    // gen <levels> <out> <per> <seed> [moves]; dagger <levels> <weights> <out> <per> <seed> <label> [moves]
    const [out, perA, seedA, pA, capA] = daggerArgs ? process.argv.slice(5, 10)
      : [...process.argv.slice(4, 7), "0", process.argv[7]];
    const per = Number(perA), r = rng(Number(seedA)), p = Number(pA), cap = Number(capA ?? Infinity);
    if (!(per >= 1) || !(p >= 0 && p <= 1) || !(cap >= 1)) throw new Error(`bad arguments: per ${per}, label ${p}, moves ${cap}`);
    const policy = daggerArgs ? makePolicy(JSON.parse(readFileSync(process.argv[4], "utf8"))) : null;
    const sink = new Sink();
    const stats: Record<string, unknown> = {};
    names.forEach((name, li) => {
      const b = load(name);
      for (const who of [0, 1] as const) {
        const m = new Mover(b, who);
        const all = canonical(m);
        // A seeded sample of `cap` moves per character (all of them past ~1,500 a level would take hours).
        const moves = all.map((mv) => [r(), mv] as const).sort((x, y) => x[0] - y[0]).slice(0, cap).map(([, mv]) => mv);
        let starts = 0, solved = 0, ok = 0;
        const f = new Float32Array(FEATS), patch = new Uint8Array(PATCH);
        for (const mv of moves) {
          for (let k = 0; k <= per; k++) {
            // k 0: the canonical start (gen only); then perturbed ones.
            if (k === 0 ? daggerArgs || !m.stand(mv.n) : !perturbed(m, mv, r)) continue;
            starts++;
            if (policy) { if (rollout(m, mv, policy, sink, li, p, r)) ok++; continue; }
            // gen: the expert's open-loop route from this start, every frame labelled with its key.
            const e = m.expert(mv.m, mv.sig, 2 * mv.frames, mv.mac);
            if (!e) continue;
            solved++;
            for (let t = 0; t < e.frames; t++) {
              const a = e.idle ? 1 : toAction(...macroKey(MACROS[e.mac], t));
              m.features(mv.m, t, f, patch);
              sink.add(f, patch, a, li);
              m.step(a);
            }
          }
        }
        stats[`${name}:${WHO[who]}`] = { moves: moves.length, compiled: all.length, starts, solved, controllerOk: ok };
        console.error(`${name} ${WHO[who]}: ${moves.length} moves, ${starts} starts, expert ${solved}, controller ${ok}, `
          + `${sink.frames} frames so far, ${((performance.now() - t0) / 1000).toFixed(0)}s`);
      }
    });
    sink.write(out, { levels: names, stats });
    return;
  }
  if (cmd === "eval") {
    // Per level, `per` perturbed starts of random canonical moves, both characters: is the start solvable by the
    // one-move re-plan (open-loop, the gate's reference), and does the controller reach the target?
    const policy = process.argv[4] === "-" ? null : makePolicy(JSON.parse(readFileSync(process.argv[4], "utf8")));
    const per = Number(process.argv[5]);
    const r = rng(Number(process.argv[6]));
    const rows: unknown[] = [];
    const timing = { n: 0, ms: 0 };
    for (const name of names) {
      const b = load(name);
      const ms = [0, 1].map((who) => { const m = new Mover(b, who as 0 | 1); return { m, moves: canonical(m) }; });
      let tries = 0;
      for (let k = 0; k < per && tries < per * 20; tries++) {
        const { m, moves } = ms[k % 2];
        if (!moves.length) continue;
        const mv = moves[Math.floor(r() * moves.length)];
        if (!perturbed(m, mv, r)) continue;
        k++;
        const snap = new Snapshot().capture([b.host]), clock = getClock();
        const e = m.expert(mv.m, mv.sig, 2 * mv.frames, mv.mac);
        let ctl: boolean | null = null;
        if (policy) { snap.restore(); setClock(clock); ctl = rollout(m, mv, policy, null, 0, 0, r, timing); }
        rows.push({ level: name, who: m.who, n: mv.n, m: mv.m, frames: mv.frames, replan: !!e, controller: ctl });
      }
    }
    console.log(JSON.stringify({ rows, msPerDecision: timing.n ? timing.ms / timing.n : null, seconds: (performance.now() - t0) / 1000 }));
    return;
  }
  throw new Error(`unknown command ${cmd}`);
}


if (process.argv[1]?.endsWith("movectl.js")) main();
