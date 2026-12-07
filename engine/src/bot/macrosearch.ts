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
 * Search: best-first on G x frames so far + the heuristic (navplan's joint plan and navdist's door distances in the
 * live arrangement). Navdist is optimistic (navcompile: it promises moves the engine won't make, almost never the
 * reverse), so it is only a guide and a proposal order, never a verdict: nothing is refuted. The first state in a
 * cell wins and is never reopened: states of one cell part ways too often for a cheaper path to keep the same moves
 * working (bot/results/m1_findings_2026-12-07.md: 17% of moves land elsewhere from a state of the same cell, because
 * an open-loop move is sensitive to where in its tile it starts). Per character, place and lever state, the first
 * expansion runs every move and keeps one per distinct outcome; later expansions there run only those. When the
 * search makes no headway on the guide's next step, the step's character alone searches toward it (focus).
 *
 * Snapshots are ~0.5 MB, so at most SNAP_CAP are kept; a state whose snapshot was dropped is rebuilt by replaying
 * its keys from its nearest kept ancestor (deterministic). A found route is the joint keys of every frame from the
 * level's first frame on; it is replayed from a fresh build to check it wins.
 *
 *   node engine/dist/bot/macrosearch.js <level> [seconds=600] [out.json] [win|gems] [seed.json: a won route]
 */
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { getClock, setClock } from "../game/game.js";
import { Snapshot } from "../net/snapshot.js";
import type { Ported } from "../ported.js";
import { type Built, buildLevel, firstFrame, frame } from "./frame.js";
import { OPTIMISTIC, landing } from "./navdist.js";
import { type JointStep, LEVER_REACH, type Place, jointPlan, leverBits, places } from "./navplan.js";
import { MACROS, type Macro, SLOPE_MACROS, useEngineEdges } from "./navcompile.js";
import { useFileStore } from "./navstore.js";
import { ENTITY_SLOTS, KIND, LEVER_SLOTS, PUSHER_SLOTS, PartnerHistory, STATE_FLOATS, STATE_NAMES, readState, touching } from "./state.js";

const HORIZON = 70;
/**
 * After a move: idle frames until both characters stand (grounded, |vx| < 0.1), at most this many; each time the cap
 * ends a settle it is counted in the result. Bodies are not waited for: platforms in transit, swinging seesaws and
 * rolling balls are part of the cell, so a state mid-travel is a state like any other. (Waiting for every body to stop,
 * cap 40, was tried on 2026-12-07: adventure 7 went from won in 53 expansions to lost at 1500, at ~10x the frames.)
 */
const SETTLE_CAP = 12;
/** FBWG_MS_SPLIT_EVERY=n (off by default): every n-th time a move reaches a known cell, one move is run from both
 * states and the outcomes compared (splitChecks / splitDiffer; FBWG_MS_SPLITLOG=1 keeps each check's numbers). */
const SPLIT_EVERY = Number(process.env.FBWG_MS_SPLIT_EVERY ?? 0);
/** Expansions without headway on the guide's next step before a focused search, and that search's expansions. */
const STALL = Number(process.env.FBWG_MS_STALL ?? 400);
const FOCUS = Number(process.env.FBWG_MS_VERIFY ?? 200);
/** Priority = G x frames so far + door distance: greedy toward the doors, a little cost so it prefers short routes. */
const G = Number(process.env.FBWG_MS_G ?? 0.25);
/** Snapshots kept (~0.5 MB each); the rest are rebuilt by replay. FBWG_MS_SNAPS overrides (several planners at once). */
const SNAP_CAP = Number(process.env.FBWG_MS_SNAPS ?? 1500);
/** Per character, how many of its best single moves are paired into joint moves. */
const JOINT_K = 3;
/** Expansions per search, over all its re-plans (FBWG_MS_EXPANSIONS): the same work per level however many searches
 * share the machine. The seconds argument stays as a safety cap. */
const EXPANSIONS = Number(process.env.FBWG_MS_EXPANSIONS ?? Infinity);
const IDX = Object.fromEntries(STATE_NAMES.map((n, i) => [n, i]));
const WHO = ["fire", "water"] as const;
const MOVING = new Set<number>([KIND.slide, KIND.rot, KIND.hanging, KIND.pulley, KIND.seesaw, KIND.box, KIND.ball]);
/** Bodies nobody drives, that characters move by weight or pushing: new places for them count as novel. */
const LOOSE = new Set<number>([KIND.pulley, KIND.seesaw, KIND.box, KIND.ball]);

/** A move: per frame t, the horizontal key (-1, 0, 1) and whether up is pressed; `jump` moves end on landing. */
interface Move { name: string; h: (t: number) => number; up: (t: number) => boolean; jump: boolean; len: number; slope?: true }
/** One move set (M1): the jumps are navcompile.ts's MACROS, the ones the compiler and the controller spike run. */
const fromMacro = (m: Macro, slope = false): Move => {
  const [a, k, then] = m.pattern;
  return { name: `jump${m.d}p${m.pre}${m.idle ? "i" : ""}[${a},${k},${then}]`, jump: true, len: HORIZON,
    h: (t) => m.d * (t < m.pre ? (m.idle ? 0 : 1) : t - m.pre < k ? a : then), up: (t) => t === m.pre,
    ...(slope ? { slope: true as const } : {}) };
};
// Waits: a short one, and a long one for the doors (both must stand in their doors while they open: a win
// comes only after that, so "both at the doors" is not yet a win). Walks of fixed lengths (navcompile's one walk
// records every place it passes instead; a search needs the stops). Then the jumps, and on slopes only the
// slide-then-jumps (adventure 14's pop onto the pillar).
export const MOVES: Move[] = [{ name: "wait", h: () => 0, up: () => false, jump: false, len: 26 },
  { name: "waitlong", h: () => 0, up: () => false, jump: false, len: 120 }];
for (const d of [-1, 1]) for (const len of [4, 8, 16, 32, 70]) MOVES.push({ name: `walk${d}x${len}`, h: () => d, up: () => false, jump: false, len });
for (const m of MACROS) if (m.jump) MOVES.push(fromMacro(m));
for (const m of SLOPE_MACROS) MOVES.push(fromMacro(m, true));

const bits = (who: 0 | 1, h: number, up: boolean): number => {
  const b = (h < 0 ? 1 : 0) | (h > 0 ? 2 : 0) | (up ? 4 : 0);
  return who ? b << 3 : b;
};

/** k: how many steps of the guiding joint plan this state has done (see search). */
interface State {
  id: number; parent: number; keys: Uint8Array; move: string; frames: number; cell: string; f: number;
  at: [string, string]; k: number;
  /** Goal "gems": bit i set once diamond i is taken. */
  gems: bigint;
  /** The heuristic (no novelty bonus), each character's part of it, and the lever|button bits. */
  h: number; d: [number, number]; lp: string;
}

class Heap {
  private a: State[] = [];
  get size(): number { return this.a.length; }
  items(): readonly State[] { return this.a; }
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

export interface Found {
  won: boolean; route: number[]; expanded: number; states: number; seconds: number; moves: string[];
  /** Frames of `route` each of `moves` ran (its keys plus its settle), in order; a move starts at the sum of those
   * before it. Cuts a won route into single moves for training without searching again. */
  lens?: number[];
  /** Goal "gems": diamonds the route takes, of how many; complete = all of them. */
  gems?: number; gemTotal?: number; complete?: boolean;
  /** Engine frames run (moves, settles, replays to rebuild dropped snapshots, split checks). */
  simFrames?: number;
  /** Settles the cap ended; split checks run, and how many found the two states of a cell parting. */
  settleCapped?: number; splitChecks?: number; splitDiffer?: number; splitLog?: number[][];
  /** The coarse search ran out of states and this came from the second try, places to the quarter tile. */
  finer?: true;
}

/** A level's diamonds from its extracted grid: [kind ("rd" Fireboy's, "bd" Watergirl's, "gd" either), x, y]. */
function levelGems(key: string): [string, number, number][] {
  const [m, n] = key.split("-");
  const dir = process.env.FBWG_LEVELS_DIR ?? join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..", "extracted", "levels");
  const path = join(dir, `${m}-${n.padStart(2, "0")}.json`);
  const grid: unknown[][] = JSON.parse(readFileSync(path, "utf8")).grid;
  const out: [string, number, number][] = [];
  grid.forEach((row, r) => row.forEach((v, c) => { if (typeof v === "string") out.push([v, c, r]); }));
  return out;
}
const popcount = (m: bigint): number => { let c = 0; for (; m; m &= m - 1n) c++; return c; };

/**
 * goal "win": both doors. goal "gems" (the improvement pass): both doors with every diamond taken; a win short of
 * that is kept as a fallback (most diamonds, then fewest frames) and returned if the time runs out first.
 * seedRoute (a known win, joint keys per frame): replayed first, and every place along it where both characters
 * stand still (at least SEED_GAP frames apart) becomes a starting state, so the search looks for detours from the
 * way home instead of solving the level again.
 *
 * M1 deleted the refutation loop (refute, re-plan from the first frame): the optimistic map is only the heuristic,
 * so a step it gets wrong costs search effort, never a wrong verdict. The focused search it used is kept (focus).
 */
export function search(b: Built, seconds: number, log = (_: string): void => {}, goal: "win" | "gems" = "win",
  seedRoute?: number[]): Found {
  const start = new Snapshot().capture([b.host]), clock = getClock(), t0 = performance.now();
  const r = attempt(b, seconds, EXPANSIONS, log, goal, seedRoute, false);
  const used = (performance.now() - t0) / 1000;
  // Ran out of states with budget left: no route at this resolution (the first state in each cell keeps it, and the
  // one that leads on can lose its cell to a worse one: puzzle 2 at 493 expansions). Again from the first frame,
  // places to the quarter tile, with what is left.
  if (r.won || r.expanded >= EXPANSIONS || used >= 0.98 * seconds) return r;
  log(`no states left after ${r.expanded} expansions: again with places to the quarter tile`);
  start.restore();
  setClock(clock);
  const r2 = attempt(b, seconds - used, EXPANSIONS - r.expanded, log, goal, seedRoute, true);
  return { ...r2, expanded: r.expanded + r2.expanded, states: r.states + r2.states, seconds: used + r2.seconds,
    simFrames: (r.simFrames ?? 0) + (r2.simFrames ?? 0), settleCapped: (r.settleCapped ?? 0) + (r2.settleCapped ?? 0),
    finer: true };
}

function attempt(b: Built, seconds: number, maxExpand: number, log: (m: string) => void, goal: "win" | "gems",
  seedRoute: number[] | undefined, fine: boolean): Found {
  const { lv, host, table, nav } = b;
  const st = new Float32Array(STATE_FLOATS);
  const hist = new PartnerHistory();
  const read = (): Float32Array => readState(lv, host, table, 0, hist, nav, st);
  const arr0 = `${nav.arrangement(lv)}|0`;
  const graphs = [nav.field(0, arr0).g, nav.field(1, arr0).g];
  const bodies: Ported[] = [lv.pers1, lv.pers2];
  const gemList = goal === "gems" ? levelGems(b.key) : [];
  const ALL = gemList.reduce((m, _, i) => m | (1n << BigInt(i)), 0n);
  const GEM_W = 150;
  /** Goal "gems": how much the diamonds weigh against getting home (the doors always count). */
  const GEM_SCALE = Number(process.env.FBWG_MS_GEMW ?? 0.4);
  const cl = lv.myContactListener;
  /** After a frame: each rise of a colour's count takes the nearest untaken diamond of that colour (green: to either). */
  const takeGems = (mask: bigint, before: number[]): bigint => {
    const now = [cl.RedCount, cl.BlueCount, cl.GreenCount];
    ["rd", "bd", "gd"].forEach((kind, ki) => {
      for (let c = before[ki]; c < now[ki]; c++) {
        let best = -1, bd = Infinity;
        gemList.forEach(([k, x, y], gi) => {
          if (k !== kind || (mask >> BigInt(gi)) & 1n) return;
          for (const who of kind === "rd" ? [0] : kind === "bd" ? [1] : [0, 1]) {
            const p = bodies[who].GetPosition(), d = (p.x - x) ** 2 + (p.y - y) ** 2;
            if (d < bd) { bd = d; best = gi; }
          }
        });
        if (best >= 0) mask |= 1n << BigInt(best);
      }
    });
    return mask;
  };
  /** The place: the graph node, else the rounded cell; `fine` (search's second try) adds the position to the quarter
   * tile. (As the first try's key it was measured on 2026-12-07: about 60% more expansions and 45% more engine
   * frames over six levels, and no more wins; so only after the coarse key runs out of states.) */
  const place = (who: 0 | 1): [number, string] => {
    const p = bodies[who].GetPosition();
    const n = landing(graphs[who], p.x, p.y);
    const q = fine ? `@${Math.round(4 * p.x)},${Math.round(4 * p.y)}` : "";
    return [n, (n >= 0 ? `${n}` : `c${Math.round(p.x)},${Math.round(p.y)}`) + q];
  };
  const onSlope = (who: 0 | 1): boolean => {
    const p = bodies[who].GetPosition(), n = landing(graphs[who], p.x, p.y);
    return n >= 0 && graphs[who].nodes[n].slope;
  };
  /** Lever and button bits of a state, "levers|buttons". */
  const lpOf = (s: Float32Array): string => {
    let lev = 0, push = 0;
    for (let i = 0; i < LEVER_SLOTS; i++) if (Math.round(s[IDX[`lever${i}`]]) > 0) lev |= 1 << i;
    for (let j = 0; j < PUSHER_SLOTS; j++) if (s[IDX[`pusher${j}`]] >= 0.5) push |= 1 << j;
    return `${lev}|${push}`;
  };
  const cellOf = (s: Float32Array): string => {
    const parts = [place(0)[1], place(1)[1], lpOf(s)];
    for (let k = 0; k < ENTITY_SLOTS; k++) {
      if (!MOVING.has(Math.round(s[IDX[`ent${k}_kind`]]))) continue;
      parts.push(`${Math.round(2 * s[IDX[`ent${k}_x`]])},${Math.round(2 * s[IDX[`ent${k}_y`]])},${Math.round(10 * s[IDX[`ent${k}_angle`]])}`);
    }
    return parts.join("|");
  };
  // A door counts only while its character touches the door's sensor (finish flag 1); navdist's door places
  // include the cells beside it. Standing off the sensor costs DOOR_OFF more, so the search steps onto it.
  const DOOR_OFF = 60;
  // The guide: navplan.ts's joint plan from the spawn (who goes where, flips which lever, brings a box onto which
  // button), built on navdist's optimistic map. A state's progress k counts the plan's steps done, in order; the
  // heuristic is the steps left x STEP_W plus the frames from the next step's character to that step's place,
  // then the door distances once the plan is done. Without it, a level whose doors are shut at the start (lever
  // off) scores every state the same, and the search goes blind (adventure 1: 2475 expansions, no win).
  const STEP_W = 300;
  const p1 = lv.pers1.GetPosition(), p2 = lv.pers2.GetPosition();
  const starts: [[number, number], [number, number]] = [[p1.x, p1.y], [p2.x, p2.y]];
  // Strict first; with no strict plan, the relaxed ones (navplan.ts jointPlan relax: objects or a phantom hold
  // holding buttons), so the search is still pointed somewhere instead of searching blind.
  let relaxed = 0;
  let plan: JointStep[] = jointPlan(lv, nav, starts, 20000) ?? [];
  for (const r of [1, 2]) if (!plan.length && !process.env.FBWG_MS_NORELAX) { plan = jointPlan(lv, nav, starts, 20000, undefined, r) ?? []; relaxed = r; }
  const byName = new Map<string, Place>(places(lv, nav).ps.map((q) => [q.name, q]));
  // The lever value each flip leaves (the plan's own count of flips per lever).
  // From the levers as they start (some levels start with levers on: a flip may turn one off).
  const lever0 = leverBits(lv);
  const flipTo: number[] = [];
  { const l: Record<number, number> = {}; plan.forEach((st, i) => { const q = byName.get(st.place)!; if (st.act === "flip") { l[q.lever!] = 1 - (l[q.lever!] ?? (lever0 >> q.lever!) & 1); flipTo[i] = l[q.lever!]; } }); }
  log(`guide${plan.length && relaxed ? ` (relaxed ${relaxed})` : ""}: ${plan.length ? plan.map((x) => `${WHO[x.who]} ${x.act}${x.free ? " (free)" : ""} ${x.place}${x.needs ? ` (needs ${x.needs.toString(2)} held)` : ""}`).join(", ") : "none (no joint plan)"}`);
  const done = (i: number, s: Float32Array): boolean => {
    const st = plan[i], q = byName.get(st.place);  // a push to where a box stops has no place
    // The state reads a lever -1 (off) to +1 (on).
    if (st.act === "flip") return (s[IDX[`lever${q!.lever}`]] > 0 ? 1 : 0) === flipTo[i];
    if (st.act === "box" && q?.balance !== undefined) {  // a box or ball resting on that side of the pulley or seesaw
      const bl = nav.balances[q.balance], body = bl.bodies[Math.min(q.side!, bl.bodies.length - 1)];
      const c = body.GetPosition();
      return pushable.some((bx) => touching(bx, body) && bx.GetPosition().y < c.y
        && (bl.bodies.length === 2 || (q.side ? bx.GetPosition().x > c.x : bx.GetPosition().x < c.x)));
    }
    if (st.act === "box" && q?.button !== undefined) return s[IDX[`pusher${q.button}`]] >= 0.5;
    if (st.act === "box") {  // its box within half a tile of where the push leaves it
      const body = boxesOf(st)[0], to = st.to!;
      return !!body && Math.abs(body.GetPosition().x - to[0]) < 0.6 && Math.abs(body.GetPosition().y - to[1]) < 0.6;
    }
    if (!q) return false;
    // At a lever: near enough to hit its handle, or already past it (the flip that follows is done: flipped mid-air).
    if (q.lever !== undefined && plan[i + 1]?.act === "flip" && plan[i + 1].place === st.place && done(i + 1, s)) return true;
    const p = bodies[st.who].GetPosition();
    const [rx, ry] = q.lever !== undefined ? [LEVER_REACH, LEVER_REACH] : [1.3, 1.6];
    return Math.abs(p.x - q.x) < rx && Math.abs(p.y - q.y) < ry;
  };
  const progress = (k: number, s: Float32Array): number => { while (k < plan.length && done(k, s)) k++; return k; };
  // Distances that can't be walked in the live arrangement come from the optimistic map plus UNREACH (still a
  // slope toward the goal), else from the straight-line tiles: never one flat number, which left the search blind
  // (every state "4000 from the door") on levels whose doors start shut.
  const UNREACH = 300;
  const doorAt = [byName.get("fire door"), byName.get("water door")];
  const away = (x: number, y: number, tx: number, ty: number): number => 8 * (Math.abs(x - tx) + Math.abs(y - ty)) + 2 * UNREACH;
  const distTo = (who: 0 | 1, a: string, x: number, y: number, tx: number, ty: number): number => {
    const d = nav.framesTo(who, a, x, y, tx, ty);
    if (Number.isFinite(d)) return d;
    const o = nav.framesTo(who, OPTIMISTIC, x, y, tx, ty);
    return Number.isFinite(o) ? o + UNREACH : away(x, y, tx, ty);
  };
  const doorDist = (who: 0 | 1, a: string, x: number, y: number): number => {
    const d = nav.frames(who, a, x, y);
    if (Number.isFinite(d)) return d;
    const o = nav.frames(who, OPTIMISTIC, x, y);
    const q = doorAt[who];
    return Number.isFinite(o) ? o + UNREACH : q ? away(x, y, q.x, q.y) : 4000;
  };
  // Box steps: the character heads for the box and the box's distance to where the push leaves it counts too,
  // BOX_W frames a tile.
  const BOX_W = 12;
  /** Tiles beside a lever's pivot, on the side its handle leans to, that a lever step heads for. */
  const LEVER_SIDE = 1.2;
  const pushable = (b.table.ents as ({ kind: number; body: Ported } | null | undefined)[])
    .filter((e) => e && (e.kind === KIND.box || e.kind === KIND.ball)).map((e) => e!.body);
  // A box step's box: for a free hold any box or ball; otherwise the plan's (JointStep.box, where the plan has it
  // then), matched at the first frame to the nearest box or ball there, so it stays the same body as it moves.
  const stepBox = plan.map((st) => {
    if (!st.box) return null;
    let best: Ported = null, bd = Infinity;
    for (const body of pushable) {
      const p = body.GetPosition(), d = Math.abs(p.x - st.box[0]) + Math.abs(p.y - st.box[1]);
      if (d < bd) { bd = d; best = body; }
    }
    return best;
  });
  const boxesOf = (st: JointStep): Ported[] => st.free ? pushable : [stepBox[plan.indexOf(st)]].filter(Boolean);
  /** [h, Fireboy's part, Watergirl's part]. */
  const parts = (s: Float32Array, k = plan.length, mask = ALL): [number, number, number] => {
    const a = `${nav.arrangement(lv)}|0`;
    // Goal "gems": GEM_SCALE x (GEM_W per diamond left + each character's frames to its nearest diamond of its own
    // colour or green), on top of the plan and door part, which always counts: diamonds are detours from the way
    // home, not a new goal that never ends.
    const left = popcount(ALL & ~mask);
    let gemPart = left * GEM_W;
    if (left) for (const who of [0, 1] as const) {
      const p = bodies[who].GetPosition();
      let best = Infinity;
      gemList.forEach(([kind, x, y], gi) => {
        if ((mask >> BigInt(gi)) & 1n || (kind === "rd" && who) || (kind === "bd" && !who)) return;
        best = Math.min(best, distTo(who, a, p.x, p.y, x, y));
      });
      if (best < Infinity) gemPart += best;
    }
    gemPart *= GEM_SCALE;
    // Steps left x STEP_W, plus, per character, the frames to its own next pending step (both progress at once):
    // to that step's place, to its box, or to its door once it has no step left. A character on its door's sensor
    // costs nothing. Soft holds: while a pending step of the other's needs a button this character stands on (the
    // plan's "needs"), its target is that button, so stepping off costs the way back, without forbidding it.
    const d: [number, number] = [0, 0];
    for (const who of [0, 1] as const) {
      const p = bodies[who].GetPosition();
      let i = k;
      while (i < plan.length && plan[i].who !== who) i++;
      let hold: Place | undefined;
      for (let j = k; j < i && !hold; j++) {
        const nb = plan[j].needs;
        if (nb && plan[j].who !== who) hold = byName.get(`button ${31 - Math.clz32(nb & -nb)}`);
      }
      const st = plan[i], q = st && byName.get(st.place);
      if (hold) d[who] = distTo(who, a, p.x, p.y, hold.x, hold.y);
      else if (!st || q?.door !== undefined) {
        d[who] = s[IDX[`finish${who + 1}`]] === 1 ? 0 : doorDist(who, a, p.x, p.y) + DOOR_OFF;
      } else if (st.act === "box" && boxesOf(st).length) {
        // To the box (a free hold: whichever is nearest), plus the box's way to where the push leaves it.
        const [tx, ty] = st.to ?? [q!.x, q!.y];
        d[who] = Math.min(...boxesOf(st).map((body) => {
          const bp = body.GetPosition();
          return distTo(who, a, p.x, p.y, bp.x, bp.y) + BOX_W * (Math.abs(bp.x - tx) + Math.abs(bp.y - ty));
        }));
      } else if (q?.lever !== undefined) {
        // A lever flips when walked into from the side its handle leans to (adventure 14: lever 2 leans left):
        // head for that side, from the handle's angle now.
        const lean = Math.sign(Math.sin((lv.myLevers as Ported[])[q.lever].GetUserData().GetAngle())) || 1;
        d[who] = distTo(who, a, p.x, p.y, q.x + lean * LEVER_SIDE, q.y);
      } else d[who] = q ? distTo(who, a, p.x, p.y, q.x, q.y) : 0;
    }
    return [(plan.length - k) * STEP_W + gemPart + d[0] + d[1], d[0], d[1]];
  };
  const heuristic = (s: Float32Array, k = plan.length, mask = ALL): number => parts(s, k, mask)[0];

  let simFrames = 0, settleCapped = 0, splitChecks = 0, splitDiffer = 0, dupes = 0;
  const step = (kb: number): void => { frame(lv, kb); simFrames++; };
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
    for (let i = chain.length - 1; i >= 0; i--) for (const kb of states[chain[i]].keys) step(kb);
  };

  // Novelty: the first state with a given combination of lever states, buttons held and loose-body places
  // (pulleys, seesaws, boxes, balls, to the whole tile), with its plan progress, jumps the queue by NOVEL. The guide
  // comes from navdist's optimistic map and can ask for the impossible (adventure 3: "Fireboy to lever 0", up a
  // pulley shaft that rises only while its other side is weighed down); trying every new combination early is how
  // the search finds what the map missed.
  const NOVEL = Number(process.env.FBWG_MS_NOVEL ?? 150);  // below STEP_W: a new combination never outranks a plan step
  const combos = new Set<string>();
  const comboOf = (s: Float32Array, k: number): string => {
    let lev = 0, push = 0;
    for (let i = 0; i < LEVER_SLOTS; i++) if (Math.round(s[IDX[`lever${i}`]]) > 0) lev |= 1 << i;
    for (let j = 0; j < PUSHER_SLOTS; j++) if (s[IDX[`pusher${j}`]] >= 0.5) push |= 1 << j;
    const loose: string[] = [];
    // FBWG_MS_LOOSE=0: levers and buttons only. The loose-body term was added for adventure 3 and coincided with
    // adventures 1 (box) and 4 (pulley), won before, failing in the 2026-12-06 batch: every push counted as new.
    if (process.env.FBWG_MS_LOOSE !== "0") for (let e = 0; e < ENTITY_SLOTS; e++) {
      if (!LOOSE.has(Math.round(s[IDX[`ent${e}_kind`]]))) continue;
      loose.push(`${Math.round(s[IDX[`ent${e}_x`]])},${Math.round(s[IDX[`ent${e}_y`]])}`);
    }
    return `${k}|${lev}|${push}|${loose.join(";")}`;
  };
  const t0 = performance.now();
  const s0 = read();
  const k0 = progress(0, s0);
  combos.add(comboOf(s0, k0));
  const p0 = parts(s0, k0, 0n);
  const root: State = { id: 0, parent: -1, keys: new Uint8Array(0), move: "", frames: 0, cell: `${k0}|0|${cellOf(s0)}`,
    f: p0[0], at: [place(0)[1], place(1)[1]], k: k0, gems: 0n, h: p0[0], d: [p0[1], p0[2]], lp: lpOf(s0) };
  states.push(root);
  keep(0);
  const seen = new Map<string, number>([[root.cell, 0]]);
  const open = new Heap();
  open.push(root);
  const useful = new Map<string, number[]>();  // `${who}|${quarter-tile position}|${levers|buttons}` -> moves with distinct outcomes
  let expanded = 0, bestH = Infinity;
  const pathTo = (id: number): { route: number[]; moves: string[]; lens: number[] } => {
    const chain: State[] = [];
    for (let k = id; k > 0; k = states[k].parent) chain.unshift(states[k]);
    return { route: chain.flatMap((s) => [...s.keys]), moves: chain.map((s) => s.move), lens: chain.map((s) => s.keys.length) };
  };
  /** Both characters grounded and nearly still. */
  const standing = (s: Float32Array): boolean =>
    [0, 1].every((w) => s[IDX[`${WHO[w]}_grounded`]] > 0 && Math.abs(s[IDX[`${WHO[w]}_vx`]]) < 0.1);
  /** From the live state: each character's move (null: idle) at once, until both finish (a jump lands, a walk
   * runs its length), then idle until both stand still. The keys and final state, or null if anyone died. */
  const simulate = (mvs: [Move | null, Move | null], mask: bigint): { keys: number[]; s: Float32Array; mask: bigint } | null => {
    const keys: number[] = [];
    const done = [mvs[0] === null, mvs[1] === null], air = [false, false];
    for (let t = 0; !(done[0] && done[1]); t++) {
      let kb = 0;
      for (const w of [0, 1] as const) {
        const mv = mvs[w];
        if (!mv || done[w]) continue;
        if (t >= mv.len) { done[w] = true; continue; }
        kb |= bits(w, mv.h(t), mv.up(t));
      }
      if (done[0] && done[1]) break;
      const before = [cl.RedCount, cl.BlueCount, cl.GreenCount];
      step(kb);
      keys.push(kb);
      if (gemList.length) mask = takeGems(mask, before);
      const s = read();
      if (s[IDX.won]) return { keys, s, mask };
      if (s[IDX.dead_fire] || s[IDX.dead_water]) return null;
      for (const w of [0, 1] as const) {
        if (!mvs[w] || done[w]) continue;
        if (!(s[IDX[`${WHO[w]}_grounded`]] > 0)) air[w] = true;
        else if (mvs[w]!.jump && air[w]) done[w] = true;
      }
    }
    for (let t = 0; ; t++) {
      const s = read();
      if (s[IDX.won]) return { keys, s, mask };
      if (s[IDX.dead_fire] || s[IDX.dead_water]) return null;
      if (standing(s)) break;
      if (t >= SETTLE_CAP) { settleCapped++; break; }
      const before = [cl.RedCount, cl.BlueCount, cl.GreenCount];
      step(0);
      keys.push(0);
      if (gemList.length) mask = takeGems(mask, before);
    }
    const s = read();
    return s[IDX.dead_fire] || s[IDX.dead_water] ? null : { keys, s: s.slice(), mask };
  };
  /** A new state from `cur` (unless its cell was seen); returns the result if it wins. A win is checked before the
   * seen test: a wait that opens the doors ends in a cell like the one it started from. */
  let fallback: State | null = null;  // goal "gems": the best win short of every diamond
  /** FBWG_MS_SPLITLOG=1: every split check's numbers, for working out what a node must also tell apart. */
  const splitLog: number[][] | null = process.env.FBWG_MS_SPLITLOG ? [] : null;
  const stats = () => ({ simFrames, settleCapped, splitChecks, splitDiffer, ...(splitLog ? { splitLog } : {}) });
  /** The live state, just reached from cur, is in a known cell: run one move from it and from the cell's
   * representative and compare where they land (the M1 measure: do the states of one cell behave alike?). */
  const splitCheck = (old: State, mask: bigint): void => {
    const mi = splitChecks % MOVES.length, who = (splitChecks % 2) as 0 | 1;
    splitChecks++;
    const one = (): string => {
      const r = simulate(who === 0 ? [MOVES[mi], null] : [null, MOVES[mi]], mask);
      return r ? (r.s[IDX.won] ? "won" : cellOf(r.s)) : "dead";
    };
    const s1 = read().slice();
    const a = one();
    restore(old.id);
    const s2 = read().slice();
    const b2 = one();
    const differ = b2 !== a;
    // Coarse: the same places, levers, buttons and bodies, ignoring where in its tile each character stands.
    const coarse = (c: string): string => c.split("|").map((x, i) => (i < 2 ? x.replace(/\.-?\d+$/, "") : x)).join("|");
    const differCoarse = coarse(b2) !== coarse(a);
    if (differ) splitDiffer++;
    if (splitLog) {
      // How the two states of the cell differ: the mover's and the other's x, the mover's vx, the largest moving-body
      // offset, both settled (still), the mover's jump latch.
      const w = WHO[who], o = WHO[1 - who];
      let body = 0;
      for (let e = 0; e < ENTITY_SLOTS; e++) {
        if (!MOVING.has(Math.round(s1[IDX[`ent${e}_kind`]]))) continue;
        body = Math.max(body, Math.abs(s1[IDX[`ent${e}_x`]] - s2[IDX[`ent${e}_x`]]), Math.abs(s1[IDX[`ent${e}_y`]] - s2[IDX[`ent${e}_y`]]));
      }
      splitLog.push([differ ? 1 : 0, differCoarse ? 1 : 0, mi, Math.abs(s1[IDX[`${w}_x`]] - s2[IDX[`${w}_x`]]), Math.abs(s1[IDX[`${o}_x`]] - s2[IDX[`${o}_x`]]),
        Math.abs(s1[IDX[`${w}_vx`]] - s2[IDX[`${w}_vx`]]), body, standing(s1) && standing(s2) ? 1 : 0,
        s1[IDX[`${w}_jump_latched`]] !== s2[IDX[`${w}_jump_latched`]] ? 1 : 0]);
    }
  };
  const add = (cur: State, r: { keys: number[]; s: Float32Array; mask: bigint }, move: string): Found | null => {
    const k = progress(cur.k, r.s);
    const cell = r.s[IDX.won] ? `won|${states.length}` : `${k}|${r.mask}|${cellOf(r.s)}`;
    const known = seen.get(cell);
    if (known !== undefined) {
      // Leaves the engine anywhere: every caller restores cur before its next move.
      if (SPLIT_EVERY && ++dupes % SPLIT_EVERY === 0 && known !== cur.id) splitCheck(states[known], r.mask);
      return null;
    }
    const [h, d0, d1] = parts(r.s, k, r.mask);
    const frames = cur.frames + r.keys.length;
    const node: State = { id: states.length, parent: cur.id, keys: Uint8Array.from(r.keys), move, frames, cell,
      f: G * frames + h, at: [place(0)[1], place(1)[1]], k, gems: r.mask, h, d: [d0, d1], lp: lpOf(r.s) };
    const combo = comboOf(r.s, k);
    if (!combos.has(combo)) { combos.add(combo); node.f -= NOVEL; }
    states.push(node);
    seen.set(cell, node.id);
    trackProgress(node);
    if (r.s[IDX.won]) {
      const result = (n: State): Found => ({ won: true, ...pathTo(n.id), expanded, states: states.length,
        seconds: (performance.now() - t0) / 1000, gems: popcount(n.gems), gemTotal: gemList.length,
        complete: n.gems === ALL, ...stats() });
      if (goal === "win" || r.mask === ALL) return result(node);
      if (!fallback || popcount(r.mask) > popcount(fallback.gems) || (popcount(r.mask) === popcount(fallback.gems) && frames < fallback.frames)) {
        fallback = node;
        log(`fallback win: ${popcount(r.mask)}/${gemList.length} diamonds, ${frames} frames`);
      }
      return null;  // a finished level can't go on to more diamonds
    }
    keep(node.id);
    open.push(node);
    return null;
  };
  if (seedRoute) {
    const SEED_GAP = 20;
    let prev = root, mask = 0n, since: number[] = [], seeded = 0;
    for (let t = 0; t < seedRoute.length; t++) {
      const before = [cl.RedCount, cl.BlueCount, cl.GreenCount];
      step(seedRoute[t]);
      since.push(seedRoute[t]);
      if (gemList.length) mask = takeGems(mask, before);
      const s = read();
      if (s[IDX.won] || s[IDX.dead_fire] || s[IDX.dead_water]) break;
      const still = [0, 1].every((w) => s[IDX[`${WHO[w]}_grounded`]] > 0 && Math.abs(s[IDX[`${WHO[w]}_vx`]]) < 0.1);
      if (!still || since.length < SEED_GAP) continue;
      const k = progress(prev.k, s);
      const cell = `${k}|${mask}|${cellOf(s)}`;
      const [h, d0, d1] = parts(s, k, mask);
      const node: State = { id: states.length, parent: prev.id, keys: Uint8Array.from(since), move: "seed",
        frames: prev.frames + since.length, cell, f: G * (prev.frames + since.length) + h, at: [place(0)[1], place(1)[1]],
        k, gems: mask, h, d: [d0, d1], lp: lpOf(s) };
      since = [];
      prev = node;
      states.push(node);
      if (!seen.has(cell)) { seen.set(cell, node.id); open.push(node); seeded++; }
      keep(node.id);
    }
    log(`seeded ${seeded} starts along the known route (${seedRoute.length} frames)`);
  }
  // The focused search (kept from the old planner, minus its refutation: adventure 2 is won through it). When the
  // search makes no headway on the guide's next "go" or "flip" step for STALL expansions, that step's character alone
  // searches toward it, the other idle, from the open states at that step, nearest first, up to FOCUS expansions; what
  // it finds goes into the graph like anything else. Once per step; then the main search carries on either way.
  let maxK = k0, gainAt = 0, stepBest = Infinity;
  const focused = new Set<number>();
  const trackProgress = (n: State): void => {
    if (n.k > maxK) { maxK = n.k; gainAt = expanded; stepBest = Infinity; }
    if (n.k === maxK && n.h < stepBest - 1) { stepBest = n.h; gainAt = expanded; }
  };
  const stalled = (): boolean => {
    const st = plan[maxK];
    return (st?.act === "go" || st?.act === "flip") && expanded - gainAt > STALL && !focused.has(maxK);
  };
  const focus = (): Found | null => {
    const si = maxK, who = plan[si].who;
    focused.add(si);
    const todo = open.items().filter((x) => x.k === si).sort((x, y) => x.d[who] - y.d[who]).slice(0, 32);
    let got = false;
    for (let n = 0; n < FOCUS && todo.length && !got && expanded < maxExpand && (performance.now() - t0) / 1000 < seconds; n++) {
      let bi = 0;
      for (let i = 1; i < todo.length; i++) if (todo[i].d[who] < todo[bi].d[who]) bi = i;
      const cur = todo.splice(bi, 1)[0];
      expanded++;
      if (!snaps.has(cur.id)) { restore(cur.id); keep(cur.id); }
      for (const mv of MOVES) {
        if (mv.slope) continue;
        restore(cur.id);
        const r = simulate(who === 0 ? [mv, null] : [null, mv], cur.gems);
        if (!r) continue;
        const before = states.length;
        const won = add(cur, r, `${WHO[who]}:${mv.name}`);
        if (won) return won;
        if (states.length > before) {
          const nn = states[states.length - 1];
          if (nn.k > si) got = true;
          todo.push(nn);
        }
      }
    }
    log(`stall at plan step ${si} (${WHO[who]} ${plan[si].act} ${plan[si].place}): focused search ${got ? "got past it" : "did not"}`);
    gainAt = expanded;
    return null;
  };
  while (open.size && (performance.now() - t0) / 1000 < seconds && expanded < maxExpand) {
    const cur = open.pop();
    expanded++;
    if (stalled()) { const w = focus(); if (w) return w; }
    // Every move below starts with restore(cur): rebuild cur once (if its snapshot was dropped) and snapshot it, or
    // each of its ~150 moves would replay the whole chain from a kept ancestor again.
    if (!snaps.has(cur.id)) { restore(cur.id); keep(cur.id); }
    bestH = Math.min(bestH, cur.h);
    if (expanded % 200 === 0) log(`expanded ${expanded}, states ${states.length}, plan step ${cur.k}/${plan.length}, f ${cur.f.toFixed(0)}, best h ${bestH.toFixed(0)}, ${((performance.now() - t0) / 1000).toFixed(0)}s`);
    // Single moves (one character, the other idle), then joint ones: each character's JOINT_K best singles
    // (nearest the goal afterwards), every pair run at once, so both can move together.
    const best: [{ mi: number; h: number }[], { mi: number; h: number }[]] = [[], []];
    for (const who of [0, 1] as const) {
      // Per character, its position to the quarter tile and the lever/button state: a jump that bonks a shut gate
      // may go through once it opens, and from the same coarse place a few tenths of a tile decide which moves
      // lead anywhere (adventure 9: keyed by coarse place, the one jump off Watergirl's slope was dropped and the
      // hold stalled; keyed so, won in 529 expansions). Slide-then-jumps only from a slope.
      restore(cur.id);
      const pos = bodies[who].GetPosition();
      const ukey = `${who}|${Math.round(4 * pos.x)},${Math.round(4 * pos.y)}|${cur.lp}`;
      const known = useful.get(ukey);
      const outcomes = new Map<string, number>();
      const slope = onSlope(who);
      for (const mi of known ?? MOVES.map((_, i) => i).filter((i) => slope || !MOVES[i].slope)) {
        restore(cur.id);
        const r = simulate(who === 0 ? [MOVES[mi], null] : [null, MOVES[mi]], cur.gems);
        if (!r) continue;
        const cell = r.s[IDX.won] ? `won|${states.length}` : cellOf(r.s);
        if (!outcomes.has(cell)) outcomes.set(cell, mi);
        const h = heuristic(r.s, progress(cur.k, r.s), r.mask);
        if (MOVES[mi].h(0) !== 0 || MOVES[mi].up(0)) best[who].push({ mi, h });
        const won = add(cur, r, `${WHO[who]}:${MOVES[mi].name}`);
        if (won) return won;
      }
      if (!known) useful.set(ukey, [...new Set(outcomes.values())]);
    }
    const top = best.map((b) => b.sort((x, y) => x.h - y.h).slice(0, JOINT_K).map((x) => x.mi));
    for (const a of top[0]) for (const c of top[1]) {
      restore(cur.id);
      const r = simulate([MOVES[a], MOVES[c]], cur.gems);
      if (!r) continue;
      const won = add(cur, r, `both:${MOVES[a].name}+${MOVES[c].name}`);
      if (won) return won;
    }
    if (cur.id !== 0) snaps.delete(cur.id);  // expanded: its children hold their own snapshots
  }
  const fb = fallback as State | null;
  if (fb) return { won: true, ...pathTo(fb.id), expanded, states: states.length, seconds: (performance.now() - t0) / 1000,
    gems: popcount(fb.gems), gemTotal: gemList.length, complete: false, ...stats() };
  return { won: false, route: [], moves: [], expanded, states: states.length, seconds: (performance.now() - t0) / 1000,
    ...stats() };
}

/** Replays a route from a fresh build of the level: does it win, and how many diamonds does it take (the game's
 * own red + blue + green counts)? */
export function replay(mode: string, num: number, route: number[]): { won: boolean; gems: number } {
  const b = buildLevel(mode, num);
  firstFrame(b, 0);
  const st = new Float32Array(STATE_FLOATS);
  const hist = new PartnerHistory();
  const cl = b.lv.myContactListener;
  for (const kb of route) {
    frame(b.lv, kb);
    readState(b.lv, b.host, b.table, 0, hist, b.nav, st);
    if (st[IDX.won]) break;
  }
  return { won: st[IDX.won] > 0, gems: cl.RedCount + cl.BlueCount + cl.GreenCount };
}

if (process.argv[1]?.endsWith("macrosearch.js")) {
  useFileStore();
  const [mode, num] = (process.argv[2] ?? "adventure-1").split("-");
  const seconds = Number(process.argv[3] ?? 600);
  const b = buildLevel(mode, Number(num));
  const extra = useEngineEdges(b);
  if (extra) console.log(`map: ${extra} engine-tested moves added (navcompile)`);
  firstFrame(b, 0);
  const goal = process.argv[5] === "gems" ? "gems" : "win";
  const seed = process.argv[6] ? JSON.parse(readFileSync(process.argv[6], "utf8")) : null;
  const r = search(b, seconds, (m) => console.log(m), goal, seed ? (seed.route ?? seed.frames) : undefined);
  const v = r.won ? replay(mode, Number(num), r.route) : { won: false, gems: 0 };
  const out = { level: `${mode}-${num}`, ...r, verified: v.won, routeFrames: r.route.length, gems: v.gems,
    gemTotal: levelGems(`${mode}-${num}`).length, engineEdges: extra };
  console.log(JSON.stringify({ ...out, route: undefined, lens: undefined, moves: r.moves.length }));
  if (process.argv[4]) writeFileSync(process.argv[4], JSON.stringify(out));
}
