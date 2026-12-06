/**
 * How one character can move through a level, for the scripted brain
 * (scripted.ts): a cell model of the level, a predictor of the character's
 * flight, and a graph of standing places joined by the moves the predictor
 * says work. Browser-safe (no Node APIs), deterministic, no RNG.
 *
 * Physics, measured on the live game (game.ts Update; 26 frames a second, one
 * world unit = one tile, gravity 26 tiles/s^2):
 *   - a jump sets vy to -13.5; the step then adds g, so the apex is 3.25 tiles
 *     at frame 12 and a jump from flat ground lands at frame 25;
 *   - holding a direction adds 0.82 tiles/s a frame in the air (about 0.58 on
 *     the ground, where friction acts) up to ~7.4, three times as much when
 *     reversing; with no direction held vx decays by x0.66 a frame (x0.6 on
 *     the ground);
 *   - the body is 1.6 tall (centre to feet 0.8) and ~1 wide; the feet are a
 *     0.3 circle, which is what touches pools;
 *   - a pool tile's solid is its lower half, so pools are 0.5 lower than the
 *     floor and their sensor fills the upper half: a character walks through
 *     its own pools and dies when its feet dip into another's;
 *   - floor slopes (-1 down to the right, -2 up to the right) are walked up and
 *     down; ceiling slopes (-3, -4) count as solid.
 *
 * A node is a cell the character can stand in: free, a free or non-solid cell
 * above it for the head, and a support below (solid, slope, or a pool that is
 * safe for it). An edge is a macro the predictor ran from the node's standing
 * position (walk a column, walk off and steer, or jump with or without a
 * run-up and steer to a column); the controller replays the same steering
 * rule, so an edge is something the character can actually do.
 */
import { COLS, ROWS, SOLID } from "./state.js";

export const FREE = 0;
export const WALL = 1;
/** Floor slope rising to the right (tile -2): solid below its diagonal. */
export const SUP = 2;
/** Floor slope falling to the right (tile -1). */
export const SDN = 3;
export const POOL = 4;
export const DEATH = 5;
/** Ceiling slopes: solid upper right (tile -3) and upper left (tile -4); their tops are flat. */
export const CR = 6;
export const CL = 7;

export const N = ROWS * COLS;
const HW = 0.45;
const SLOPE_LIFT = 0.3 * (Math.SQRT2 - 1);
const FEET = 0.8;
export const JUMP_VY = -13.5;
const MAX_VX = 7;
const AIR_ACC = 0.82;
const GROUND_ACC = 0.58;
const AIR_DRAG = 0.66;
const GROUND_DRAG = 0.6;
/** Frames a predicted move may last before it is given up. */
const HORIZON = 70;

/** The cell kinds one character meets, from the static grid: `deadly` are its killing pool codes. */
export function baseCells(grid: ArrayLike<number>, obstacles: ArrayLike<number>, deadly: readonly number[]): Uint8Array {
  const out = new Uint8Array(N);
  for (let i = 0; i < N; i++) {
    const v = grid[i];
    if (v === SOLID || obstacles[i]) out[i] = WALL;
    else if (v === -3) out[i] = CR;
    else if (v === -4) out[i] = CL;
    else if (v === -2) out[i] = SUP;
    else if (v === -1) out[i] = SDN;
    else if (v >= 5) out[i] = deadly.includes(v) ? DEATH : POOL;
  }
  return out;
}

const kindAt = (g: Uint8Array, r: number, c: number): number =>
  r < 0 || r >= ROWS || c < 0 || c >= COLS ? WALL : g[r * COLS + c];

/** True if the point lies in the solid part of its cell. */
export function solidAt(g: Uint8Array, px: number, py: number): boolean {
  const r = Math.round(py), c = Math.round(px);
  switch (kindAt(g, r, c)) {
    case WALL: return true;
    case SUP: return py > r + c - px;
    case SDN: return py > r - c + px;
    case CR: return py < r - c + px;
    case CL: return py < r + c - px;
    case POOL: case DEATH: return py > r;
    default: return false;
  }
}

/** The walkable top of cell (r, c) at x, or Infinity if it has none. */
function surface(g: Uint8Array, r: number, c: number, x: number): number {
  switch (kindAt(g, r, c)) {
    case WALL: case CR: case CL: return r - 0.5;
    // The feet circle rests on a 45 degree slope r (sqrt 2 - 1) = 0.124 higher than the surface under its centre.
    case SUP: return Math.min(r + 0.5, Math.max(r - 0.5, r + c - x - SLOPE_LIFT));
    case SDN: return Math.min(r + 0.5, Math.max(r - 0.5, r - c + x - SLOPE_LIFT));
    case POOL: case DEATH: return r;
    default: return Infinity;
  }
}

/** The highest surface under feet at x, with its top between lo and hi (y grows down). */
function ground(g: Uint8Array, x: number, lo: number, hi: number): number {
  let best = Infinity;
  for (let k = -1; k <= 1; k++) {
    const sx = x + k * 0.2;
    const c = Math.round(sx);
    // A cell's surface lies within [r - 0.5, r + 0.5]: only rows that can hold one between lo and hi.
    for (let r = Math.ceil(lo - 0.5); r <= Math.floor(hi + 0.5); r++) {
      const s = surface(g, r, c, sx);
      if (s >= lo && s <= hi && s < best) best = s;
    }
  }
  return best;
}

/**
 * True if the feet circle (radius 0.3, bottom at `bottom`) overlaps the
 * sensor of a pool that kills this character: its upper half, from the floor
 * line r - 0.5 down (the whole cell for the edge tiles, which only matters
 * deeper than the feet ever get alive).
 */
export function dies(g: Uint8Array, x: number, bottom: number): boolean {
  // Rows whose sensor top (rr - 0.5) is above the feet and whose cell still reaches the feet circle.
  for (let rr = Math.ceil(bottom - 1.1); rr <= Math.floor(bottom + 0.5); rr++) {
    const depth = bottom - (rr - 0.5) - 0.01;
    if (depth <= 0) continue;
    const h = Math.min(depth, 0.3);
    const chord = Math.sqrt(2 * 0.3 * h - h * h);
    for (let c = Math.round(x - chord + 1e-6); c <= Math.round(x + chord - 1e-6); c++) if (kindAt(g, rr, c) === DEATH) return true;
  }
  return false;
}

/** True if the body's leading side at x meets something solid between head and knees. */
function wallAt(g: Uint8Array, x: number, y: number): boolean {
  return solidAt(g, x, y - 0.65) || solidAt(g, x, y - 0.3) || solidAt(g, x, y + 0.05) || solidAt(g, x, y + 0.22);
}

/** True if the head (centre top and the two upper corners) at (x, y) is in something solid. */
function headHit(g: Uint8Array, x: number, y: number): boolean {
  return solidAt(g, x, y - FEET) || solidAt(g, x - 0.35, y - 0.72) || solidAt(g, x + 0.35, y - 0.72);
}

/** Steering toward column `tc`: the direction to hold this frame (the rule the predictor and the controller share). */
export function steer(x: number, vx: number, tc: number): number {
  const e = tc - x;
  const d = Math.sign(e);
  if (d === 0) return 0;
  const moving = vx * d > 0 ? Math.abs(vx) : 0;
  return Math.abs(e) > 0.12 + moving * 0.11 ? d : 0;
}

/** The predictor's state: position, velocity, on the ground or not, dead. */
export interface Body {
  x: number; y: number; vx: number; vy: number; ground: boolean; dead: boolean;
  /** Set when a ceiling slope deflected the body (the predictor is least sure of those). */
  bent?: boolean;
  /** Set when a fan pushed the body. */
  blown?: boolean;
}

/**
 * One frame of the simplified physics: hold `d` (-1, 0, 1), jump if `jump`
 * and on the ground. Mutates `b`.
 */
/**
 * A fan that blows: its area (lower = x0,y0, upper = x1,y1) and direction (game.ts `vertical`: 1 up, 2 right,
 * 3 down, 4 left).
 */
export interface Wind { x0: number; y0: number; x1: number; y1: number; dir: number }

/**
 * The fans' push on a body, as game.ts Update applies it to a character overlapping a fan's area: a force
 * min(1 / distance from the far edge, 0.4) x (13 x the area's length that way + 20 (sin(t / 10) + 1)), here
 * with the sine at its mean, then the velocity damped by 0.95. Returns true if any fan acted.
 */
function blow(winds: readonly Wind[], b: Body): boolean {
  let any = false;
  for (const w of winds) {
    if (b.x + HW < w.x0 || b.x - HW > w.x1 || b.y + FEET < w.y0 || b.y - FEET > w.y1) continue;
    any = true;
    let fx = 0, fy = 0;
    if (w.dir === 1) fy = -Math.min(1 / Math.abs(b.y - w.y1), 0.4) * (Math.abs(w.y1 - w.y0) * 13 + 20);
    else if (w.dir === 3) fy = Math.min(1 / Math.abs(b.y - w.y1), 0.4) * (Math.abs(w.y1 - w.y0) * 13 + 20);
    else if (w.dir === 2) fx = Math.min(1 / Math.abs(b.x - w.x0), 0.4) * (Math.abs(w.x1 - w.x0) * 13 + 20);
    else if (w.dir === 4) fx = -Math.min(1 / Math.abs(b.x - w.x1), 0.4) * (Math.abs(w.x1 - w.x0) * 13 + 20);
    b.vx += fx / 0.794 / 26;
    b.vy += fy / 0.794 / 26;
    b.vx *= 0.95;
    b.vy *= 0.95;
  }
  return any;
}

export function tick(g: Uint8Array, b: Body, d: number, jump: boolean, winds?: readonly Wind[]): void {
  if (jump && b.ground) { b.vy = JUMP_VY; b.ground = false; }
  if (winds && winds.length) {
    const vy = b.vy;
    const pushed = blow(winds, b);
    if (pushed) b.blown = true;
    if (pushed && b.ground && b.vy < -1) b.ground = false;
    else if (b.ground) b.vy = vy;
  }
  if (d !== 0) {
    if (b.vx * d < MAX_VX) b.vx += (b.ground ? GROUND_ACC : AIR_ACC) * (b.vx * d < 0 ? 3 : 1) * d;
  } else {
    b.vx *= b.ground ? GROUND_DRAG : AIR_DRAG;
  }
  if (!b.ground) b.vy += 1;
  // Horizontal, then vertical.
  let nx = b.x + b.vx / 26;
  let by = b.y;
  if (b.vx !== 0 && wallAt(g, nx + Math.sign(b.vx) * HW, by)) {
    // In the air, a ceiling slope met by the head alone pushes the body down along its diagonal, not back.
    const lead = nx + Math.sign(b.vx) * HW, k = kindAt(g, Math.round(by - 0.65), Math.round(lead));
    let dy = 0;
    if (!b.ground && (k === CR || k === CL)) for (const t of [0.1, 0.2, 0.3, 0.4]) if (!wallAt(g, lead, by + t)) { dy = t; break; }
    if (dy) { by += dy; b.bent = true; if (b.vy < 0) b.vy = 0; } else { nx = b.x; b.vx = 0; }
  }
  let ny = by + b.vy / 26;
  if (b.vy < 0 && headHit(g, nx, ny)) {
    // A ceiling slope's diagonal under the head deflects the rise along it (velocity projected on the diagonal)
    // instead of stopping it, when every probe that hits is on ceiling slopes of one kind; anything else, or a
    // deflection that still hits, stops it.
    let hit = 0;
    if (solidAt(g, nx, ny - FEET)) hit |= 1 << kindAt(g, Math.round(ny - FEET), Math.round(nx));
    for (const dx of [-0.35, 0.35]) if (solidAt(g, nx + dx, ny - 0.72)) hit |= 1 << kindAt(g, Math.round(ny - 0.72), Math.round(nx + dx));
    // CR's diagonal runs (1, 1), CL's (1, -1).
    const slide = hit === 1 << CR ? 1 : hit === 1 << CL ? -1 : 0;
    let ok = false;
    if (slide) {
      const along = (b.vx + slide * b.vy) / 2;
      const vx = along, vy = slide * along;
      const tx = b.x + vx / 26, ty = by + vy / 26;
      if (vy < 0 && !headHit(g, tx, ty) && !wallAt(g, tx + Math.sign(vx) * HW, b.y)) { b.vx = vx; b.vy = vy; nx = tx; ny = ty; ok = b.bent = true; }
    }
    if (!ok) { ny = by; b.vy = 0; }
  }
  if (b.ground) {
    const s = ground(g, nx, b.y + FEET - 0.55, b.y + FEET + 0.35);
    if (s === Infinity) b.ground = false;
    else { ny = s - FEET; b.vy = 0; }
  } else if (b.vy >= 0) {
    const s = ground(g, nx, by + FEET - 0.05, ny + FEET);
    if (s !== Infinity) { ny = s - FEET; b.vy = 0; b.ground = true; }
  }
  b.x = nx;
  b.y = ny;
  if (dies(g, b.x, b.y + FEET)) b.dead = true;
}

/**
 * A per-decision work meter, so no single decision runs long (the browser
 * calls decide on its main thread at 26 Hz). While `on`, a node's moves cost
 * one unit the first time a brain uses them in an episode (`seen`, the
 * brain's own set), whether they are computed or found in a cache: what a
 * brain does never depends on what another brain left in the caches. Out of
 * units, edges() throws OUT_OF_WORK and the brain tries again next frame;
 * work done stays cached.
 */
export const meter = { on: false, left: 0, seen: null as Set<string> | null };
export const OUT_OF_WORK = new Error("out of work this frame");

/** Charge one unit for `key` unless this brain has paid for it this episode. */
export function charge(key: string, units = 1): void {
  if (!meter.on || !meter.seen || meter.seen.has(key)) return;
  if (meter.left <= 0) throw OUT_OF_WORK;
  meter.left -= units;
  meter.seen.add(key);
}

/** A move from a node. */
export const WALK = 0;
export const FALL = 1;
export const JUMP = 2;

export interface Edge {
  to: number;
  /** Frames the predictor took, plus a risk penalty for jumps. */
  cost: number;
  kind: number;
  /** Walk direction, or the side of the run-up for a jump (0 for none). */
  d: number;
  /** The column steered to in the air. */
  tc: number;
  /** Speed at take-off the jump was predicted with (0: standing). */
  vx0: number;
  /** Frames after take-off before steering starts. */
  delay: number;
  /** Take-off x offset from the node's column (a standing jump from the high end of a slope). */
  x0?: number;
  /** A fan ride: steer to this x first, until the fan has lifted us (`ridden`), then to tc. */
  via?: number;
}

/** A fan ride's first leg is over: in the air a while and no longer rising fast. */
export const ridden = (since: number, vy: number): boolean => since > 10 && vy > -0.5;

/** A standing place; on a slope a character slides unless it keeps moving, so no move should stop there. */
export interface Node { r: number; c: number; /** standing centre y */ y: number; slope: boolean }

/** Standing y over a support cell kind at row rs. */
const standY = (k: number, rs: number): number =>
  (k === WALL || k === CR || k === CL ? rs - 0.5 : k === SUP || k === SDN ? rs - SLOPE_LIFT : rs) - FEET;

/**
 * The standing graph for one character in one arrangement of the level.
 * Edges are computed per node on first use and kept.
 */
export class NavGraph {
  readonly nodeAt = new Int16Array(N).fill(-1);
  readonly nodes: Node[] = [];
  private out: (Edge[] | undefined)[] = [];
  private wkeys: (string | undefined)[] = [];
  private b: Body = { x: 0, y: 0, vx: 0, vy: 0, ground: true, dead: false };

  /**
   * `soft`: cells a walk should rather not cross (levers: walking through one
   * flips it), and that no run-up may use.
   */
  /** A name for the graph that is the same in every process (the meter's keys use it). */
  id = "";
  private get windSig(): string { return this.winds.map((w) => `${w.x0},${w.y0},${w.x1},${w.y1},${w.dir}`).join(";"); }

  constructor(readonly g: Uint8Array, readonly soft?: Uint8Array, readonly shared?: Map<string, Edge[]>,
    readonly winds: readonly Wind[] = []) {
    for (let r = 1; r < ROWS - 1; r++) {
      for (let c = 0; c < COLS; c++) {
        if (g[r * COLS + c] !== FREE) continue;
        const head = kindAt(g, r - 1, c);
        if (head === WALL || head === CR || head === CL) continue;
        const k = kindAt(g, r + 1, c);
        if (k === FREE || k === DEATH) continue;
        this.nodeAt[r * COLS + c] = this.nodes.length;
        this.nodes.push({ r, c, y: standY(k, r + 1), slope: k === SUP || k === SDN });
      }
    }
  }

  /** The node a body at (x, y) stands on, or -1. */
  locate(x: number, y: number): number {
    const c0 = Math.round(x);
    let best = -1, bd = 0.65;
    for (const c of [c0, c0 + (x > c0 ? 1 : -1)]) {
      if (c < 0 || c >= COLS) continue;
      const w = c === c0 ? 0 : 0.25;
      for (let r = Math.round(y) - 1; r <= Math.round(y) + 1; r++) {
        if (r < 0 || r >= ROWS) continue;
        const n = this.nodeAt[r * COLS + c];
        if (n < 0) continue;
        const dd = Math.abs(this.nodes[n].y - y) + w + (c === c0 ? 0 : Math.abs(x - c) - 0.5);
        if (dd < bd) { bd = dd; best = n; }
      }
    }
    return best;
  }

  /**
   * The node right under a body standing on something the grid leaves out (a
   * lever, a box edge, a button): the nearest node in its column up to 1.6
   * below, or -1.
   */
  locateBelow(x: number, y: number): number {
    const c = Math.round(x);
    if (c < 0 || c >= COLS) return -1;
    let best = -1, bd = Infinity;
    for (let r = Math.max(0, Math.round(y) - 1); r <= Math.min(ROWS - 1, Math.round(y) + 2); r++) {
      const n = this.nodeAt[r * COLS + c];
      if (n < 0) continue;
      const dy = this.nodes[n].y - y;
      if (dy > -0.7 && dy < 1.6 && Math.abs(dy) < bd) { bd = Math.abs(dy); best = n; }
    }
    return best;
  }

  /**
   * Run a move from a standing start and return where it lands (node or -1)
   * and how many frames it took. `pre`: frames of holding `d` on the ground
   * before the jump (0 jumps at once); `jump` false walks or walks off.
   */
  simulate(x: number, y: number, vx: number, ground: boolean, d: number, jump: boolean, tc: number, delay: number,
    stopAtColumn = -1, via?: number): { node: number; frames: number; x: number; y: number } {
    const b = this.b;
    b.x = x; b.y = y; b.vx = vx; b.vy = 0; b.ground = ground; b.dead = false; b.bent = false;
    let airborne = !ground, t = 0, since = 0, rode = via === undefined;
    this.risky = false;
    this.blown = false;
    b.bent = false;
    b.blown = false;
    for (const horizon = this.winds.length ? 2 * HORIZON : HORIZON; t < horizon; t++) {
      let hold: number;
      if (!rode && ridden(since, b.vy)) rode = true;
      if (!rode) hold = steer(b.x, b.vx, via!);
      else if (!jump && !airborne) hold = d;
      else hold = since < delay ? 0 : steer(b.x, b.vx, tc);
      tick(this.g, b, hold, jump && t === 0, this.winds);
      if (b.blown) this.blown = true;
      if (b.dead) return { node: -1, frames: t + 1, x: b.x, y: b.y };
      // A jump that bumps its head and is down again at once goes nowhere.
      if (jump && b.ground && since < 3) return { node: -1, frames: t + 1, x: b.x, y: b.y };
      if (!b.ground) {
        airborne = true;
        since++;
        if (!this.risky) this.risky = this.hazardBelow(b.x, b.y);
        continue;
      }
      if (airborne) {
        // Landed: brake toward the landing column for a few frames, as the controller does; where that column has
        // nowhere to stand (the low end of a slope), on to a target column next to it, as the controller goes on.
        const land = { ...b };
        for (const tcol of jump && Math.abs(tc - b.x) < 1.2 && Math.round(b.x) !== tc ? [Math.round(b.x), tc] : [Math.round(b.x)]) {
          Object.assign(b, land);
          let ok = true;
          for (let k = 0; k < 10 && (Math.abs(b.vx) > 0.3 || k < 2); k++) {
            tick(this.g, b, steer(b.x, b.vx, tcol), false, this.winds);
            if (b.dead || !b.ground) { ok = false; break; }
          }
          const node = ok ? this.locate(b.x, b.y) : -1;
          if (node >= 0 || tcol === tc || !jump) return { node, frames: t + 1, x: b.x, y: b.y };
        }
        return { node: -1, frames: t + 1, x: b.x, y: b.y };
      }
      if (stopAtColumn >= 0 && Math.abs(b.x - stopAtColumn) < 0.3) {
        return { node: this.locate(b.x, b.y), frames: t + 1, x: b.x, y: b.y };
      }
    }
    return { node: -1, frames: t, x: b.x, y: b.y };
  }

  /**
   * A move counts only if it still lands somewhere, alive, when started a
   * little early or late and a little slow or fast: real take-offs are never
   * exactly on the column centre.
   */
  /** Set by simulate: the flight passed over a pool that kills (so its margins matter). */
  private risky = false;
  /** Set by simulate: a fan pushed the body. */
  private blown = false;

  /** A killing pool within a few rows under the feet, at or beside x. */
  private hazardBelow(x: number, y: number): boolean {
    const r0 = Math.round(y + FEET);
    for (let c = Math.round(x - 0.6); c <= Math.round(x + 0.6); c++) {
      for (let r = r0; r <= r0 + 4; r++) if (kindAt(this.g, r, c) === DEATH) return true;
    }
    return false;
  }

  private robust(x: number, y: number, vx0: number, jump: boolean, tc: number, delay: number, d: number, to: number, m = 1): boolean {
    for (const [dx, dv] of [[-0.22 * m, -0.7 * m], [0.22 * m, 0.7 * m]]) {
      const r = this.simulate(x + dx * d, y, vx0 + dv * d, true, jump ? 0 : d, jump, tc, delay);
      if (r.node !== to) return false;
    }
    return true;
  }

  /** The node's moves, computed once. */
  /** A node's surroundings as a key: every cell its moves can reach, with its own cell. */
  private windowKey(n: number): string {
    const known = this.wkeys[n];
    if (known !== undefined) return known;
    const { r, c } = this.nodes[n];
    let h1 = 2166136261, h2 = 5381;
    for (let rr = Math.max(0, r - 5); rr < ROWS; rr++) {
      for (let cc = Math.max(0, c - 8); cc <= Math.min(COLS - 1, c + 8); cc++) {
        const v = this.g[rr * COLS + cc];
        h1 = Math.imul(h1 ^ v, 16777619);
        h2 = (Math.imul(h2, 33) + v) | 0;
      }
    }
    // The fans blowing are part of every node's surroundings.
    const key = `w|${r * COLS + c}:${h1 >>> 0}:${h2 >>> 0}${this.winds.length ? `|${this.windSig}` : ""}`;
    this.wkeys[n] = key;
    return key;
  }

  edges(n: number): Edge[] {
    // Graphs of one level differ only where movers stand: a node whose surroundings match one already
    // worked out reuses its moves, by cell. The meter charges by surroundings too, so a brain pays for the
    // real work once, whichever graph asks.
    const key = this.windowKey(n);
    // Where fans blow, a node's moves take about three times the work (longer flights, fan rides).
    charge(key, this.winds.length ? 3 : 1);
    const known = this.out[n];
    if (known) return known;
    const { r, c, y } = this.nodes[n];
    if (this.shared) {
      const hit = this.shared.get(key);
      if (hit) {
        const list: Edge[] = [];
        for (const e of hit) {
          const to = this.nodeAt[e.to];
          if (to >= 0) list.push({ ...e, to });
        }
        this.out[n] = list;
        return list;
      }
    }
    const best = new Map<number, Edge>();
    const add = (e: Edge): void => {
      if (e.to < 0 || e.to === n) return;
      const o = best.get(e.to);
      if (!o || e.cost < o.cost) best.set(e.to, e);
    };
    const soft = (cc: number): boolean => !!this.soft && cc >= 0 && cc < COLS && this.soft[r * COLS + cc] === 1;
    // A run-up's runway: the node in column cc a walk away from node m (same height, or a row off along a slope).
    const runway = (m: number, cc: number): number => {
      if (m < 0 || cc < 0 || cc >= COLS) return -1;
      const { r: mr, y: my, slope } = this.nodes[m];
      for (const rr of [mr, mr - 1, mr + 1]) {
        const k = rr >= 0 && rr < ROWS ? this.nodeAt[rr * COLS + cc] : -1;
        if (k < 0 || (this.soft && this.soft[rr * COLS + cc] === 1)) continue;
        const dy = Math.abs(this.nodes[k].y - my);
        if (dy < 0.05 || ((slope || this.nodes[k].slope) && dy <= 1.05)) return k;
      }
      return -1;
    };
    for (const d of [-1, 1]) {
      // Walk one column; if that walks off an edge, steer the fall to a few columns.
      const w = this.simulate(c, y, 0, true, d, false, c + d, 0, c + d);
      if (w.node >= 0 && this.nodes[w.node].c === c + d) {
        add({ to: w.node, cost: w.frames + (soft(c) || soft(c + d) ? 20 : 0), kind: WALK, d, tc: c + d, vx0: 0, delay: 0 });
      } else {
        for (let k = 1; k <= 4; k++) {
          const f = this.simulate(c, y, 0, true, d, false, c + d * k, 0);
          // Kept only where it lands on the column it steers to, and (over a pool) where it still does from a sloppy start.
          // (Where a fan blows, wherever the fall lands: the fan, not the steering, decides the column.)
          const there = f.node >= 0 && (this.nodes[f.node].c === c + d * k || (this.winds.length > 0 && this.blown));
          if (there && (!this.risky || this.robust(c, y, 0, false, c + d * k, 0, d, f.node))) add({ to: f.node, cost: f.frames + 2, kind: FALL, d, tc: c + d * k, vx0: 0, delay: 0 });
        }
      }
    }
    const sk = kindAt(this.g, r + 1, c), up = sk === SUP ? 1 : sk === SDN ? -1 : 0;
    // (Pressed against a wall there, the take-off is exact: no margin needed for a flight a ceiling slope bends.)
    let upX = 0, upY = y, pressed = false;
    if (up) {
      const b = this.b;
      b.x = c; b.y = y; b.vx = 0; b.vy = 0; b.ground = true; b.dead = false;
      for (let i = 0; i < 6 && b.ground && !b.dead; i++) tick(this.g, b, up, false, this.winds);
      if (b.ground && !b.dead && Math.abs(b.x - c) > 0.02 && Math.abs(b.x - c) < 0.5) {
        upX = b.x - c; upY = b.y; pressed = b.vx === 0;
      }
    }
    for (let dc = -6; dc <= 6; dc++) {
      if (dc === 0) continue;
      const d = Math.sign(dc);
      const tc = c + dc;
      if (tc < 0 || tc >= COLS) continue;
      // A jump steered to a column must land on it: skip columns with nowhere to stand near this height.
      let any = false;
      for (let rr = Math.max(0, r - 4); rr <= Math.min(ROWS - 1, r + 12) && !any; rr++) any = this.nodeAt[rr * COLS + tc] >= 0;
      if (!any) continue;
      const tries: [number, number, number?][] = [[0, 0]];
      if (Math.abs(dc) <= 2) tries.push([0, 6]);
      if (upX) tries.push([0, 0, upX], [0, 6, upX]);
      const back1 = soft(c) ? -1 : runway(n, c - d);
      if (back1 >= 0) tries.push([runway(back1, c - 2 * d) >= 0 ? 6.5 * d : 4 * d, 0]);
      // On a slope, a standing jump from as far up it as walking gets in 6 frames (to a wall, often) too.
      // Cheapest kind first (standing, then from up the slope, then a run-up); the first that works is the move.
      for (const [vx0, delay, x0 = 0] of tries) {
        const sx = c + x0, sy = x0 ? upY : y;
        const j = this.simulate(sx, sy, vx0, true, 0, true, tc, delay);
        const bent = !!this.b.bent;
        // Over a pool, or off a run-up (whose take-off is never where it was planned), it must land from a sloppy start too.
        if (j.node < 0 || this.nodes[j.node].c !== tc || ((this.risky || vx0 !== 0) && !this.robust(sx, sy, vx0, true, tc, delay, d, j.node))) continue;
        // So must one that bent off a ceiling slope, or that climbs to within a few tenths of the apex (3.25).
        if (bent && !(x0 && pressed) && !this.robust(sx, sy, vx0, true, tc, delay, d, j.node, 0.5)) continue;
        if (sy - this.nodes[j.node].y > 2.8 && !this.robust(sx, sy, vx0, true, tc, delay, d, j.node)) continue;
        add({ to: j.node, cost: j.frames + 6 + (vx0 ? 30 : 0) + (x0 ? 8 : 0), kind: JUMP, d: vx0 ? d : 0, tc, vx0, delay, ...(x0 ? { x0 } : {}) });
        break;
      }
    }
    // Fan rides: into a fan within reach, up with it, then off to a column on either side.
    for (const w of this.winds) {
      if (w.dir !== 1) continue;
      const wx = (w.x0 + w.x1) / 2;
      if (Math.abs(wx - c) > 5 || y < w.y0 - 1 || y > w.y1 + 2) continue;
      for (let tc = Math.max(0, Math.round(w.x0) - 7); tc <= Math.min(COLS - 1, Math.round(w.x1) + 7); tc++) {
        for (const jump of [false, true]) {
          const f = this.simulate(c, y, 0, true, Math.sign(wx - c) || 1, jump, tc, 0, -1, wx);
          if (f.node >= 0 && this.nodes[f.node].c === tc) {
            add({ to: f.node, cost: f.frames + 10, kind: jump ? JUMP : FALL, d: Math.sign(wx - c) || 1, tc, vx0: 0, delay: 0, via: wx });
          }
        }
      }
    }
    const list = [...best.values()];
    for (const e of list) if (this.nodes[e.to].slope && e.kind !== WALK) e.cost += 12;
    this.out[n] = list;
    // (The key covers every row below the node and 8 columns each way: every landing is inside it.)
    if (this.shared) {
      this.shared.set(key, list.map((e) => ({ ...e, to: this.nodes[e.to].r * COLS + this.nodes[e.to].c })));
    }
    return list;
  }
}

/** A min-heap of node ids keyed by a float distance array. */
export function dijkstra(count: number, sources: { n: number; d: number }[], next: (n: number, visit: (m: number, w: number) => void) => void,
  dist: Float64Array, prev?: Int32Array): void {
  dist.fill(Infinity);
  prev?.fill(-1);
  const heap: number[] = [];
  const key: number[] = [];
  const push = (n: number, d: number): void => {
    heap.push(n); key.push(d);
    let i = heap.length - 1;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (key[p] <= key[i]) break;
      [heap[p], heap[i]] = [heap[i], heap[p]];
      [key[p], key[i]] = [key[i], key[p]];
      i = p;
    }
  };
  const pop = (): [number, number] => {
    const top: [number, number] = [heap[0], key[0]];
    const ln = heap.pop()!, lk = key.pop()!;
    if (heap.length) {
      heap[0] = ln; key[0] = lk;
      let i = 0;
      for (;;) {
        const a = 2 * i + 1, b = a + 1;
        let m = i;
        if (a < heap.length && key[a] < key[m]) m = a;
        if (b < heap.length && key[b] < key[m]) m = b;
        if (m === i) break;
        [heap[m], heap[i]] = [heap[i], heap[m]];
        [key[m], key[i]] = [key[i], key[m]];
        i = m;
      }
    }
    return top;
  };
  for (const s of sources) if (s.n >= 0 && s.n < count && s.d < dist[s.n]) { dist[s.n] = s.d; push(s.n, s.d); }
  while (heap.length) {
    const [n, d] = pop();
    if (d > dist[n]) continue;
    next(n, (m, w) => {
      const nd = d + w;
      if (nd < dist[m]) { dist[m] = nd; if (prev) prev[m] = n; push(m, nd); }
    });
  }
}

/** Frames from one start to every node (Infinity where unreachable), and each node's predecessor. */
export interface Paths { dist: Float64Array; prev: Int32Array; /** nodes in the order the search expanded them */ order: number[] }

/** `skip(from, e)`: moves to leave out (ones that kept failing). */
export function distancesFrom(g: NavGraph, start: number, skip?: (from: number, e: Edge) => boolean): Paths {
  const dist = new Float64Array(g.nodes.length);
  const prev = new Int32Array(g.nodes.length);
  const order: number[] = [];
  if (start < 0) { dist.fill(Infinity); prev.fill(-1); return { dist, prev, order }; }
  dijkstra(g.nodes.length, [{ n: start, d: 0 }], (n, visit) => {
    order.push(n);
    for (const e of g.edges(n)) if (!skip || !skip(n, e)) visit(e.to, e.cost);
  }, dist, prev);
  return { dist, prev, order };
}

/** The first move on the cheapest way from `from` to `goal`, or null. */
export function firstMove(g: NavGraph, p: Paths, from: number, goal: number, skip?: (from: number, e: Edge) => boolean): Edge | null {
  if (goal === from || p.dist[goal] === Infinity) return null;
  let cur = goal;
  for (let i = 0; i < g.nodes.length && p.prev[cur] !== from; i++) {
    cur = p.prev[cur];
    if (cur < 0) return null;
  }
  if (p.prev[cur] !== from) return null;
  let best: Edge | null = null;
  for (const e of g.edges(from)) if (e.to === cur && (!skip || !skip(from, e)) && (!best || e.cost < best.cost)) best = e;
  return best;
}

/** The nodes of the cheapest way from `from` to `goal`, from first step to goal. */
export function pathNodes(p: Paths, from: number, goal: number): number[] {
  const out: number[] = [];
  for (let cur = goal; cur !== from && cur >= 0 && out.length < p.prev.length; cur = p.prev[cur]) out.push(cur);
  return out.reverse();
}
