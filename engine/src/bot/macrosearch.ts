/**
 * A planner over real engine states (rebuild plan, Phase 2): the engine is the model, so boxes, balls, pulleys,
 * seesaws, fans and every lever and button behave as the game makes them, not as a map assumes.
 *
 * A state is a snapshot of the live level (plus its clock). A move is one character's key pattern (navcompile.ts
 * MACROS: jumps after 0-20 frames of running, steered; walks of 4-70 frames; a short wait), run in the engine with
 * the other character idle, until it lands and settles, dies, or HORIZON frames pass. Pushing a box, flipping a
 * lever, standing on a button, riding a platform or a pulley: all happen through these moves, by the physics.
 * States are told apart by a cell: both characters' standing places (navdist graph of the first arrangement, else
 * the rounded cell), lever states, buttons down, and every moving body's place rounded to half a tile.
 *
 * Search: best-first on G x frames so far + navdist's two door distances in the live arrangement. Navdist is
 * optimistic (navcompile: it promises moves the engine won't make, almost never the reverse), so as a heuristic it
 * guides without ruling anything out. Per character and place, the first expansion runs every pattern and keeps
 * one per distinct outcome; later expansions there run only those.
 *
 * Snapshots are ~0.5 MB, so at most SNAP_CAP are kept; a state whose snapshot was dropped is rebuilt by replaying
 * its keys from its nearest kept ancestor (deterministic). A found route is the joint keys of every frame from the
 * level's first frame on; it is replayed from a fresh build to check it wins.
 *
 *   node engine/dist/bot/macrosearch.js <level> [seconds=600] [out.json]
 */
import { writeFileSync } from "node:fs";
import { getClock, setClock } from "../game/game.js";
import { Snapshot } from "../net/snapshot.js";
import type { Ported } from "../ported.js";
import { type Built, buildLevel, firstFrame, frame } from "./frame.js";
import { landing } from "./navdist.js";
import { useFileStore } from "./navstore.js";
import { ENTITY_SLOTS, KIND, LEVER_SLOTS, PUSHER_SLOTS, PartnerHistory, STATE_FLOATS, STATE_NAMES, readState } from "./state.js";

const HORIZON = 70;
const SETTLE = 12;
/** Priority = G x frames so far + door distance: greedy toward the doors, a little cost so it prefers short routes. */
const G = Number(process.env.FBWG_MS_G ?? 0.25);
const SNAP_CAP = 1500;
const IDX = Object.fromEntries(STATE_NAMES.map((n, i) => [n, i]));
const WHO = ["fire", "water"] as const;
const MOVING = new Set<number>([KIND.slide, KIND.rot, KIND.hanging, KIND.pulley, KIND.seesaw, KIND.box, KIND.ball]);

/** A move: per frame t, the horizontal key (-1, 0, 1) and whether up is pressed; `jump` moves end on landing. */
interface Move { name: string; h: (t: number) => number; up: (t: number) => boolean; jump: boolean; len: number }
const PATTERNS: [number, number, number][] = [
  [1, HORIZON, 1], [0, HORIZON, 0], [1, 4, 0], [1, 8, 0], [1, 12, 0], [1, 4, -1], [1, 8, -1], [1, 12, -1], [-1, 6, 1],
  [0, 8, 1], [0, 10, 1], [0, 12, 1], [0, 14, 1],
];
// Waits: a short one, and a long one for the doors (both must stand in their doors while they open: a win
// comes only after that, so "both at the doors" is not yet a win).
export const MOVES: Move[] = [{ name: "wait", h: () => 0, up: () => false, jump: false, len: 26 },
  { name: "waitlong", h: () => 0, up: () => false, jump: false, len: 120 }];
for (const d of [-1, 1]) {
  for (const len of [4, 8, 16, 32, 70]) MOVES.push({ name: `walk${d}x${len}`, h: () => d, up: () => false, jump: false, len });
  for (const pre of [0, 3, 6, 12, 20]) for (const [a, k, then] of PATTERNS) {
    MOVES.push({ name: `jump${d}p${pre}[${a},${k},${then}]`, jump: true, len: HORIZON,
      h: (t) => d * (t < pre ? 1 : t - pre < k ? a : then), up: (t) => t === pre });
  }
}

const bits = (who: 0 | 1, h: number, up: boolean): number => {
  const b = (h < 0 ? 1 : 0) | (h > 0 ? 2 : 0) | (up ? 4 : 0);
  return who ? b << 3 : b;
};

interface State { id: number; parent: number; keys: Uint8Array; frames: number; cell: string; f: number; at: [number, number] }

class Heap {
  private a: State[] = [];
  get size(): number { return this.a.length; }
  push(s: State): void {
    const a = this.a;
    a.push(s);
    for (let i = a.length - 1; i > 0;) { const p = (i - 1) >> 1; if (a[p].f <= a[i].f) break; [a[p], a[i]] = [a[i], a[p]]; i = p; }
  }
  pop(): State {
    const a = this.a, top = a[0], last = a.pop()!;
    if (a.length) {
      a[0] = last;
      for (let i = 0; ;) {
        const l = 2 * i + 1, r = l + 1;
        let m = i;
        if (l < a.length && a[l].f < a[m].f) m = l;
        if (r < a.length && a[r].f < a[m].f) m = r;
        if (m === i) break;
        [a[m], a[i]] = [a[i], a[m]];
        i = m;
      }
    }
    return top;
  }
}

export interface Found { won: boolean; route: number[]; expanded: number; states: number; seconds: number; moves: string[] }

export function search(b: Built, seconds: number, log = (_: string): void => {}): Found {
  const { lv, host, table, nav } = b;
  const st = new Float32Array(STATE_FLOATS);
  const hist = new PartnerHistory();
  const read = (): Float32Array => readState(lv, host, table, 0, hist, nav, st);
  const arr0 = `${nav.arrangement(lv)}|0`;
  const graphs = [nav.field(0, arr0).g, nav.field(1, arr0).g];
  const bodies: Ported[] = [lv.pers1, lv.pers2];
  const place = (who: 0 | 1): [number, string] => {
    const p = bodies[who].GetPosition();
    const n = landing(graphs[who], p.x, p.y);
    return [n, n >= 0 ? `${n}` : `c${Math.round(p.x)},${Math.round(p.y)}`];
  };
  const cellOf = (s: Float32Array): string => {
    const parts = [place(0)[1], place(1)[1]];
    let lev = 0, push = 0;
    for (let i = 0; i < LEVER_SLOTS; i++) if (Math.round(s[IDX[`lever${i}`]]) > 0) lev |= 1 << i;
    for (let j = 0; j < PUSHER_SLOTS; j++) if (s[IDX[`pusher${j}`]] >= 0.5) push |= 1 << j;
    parts.push(`${lev}`, `${push}`);
    for (let k = 0; k < ENTITY_SLOTS; k++) {
      if (!MOVING.has(Math.round(s[IDX[`ent${k}_kind`]]))) continue;
      parts.push(`${Math.round(2 * s[IDX[`ent${k}_x`]])},${Math.round(2 * s[IDX[`ent${k}_y`]])},${Math.round(10 * s[IDX[`ent${k}_angle`]])}`);
    }
    return parts.join("|");
  };
  // A door counts only while its character touches the door's sensor (finish flag 1); navdist's door places
  // include the cells beside it. Standing off the sensor costs DOOR_OFF more, so the search steps onto it.
  const DOOR_OFF = 60;
  const heuristic = (s: Float32Array): number => {
    const a = `${nav.arrangement(lv)}|0`;
    let h = 0;
    for (const who of [0, 1] as const) {
      if (s[IDX[`finish${who + 1}`]] === 1) continue;
      const p = bodies[who].GetPosition();
      const d = nav.frames(who, a, p.x, p.y);
      h += (Number.isFinite(d) ? d : 4000) + DOOR_OFF;
    }
    return h;
  };

  // Snapshots: kept for at most SNAP_CAP states (the most recently made); the rest are rebuilt by replay.
  const snaps = new Map<number, { snap: Snapshot; clock: number }>();
  const states: State[] = [];
  const keep = (id: number): void => {
    snaps.set(id, { snap: new Snapshot().capture([host]), clock: getClock() });
    if (snaps.size > SNAP_CAP) {  // the oldest, never the root: every replay chain ends there
      for (const k of snaps.keys()) if (k !== 0) { snaps.delete(k); break; }
    }
  };
  const restore = (id: number): void => {
    const chain: number[] = [];
    let k = id;
    while (!snaps.has(k)) { chain.push(k); k = states[k].parent; }
    const s = snaps.get(k)!;
    s.snap.restore();
    setClock(s.clock);
    for (let i = chain.length - 1; i >= 0; i--) for (const kb of states[chain[i]].keys) frame(lv, kb);
  };

  const t0 = performance.now();
  const s0 = read();
  const root: State = { id: 0, parent: -1, keys: new Uint8Array(0), frames: 0, cell: cellOf(s0), f: 0, at: [place(0)[0], place(1)[0]] };
  states.push(root);
  keep(0);
  const seen = new Map<string, number>([[root.cell, 0]]);
  const open = new Heap();
  open.push(root);
  const useful = new Map<string, number[]>();  // `${who}|${place}` -> move indices with distinct outcomes
  let expanded = 0, bestH = Infinity;
  const pathTo = (id: number): { route: number[]; moves: string[] } => {
    const chain: State[] = [];
    for (let k = id; k > 0; k = states[k].parent) chain.unshift(states[k]);
    return { route: chain.flatMap((s) => [...s.keys]), moves: chain.map((s) => (s as State & { move?: string }).move ?? "") };
  };
  while (open.size && (performance.now() - t0) / 1000 < seconds) {
    const cur = open.pop();
    expanded++;
    bestH = Math.min(bestH, cur.f - G * cur.frames);
    if (expanded % 200 === 0) log(`expanded ${expanded}, states ${states.length}, f ${cur.f.toFixed(0)}, best door distance ${bestH.toFixed(0)}, ${((performance.now() - t0) / 1000).toFixed(0)}s`);
    for (const who of [0, 1] as const) {
      const ukey = `${who}|${cur.at[who]}`;
      const known = useful.get(ukey);
      const tryMoves = known ?? MOVES.map((_, i) => i);
      const outcomes = new Map<string, number>();
      for (const mi of tryMoves) {
        const mv = MOVES[mi];
        restore(cur.id);
        const keys: number[] = [];
        let dead = false, airborne = false;
        for (let t = 0; t < mv.len; t++) {
          const kb = bits(who, mv.h(t), mv.up(t));
          frame(lv, kb);
          keys.push(kb);
          const s = read();
          if (s[IDX.won]) break;
          if (s[IDX.dead_fire] || s[IDX.dead_water]) { dead = true; break; }
          const g = s[IDX[`${WHO[who]}_grounded`]] > 0;
          if (!g) airborne = true;
          else if (mv.jump && airborne) break;
        }
        if (dead) continue;
        // Settle: idle until both stand still (or SETTLE frames), so the state is one a plan can rest in.
        for (let t = 0; t < SETTLE; t++) {
          const s = read();
          if (s[IDX.won] || s[IDX.dead_fire] || s[IDX.dead_water]) break;
          const still = [0, 1].every((w) => s[IDX[`${WHO[w]}_grounded`]] > 0 && Math.abs(s[IDX[`${WHO[w]}_vx`]]) < 0.1);
          if (still) break;
          frame(lv, 0);
          keys.push(0);
        }
        const s = read();
        if (s[IDX.dead_fire] || s[IDX.dead_water]) continue;
        // A win first: a wait that opens the doors ends in a state that looks like the one it started from (the
        // cell has no door progress), so the seen check would throw it away.
        const cell = s[IDX.won] ? `won|${states.length}` : cellOf(s);
        if (!outcomes.has(cell)) outcomes.set(cell, mi);
        if (seen.has(cell)) continue;
        const frames = cur.frames + keys.length;
        const node: State & { move?: string } = { id: states.length, parent: cur.id, keys: Uint8Array.from(keys), frames,
          cell, f: G * frames + heuristic(s), at: [place(0)[0], place(1)[0]], move: `${WHO[who]}:${mv.name}` };
        states.push(node);
        seen.set(cell, node.id);
        if (s[IDX.won]) {
          const p = pathTo(node.id);
          return { won: true, ...p, expanded, states: states.length, seconds: (performance.now() - t0) / 1000 };
        }
        keep(node.id);
        open.push(node);
      }
      if (!known) useful.set(ukey, [...new Set(outcomes.values())]);
    }
  }
  return { won: false, route: [], moves: [], expanded, states: states.length, seconds: (performance.now() - t0) / 1000 };
}

/** Replays a route from a fresh build of the level: does it win? */
export function replayWins(mode: string, num: number, route: number[]): boolean {
  const b = buildLevel(mode, num);
  firstFrame(b, 0);
  const st = new Float32Array(STATE_FLOATS);
  const hist = new PartnerHistory();
  for (const kb of route) {
    frame(b.lv, kb);
    readState(b.lv, b.host, b.table, 0, hist, b.nav, st);
    if (st[IDX.won]) return true;
  }
  return false;
}

if (process.argv[1]?.endsWith("macrosearch.js")) {
  useFileStore();
  const [mode, num] = (process.argv[2] ?? "adventure-1").split("-");
  const seconds = Number(process.argv[3] ?? 600);
  const b = buildLevel(mode, Number(num));
  firstFrame(b, 0);
  const r = search(b, seconds, (m) => console.log(m));
  const verified = r.won ? replayWins(mode, Number(num), r.route) : false;
  const out = { level: `${mode}-${num}`, ...r, verified, routeFrames: r.route.length };
  console.log(JSON.stringify({ ...out, route: undefined, moves: r.moves.length }));
  if (process.argv[4]) writeFileSync(process.argv[4], JSON.stringify(out));
}
