/**
 * Jump-aware distance from anywhere to each character's own door: what the
 * state's fire_bfs / water_bfs and the observation's two distance planes
 * carry. It replaces a 4-connected flood through open air, which called
 * adventure 3's doors a few tiles away from behind a 3.2-tile bar no jump
 * clears (a jump lifts the centre ~3.25 tiles, the feet ~2).
 *
 * The scripted brain's model of the level (scripted.ts buildModel) and its
 * standing graph (nav.ts NavGraph: nodes are places a character can stand,
 * edges are walks, falls, jumps and fan rides its flight predictor says land)
 * give, per character and per arrangement, the frames from every standing
 * place to the door, by a Dijkstra search back from the door's nodes.
 *
 * An arrangement is what the levers and buttons ask for, read from the live
 * level: each driven platform in the pose its triggers set (rest or
 * triggered, scripted.ts moverTriggered) and each fan on or off. A box can be
 * anywhere pushing takes it: the cells it may fill stay open and their tops
 * are places to stand. Everything else that moves (balls, seesaws, pulleys,
 * swinging and undriven platforms) stands where it was after the level's
 * first frame. So the
 * distance is a pure function of the live lever and button states and the
 * character's position: a gate a lever opens reads unreachable until the
 * lever is pulled, then the way through.
 *
 * Where the character is not on a standing place (in the air, on a box or a
 * platform between poses) it counts from the place it would land on: the
 * first standing place straight down, in its column or the next one, with
 * nothing but open air in between. Nowhere to land, or no way to the door:
 * 1. Otherwise frames / NAV_SCALE, capped at 1.
 *
 * Build after the level's first frame (frame.ts buildLevel does it on a copy
 * and restores the snapshot): before it every fan reads on.
 */
import type { Ported } from "../ported.js";
import { COLS, KIND, ROWS, type Table, touching } from "./state.js";
import { type Body, type Wind, CL, CR, FREE, NavGraph, WALL, dijkstra, tick } from "./nav.js";
import {
  type Model, type Pose, K, boxPlaces, buildModel, buttonDown, halfSize, leverOn, livePose, moverTriggered, poseAt, raster,
} from "./scripted.js";

/** Envelope limits: rows a jump climbs onto (the feet clear ~2 of the centre's ~3.25) and columns it crosses. */
const JUMP_UP = 2, JUMP_ACROSS = 5;
/** How far up (a jump lifts the centre 3.25) and across a place counts as within reach of an unlisted support. */
const REACH_UP = 3.3, REACH_ACROSS = JUMP_ACROSS;

/** The arrangement key of the optimistic field (see field()). */
export const OPTIMISTIC = "optimistic";

/** Frames that read as distance 1: two minutes, longer than any route to a door. */
export const NAV_SCALE = 26 * 120;

/** One character's standing graph in one arrangement: frames to the door per place, and each place's moves. */
export interface Field { g: NavGraph; dist: Float64Array; next: [number, number][][] }

/** Every field built in this process, by level, character and arrangement: pure functions of those three. */
const FIELDS = new Map<string, Field>();

/**
 * Finished fields kept between processes: each place's moves and its frames to the door, per level, character
 * and arrangement. Building them (the flight simulations in moves()) is ~0.3 s per field, paid by every process
 * on every level build and mid-episode at every new arrangement; a store makes that once per machine. The env
 * server sets a file store (navstore.ts); the browser sets none. A stored field is used only if its place count
 * matches the graph rebuilt here.
 */
export interface FieldStore {
  get(key: string): { nodes: number; edges: Int32Array; costs: Float64Array; dist: Float64Array } | undefined;
  put(key: string, nodes: number, edges: Int32Array, costs: Float64Array, dist: Float64Array): void;
}
let STORE: FieldStore | undefined;
/** framesTo's searches back from a target place, by field key and target. */
const TO = new Map<string, Float64Array>();
export function setFieldStore(store: FieldStore | undefined): void { STORE = store; }

/**
 * A pulley (two platforms on one rope, equal weights: game.ts CreatePulley) or a seesaw (a plank on a pivot). Three
 * states: 0 as it started, 1 side a down (a pulley's first platform as far as either can travel, a seesaw's left
 * half to its tilt limit), 2 side b down. The heavier side goes down; with nothing on it, or the same weight on each
 * side, it stays where it was (navplan.ts weighs).
 */
export interface Balance {
  kind: "pulley" | "seesaw";
  /** A pulley's two platforms, or the seesaw's plank. */
  bodies: Ported[];
  /** Per state, one pose per body. */
  poses: Pose[][];
  /** Per state, per side: where weight on that side counts, [x, top surface y, half width]. */
  tops: [number, number, number][][];
}

export class NavDistance {
  private readonly md: Model;
  /** Per driven platform, its rest and triggered poses. */
  private readonly poses: [Pose, Pose][];
  /** Cells every arrangement has walled: the bodies nobody drives (not boxes), after the first frame. */
  private readonly fixed: Set<number>;
  /** Cells a box can be pushed through (scripted.ts boxPlaces' steps, both ways): never walls, and their tops are places to stand. */
  private readonly boxCells = new Set<number>();
  /** Per loose body (LOOSE), the cells it covers in each pose of its sweep, in order. */
  private readonly chains: Set<number>[][] = [];
  /** The balances' chains: in the OPTIMISTIC field only (in a live arrangement a balance stands where its state puts it). */
  private readonly balanceChains: Set<number>[][] = [];
  /** Every pulley and seesaw (Balance), in the order their state bits take in an arrangement key. */
  readonly balances: Balance[] = [];
  private readonly fans: { lever: number; on: boolean }[];

  private readonly cache: Map<string, Field>;
  private key: string;
  /** Engine-tested moves the map lacks (navcompile.ts), per character: [r1, c1, r2, c2, frames]. */
  private extra: [number, number, number, number, number][][] = [[], []];

  /**
   * Adds engine-tested moves (navcompile.ts strict edges: the game makes them, the flight model does not, e.g. a
   * slope launch higher than the model allows) to every arrangement's graph where both places exist. Call before
   * any field is built: the level's field cache and store key take a digest of them.
   */
  setExtraEdges(who: 0 | 1, edges: [number, number, number, number, number][]): void {
    this.extra[who] = edges;
    this.rekey();
  }

  /** Engine moves (navcompile.ts "engine" mode) for one arrangement, per character: the places tested, and every move. */
  private engine: ({ arr: string; placed: Set<number>; edges: [number, number, number, number, number][] } | null)[] = [null, null];

  /**
   * In arrangement `arr` (a field key such as "0|0|0"), the moves from every place the engine tested (`placed`,
   * [r, c]) are the engine's (`edges`, [r1, c1, r2, c2, frames]) instead of the flight model's: a move the model
   * promises and the game won't make (adventure 12: Fireboy to lever 1) is gone. Places the engine could not stand
   * on keep the model's moves. Call before any field is built, as setExtraEdges.
   */
  setEngineMoves(who: 0 | 1, arr: string, placed: [number, number][], edges: [number, number, number, number, number][]): void {
    this.engine[who] = { arr, placed: new Set(placed.map(([r, c]) => r * COLS + c)), edges };
    this.rekey();
  }

  /** The level's field cache and store key take a digest of the engine moves given. */
  private rekey(): void {
    let h = 2166136261;
    const e = this.engine.map((x) => x && [x.arr, [...x.placed], x.edges]);
    for (const ch of JSON.stringify([this.extra, e])) h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
    this.key = `${this.key.split("|x")[0]}|x${(h >>> 0).toString(36)}`;
  }

  /**
   * `key`: the level's name, to share fields across every build of the level in the process (the env rebuilds
   * levels as its cache turns over); without one, fields stay with this object.
   */
  constructor(lv: Ported, key?: string) {
    this.key = key ?? "";
    this.cache = key === undefined ? new Map() : FIELDS;
    this.md = buildModel(lv);
    // Bodies nobody drives: pulleys, seesaws and balls move under the characters, so they are swept like boxes
    // (loose: open, with a place to stand on top of every pose they can take, and a ride between neighbouring
    // poses); the rest (swinging and undriven platforms) are walls where they are after the first frame.
    const kindOf = new Map<Ported, number>();
    for (const e of this.md.table.ents) if (e) kindOf.set(e.body, e.kind);
    const loose = this.md.others.filter((o) => LOOSE.includes(kindOf.get(o) ?? -1));
    this.md.others = this.md.others.filter((o) => !loose.includes(o));
    this.fixed = new Set();
    for (const o of this.md.others) solid(o, livePose(o), this.fixed);
    const travel = new Map<Ported, [number, number]>();  // per pulley platform: how far it can rise, and fall
    for (const o of loose) {
      const kind = kindOf.get(o)!;
      const poses = sweep(o, kind, this.md.base[0]);
      const chain = poses.map((q) => covers(o, q));
      // Balls, and a seesaw with no room to tilt, stay loose: open, standable at every pose.
      if (kind === KIND.ball || (kind === KIND.seesaw && poses.length < 2)) { this.chains.push(chain); continue; }
      this.balanceChains.push(chain);
      if (kind === KIND.pulley) {
        const y = o.GetPosition().y;
        travel.set(o, [poses.filter((q) => q.y < y).length * 0.5, poses.filter((q) => q.y > y).length * 0.5]);
        continue;
      }
      // A seesaw: its two tilt limits (sweep's ends), side a (its left half) down in state 1.
      const [hw, hh] = halfSize(o);
      const leftY = (q: Pose): number => q.y - hw * Math.sin(q.a);  // the plank's left end, (-hw, 0) turned by a
      const [lo, hi] = [poses[0], poses[poses.length - 1]];
      const [aDown, bDown] = leftY(lo) > leftY(hi) ? [lo, hi] : [hi, lo];
      const top = (q: Pose, side: number): [number, number, number] => {
        const lx = (side ? 1 : -1) * hw / 2, cs = Math.cos(q.a), sn = Math.sin(q.a);
        return [q.x + cs * lx + sn * hh, q.y + sn * lx - cs * hh, hw / 2];
      };
      const states = [livePose(o), aDown, bDown];
      this.balances.push({ kind: "seesaw", bodies: [o], poses: states.map((q) => [q]),
        tops: states.map((q) => [top(q, 0), top(q, 1)]) });
    }
    for (const o of travel.keys()) {
      let j: Ported = null;
      for (let e = o.GetJointList(); e; e = e.next) if (e.joint.m_groundAnchor1 !== undefined) j = j ?? e.joint;
      if (!j || j.m_body1 !== o || !travel.has(j.m_body2)) continue;  // each pair once, from its first body
      const [a, b] = [o, j.m_body2 as Ported];
      const [pa, pb] = [livePose(a), livePose(b)];
      const [upA, downA] = travel.get(a)!, [upB, downB] = travel.get(b)!;
      const dA = Math.min(downA, upB), dB = Math.min(downB, upA);
      const poses: Pose[][] = [[pa, pb], [{ ...pa, y: pa.y + dA }, { ...pb, y: pb.y - dA }],
        [{ ...pa, y: pa.y - dB }, { ...pb, y: pb.y + dB }]];
      const top = (body: Ported, q: Pose): [number, number, number] => { const [hw, hh] = halfSize(body); return [q.x, q.y - hh, hw]; };
      this.balances.push({ kind: "pulley", bodies: [a, b], poses, tops: poses.map(([qa, qb]) => [top(a, qa), top(b, qb)]) });
    }
    for (const b of this.md.boxes) {
      raster(b.body, livePose(b.body), this.boxCells);
      boxPlaces(this.md.base[0], b.body, (q) => raster(b.body, q, this.boxCells));
    }
    this.poses = this.md.movers.map((m) => [poseAt(m, m.rest), poseAt(m, m.trig)]);
    this.fans = this.md.fans.map((f) => ({ lever: f.lever, on: f.on }));
  }

  /** The arrangement the live level's levers and buttons ask for, as a key part. */
  arrangement(lv: Ported): string {
    let levers = 0, held = 0;
    (lv.myLevers as Ported[]).forEach((j, i) => { if (leverOn(j)) levers |= 1 << i; });
    (lv.myPushers as Ported[]).forEach((j, i) => { if (buttonDown(j)) held |= 1 << i; });
    return this.arrangementOf(levers, held, this.balanceState());
  }

  /** The live balances' states (2 bits each, balance k at bit 2k): per balance, the state whose pose is nearest
   * (a pulley by its first platform's height, a seesaw by its tilt). */
  balanceState(): number {
    let s = 0;
    this.balances.forEach((bl, k) => {
      const body = bl.bodies[0], seesaw = bl.kind === "seesaw";
      const now = seesaw ? body.GetAngle() : body.GetPosition().y;
      const at = (st: number): number => (seesaw ? bl.poses[st][0].a : bl.poses[st][0].y);
      let best = 0;
      for (let st = 1; st < 3; st++) if (Math.abs(at(st) - now) < Math.abs(at(best) - now)) best = st;
      s |= best << (2 * k);
    });
    return s;
  }

  /**
   * The arrangement for lever states `levers`, held buttons `held` (bit i: lever or button i) and balance states
   * `balances` (balanceState's packing; 0: every pulley and seesaw as it started). The key's first part holds the
   * driven platforms' bits, then each balance's two.
   */
  arrangementOf(levers: number, held: number, balances = 0): string {
    let trig = balances * 2 ** this.md.movers.length, fans = 0;
    const cfg = { levers, held, boxes: [] };
    this.md.movers.forEach((m, i) => { if (moverTriggered(m, cfg)) trig |= 1 << i; });
    this.fans.forEach((f, j) => { if (f.lever >= 0 ? ((levers >> f.lever) & 1) === 1 : f.on) fans |= 1 << j; });
    return `${trig}|${fans}`;
  }

  /** Frames from every standing place to the door, for one character in one arrangement (cached). */
  field(who: 0 | 1, arrangement: string): Field {
    const key = `${this.key}|${who}|${arrangement}`;
    const known = this.cache.get(key);
    if (known) return known;
    // OPTIMISTIC: every driven platform loose between its two poses (both standable, a ride between), every fan
    // on. Not a live arrangement: a check that the model sees some way to each door at all (navcheck.ts).
    const opt = arrangement === OPTIMISTIC;
    const [trig, fanBits, moving = 0] = opt ? [0, -1, -1] : arrangement.split("|").map(Number);
    const md = this.md;
    const cov = new Set(this.fixed);
    md.movers.forEach((m, i) => { if (!((moving >> i) & 1)) solid(m.body, this.poses[i][(trig >> i) & 1], cov); });
    if (!opt) this.balances.forEach((bl, k) => bl.poses[this.balanceOf(trig, k)].forEach((q, i) => solid(bl.bodies[i], q, cov)));
    const cells = md.base[who].slice();
    for (const i of cov) cells[i] = WALL;
    const winds = md.fans.filter((_, j) => (fanBits >> j) & 1).map((f) => f.wind);
    {
      const g = new NavGraph(cells, md.soft, undefined, winds);
      // On top of a box, wherever pushing could have left it: a place to stand (the box is not a wall, so the
      // cells it might fill stay open too). Optimistic on purpose, as the box may be anywhere along its way.
      const top = (i: number, own: Set<number>): number => {
        const r = Math.floor(i / COLS) - 1, c = i % COLS, k = r * COLS + c;
        if (r < 1 || cells[k] !== FREE || own.has(k)) return -1;
        if (g.nodeAt[k] >= 0) return g.nodeAt[k];
        const head = cells[k - COLS];
        if (head === WALL || head === CR || head === CL) return -1;
        g.nodeAt[k] = g.nodes.length;
        g.nodes.push({ r, c, y: r + 0.5 - 0.8, slope: false });
        return g.nodeAt[k];
      };
      for (const i of this.boxCells) top(i, this.boxCells);
      // A loose body's tops in each pose, and a ride from each to the tops of the next pose in the same column.
      const rides: [number, number, number][] = [];
      // (A driven platform's way from rest to triggered, in 8 steps, so a ride sideways connects too.)
      const chains = opt ? [...this.chains, ...this.balanceChains, ...this.poses.map(([a, z], i) => Array.from({ length: 9 }, (_, k) =>
        covers(md.movers[i].body, { x: a.x + (z.x - a.x) * k / 8, y: a.y + (z.y - a.y) * k / 8, a: a.a + (z.a - a.a) * k / 8 })))] : this.chains;
      for (const chain of chains) {
        const tops = chain.map((cs) => [...cs].map((i) => top(i, cs)).filter((n) => n >= 0));
        for (let k = 0; k + 1 < tops.length; k++) {
          for (const a of tops[k]) for (const b of tops[k + 1]) {
            const na = g.nodes[a], nb = g.nodes[b];
            if (na.c === nb.c) { const cost = 3 * Math.abs(na.r - nb.r) + 2; rides.push([a, b, cost], [b, a, cost]); }
          }
        }
      }
      const next: [number, number][][] = g.nodes.map(() => []);
      const store = this.key ? STORE : undefined;  // unnamed levels would share keys
      const stored = store?.get(key);
      let dist: Float64Array;
      if (stored && stored.nodes === g.nodes.length) {
        for (let i = 0; i < stored.costs.length; i++) next[stored.edges[2 * i]].push([stored.edges[2 * i + 1], stored.costs[i]]);
        dist = stored.dist;
      } else {
        const back: number[][] = g.nodes.map(() => []);
        const eng = this.engine[who]?.arr === arrangement ? this.engine[who] : null;
        const tested = (n: number): boolean => !!eng?.placed.has(g.nodes[n].r * COLS + g.nodes[n].c);
        for (let n = 0; n < g.nodes.length; n++) {
          if (tested(n)) continue;  // the engine's moves below
          for (const [to, cost] of moves(g, n, winds)) { back[to].push(n, cost); next[n].push([to, cost]); }
        }
        for (const [a, b2, cost] of rides) { back[b2].push(a, cost); next[a].push([b2, cost]); }
        for (const [r1, c1, r2, c2, cost] of eng ? eng.edges : this.extra[who]) {
          const a = g.nodeAt[r1 * COLS + c1], z = g.nodeAt[r2 * COLS + c2];
          if (a >= 0 && z >= 0 && a !== z && (!eng || tested(a))) { back[z].push(a, cost); next[a].push([z, cost]); }
        }
        const door = md.keys[md.doors[who]];
        if (door.kind !== K.Door) throw new Error("navdist: the model's door key is not a door");
        const sources = door.cells.map((c) => ({ n: g.nodeAt[c], d: 0 })).filter((s) => s.n >= 0);
        dist = new Float64Array(g.nodes.length);
        dijkstra(g.nodes.length, sources, (n, visit) => {
          const b = back[n];
          for (let i = 0; i < b.length; i += 2) visit(b[i], b[i + 1]);
        }, dist);
        if (store) {
          const m = next.reduce((s, e) => s + e.length, 0);
          const edges = new Int32Array(2 * m), costs = new Float64Array(m);
          let i = 0;
          next.forEach((es, from) => { for (const [to, cost] of es) { edges[2 * i] = from; edges[2 * i + 1] = to; costs[i++] = cost; } });
          store.put(key, g.nodes.length, edges, costs, dist);
        }
      }
      const f = { g, dist, next };
      this.cache.set(key, f);
      return f;
    }
  }

  /** Frames from (x, y) to the door in an arrangement; Infinity with nowhere to land or no way there. */
  frames(who: 0 | 1, arrangement: string, x: number, y: number): number {
    const { g, dist } = this.field(who, arrangement);
    const n = landing(g, x, y);
    if (n >= 0) return dist[n];
    // Nothing to land on below: standing on something the cells leave out (a button, a lever, a seesaw), or over
    // a drop. Count from the best place a jump from here could reach: up to REACH_UP above, REACH_ACROSS either
    // side, or a little below, a few frames a tile on the way.
    let best = Infinity;
    for (let m = 0; m < g.nodes.length; m++) {
      const o = g.nodes[m], dx = Math.abs(o.c - x), dy = o.y - y;
      if (dx <= REACH_ACROSS && dy >= -REACH_UP && dy <= 1.6) best = Math.min(best, dist[m] + 3 * (dx + Math.abs(dy)));
    }
    return best;
  }

  /**
   * Frames from (x, y) to the place nearest (tx, ty) in an arrangement, over the same moves as the door field
   * (macrosearch.ts steers toward a plan's next lever or button by it); Infinity with no way. Per target, one
   * search back from it, cached with the field.
   */
  framesTo(who: 0 | 1, arrangement: string, x: number, y: number, tx: number, ty: number): number {
    const f = this.field(who, arrangement);
    const t = landing(f.g, tx, ty), n = landing(f.g, x, y);
    if (t < 0) return Infinity;
    const key = `${this.key}|${who}|${arrangement}|to${t}`;
    let dist = TO.get(key);
    if (!dist) {
      const back: number[][] = f.g.nodes.map(() => []);
      f.next.forEach((es, from) => { for (const [to, cost] of es) back[to].push(from, cost); });
      dist = new Float64Array(f.g.nodes.length);
      dijkstra(f.g.nodes.length, [{ n: t, d: 0 }], (k, visit) => {
        const b = back[k];
        for (let i = 0; i < b.length; i += 2) visit(b[i], b[i + 1]);
      }, dist);
      TO.set(key, dist);
    }
    if (n >= 0) return dist[n];
    // Standing on something the cells leave out (a button, a lever, a moving platform): as frames() does.
    let best = Infinity;
    for (let m = 0; m < f.g.nodes.length; m++) {
      const o = f.g.nodes[m], dx = Math.abs(o.c - x), dy = o.y - y;
      if (dx <= REACH_ACROSS && dy >= -REACH_UP && dy <= 1.6) best = Math.min(best, dist[m] + 3 * (dx + Math.abs(dy)));
    }
    return best;
  }

  /**
   * Frames to the door for a character at (x, y) in the live level (`table`: its slot table). Riding a driven
   * platform still travelling to the pose the arrangement asks for (touching it, above its centre), it counts
   * from where the platform will set it down, in the settled arrangement; otherwise the better of the settled
   * arrangement and, per platform still travelling, the arrangement it is leaving.
   */
  framesAt(lv: Ported, table: Table, who: 0 | 1, x: number, y: number): number {
    const arr = this.arrangement(lv);
    const me: Ported = who ? lv.pers2 : lv.pers1;
    for (let i = 0; i < this.md.movers.length; i++) {
      const body = table.ents[this.md.movers[i].slot]?.body;
      if (!body || !this.travelling(i, arr, body) || !touching(me, body) || body.GetPosition().y <= y) continue;
      const live = livePose(body), to = this.poses[i][(Number(arr.split("|")[0]) >> i) & 1];
      return this.frames(who, `${arr}|0`, x + to.x - live.x, y + to.y - live.y);
    }
    // A platform on its way may still be where it came from, or already where it is going: the better of the
    // two (and so on for each one travelling). Never "no way" because of a platform that is only passing; and
    // only arrangements of settled platforms, which recur, so no field per moment of a journey.
    const [trigS, fans] = arr.split("|");
    const trig = Number(trigS);
    let best = this.frames(who, `${arr}|0`, x, y);
    this.md.movers.forEach((m, i) => {
      const body = table.ents[m.slot]?.body;
      if (body && this.travelling(i, arr, body)) best = Math.min(best, this.frames(who, `${trig ^ (1 << i)}|${fans}|0`, x, y));
    });
    return best;
  }

  /** Levers, buttons and driven platforms in the level (for checks that go through every arrangement). */
  get counts(): { levers: number; buttons: number; movers: number } {
    return { levers: this.md.leverMover.length, buttons: this.md.buttonMover.length, movers: this.md.movers.length };
  }

  /** A driven platform's pose in an arrangement key, and the cells it covers there. */
  moverPose(i: number, arrangement: string): Pose {
    return this.poses[i][(Number(arrangement.split("|")[0]) >> i) & 1];
  }

  /** Balance k's state in an arrangement key's first part (as a number). */
  balanceOf(trig: number, k: number): number {
    return Math.floor(trig / 2 ** (this.md.movers.length + 2 * k)) & 3;
  }

  /** Every platform that moves with the arrangement, at its pose there: driven platforms, then balance bodies. */
  platforms(arrangement: string): [Ported, Pose][] {
    const trig = Number(arrangement.split("|")[0]);
    const out: [Ported, Pose][] = this.md.movers.map((m, i) => [m.body, this.poses[i][(trig >> i) & 1]]);
    this.balances.forEach((bl, k) => bl.poses[this.balanceOf(trig, k)].forEach((q, i) => out.push([bl.bodies[i], q])));
    return out;
  }

  /** The driven platform's body (the model's own level). */
  moverBody(i: number): Ported {
    return this.md.movers[i].body;
  }

  /** A driven platform not yet in the pose the arrangement asks for. */
  private travelling(i: number, arr: string, body: Ported): boolean {
    const live = livePose(body), to = this.poses[i][(Number(arr.split("|")[0]) >> i) & 1];
    return Math.abs(live.x - to.x) + Math.abs(live.y - to.y) > 0.12 || Math.abs(live.a - to.a) > 0.05;
  }

  /**
   * The arrangement and which driven platforms are still travelling (bit i: platform i), as one key: where the
   * distance rules change (navroutes.ts compares frames by it). `table`: the live level's slot table.
   */
  key0(arr: string, table: Table): string {
    let moving = 0;
    this.md.movers.forEach((m, i) => {
      const body = table.ents[m.slot]?.body;
      if (body && this.travelling(i, arr, body)) moving |= 1 << i;
    });
    return `${arr}|${moving}`;
  }

  /** The state's distance for a character at (x, y) in the live level: [0, 1], 1 for no way to the door. */
  at(lv: Ported, table: Table, who: 0 | 1, x: number, y: number): number {
    return scaled(this.framesAt(lv, table, who, x, y));
  }

  /** The observation plane for one character: every cell's distance, as a character centred there would read. */
  plane(lv: Ported, who: 0 | 1): Float32Array {
    const arr = `${this.arrangement(lv)}|0`;
    const out = new Float32Array(ROWS * COLS);
    for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) out[r * COLS + c] = scaled(this.frames(who, arr, c, r));
    return out;
  }
}


const scaled = (frames: number): number => (frames === Infinity ? 1 : Math.min(1, frames / NAV_SCALE));

/**
 * The standing place a body at (x, y) is on, or would land on falling straight down (in its column or the next,
 * through open air only); -1 if none.
 */
export function landing(g: NavGraph, x: number, y: number): number {
  let n = g.locate(x, y);
  if (n >= 0) return n;
  n = g.locateBelow(x, y);
  if (n >= 0) return n;
  const c0 = Math.round(x);
  for (const c of [c0, x >= c0 ? c0 + 1 : c0 - 1]) {
    if (c < 0 || c >= COLS) continue;
    for (let r = Math.max(0, Math.round(y)); r < ROWS; r++) {
      const i = r * COLS + c;
      if (g.nodeAt[i] >= 0) return g.nodeAt[i];
      if (g.g[i] !== FREE) break;
    }
  }
  return -1;
}

/**
 * The cells a body walls off at a pose: those scripted.ts raster covers with the body nudged 0.12 tiles each way,
 * all four. raster alone counts a cell its edge only clips (2 of 4 sample points), which shut adventure 9's
 * passage under a platform swung up to 0.1 tiles over Fireboy's head; a wall drawn too big says "no way" where
 * there is one, the costly mistake.
 */
function solid(body: Ported, q: Pose, out: Set<number>): void {
  let core: Set<number> | null = null;
  for (const [dx, dy] of [[-0.12, 0], [0.12, 0], [0, -0.12], [0, 0.12]]) {
    const c = new Set<number>();
    raster(body, { ...q, x: q.x + dx, y: q.y + dy }, c);
    core = core ? new Set([...core].filter((i) => c.has(i))) : c;
  }
  for (const i of core!) out.add(i);
}

/**
 * The cells a body covers at a pose, for places to stand on it: scripted.ts raster, also a quarter tile up and
 * down, since raster's sample points miss a plank thinner than half a tile lying across a row's middle
 * (adventure 4's pulleys are 0.4 thick).
 */
function covers(body: Ported, q: Pose): Set<number> {
  const c = new Set<number>();
  for (const dy of [0, -0.25, 0.25]) raster(body, { ...q, y: q.y + dy }, c);
  return c;
}

/** Kinds of the bodies nobody drives that move under the characters, swept as loose (state.ts KIND). */
const LOOSE: number[] = [KIND.pulley, KIND.seesaw, KIND.ball];

/**
 * The poses a loose body can take, in order: a pulley platform up and down its rope (b2PulleyJoint lengths
 * within their limits) until it would enter a wall, half a tile a step; a seesaw tilted about its pivot each way
 * until it would enter a wall (or pass its limits), 0.05 rad a step; a ball along where pushing would roll it
 * (scripted.ts boxPlaces). Always the pose it has now.
 */
function sweep(body: Ported, kind: number, cells: Uint8Array): Pose[] {
  const now = livePose(body);
  if (kind === KIND.ball) {
    const out: Pose[] = [now];
    boxPlaces(cells, body, (q) => out.push(q));
    return out;
  }
  // The joint that moves it: a pulley's rope, a seesaw's pivot.
  let joint: Ported = null;
  for (let e = body.GetJointList(); e; e = e.next) {
    if (kind === KIND.seesaw ? e.joint.m_lowerAngle !== undefined : e.joint.m_groundAnchor1 !== undefined) joint = joint ?? e.joint;
  }
  const hits = (q: Pose): boolean => {
    const cov = new Set<number>();
    raster(body, q, cov);
    for (const i of cov) if (cells[i] === WALL) return true;
    return q.y < 0 || q.y > ROWS;
  };
  if (kind === KIND.seesaw) {
    if (!joint || joint.m_lowerAngle === undefined) return [now];
    // Tilted each way, 0.05 rad a step, until it would enter a wall, pass its joint limit, or reach 1.2 rad.
    const cur = joint.GetJointAngle(), q = joint.GetAnchor1();
    const at = (d: number): Pose => {
      const cs = Math.cos(d), sn = Math.sin(d), rx = now.x - q.x, ry = now.y - q.y;
      return { x: q.x + cs * rx - sn * ry, y: q.y + sn * rx + cs * ry, a: now.a + d };
    };
    // A thin plank slips between raster's sample points, so the stop is where a corner first enters a wall: the
    // low end resting on the floor (adventure 10, speed 5: no joint limit, it rests at 0.30 rad either way).
    // Its polygons' corners (the plank's ends taper: game.ts builds it from a box and two end triangles). A corner
    // already resting on a wall at the start (the low end on the floor) counts again once it lifts clear.
    const pts: [number, number][] = [];
    for (let sh = body.GetShapeList(); sh; sh = sh.GetNext()) {
      if (sh.GetType() === 0) continue;
      const vs = sh.GetVertices();
      for (let i = 0; i < sh.m_vertexCount; i++) pts.push([vs[i].x, vs[i].y]);
    }
    const corners = (q: Pose): boolean[] => pts.map(([lx, ly]) => {
      const x = q.x + Math.cos(q.a) * lx - Math.sin(q.a) * ly, y = q.y + Math.sin(q.a) * lx + Math.cos(q.a) * ly;
      const r = Math.round(y), c = Math.round(x);
      return r < 0 || r >= ROWS || c < 0 || c >= COLS || cells[r * COLS + c] === WALL;
    });
    const side = (sgn: number): Pose[] => {
      const out: Pose[] = [];
      const resting = corners(now);
      let last: Pose | null = null;
      for (let k = 1; k <= 120; k++) {
        const d = sgn * 0.01 * k;
        if (joint.m_enableLimit && (cur + d < joint.m_lowerAngle || cur + d > joint.m_upperAngle)) break;
        const pose = at(d), inWall = corners(pose);
        if (inWall.some((w, i) => w && !resting[i])) break;
        inWall.forEach((w, i) => { if (!w) resting[i] = false; });
        if (k % 5 === 0) out.push(pose);  // poses for the optimistic chain every 0.05 rad, as before
        last = pose;
      }
      if (last && out[out.length - 1] !== last) out.push(last);  // and the tilt where it stops
      return out;
    };
    return [...side(-1).reverse(), now, ...side(1)];
  }
  // A pulley platform.
  let lo = -Infinity, hi = Infinity;
  if (joint && joint.m_groundAnchor1 !== undefined) {
    const first = joint.m_body1 === body;
    const ga = first ? joint.m_groundAnchor1 : joint.m_groundAnchor2;
    const la = first ? joint.m_localAnchor1 : joint.m_localAnchor2;
    const r = joint.m_ratio, c = joint.m_constant;
    const [lmin, lmax] = first ? [c - r * joint.m_maxLength2, joint.m_maxLength1] : [(c - joint.m_maxLength1) / r, joint.m_maxLength2];
    lo = ga.y + Math.max(0, lmin) - la.y;
    hi = ga.y + lmax - la.y;
  }
  const up: Pose[] = [], down: Pose[] = [];
  for (let k = 1; k <= 60; k++) {
    const q = { x: now.x, y: now.y - 0.5 * k, a: now.a };
    if (q.y < lo || hits(q)) break;
    up.push(q);
  }
  for (let k = 1; k <= 60; k++) {
    const q = { x: now.x, y: now.y + 0.5 * k, a: now.a };
    if (q.y > hi || hits(q)) break;
    down.push(q);
  }
  return [...up.reverse(), now, ...down];
}

/** Frames a move may last before it is given up (as nav.ts). */
const HORIZON = 70;
/**
 * Frames of walking toward d before a jump, on the node itself: along a slope that is a take-off higher up it
 * (adventure 7: Fireboy climbs 3 rows that way, which a jump from the slope's middle cannot).
 */
const PRE = [0, 3, 6];
/** Take-off speeds (tiles/s; 7 is about the most a run reaches) and the runway each needs, in standing places. */
const SPEEDS: [number, number][] = [[0, 0], [3.5, 1], [7, 2]];
/**
 * Open-loop steering in the air, relative to the move's direction d: hold `a` for `k` frames, then `b`. Wide on
 * purpose: a way the route takes but this misses reads as no way at all, which is worse than a little optimism.
 */
const PATTERNS: [number, number, number][] = [
  [1, HORIZON, 1], [0, HORIZON, 0], [1, 4, 0], [1, 8, 0], [1, 12, 0], [1, 4, -1], [1, 8, -1], [1, 12, -1], [-1, 6, 1], [0, 8, 1],
  // Straight up first, sideways near the top (apex at frame 12): onto a ledge whose edge is right overhead.
  [0, 10, 1], [0, 12, 1], [0, 14, 1],
];

/**
 * Where a character standing on node n can get in one move, with the frames it takes: walking along the ground
 * (every place passed), walking or running off an edge, and jumping standing, after PRE frames of walking, or off
 * a run-up, each steered by
 * every PATTERN, through the fans that blow, with nav.ts's measured physics. Dying ends a move.
 */
export function moves(g: NavGraph, n: number, winds: readonly Wind[]): Map<number, number> {
  const out = new Map<number, number>();
  const add = (to: number, cost: number): void => {
    if (to >= 0 && to !== n && cost < (out.get(to) ?? Infinity)) out.set(to, cost);
  };
  const { r, c, y } = g.nodes[n];
  const runway = (d: number, k: number): boolean => {
    for (let i = 1; i <= k; i++) {
      const cc = c - d * i;
      if (cc < 0 || cc >= COLS) return false;
      let ok = false;
      for (const rr of [r - 1, r, r + 1]) if (rr >= 0 && rr < ROWS && g.nodeAt[rr * COLS + cc] >= 0) ok = true;
      if (!ok) return false;
    }
    return true;
  };
  const b: Body = { x: 0, y: 0, vx: 0, vy: 0, ground: true, dead: false };
  for (const d of [-1, 1]) {
    for (const [speed, need] of SPEEDS) {
      if (!runway(d, need)) continue;
      const extra = need * 6;
      for (const jump of [false, true]) {
        for (const pre of jump ? PRE : [0]) for (const [a, k, then] of PATTERNS) {
          if (!jump && a !== 1) continue;
          b.x = c; b.y = y; b.vx = speed * d; b.vy = 0; b.ground = true; b.dead = false;
          let airborne = false;
          for (let t = 0; t < HORIZON; t++) {
            tick(g.g, b, (t < pre ? 1 : t - pre < k ? a : then) * d, jump && t === pre, winds);
            if (b.dead) break;
            // A run-up that leaves the ground is a walk off an edge: those are their own moves.
            if (t < pre) { if (!b.ground) break; continue; }
            if (!b.ground) { airborne = true; continue; }
            const at = landing(g, b.x, b.y);
            if (airborne || jump) { add(at, t + 1 + extra); break; }
            add(at, t + 1 + extra);
            if (b.vx === 0) break;
          }
        }
      }
    }
  }
  envelope(g, n, winds, add);
  return out;
}


/**
 * Moves by rules, not flights, for what the open-loop flights miss (a fan ridden at the top of its pulse, a
 * steered fall): a step to a standing place beside, at most a row up or down; stepping off an edge and falling
 * straight, drifting at most 2 + rows fallen / 2 columns; a jump up to JUMP_UP rows and JUMP_ACROSS columns over
 * open cells, then straight down; and inside a fan that blows up, to any standing place over its columns (two
 * either side) from 2.5 rows above its top down, or across a sideways fan's rows. Costs are rough frames.
 */
function envelope(g: NavGraph, n: number, winds: readonly Wind[], add: (to: number, cost: number) => void): void {
  const { r, c, y } = g.nodes[n];
  const free = (rr: number, cc: number): boolean => rr >= 0 && rr < ROWS && cc >= 0 && cc < COLS && g.g[rr * COLS + cc] === FREE;
  const node = (rr: number, cc: number): number => (rr >= 0 && rr < ROWS && cc >= 0 && cc < COLS ? g.nodeAt[rr * COLS + cc] : -1);
  const fallTo = (rr: number, cc: number): number => {
    for (let r2 = rr; r2 < ROWS; r2++) {
      const i = r2 * COLS + cc;
      if (g.nodeAt[i] >= 0) return g.nodeAt[i];
      if (g.g[i] !== FREE) return -1;
    }
    return -1;
  };
  for (const d of [-1, 1]) {
    for (const dr of [-1, 0, 1]) add(node(r + dr, c + d), 4);
    for (let k = 1; k <= 6; k++) {
      const cc = c + d * k;
      if (!free(r, cc) || !free(r - 1, cc)) break;
      const m = fallTo(r, cc);
      if (m < 0) continue;
      const fallen = g.nodes[m].r - r;
      if (k <= 2 + Math.floor(fallen / 2)) add(m, 3 * k + 2 * Math.max(0, fallen));
    }
    for (let h = 1; h <= JUMP_UP; h++) {
      if (!free(r - h, c) || !free(r - h - 1, c)) break;
      for (let dc = 1; dc <= JUMP_ACROSS; dc++) {
        const cc = c + d * dc;
        if (!free(r - h, cc) || !free(r - h - 1, cc)) break;
        const m = fallTo(r - h, cc);
        if (m >= 0) add(m, 2 * h + 3 * dc + 2 * Math.max(0, g.nodes[m].r - (r - h)));
      }
    }
  }
  for (const w of winds) {
    // The body (0.45 half wide, 0.8 centre to feet or head) overlaps the fan's area.
    if (c + 0.45 < w.x0 || c - 0.45 > w.x1 || y + 0.8 < w.y0 - 0.5 || y - 0.8 > w.y1 + 0.5) continue;
    for (let m = 0; m < g.nodes.length; m++) {
      const o = g.nodes[m];
      const cost = 3 * (Math.abs(o.r - r) + Math.abs(o.c - c));
      if (w.dir === 1 && o.c >= Math.floor(w.x0) - 2 && o.c <= Math.ceil(w.x1) + 2 && o.y >= w.y0 - 2.5 && o.y <= w.y1 + 1) add(m, cost);
      if ((w.dir === 2 || w.dir === 4) && o.y >= w.y0 - 1 && o.y <= w.y1 + 1 && o.c >= Math.floor(w.x0) - 2 && o.c <= Math.ceil(w.x1) + 2) {
        if ((w.dir === 2 ? o.c - c : c - o.c) >= 0) add(m, cost);
      }
    }
  }
}
