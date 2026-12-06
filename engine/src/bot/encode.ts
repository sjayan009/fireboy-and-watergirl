/**
 * The observation: shared by the env server (OP_INFO, OP_ENCODE) and the
 * browser runtime, so training and play encode with the same code.
 * bot/fbwg_env.py assembles the same thing from OP_INFO's planes and each
 * step's record; tests prove the two equal. No Node APIs here.
 *
 *   grid  float32, CHANNELS x ROWS x COLS: the STATIC_CHANNELS from the level
 *         (prepare), then one channel per dyn bit (bit k is channel
 *         STATIC_CHANNELS + k), then the fire and water distance planes
 *         (navdist.ts NavDistance.plane).
 *   vec   float32, STATE_FLOATS + 3: every STATE float as (v + OFFSET) /
 *         SCALE, angles wrapped to [-1, 1), timecount clipped at 1; then
 *         sin and cos of the fan phase (timecount + 1) / 10, then `side`.
 *
 * The arithmetic is done in float64 on the float32 state and rounded once, in
 * the same order Python does it, so the two match bit for bit.
 */
import {
  COLS, ENTITY_SLOTS, FAN_SLOTS, FIRE_HAZARDS, KIND_COUNT, PUSHER_SLOTS, ROWS, SLOPES, SOLID, STATE_FLOATS, STATE_NAMES,
  WATER_HAZARDS, POOLS, type LevelStatic,
} from "./state.js";

export const STATIC_NAMES: readonly string[] = [
  "solid", "slope1", "slope2", "slope3", "slope4", "water", "lava", "goo", "fire_door", "water_door",
];
/** The dyn bits in bit order (state.ts DYN_*). */
export const DYN_NAMES: readonly string[] = [
  "moving", "red_diamond", "blue_diamond", "green_diamond", "wind_up", "wind_right", "wind_down", "wind_left",
];
export const CHANNELS: readonly string[] = [...STATIC_NAMES, ...DYN_NAMES, "bfs_fire", "bfs_water"];
export const STATIC_CHANNELS = STATIC_NAMES.length;
const PLANE = ROWS * COLS;

/** 150 s at 26 frames a second: past every medal time (the longest is 145 s). */
export const TIME_SCALE = 26 * 150;
/** Character speeds stay under 16 in 99.9% of frames; spin under 2.4 rad/s in 99%; at most 13 diamonds a colour. */
export const VEL_SCALE = 15;
export const SPIN_SCALE = 5;
export const COUNT_SCALE = 13;
/** Entity sizes: most are under 4 tiles; the seesaw plank is 15. */
export const SIZE_SCALE = 4;
export const VEC_FLOATS = STATE_FLOATS + 3;

const ends = (n: string, ...s: string[]): boolean => s.some((e) => n.endsWith(e));

/** Per STATE float: vec = (v + OFFSET) / SCALE, before the angle wrap and the time clip. */
export const SCALE: readonly number[] = STATE_NAMES.map((n) =>
  ends(n, "_x", "_x0", "_x1") ? COLS : ends(n, "_y", "_y0", "_y1") ? ROWS : ends(n, "_vx", "_vy") ? VEL_SCALE
    : ends(n, "_spin") ? SPIN_SCALE : ends(n, "_count") ? COUNT_SCALE : ends(n, "_w", "_h") ? SIZE_SCALE
      : ends(n, "_kind") ? KIND_COUNT - 1 : ends(n, "_link") ? ENTITY_SLOTS + FAN_SLOTS
        : ends(n, "_button") ? PUSHER_SLOTS : n === "timecount" ? TIME_SCALE : 1);
/** -1 (no link, on no button) encodes as 0. */
export const OFFSET: readonly number[] = STATE_NAMES.map((n) => (ends(n, "_link", "_button") ? 1 : 0));
/** Radians, wrapped to [-1, 1) as ((a + pi) mod 2pi) / pi - 1, Python's mod. */
export const ANGLES: readonly number[] = STATE_NAMES.flatMap((n, i) => (ends(n, "_angle") ? [i] : []));
export const TIME_INDEX = STATE_NAMES.indexOf("timecount");

/** The per-level part of every observation: static channels then the two distance planes. */
export interface Prepared {
  /** float32, (STATIC_CHANNELS + 2) x ROWS x COLS. */
  planes: Float32Array;
}

/**
 * The old distance (schema 10 and before; now only bot/goexplore.py's lever proximity mirrors it): from every cell
 * to `door`, 4-connected, normalised: reachable
 * cells d / (largest d + 1), so they stay under 1, and unreachable or
 * impassable cells exactly 1. Passable: not SOLID, not a hazard, not a wall.
 * Ignores movers and jump height: a shaping potential, not a planner.
 */
export function bfsField(grid: ArrayLike<number>, rows: number, cols: number, door: [number, number],
  hazards: readonly number[], walls?: ArrayLike<number>): Float32Array {
  const n = rows * cols;
  const dist = new Int32Array(n).fill(-1);
  const start = door[0] * cols + door[1];
  dist[start] = 0;
  const queue = new Int32Array(n);
  let head = 0, tail = 0, far = 0;
  queue[tail++] = start;
  const open = (i: number): boolean => grid[i] !== SOLID && !hazards.includes(grid[i]) && !(walls && walls[i]);
  while (head < tail) {
    const i = queue[head++];
    const r = Math.floor(i / cols);
    const c = i - r * cols;
    for (const j of [r > 0 ? i - cols : -1, r < rows - 1 ? i + cols : -1, c > 0 ? i - 1 : -1, c < cols - 1 ? i + 1 : -1]) {
      if (j < 0 || dist[j] >= 0 || !open(j)) continue;
      dist[j] = dist[i] + 1;
      far = Math.max(far, dist[j]);
      queue[tail++] = j;
    }
  }
  const out = new Float32Array(n);
  for (let i = 0; i < n; i++) out[i] = dist[i] >= 0 ? dist[i] / (far + 1) : 1;
  return out;
}

/** The static channels and the two distance planes (fire, water) for one level, built once per level. */
export function prepare(s: LevelStatic, dist: readonly [Float32Array, Float32Array]): Prepared {
  const planes = new Float32Array((STATIC_CHANNELS + 2) * PLANE);
  const sets: ((v: number, i: number) => boolean)[] = [
    (v, i) => v === SOLID || s.obstacles[i] === 1,
    ...SLOPES.map((code) => (v: number) => v === code),
    (v) => POOLS.water.includes(v), (v) => POOLS.lava.includes(v), (v) => POOLS.goo.includes(v),
  ];
  sets.forEach((f, ch) => { for (let i = 0; i < PLANE; i++) if (f(s.grid[i], i)) planes[ch * PLANE + i] = 1; });
  planes[8 * PLANE + s.fireDoor[0] * COLS + s.fireDoor[1]] = 1;
  planes[9 * PLANE + s.waterDoor[0] * COLS + s.waterDoor[1]] = 1;
  planes.set(dist[0], STATIC_CHANNELS * PLANE);
  planes.set(dist[1], (STATIC_CHANNELS + 1) * PLANE);
  return { planes };
}

/** The fire (0) or water (1) distance plane of a prepared level. */
export const bfsPlane = (p: Prepared, who: 0 | 1): Float32Array =>
  p.planes.subarray((STATIC_CHANNELS + who) * PLANE, (STATIC_CHANNELS + who + 1) * PLANE);

/** One observation. `state` is the float32 record, `side` 0 Fireboy or 1 Watergirl. */
export function encode(p: Prepared, dyn: Uint8Array, state: Float32Array, side: number):
  { grid: Float32Array; vec: Float32Array } {
  if (side !== 0 && side !== 1) throw new Error(`side must be 0 or 1, got ${side}`);
  const grid = new Float32Array(CHANNELS.length * PLANE);
  grid.set(p.planes.subarray(0, STATIC_CHANNELS * PLANE));
  for (let k = 0; k < DYN_NAMES.length; k++) {
    const base = (STATIC_CHANNELS + k) * PLANE;
    for (let i = 0; i < PLANE; i++) if (dyn[i] & (1 << k)) grid[base + i] = 1;
  }
  grid.set(p.planes.subarray(STATIC_CHANNELS * PLANE), (STATIC_CHANNELS + DYN_NAMES.length) * PLANE);

  const vec = new Float32Array(VEC_FLOATS);
  for (let i = 0; i < STATE_FLOATS; i++) vec[i] = (state[i] + OFFSET[i]) / SCALE[i];
  for (const i of ANGLES) {
    let m = (state[i] + Math.PI) % (2 * Math.PI);
    if (m !== 0 && m < 0) m += 2 * Math.PI;
    vec[i] = m / Math.PI - 1;
  }
  const t = state[TIME_INDEX];
  vec[TIME_INDEX] = Math.min(t / TIME_SCALE, 1);
  // Every fan pushes with 20 * (sin(timecount / 10) + 1) on top of its size,
  // and the game adds 1 to timecount before the next frame's push.
  vec[STATE_FLOATS] = Math.sin((t + 1) / 10);
  vec[STATE_FLOATS + 1] = Math.cos((t + 1) / 10);
  vec[STATE_FLOATS + 2] = side;
  return { grid, vec };
}
