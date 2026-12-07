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
import { useEngineEdges } from "./navcompile.js";
import { useFileStore } from "./navstore.js";
import { ENTITY_SLOTS, KIND, LEVER_SLOTS, PUSHER_SLOTS, PartnerHistory, STATE_FLOATS, STATE_NAMES, readState } from "./state.js";

const HORIZON = 70;
const SETTLE = 12;
/** Priority = G x frames so far + door distance: greedy toward the doors, a little cost so it prefers short routes. */
const G = Number(process.env.FBWG_MS_G ?? 0.25);
/** Snapshots kept (~0.5 MB each); the rest are rebuilt by replay. FBWG_MS_SNAPS overrides (several planners at once). */
const SNAP_CAP = Number(process.env.FBWG_MS_SNAPS ?? 1500);
/** Per character, how many of its best single moves are paired into joint moves. */
const JOINT_K = 3;
/** Expansions per search, over all its re-plans (FBWG_MS_EXPANSIONS): the same work per level however many searches
 * share the machine. The seconds argument stays as a safety cap. */
const EXPANSIONS = Number(process.env.FBWG_MS_EXPANSIONS ?? Infinity);
/** Before a stalled step is refuted: expansions of a search for that one character to that place, the other idle. */
const VERIFY = Number(process.env.FBWG_MS_VERIFY ?? 200);
const IDX = Object.fromEntries(STATE_NAMES.map((n, i) => [n, i]));
const WHO = ["fire", "water"] as const;
const MOVING = new Set<number>([KIND.slide, KIND.rot, KIND.hanging, KIND.pulley, KIND.seesaw, KIND.box, KIND.ball]);
/** Bodies nobody drives, that characters move by weight or pushing: new places for them count as novel. */
const LOOSE = new Set<number>([KIND.pulley, KIND.seesaw, KIND.box, KIND.ball]);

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

/** k: how many steps of the guiding joint plan this state has done (see search). */
interface State {
  id: number; parent: number; keys: Uint8Array; frames: number; cell: string; f: number; at: [string, string]; k: number;
  /** Goal "gems": bit i set once diamond i is taken. */
  gems: bigint;
  /** The heuristic (no novelty bonus), each character's part of it, and the lever|button bits. */
  h: number; d: [number, number]; lp: string;
}

class Heap {
  private a: State[] = [];
  constructor(private readonly key: (s: State) => number = (s) => s.f) {}
  items(): readonly State[] { return this.a; }
  get size(): number { return this.a.length; }
  push(s: State): void {
    const a = this.a;
    a.push(s);
    for (let i = a.length - 1; i > 0;) { const p = (i - 1) >> 1; if (this.key(a[p]) <= this.key(a[i])) break; [a[p], a[i]] = [a[i], a[p]]; i = p; }
  }
  pop(): State {
    const a = this.a, top = a[0], last = a.pop()!;
    if (a.length) {
      a[0] = last;
      for (let i = 0; ;) {
        const l = 2 * i + 1, r = l + 1;
        let m = i;
        if (l < a.length && this.key(a[l]) < this.key(a[m])) m = l;
        if (r < a.length && this.key(a[r]) < this.key(a[m])) m = r;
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
 */
/** A guide step the search could not do: who, the place, and the arrangement the plan assumed the walk in. */
interface Stall { who: 0 | 1; place: string; arrangement: string; step: number }

/** Expansions without getting any closer to the guide's next step (no new best distance, no step done) before
 * that step counts as refuted: slow progress is not a stall. */
const STALL = Number(process.env.FBWG_MS_STALL ?? 400);
/** Refutations (re-plans) per search. */
const REPLANS = 3;

/**
 * The search with the self-correcting guide (CEGAR): the guide is navdist's optimistic map's joint plan; when the
 * engine can't do a "go" step (STALL expansions without it), that walk is refuted in the arrangement the plan
 * assumed (jointPlan's forbid set), the plan is made again without it, and the search restarts from the level's
 * first frame with the rest of the time, up to REPLANS times. Every refutation is logged: what the map got wrong.
 */
export function search(b: Built, seconds: number, log = (_: string): void => {}, goal: "win" | "gems" = "win",
  seedRoute?: number[]): Found & { refuted: string[] } {
  const start = new Snapshot().capture([b.host]);
  const clock = getClock();
  const forbid = new Set<string>();
  const t0 = performance.now();
  let used = 0;
  // Goal "win": a re-plan starts from the stalled attempt's best branch (replayed as seeds), not from scratch.
  let seeds = seedRoute;
  for (let round = 0; ; round++) {
    start.restore();
    setClock(clock);
    const left = seconds - (performance.now() - t0) / 1000;
    const r = attempt(b, left, EXPANSIONS - used, log, goal, seeds, forbid, round < REPLANS);
    used += r.expanded;
    const out = (x: Found): Found & { refuted: string[] } => ({ ...x, expanded: used, seconds: (performance.now() - t0) / 1000, refuted: [...forbid] });
    if (!r.stall || left <= 0 || used >= EXPANSIONS) return out(r);
    if (goal === "win" && r.best?.length) seeds = r.best;
    const key = `${r.stall.who}|${r.stall.place}|${r.stall.arrangement}`;
    if (forbid.has(key)) {
      // Refuted already and planned around, yet stuck at the same step: no new refutation to make. Search on
      // without stall checks for the rest of the time.
      start.restore();
      setClock(clock);
      const rest = attempt(b, seconds - (performance.now() - t0) / 1000, EXPANSIONS - used, log, goal, seeds, forbid, false);
      used += rest.expanded;
      return out(rest);
    }
    forbid.add(key);
    log(`refuted: ${WHO[r.stall.who]} can't ${r.stall.place.startsWith("flip ") ? "" : "reach "}${r.stall.place} in arrangement ${r.stall.arrangement} (plan step ` +
      `${r.stall.step}); re-planning`);
  }
}

function attempt(b: Built, seconds: number, maxExpand: number, log: (m: string) => void, goal: "win" | "gems",
  seedRoute: number[] | undefined, forbid: Set<string>, mayStall: boolean): Found & { stall?: Stall; best?: number[] } {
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
  const place = (who: 0 | 1): [number, string] => {
    const p = bodies[who].GetPosition();
    const n = landing(graphs[who], p.x, p.y);
    return [n, n >= 0 ? `${n}` : `c${Math.round(p.x)},${Math.round(p.y)}`];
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
  let plan: JointStep[] = jointPlan(lv, nav, starts, 20000, forbid) ?? [];
  for (const r of [1, 2]) if (!plan.length && !process.env.FBWG_MS_NORELAX) { plan = jointPlan(lv, nav, starts, 20000, forbid, r) ?? []; relaxed = r; }
  const byName = new Map<string, Place>(places(lv, nav).ps.map((q) => [q.name, q]));
  // The lever value each flip leaves (the plan's own count of flips per lever).
  // From the levers as they start (some levels start with levers on: a flip may turn one off).
  const lever0 = leverBits(lv);
  const flipTo: number[] = [];
  { const l: Record<number, number> = {}; plan.forEach((st, i) => { const q = byName.get(st.place)!; if (st.act === "flip") { l[q.lever!] = 1 - (l[q.lever!] ?? (lever0 >> q.lever!) & 1); flipTo[i] = l[q.lever!]; } }); }
  log(`guide${plan.length && relaxed ? ` (relaxed ${relaxed})` : ""}: ${plan.length ? plan.map((x) => `${WHO[x.who]} ${x.act}${x.free ? " (free)" : ""} ${x.place}${x.needs ? ` (needs ${x.needs.toString(2)} held)` : ""}`).join(", ") : "none (no joint plan)"}`);
  const done = (i: number, s: Float32Array): boolean => {
    const st = plan[i], q = byName.get(st.place)!;
    // The state reads a lever -1 (off) to +1 (on).
    if (st.act === "flip") return (s[IDX[`lever${q.lever}`]] > 0 ? 1 : 0) === flipTo[i];
    if (st.act === "box") return s[IDX[`pusher${q.button}`]] >= 0.5;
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
  // Box steps: the boxes and balls whose pushes reach the button (matched to the plan's start positions); the
  // character heads for the nearest and the box's distance to the button counts too, BOX_W frames a tile.
  const BOX_W = 12;
  const pushable = (b.table.ents as ({ kind: number; body: Ported } | null | undefined)[])
    .filter((e) => e && (e.kind === KIND.box || e.kind === KIND.ball)).map((e) => e!.body);
  const boxesFor = new Map<string, Ported[]>();
  for (const q of byName.values()) {
    if (!q.from?.length) continue;
    boxesFor.set(q.name, pushable.filter((body) => { const p = body.GetPosition(); return q.from!.some(([x, y]) => Math.abs(p.x - x) < 0.5 && Math.abs(p.y - y) < 0.5); }));
  }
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
      } else if (st.act === "box" && (st.free ? pushable : boxesFor.get(q!.name) ?? []).length) {
        // A free hold: whichever box or ball is nearest the button, the character heading for it.
        d[who] = Math.min(...(st.free ? pushable : boxesFor.get(q!.name)!).map((body) => {
          const bp = body.GetPosition();
          return distTo(who, a, p.x, p.y, bp.x, bp.y) + BOX_W * (Math.abs(bp.x - q!.x) + Math.abs(bp.y - q!.y));
        }));
      } else d[who] = distTo(who, a, p.x, p.y, q!.x, q!.y);
    }
    return [(plan.length - k) * STEP_W + gemPart + d[0] + d[1], d[0], d[1]];
  };
  const heuristic = (s: Float32Array, k = plan.length, mask = ALL): number => parts(s, k, mask)[0];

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
  const root: State = { id: 0, parent: -1, keys: new Uint8Array(0), frames: 0, cell: `${k0}|0|${cellOf(s0)}`,
    f: p0[0], at: [place(0)[1], place(1)[1]], k: k0, gems: 0n, h: p0[0], d: [p0[1], p0[2]], lp: lpOf(s0) };
  states.push(root);
  keep(0);
  const seen = new Map<string, number>([[root.cell, 0]]);
  const open = new Heap();
  open.push(root);
  const useful = new Map<string, number[]>();  // `${who}|${place}` -> move indices with distinct outcomes
  let expanded = 0, bestH = Infinity;
  let maxK = k0, gainAt = 0;  // the furthest plan step any state reached, and when it last got closer
  let stepBest = Infinity;    // the best heuristic of any state at that step so far
  let stepBestId = 0;         // ... and that state (a re-plan starts from its branch)
  const pathTo = (id: number): { route: number[]; moves: string[]; lens: number[] } => {
    const chain: State[] = [];
    for (let k = id; k > 0; k = states[k].parent) chain.unshift(states[k]);
    return { route: chain.flatMap((s) => [...s.keys]), moves: chain.map((s) => (s as State & { move?: string }).move ?? ""),
      lens: chain.map((s) => s.keys.length) };
  };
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
      frame(lv, kb);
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
    for (let t = 0; t < SETTLE; t++) {
      const s = read();
      if (s[IDX.won]) return { keys, s, mask };
      if (s[IDX.dead_fire] || s[IDX.dead_water]) return null;
      if ([0, 1].every((w) => s[IDX[`${WHO[w]}_grounded`]] > 0 && Math.abs(s[IDX[`${WHO[w]}_vx`]]) < 0.1)) break;
      const before = [cl.RedCount, cl.BlueCount, cl.GreenCount];
      frame(lv, 0);
      keys.push(0);
      if (gemList.length) mask = takeGems(mask, before);
    }
    const s = read();
    return s[IDX.dead_fire] || s[IDX.dead_water] ? null : { keys, s: s.slice(), mask };
  };
  /** A new state from `cur` (unless its cell was seen); returns the result if it wins. A win is checked before the
   * seen test: a wait that opens the doors ends in a cell like the one it started from. */
  let fallback: State | null = null;  // goal "gems": the best win short of every diamond
  const add = (cur: State, r: { keys: number[]; s: Float32Array; mask: bigint }, move: string): Found | null => {
    const k = progress(cur.k, r.s);
    if (k > maxK) { maxK = k; gainAt = expanded; stepBest = Infinity; }
    const cell = r.s[IDX.won] ? `won|${states.length}` : `${k}|${r.mask}|${cellOf(r.s)}`;
    if (seen.has(cell)) return null;
    const [h, d0, d1] = parts(r.s, k, r.mask);
    if (k === maxK && h < stepBest - 1) { stepBest = h; gainAt = expanded; stepBestId = states.length; }
    const frames = cur.frames + r.keys.length;
    const node: State & { move?: string } = { id: states.length, parent: cur.id, keys: Uint8Array.from(r.keys), frames,
      cell, f: G * frames + h, at: [place(0)[1], place(1)[1]], k, gems: r.mask, move, h, d: [d0, d1], lp: lpOf(r.s) };
    const combo = comboOf(r.s, k);
    if (!combos.has(combo)) { combos.add(combo); node.f -= NOVEL; }
    states.push(node);
    seen.set(cell, node.id);
    if (r.s[IDX.won]) {
      const result = (n: State): Found => ({ won: true, ...pathTo(n.id), expanded, states: states.length,
        seconds: (performance.now() - t0) / 1000, gems: popcount(n.gems), gemTotal: gemList.length, complete: n.gems === ALL });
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
      frame(lv, seedRoute[t]);
      since.push(seedRoute[t]);
      if (gemList.length) mask = takeGems(mask, before);
      const s = read();
      if (s[IDX.won] || s[IDX.dead_fire] || s[IDX.dead_water]) break;
      const still = [0, 1].every((w) => s[IDX[`${WHO[w]}_grounded`]] > 0 && Math.abs(s[IDX[`${WHO[w]}_vx`]]) < 0.1);
      if (!still || since.length < SEED_GAP) continue;
      const k = progress(prev.k, s);
      const cell = `${k}|${mask}|${cellOf(s)}`;
      const [h, d0, d1] = parts(s, k, mask);
      const node: State & { move?: string } = { id: states.length, parent: prev.id, keys: Uint8Array.from(since),
        frames: prev.frames + since.length, cell, f: G * (prev.frames + since.length) + h, at: [place(0)[1], place(1)[1]], k,
        gems: mask, move: "seed", h, d: [d0, d1], lp: lpOf(s) };
      if (k > maxK) { maxK = k; gainAt = expanded; stepBest = Infinity; }
      if (k === maxK && h < stepBest) { stepBest = h; stepBestId = node.id; }
      since = [];
      prev = node;
      states.push(node);
      if (!seen.has(cell)) { seen.set(cell, node.id); open.push(node); seeded++; }
      keep(node.id);
    }
    log(`seeded ${seeded} starts along the known route (${seedRoute.length} frames)`);
  }
  /** Before refuting stalled step si (a "go" or "flip"): a search for that character alone toward its place, the other idle,
   * from the open states at that step, nearest first, every move tried. A win ends the search; true once any state
   * gets past the step (the map was right, the main search was just slow there); false: refute. */
  const verify = (si: number): Found | boolean => {
    const who = plan[si].who;
    const fh = new Heap((x) => x.d[who]);
    [...open.items()].filter((x) => x.k === si).sort((x, y) => x.d[who] - y.d[who]).slice(0, 32).forEach((x) => fh.push(x));
    for (let n = 0; n < VERIFY && fh.size && expanded < maxExpand && (performance.now() - t0) / 1000 < seconds; n++) {
      const cur = fh.pop();
      expanded++;
      if (!snaps.has(cur.id)) { restore(cur.id); keep(cur.id); }
      for (const mv of MOVES) {
        restore(cur.id);
        const r = simulate(who === 0 ? [mv, null] : [null, mv], cur.gems);
        if (!r) continue;
        const before = states.length;
        const won = add(cur, r, `${WHO[who]}:${mv.name}`);
        if (won) return won;
        if (states.length > before) {
          const nn = states[states.length - 1];
          if (nn.k > si) return true;
          fh.push(nn);
        }
      }
      if (cur.id !== 0) snaps.delete(cur.id);
    }
    return false;
  };
  const verified = new Set<number>();
  while (open.size && (performance.now() - t0) / 1000 < seconds && expanded < maxExpand) {
    const step = plan[maxK];
    if (mayStall && (step?.act === "go" || step?.act === "flip") && expanded - gainAt > STALL) {
      if (!verified.has(maxK)) {
        verified.add(maxK);
        const at = maxK, v = verify(maxK);
        if (typeof v === "object") return v;
        log(`stall at plan step ${at} (${WHO[step.who]} ${step.act} ${step.place}): focused check ${v ? "got past it; no refutation" : "failed too"}`);
        if (v) { gainAt = expanded; continue; }
      }
      // The arrangement the plan assumed for this walk (jointPlan's `walk`): its lever flips so far, and the buttons
      // the other character stands on (its last place, if a button) or a box holds.
      let l = lever0, held = 0;
      const lastAt: (Place | undefined)[] = [undefined, undefined];
      for (let i = 0; i < maxK; i++) {
        const q = byName.get(plan[i].place)!;
        if (plan[i].act === "flip") l ^= 1 << q.lever!;
        else if (plan[i].act === "box") held |= 1 << q.button!;
        else lastAt[plan[i].who] = q;
      }
      const other = lastAt[1 - step.who];
      if (other?.button !== undefined) {
        for (const q of byName.values()) if (q.button !== undefined && Math.abs(q.x - other.x) < 0.8 && Math.abs(q.y - other.y) < 1.2) held |= 1 << q.button;
      }
      return { won: false, route: [], moves: [], expanded, states: states.length, seconds: (performance.now() - t0) / 1000,
        stall: { who: step.who, place: step.act === "flip" ? `flip ${step.place}` : step.place, arrangement: `${nav.arrangementOf(l, held)}|0`, step: maxK },
        best: pathTo(stepBestId).route };
    }
    const cur = open.pop();
    expanded++;
    // Every move below starts with restore(cur): rebuild cur once (if its snapshot was dropped) and snapshot it, or
    // each of its ~150 moves would replay the whole chain from a kept ancestor again.
    if (!snaps.has(cur.id)) { restore(cur.id); keep(cur.id); }
    bestH = Math.min(bestH, cur.h);
    if (expanded % 200 === 0) log(`expanded ${expanded}, states ${states.length}, plan step ${cur.k}/${plan.length}, f ${cur.f.toFixed(0)}, best h ${bestH.toFixed(0)}, ${((performance.now() - t0) / 1000).toFixed(0)}s`);
    // Single moves (one character, the other idle), then joint ones: each character's JOINT_K best singles
    // (nearest the goal afterwards), every pair run at once, so both can move together.
    const best: [{ mi: number; h: number }[], { mi: number; h: number }[]] = [[], []];
    for (const who of [0, 1] as const) {
      // Per character, place and lever/button state: a jump that bonks a shut gate may go through once it opens.
      // The place is cellOf's (the node, or the whole tile off the graph): keyed by node number, every off-graph
      // spot shared node -1, so a move that died at one was never tried at any other.
      const ukey = `${who}|${cur.at[who]}|${cur.lp}`;
      const known = useful.get(ukey);
      const outcomes = new Map<string, number>();
      for (const mi of known ?? MOVES.map((_, i) => i)) {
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
    gems: popcount(fb.gems), gemTotal: gemList.length, complete: false };
  return { won: false, route: [], moves: [], expanded, states: states.length, seconds: (performance.now() - t0) / 1000 };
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
  console.log(JSON.stringify({ ...out, route: undefined, moves: r.moves.length }));
  if (process.argv[4]) writeFileSync(process.argv[4], JSON.stringify(out));
}
