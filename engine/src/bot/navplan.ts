/**
 * The causal plan of every level, from navdist.ts: per character, the fewest changes of lever and button states
 * that take it from its spawn to its door, and which settings it passes through. A 0-1 search over (arrangement,
 * place): moves within an arrangement cost 0, switching to another arrangement costs 1 (the character stays where
 * it stands, or is carried on a driven platform whose pose changes), as navcheck.ts's anyWay. Each arrangement
 * is named by the lever states and held buttons that give it (several can; the one with fewest held buttons and
 * levers on).
 *
 * Not a joint plan: each character is planned alone, with the levers and buttons free to be set by anyone (no
 * check that anyone can reach them); a button "held" means someone stands on it. So: which settings open each
 * character's way, and in what order; a switch may change several settings at once.
 *
 *   node engine/dist/bot/navplan.js [out.md [level,level]]   (default bot/results/navplan.md, every level)
 */
import { writeFileSync } from "node:fs";
import { buildLevel, firstFrame } from "./frame.js";
import { useEngineEdges } from "./navcompile.js";
import type { Ported } from "../ported.js";
import { type Field, type NavDistance, landing } from "./navdist.js";
import { type Pose, boxFall, boxPlaces, buildModel, halfSize, leverOn, raster } from "./scripted.js";
import { COLS, KIND, ROWS } from "./state.js";
import { WALL } from "./nav.js";

const LEVELS: [string, number][] = [
  ...Array.from({ length: 17 }, (_, i) => ["adventure", i + 1] as [string, number]),
  ...Array.from({ length: 9 }, (_, i) => ["puzzle", i + 1] as [string, number]),
  ...Array.from({ length: 6 }, (_, i) => ["speed", i + 1] as [string, number]),
];

const bits = (n: number): number => { let c = 0; for (; n; n &= n - 1) c++; return c; };
/** Tiles across and above a lever from which a jump can hit its handle. */
export const LEVER_REACH = 2.5;

/** Fewest switches from (x, y) to the door, and the arrangements passed through; null if none, undefined if too many states. */
export function plan(nav: NavDistance, who: 0 | 1, x: number, y: number): { switches: number; path: string[] } | null | undefined {
  const { levers, buttons } = nav.counts;
  if (levers + buttons > 10) return undefined;
  const name = new Map<string, string>();
  const rank = new Map<string, number>();
  for (let k = 0; k < 1 << (levers + buttons); k++) {
    const l = k & ((1 << levers) - 1), h = k >> levers;
    const key = `${nav.arrangementOf(l, h)}|0`;
    const r = bits(l) + bits(h);
    if (!rank.has(key) || r < rank.get(key)!) {
      rank.set(key, r);
      const on = Array.from({ length: levers }, (_, i) => ((l >> i) & 1 ? `lever ${i} on` : "")).filter(Boolean);
      const held = Array.from({ length: buttons }, (_, i) => ((h >> i) & 1 ? `button ${i} held` : "")).filter(Boolean);
      name.set(key, [...on, ...held].join(", ") || "nothing on or held");
    }
  }
  const arrs = [...name.keys()];
  const fields = arrs.map((a) => nav.field(who, a));
  const dist = arrs.map((_, i) => new Int32Array(fields[i].g.nodes.length).fill(-1));
  const prev = arrs.map((_, i) => new Int32Array(fields[i].g.nodes.length).fill(-1));
  const deque: [number, number][] = [];
  const push = (ai: number, n: number, d: number, from: number, front: boolean): void => {
    if (n < 0 || (dist[ai][n] >= 0 && dist[ai][n] <= d)) return;
    dist[ai][n] = d;
    prev[ai][n] = from;
    if (front) deque.unshift([ai, n]); else deque.push([ai, n]);
  };
  // Start in the first-frame arrangement only (index of the key with nothing on or held, if present).
  const start = arrs.findIndex((a) => rank.get(a) === 0);
  push(start >= 0 ? start : 0, landing(fields[start >= 0 ? start : 0].g, x, y), 0, -1, true);
  while (deque.length) {
    const [ai, n] = deque.shift()!;
    const d = dist[ai][n], f = fields[ai];
    if (f.dist[n] === 0) {
      const path: string[] = [];
      let a = ai, m = n;
      while (m >= 0) {
        if (!path.length || path[0] !== name.get(arrs[a])!) path.unshift(name.get(arrs[a])!);
        const p = prev[a][m];
        if (p < 0) break;
        a = Math.floor(p / 100000); m = p % 100000;
      }
      return { switches: d, path };
    }
    for (const [m] of f.next[n]) push(ai, m, d, ai * 100000 + n, true);
    const o = f.g.nodes[n];
    for (let bi = 0; bi < arrs.length; bi++) {
      if (bi === ai) continue;
      const [x2, y2] = carry(nav, arrs[ai], arrs[bi], o.c, o.y);
      push(bi, landing(fields[bi].g, x2, y2), d + 1, ai * 100000 + n, false);
    }
  }
  return null;
}

/** Where a character standing at (x, y) is after the arrangement changes from `a` to `b`: carried along by a driven
 * platform, pulley side or seesaw it stands on (the cell under its feet, row `row`, covered by it in `a`), else where it was. */
export function carry(nav: NavDistance, a: string, b: string, x: number, y: number, row = Math.round(y) + 1): [number, number] {
  const under = row * COLS + Math.round(x);
  const pas = nav.platforms(a), pbs = nav.platforms(b);
  for (let i = 0; i < pas.length; i++) {
    const [body, pa] = pas[i], pb = pbs[i][1];
    if (pa.x === pb.x && pa.y === pb.y && pa.a === pb.a) continue;
    const cov = new Set<number>();
    raster(body, pa, cov);
    if (!cov.has(under)) continue;
    // Moved with it: turned by its change of angle about its centre (a seesaw tipping), then shifted.
    const d = pb.a - pa.a, cs = Math.cos(d), sn = Math.sin(d), rx = x - pa.x, ry = y - pa.y;
    return [pb.x + cs * rx - sn * ry, pb.y + sn * rx + cs * ry];
  }
  return [x, y];
}

/** Masses that weigh a balance's side (game.ts: characters 0.79, boxes 1.08; a balance's own two sides weigh the same). */
const CHAR_MASS = 0.79, BOX_MASS = 1.08;

/**
 * The balances' states after a step: per pulley or seesaw (navdist.ts Balance), the side with more weight on it
 * (characters standing on its top, boxes resting on it: `loads`, 2 bits per balance, bit 2k side a, 2k+1 side b)
 * goes down; even weights or none, it stays (`p`, NavDistance.balanceState's packing). `at`: both characters; `a`:
 * the arrangement they stand in.
 */
function weigh(nav: NavDistance, p: number, loads: number, at: [number, number][], a: string): number {
  const trig = Number(a.split("|")[0]);
  let out = 0;
  nav.balances.forEach((bl, k) => {
    const tops = bl.tops[nav.balanceOf(trig, k)];
    const w = [0, 1].map((side) => {
      const [tx, ty, hw] = tops[side];
      const chars = at.filter(([x, y]) => Math.abs(x - tx) < hw + 0.3 && Math.abs(y - (ty - 0.8)) < 0.7).length;
      return chars * CHAR_MASS + ((loads >> (2 * k + side)) & 1) * BOX_MASS;
    });
    out |= (w[0] > w[1] ? 1 : w[1] > w[0] ? 2 : (p >> (2 * k)) & 3) << (2 * k);
  });
  return out;
}

/** A place the joint plan moves a character to. win: where a box or ball counts as on it (a button held, a pulley
 * side weighed): [half width, half height, centre y] around x. */
export interface Place {
  name: string; x: number; y: number; lever?: number; button?: number; door?: 0 | 1;
  win?: [number, number, number];
  /** A balance side's top in one of its states (navdist.ts Balance): a place only while it is in that state. */
  balance?: number; side?: 0 | 1; state?: number;
}

/** The places a joint plan uses: each lever and button, each door, each pulley side's top in each state, and the
 * top of each driven platform in both poses (where a character waits to be carried). Read from the live level
 * (lever and button order as NavDistance.arrangementOf's bits). bodies: the boxes and balls. */
export function places(lv: Ported, nav: NavDistance): { ps: Place[]; bodies: Ported[] } {
  const out: Place[] = [];
  (lv.myLevers as Ported[]).forEach((j, i) => {
    const p = j.GetUserData().GetPosition();
    out.push({ name: `lever ${i}`, x: p.x, y: p.y, lever: i });
  });
  const md = buildModel(lv);
  const bodies = [...md.boxes.map((b) => b.body), ...md.table.ents.filter((e) => e?.kind === KIND.ball).map((e) => e!.body)];
  (lv.myPushers as Ported[]).forEach((j, i) => {
    const p = j.GetUserData().GetPosition();
    out.push({ name: `button ${i}`, x: p.x, y: p.y - 0.5, button: i, win: [0.9, 1.5, p.y] });
  });
  for (let b = lv.m_world.GetBodyList(); b; b = b.GetNext()) {
    const n = b.GetUserData()?.name;
    if (n === "finish1" || n === "finish2") {
      const p = b.GetPosition();
      out.push({ name: n === "finish1" ? "fire door" : "water door", x: p.x, y: p.y, door: n === "finish1" ? 0 : 1 });
    }
  }
  nav.balances.forEach((bl, k) => bl.tops.forEach((tops, state) => tops.forEach(([x, top, hw], side) => {
    out.push({ name: `${bl.kind} ${k} ${"ab"[side]} (${state})`, x, y: top - 0.8, balance: k, side: side as 0 | 1,
      state, win: [hw + 0.3, 1.5, top] });
  })));
  for (let i = 0; i < nav.counts.movers; i++) {
    for (const pose of [0, 1]) {
      const q = nav.moverPose(i, String(pose << i));  // the key's first part: the triggered platforms' bits
      out.push({ name: `platform ${i} ${pose ? "moved" : "rest"}`, x: q.x, y: q.y - 1 });
    }
  }
  return { ps: out, bodies };
}

/** One step of a joint plan. needs: the buttons the other character must still be standing on for this walk (it
 * is out of reach without them); macrosearch keeps that character on its button until the step is done. */
export interface JointStep {
  who: 0 | 1; act: "go" | "flip" | "box"; place: string; needs?: number; free?: true;
  /** A box step: where its box or ball is (the character pushes it from there), and where the push leaves it. */
  box?: [number, number]; to?: [number, number];
}

/** The live level's lever bits (bit i: lever i on). Some levels start with levers on. */
export function leverBits(lv: Ported): number {
  let l = 0;
  (lv.myLevers as Ported[]).forEach((j, i) => { if (leverOn(j)) l |= 1 << i; });
  return l;
}

/**
 * The fewest-step joint plan from the characters at `start` to both in their doors: who goes where, flips which
 * lever and pushes which box where, in order. A state is the lever bits, the pulleys' and seesaws' states, where each box and
 * ball is, and both characters' positions. A character holds a button while it stands on it, and walks (navdist's
 * field moves, any length) to a place only if that place is reachable in the arrangement the levers, the held
 * buttons and the balances ask for (it steps off its own). A flip happens where the character stands at a lever. A
 * push ("box"): a character that reaches a box or ball pushes it along its way in this arrangement (scripted.ts
 * boxPlaces) onto a button or a pulley side, or to where it stops against a wall, and stays where it pushed from.
 * After every step the world settles (settle): platforms, pulleys and seesaws carry what stands on them, boxes fall where
 * their floor opened, boxes on buttons hold them, the balances weigh their loads. `forbid` ("who|place|arrangement"):
 * walks the engine has refuted, never planned again. Null: no plan within `budget` expanded states.
 */
export function jointPlan(lv: Ported, nav: NavDistance, start: [[number, number], [number, number]],
  budget = 20000, forbid?: Set<string>, relax = 0): JointStep[] | null {
  const { ps, bodies } = places(lv, nav);
  // relax (only when the strict plan finds nothing): 1, a button may be held by a box or ball the plan cannot show
  // getting there (one per box or ball); 2, plus one more hold by nobody in particular (a platform still on its way
  // back after its button is let go). Each such hold is a "box" step marked free; the engine search finds out
  // whether it can really happen.
  const holders = relax ? bodies.length + (relax >= 2 ? 1 : 0) : 0;
  const { levers } = nav.counts;
  const bits = (n: number): number => { let c = 0; for (; n; n &= n - 1) c++; return c; };
  const heldBy = (x: number, y: number): number => {
    let h = 0;
    for (const p of ps) if (p.button !== undefined && Math.abs(p.x - x) < 0.8 && Math.abs(p.y - y) < 1.2) h |= 1 << p.button;
    return h;
  };
  const arr = (l: number, h: number, p: number): string => `${nav.arrangementOf(l, h, p)}|0`;
  const reach = new Map<string, Set<number>>();
  const reachable = (who: 0 | 1, a: string, x: number, y: number): [Field, Set<number>] => {
    const f = nav.field(who, a);
    const n0 = landing(f.g, x, y);
    const key = `${who}|${a}|${n0}`;
    let set = reach.get(key);
    if (!set) {
      set = new Set<number>();
      if (n0 >= 0) {
        const todo = [n0];
        set.add(n0);
        while (todo.length) for (const [m] of f.next[todo.pop()!]) if (!set.has(m)) { set.add(m); todo.push(m); }
      }
      reach.set(key, set);
    }
    return [f, set];
  };
  const inWin = (p: Place, x: number, y: number): boolean => {
    const [rx, ry, cy] = p.win!;
    return Math.abs(x - p.x) < rx && Math.abs(y - cy) < ry;
  };
  const buttons = ps.filter((p) => p.button !== undefined);
  const sides = ps.filter((p) => p.balance !== undefined);
  const sizes = bodies.map((body) => halfSize(body));
  /**
   * A box carried from (x0, y0) toward (x1, y1) by what it rests on: it goes only as far as the walls let it (a
   * wall in a sliding platform's way scrapes the box off, puzzle 3), checked as scripted.ts boxPlaces checks a push.
   */
  const slide = (k: number, x0: number, y0: number, x1: number, y1: number, cells: Uint8Array): [number, number] => {
    const [hw, hh] = sizes[k];
    const wall = (x: number, y: number): boolean => {
      for (let yy = y - hh + 0.15; yy <= y + hh - 0.15; yy += 0.4) {
        for (const xx of [x - hw + 0.08, x + hw - 0.08]) {
          const r = Math.round(yy), c = Math.round(xx);
          if (r < 0 || r >= ROWS || c < 0 || c >= COLS || cells[r * COLS + c] === WALL) return true;
        }
      }
      return false;
    };
    const n = Math.ceil(Math.hypot(x1 - x0, y1 - y0) / 0.25);
    let x = x0, y = y0;
    for (let i = 1; i <= n; i++) {
      const nx = x0 + (x1 - x0) * i / n, ny = y0 + (y1 - y0) * i / n;
      if (wall(nx, ny)) break;
      x = nx; y = ny;
    }
    return [x, y];
  };
  // bx: buttons held by relax's free holds. p: the pulleys' and seesaws' states (NavDistance.balanceState's packing). boxes: each
  // box and ball's centre, [x0, y0, x1, y1, ...]; NaN once it is lost (fell into a pool or out of the level).
  type S = { l: number; bx: number; p: number; boxes: number[]; at: [number, number][] };
  const sid = (s: S): string => `${s.l}|${s.bx}|${s.p}|${s.boxes.map((v) => Math.round(v * 2)).join(",")}|`
    + s.at.map(([x, y]) => `${Math.round(x * 2)},${Math.round(y * 2)}`).join("|");
  const boxHeld = (s: S): number => {
    let h = 0;
    for (const b of buttons) for (let i = 0; i < bodies.length; i++) if (inWin(b, s.boxes[2 * i], s.boxes[2 * i + 1])) h |= 1 << b.button!;
    return h;
  };
  const held = (s: S): number => heldBy(...s.at[0]) | heldBy(...s.at[1]) | s.bx | boxHeld(s);
  /** The balance sides a box or ball rests on, in their present states (weigh's loads). */
  const loads = (s: S): number => {
    let m = 0;
    for (const q of sides) {
      if (((s.p >> (2 * q.balance!)) & 3) !== q.state) continue;
      for (let i = 0; i < bodies.length; i++) if (inWin(q, s.boxes[2 * i], s.boxes[2 * i + 1])) m |= 1 << (2 * q.balance! + q.side!);
    }
    return m;
  };
  const atDoor = (s: S, who: 0 | 1): boolean => {
    const f = nav.field(who, arr(s.l, held(s), s.p));
    const n = landing(f.g, ...s.at[who]);
    return n >= 0 && f.dist[n] === 0;
  };
  /**
   * The world after a step taken in arrangement `a`: the arrangement the levers, held buttons and balances now ask
   * for carries both characters and every box on a platform or pulley that moves, boxes fall to the floor below
   * them there, then the balances weigh their loads; again while that changes the arrangement (a box landing on a
   * button, a pulley moving).
   */
  const settle = (s0: S, a: string): S => {
    let s = s0, from = a;
    for (let i = 0; i < 4 + 2 * nav.balances.length; i++) {
      const to = arr(s.l, held(s), s.p);
      const cells = nav.field(0, to).g.g;
      const boxes = s.boxes.slice();
      for (let k = 0; k < bodies.length; k++) {
        if (Number.isNaN(boxes[2 * k])) continue;
        const [bx, by] = [boxes[2 * k], boxes[2 * k + 1]];
        const [x, y] = slide(k, bx, by, ...carry(nav, from, to, bx, by, Math.round(by + sizes[k][1] + 0.3)), cells);
        const y2 = boxFall(cells, bodies[k], x, y);
        boxes[2 * k] = y2 === null ? NaN : x;
        boxes[2 * k + 1] = y2 === null ? NaN : y2;
      }
      s = { ...s, at: s.at.map(([x, y]) => carry(nav, from, to, x, y)), boxes };
      const p = weigh(nav, s.p, loads(s), s.at, to);
      s = { ...s, p };
      if (arr(s.l, held(s), s.p) === to) return s;
      from = to;
    }
    return s;
  };
  // From the levers as they are now: adventures 11, 12, 14, 15 and puzzle 7 start with some on.
  const s0: S = { l: leverBits(lv), bx: 0, p: nav.balanceState(),
    boxes: bodies.flatMap((body) => [body.GetPosition().x, body.GetPosition().y]), at: [start[0], start[1]] };
  const prev = new Map<string, [string, JointStep] | null>([[sid(s0), null]]);
  const queue: S[] = [s0];
  for (let qi = 0; qi < queue.length && qi < budget; qi++) {
    const s = queue[qi];
    if (atDoor(s, 0) && atDoor(s, 1)) {
      const steps: JointStep[] = [];
      for (let k = sid(s), p = prev.get(k); p; k = p[0], p = prev.get(k)) steps.unshift(p[1]);
      return steps;
    }
    const visit = (n: S, step: JointStep): void => {
      const k = sid(n);
      if (prev.has(k)) return;
      prev.set(k, [sid(s), step]);
      queue.push(n);
    };
    const now = arr(s.l, held(s), s.p);
    for (const who of [0, 1] as const) {
      const other = 1 - who;
      // Stepping off its own button (boxes and the other's buttons still held).
      const walk = arr(s.l, heldBy(...s.at[other]) | s.bx | boxHeld(s), s.p);
      const base = s.at.map(([x, y]) => carry(nav, now, walk, x, y));  // the other may be carried
      const [f, set] = reachable(who, walk, ...base[who]);
      // The same walk without the other's buttons: a place reachable only with them needs them held.
      const otherHeld = heldBy(...s.at[other]);
      const alone = otherHeld ? arr(s.l, s.bx | boxHeld(s), s.p) : walk;
      const [fa, setA] = reachable(who, alone, ...carry(nav, now, alone, ...s.at[who]));
      for (const p of ps) {
        if (p.door !== undefined && p.door !== who) continue;
        if (p.balance !== undefined && ((s.p >> (2 * p.balance)) & 3) !== p.state) continue;  // that side is elsewhere
        if (forbid?.has(`${who}|${p.name}|${walk}`)) continue;  // refuted in the engine (macrosearch.ts)
        const n = landing(f.g, p.x, p.y);
        // A lever's handle can be hit from beside it, mid-jump (adventure 14: lever 0 stands in a pocket a platform
        // seals; the winning route jumps over the pillar and flips it in the air): reachable from any place within
        // LEVER_REACH across and up to LEVER_REACH above it.
        const near = (): boolean => [...set].some((m) => { const o = f.g.nodes[m]; return Math.abs(o.c - p.x) <= LEVER_REACH && o.y - p.y >= -LEVER_REACH && o.y - p.y <= 0.5; });
        if ((n < 0 || !set.has(n)) && (p.lever === undefined || !near())) continue;
        const at = base.slice() as [number, number][];
        at[who] = [p.x, p.y];
        const needs = otherHeld && !setA.has(landing(fa.g, p.x, p.y)) ? otherHeld : 0;
        visit(settle({ ...s, at }, walk), { who, act: "go", place: p.name, ...(needs ? { needs } : {}) });
      }
      // Pushes: each box or ball this character reaches, along its way in this arrangement, onto a button or a
      // pulley side in its present state that the way passes, or to where it stops against a wall.
      for (let k = 0; k < bodies.length; k++) {
        const bxx = s.boxes[2 * k], bxy = s.boxes[2 * k + 1];
        if (Number.isNaN(bxx) || !set.has(landing(f.g, bxx, bxy))) continue;
        const way: Pose[] = [];
        const ends = boxPlaces(f.g.g, bodies[k], (q) => way.push(q), { x: bxx, y: bxy });
        const targets = new Map<string, [Pose, string]>();
        for (const q of way) {
          const on = buttons.find((b) => inWin(b, q.x, q.y))
            ?? sides.find((d) => ((s.p >> (2 * d.balance!)) & 3) === d.state && inWin(d, q.x, q.y));
          if (on) targets.set(on.name, [q, on.name]);
        }
        for (const q of ends) targets.set(`${q.x},${q.y}`, [q, `box ${k} to ${q.x.toFixed(1)},${q.y.toFixed(1)}`]);
        for (const [q, name] of targets.values()) {
          const boxes = s.boxes.slice();
          boxes[2 * k] = q.x;
          boxes[2 * k + 1] = q.y;
          const at = base.slice() as [number, number][];
          at[who] = [bxx, bxy];
          visit(settle({ ...s, boxes, at }, walk), { who, act: "box", place: name, box: [bxx, bxy], to: [q.x, q.y] });
        }
      }
      if (relax) for (const p of buttons) {
        if ((s.bx >> p.button!) & 1 || bits(s.bx) >= holders) continue;
        visit(settle({ ...s, bx: s.bx | (1 << p.button!), at: base }, walk), { who, act: "box", place: p.name, free: true });
      }
      for (const p of ps) {
        if (p.lever === undefined || p.lever >= levers) continue;
        if (Math.abs(p.x - s.at[who][0]) > 1.2 || Math.abs(p.y - s.at[who][1]) > 1.2) continue;
        if (forbid?.has(`${who}|flip ${p.name}|${now}`)) continue;  // the engine couldn't flip it from there
        visit(settle({ ...s, l: s.l ^ (1 << p.lever) }, now), { who, act: "flip", place: p.name });
      }
    }
  }
  return null;
}

if (process.argv[1]?.endsWith("navplan.js")) {
  const lines = ["# Causal plans (navdist.ts, engine/src/bot/navplan.ts)", "",
    "Per level and character: the fewest changes of lever/button settings from spawn to door, and the settings on",
    "the way. Each character alone, anyone may set the levers and stand on the buttons (not checked that anyone",
    "can reach them), and one change may set several at once: which settings open the way, not who works them.", "",
    "Joint plan (jointPlan): who goes where and who flips which lever, fewest steps, both characters together",
    "(F Fireboy, W Watergirl; a character on a button holds it; \"go\" is any walk or jump navdist finds).", "",
    "| level | Fireboy | Watergirl | joint plan |", "|---|---|---|---|"];
  const only = process.argv[3]?.split(",");  // optional: just these levels, e.g. adventure-5,puzzle-3
  for (const [mode, num] of LEVELS) {
    if (only && !only.includes(`${mode}-${num}`)) continue;
    const b = buildLevel(mode, num);
    useEngineEdges(b);
    firstFrame(b, 0);
    const cell = (who: 0 | 1): string => {
      const p = (who ? b.lv.pers2 : b.lv.pers1).GetPosition();
      const r = plan(b.nav, who, p.x, p.y);
      if (r === undefined) return "too many lever/button states";
      if (r === null) return "**no way found**";
      return `${r.switches}: ${r.path.join(" → ")}`;
    };
    const p1 = b.lv.pers1.GetPosition(), p2 = b.lv.pers2.GetPosition();
    const jp = jointPlan(b.lv, b.nav, [[p1.x, p1.y], [p2.x, p2.y]]);
    const verb = { go: "→", flip: "flips", box: "brings a box/ball onto" };
    const joint = jp ? jp.map((s) => `${"FW"[s.who]} ${verb[s.act]} ${s.place}`).join(", ")
      : "**no joint plan found**";
    lines.push(`| ${mode}-${num} | ${cell(0)} | ${cell(1)} | ${joint} |`);
    console.log(lines[lines.length - 1]);
  }
  writeFileSync(process.argv[2] ?? "bot/results/navplan.md", lines.join("\n") + "\n");
}
