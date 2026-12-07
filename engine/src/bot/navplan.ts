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
import { type Pose, boxPlaces, buildModel, halfSize, leverOn, livePose, raster } from "./scripted.js";
import { COLS, KIND } from "./state.js";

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
 * platform or pulley side it stands on (the cell under its feet covered by it in `a`), else where it was. */
export function carry(nav: NavDistance, a: string, b: string, x: number, y: number): [number, number] {
  const under = (Math.round(y) + 1) * COLS + Math.round(x);
  const pas = nav.platforms(a), pbs = nav.platforms(b);
  for (let i = 0; i < pas.length; i++) {
    const [body, pa] = pas[i], pb = pbs[i][1];
    if (pa.x === pb.x && pa.y === pb.y && pa.a === pb.a) continue;
    const cov = new Set<number>();
    raster(body, pa, cov);
    if (cov.has(under)) return [x + pb.x - pa.x, y + pb.y - pa.y];
  }
  return [x, y];
}

/** Masses that weigh a pulley side (game.ts: characters 0.79, boxes 1.08; the two platforms weigh the same). */
const CHAR_MASS = 0.79, BOX_MASS = 1.08;

/**
 * The pulleys' states after a step: per pulley, the side with more weight on it (characters standing on its top,
 * boxes parked on it: `loads`, 2 bits per pulley, bit 2k side a, 2k+1 side b) goes down; even weights or none, it
 * stays (`p`, NavDistance.pulleyState's packing). `at`: both characters; `a`: the arrangement they stand in.
 */
function weigh(nav: NavDistance, p: number, loads: number, at: [number, number][], a: string): number {
  const trig = Number(a.split("|")[0]);
  let out = 0;
  nav.pulleys.forEach((pl, k) => {
    const poses = pl.poses[nav.pulleyOf(trig, k)];
    const w = [0, 1].map((side) => {
      const body = side ? pl.b : pl.a, q = poses[side], [hw, hh] = halfSize(body);
      const chars = at.filter(([x, y]) => Math.abs(x - q.x) < hw + 0.3 && Math.abs(y - (q.y - hh - 0.8)) < 0.5).length;
      return chars * CHAR_MASS + ((loads >> (2 * k + side)) & 1) * BOX_MASS;
    });
    out |= (w[0] > w[1] ? 1 : w[1] > w[0] ? 2 : (p >> (2 * k)) & 3) << (2 * k);
  });
  return out;
}

/** A place the joint plan moves a character to. from: where the boxes and balls that pushing can bring onto this
 * button start (a character pushes one from there; it need not reach the button itself), on the walls alone; win:
 * where a pushed box counts as on it ([half width, half height, centre y] around x), for boxFrom in an arrangement. */
export interface Place {
  name: string; x: number; y: number; lever?: number; button?: number; door?: 0 | 1; from?: [number, number][];
  win?: [number, number, number];
  /** A pulley side's top in one of its states (navdist.ts NavDistance.pulleys): a place only while it is in that state. */
  pulley?: number; side?: 0 | 1; state?: number;
}

/** The places a joint plan uses: each lever and button, each door, and the top of each driven platform in both
 * poses (where a character waits to be carried). Read from the live level (lever and button order as
 * NavDistance.arrangementOf's bits). */
export function places(lv: Ported, nav: NavDistance): {
  ps: Place[]; boxes: number; loose: number; boxFrom: (p: Place, cells: Uint8Array) => [number, number][];
} {
  const out: Place[] = [];
  (lv.myLevers as Ported[]).forEach((j, i) => {
    const p = j.GetUserData().GetPosition();
    out.push({ name: `lever ${i}`, x: p.x, y: p.y, lever: i });
  });
  // Where pushing can leave each box and ball (scripted.ts boxPlaces, as navdist sweeps them).
  const md = buildModel(lv);
  const loose = [...md.boxes.map((b) => b.body), ...md.table.ents.filter((e) => e?.kind === KIND.ball).map((e) => e!.body)];
  // Per cell grid (the walls alone, or an arrangement's: its platforms and pulleys solid, so a box can be pushed
  // across a platform and stop on a pulley instead of falling through where they stand), each one's pushes.
  const cache = new Map<Uint8Array, Pose[][]>();
  const trailsOn = (cells: Uint8Array): Pose[][] => {
    let t = cache.get(cells);
    if (!t) cache.set(cells, t = loose.map((body) => {
      const qs: Pose[] = [livePose(body)];
      boxPlaces(cells, body, (q) => qs.push(q));
      return qs;
    }));
    return t;
  };
  const boxFrom = (p: Place, cells: Uint8Array): [number, number][] => {
    if (!p.win) return [];
    const [rx, ry, cy] = p.win;
    return trailsOn(cells).filter((qs) => qs.some((q) => Math.abs(q.x - p.x) < rx && Math.abs(q.y - cy) < ry))
      .map((qs) => [qs[0].x, qs[0].y] as [number, number]);
  };
  (lv.myPushers as Ported[]).forEach((j, i) => {
    const p = j.GetUserData().GetPosition();
    const q: Place = { name: `button ${i}`, x: p.x, y: p.y - 0.5, button: i, win: [0.9, 1.5, p.y] };
    out.push({ ...q, from: boxFrom(q, md.base[0]) });
  });
  for (let b = lv.m_world.GetBodyList(); b; b = b.GetNext()) {
    const n = b.GetUserData()?.name;
    if (n === "finish1" || n === "finish2") {
      const p = b.GetPosition();
      out.push({ name: n === "finish1" ? "fire door" : "water door", x: p.x, y: p.y, door: n === "finish1" ? 0 : 1 });
    }
  }
  // Each pulley side's top in each of its states, and the boxes and balls whose pushes reach it there.
  nav.pulleys.forEach((pl, k) => pl.poses.forEach((poses, state) => [0, 1].forEach((side) => {
    const q = poses[side], [hw, hh] = halfSize(side ? pl.b : pl.a), top = q.y - hh;
    const pq: Place = { name: `pulley ${k} ${"ab"[side]} (${state})`, x: q.x, y: top - 0.8, pulley: k,
      side: side as 0 | 1, state, win: [hw + 0.3, 1.5, top] };
    out.push({ ...pq, from: boxFrom(pq, md.base[0]) });
  })));
  for (let i = 0; i < nav.counts.movers; i++) {
    for (const pose of [0, 1]) {
      const q = nav.moverPose(i, String(pose << i));  // the key's first part: the triggered platforms' bits
      out.push({ name: `platform ${i} ${pose ? "moved" : "rest"}`, x: q.x, y: q.y - 1 });
    }
  }
  return { ps: out, boxes: loose.length, loose: loose.length, boxFrom };
}

/** One step of a joint plan. needs: the buttons the other character must still be standing on for this walk (it
 * is out of reach without them); macrosearch keeps that character on its button until the step is done. */
export interface JointStep {
  who: 0 | 1; act: "go" | "flip" | "box"; place: string; needs?: number; free?: true;
  /** A box step's box or ball: where it starts (the character pushes it from there). */
  box?: [number, number];
}

/** The live level's lever bits (bit i: lever i on). Some levels start with levers on. */
export function leverBits(lv: Ported): number {
  let l = 0;
  (lv.myLevers as Ported[]).forEach((j, i) => { if (leverOn(j)) l |= 1 << i; });
  return l;
}

/**
 * The fewest-step joint plan from the characters at `start` to both in their doors: who goes where, and who flips
 * which lever, in order. A state is the lever bits and both characters' positions; a character holds a button
 * while it stands on it, and walks (navdist's field moves, any length) to a place only if that place is reachable
 * in the arrangement the levers and the other character's button ask for (it steps off its own). A flip happens
 * where the character stands at a lever. After any change of arrangement, a character on a driven platform is
 * carried (carry). `forbid` ("who|place|arrangement"): walks the engine has refuted (macrosearch.ts found the
 * map's promise false), never planned again. Boxes are wherever pushing takes them (navdist's own optimism), so a character that reaches
 * where a box or ball starts may push it onto a button its pushes reach ("box", one per box). Null: no plan within
 * `budget` expanded states.
 */
export function jointPlan(lv: Ported, nav: NavDistance, start: [[number, number], [number, number]],
  budget = 20000, forbid?: Set<string>, relax = 0): JointStep[] | null {
  const { ps, boxes, loose, boxFrom } = places(lv, nav);
  // relax (only when the strict plan finds nothing): 1, any box or ball may end up holding any button (falling off a
  // platform that moves, carried by a pulley: object effects the map does not model); 2, plus one more hold by
  // nobody in particular (a platform still on its way back after its button is let go). Each such hold is a "box"
  // step marked free; the engine search finds out whether it can really happen.
  const holders = relax ? loose + (relax >= 2 ? 1 : 0) : boxes;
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
  // bx: the buttons a pushed box or ball holds down (one each, at most as many as there are). p: the pulleys' states
  // (NavDistance.pulleyState's packing); pb: the pulley sides a pushed box weighs down (weigh's loads).
  type S = { l: number; bx: number; p: number; pb: number; at: [number, number][] };
  const sid = (s: S): string =>
    `${s.l}|${s.bx}|${s.p}|${s.pb}|${s.at.map(([x, y]) => `${Math.round(x * 2)},${Math.round(y * 2)}`).join("|")}`;
  const held = (s: S): number => heldBy(...s.at[0]) | heldBy(...s.at[1]) | s.bx;
  const atDoor = (s: S, who: 0 | 1): boolean => {
    const f = nav.field(who, arr(s.l, held(s), s.p));
    const n = landing(f.g, ...s.at[who]);
    return n >= 0 && f.dist[n] === 0;
  };
  /** Both characters carried from arrangement a to b. */
  const moved = (s: S, a: string, b: string): [number, number][] => s.at.map(([x, y]) => carry(nav, a, b, x, y));
  /**
   * After a step, from arrangement `a` (where it happened): the buttons now held move their platforms, then the
   * pulleys weigh their loads (weigh), each carrying whoever stands on it; a pulley that moves can set another
   * weighing (someone carried onto a side), so again until nothing changes (at most once per pulley).
   */
  const settle = (s: S, a: string): S => {
    let n: S = { ...s, at: moved(s, a, arr(s.l, held(s), s.p)) };
    for (let i = 0; i <= nav.pulleys.length; i++) {
      const from = arr(n.l, held(n), n.p);
      const p = weigh(nav, n.p, n.pb, n.at, from);
      if (p === n.p) break;
      n = { ...n, p, at: moved(n, from, arr(n.l, held(n), p)) };
    }
    return n;
  };
  // From the levers as they are now: adventures 11, 12, 14, 15 and puzzle 7 start with some on.
  const s0: S = { l: leverBits(lv), bx: 0, p: nav.pulleyState(), pb: 0, at: [start[0], start[1]] };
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
    const used = bits(s.bx) + bits(s.pb);  // boxes and balls already parked on buttons or pulleys
    for (const who of [0, 1] as const) {
      const other = 1 - who;
      const walk = arr(s.l, heldBy(...s.at[other]) | s.bx, s.p);
      const base = moved(s, now, walk);  // stepping off its button: the other may be carried
      const [f, set] = reachable(who, walk, ...base[who]);
      // The same walk without the other's buttons: a place reachable only with them needs them held.
      const otherHeld = heldBy(...s.at[other]);
      const alone = otherHeld ? arr(s.l, s.bx, s.p) : walk;
      const [fa, setA] = reachable(who, alone, ...moved(s, now, alone)[who]);
      for (const p of ps) {
        if (p.door !== undefined && p.door !== who) continue;
        if (p.pulley !== undefined && ((s.p >> (2 * p.pulley)) & 3) !== p.state) continue;  // that side is elsewhere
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
      // Optimistic, as navdist: whoever reaches where a box or ball starts can push it onto a button or a pulley side
      // its pushes reach (one each per box or ball); the character stays where it pushed from.
      for (const p of ps) {
        if (!p.win || used >= holders) continue;
        let n: S;
        if (p.pulley !== undefined) {
          const bit = 1 << (2 * p.pulley + p.side!);
          if (((s.p >> (2 * p.pulley)) & 3) !== p.state || s.pb & bit) continue;
          n = { ...s, pb: s.pb | bit };
        } else {
          if ((s.bx >> p.button!) & 1) continue;
          n = { ...s, bx: s.bx | (1 << p.button!) };
        }
        const src = boxFrom(p, f.g.g).find(([x, y]) => set.has(landing(f.g, x, y)));  // pushed in this arrangement
        if (!src) continue;
        const at = base.slice() as [number, number][];
        at[who] = src;
        visit(settle({ ...n, at }, walk), { who, act: "box", place: p.name, box: src });
      }
      if (relax) for (const p of ps) {
        if (p.button === undefined || (s.bx >> p.button) & 1 || used >= holders) continue;
        visit(settle({ ...s, bx: s.bx | (1 << p.button), at: base }, walk), { who, act: "box", place: p.name, free: true });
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
