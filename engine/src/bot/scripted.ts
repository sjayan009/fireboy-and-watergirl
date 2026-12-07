/**
 * The scripted partner bot: a finite-state machine over a cooperative plan.
 * Browser-safe and deterministic given its inputs and seed; it reads only
 * the live level, as the browser can every frame.
 *
 * Per level (reset, cached per level object): the static cells for each
 * character, the movers (platforms a lever or button drives) with their rest
 * and triggered poses, the boxes with a few places pushing could leave them,
 * and the keys: the doors, the levers, the buttons, the top of every mover in
 * each pose, the push sides of the boxes. nav.ts builds the standing graph of
 * one character in one arrangement of the level, lazily, cached by the
 * arrangement.
 *
 * The plan: a cheapest-first search over (lever states, box places, where
 * each character is, as a key), with three kinds of step -- a character walks
 * to a key (standing on a button holds it down, stepping off lets it go, and
 * whoever stands on a mover's top rides it), flips a lever, or pushes a box.
 * The goal is both characters at their own doors. Both scripted characters
 * search the same way from the same state (Fireboy's steps first), so they
 * agree on who does what; the bot does its own steps and waits for the
 * partner's. With no joint plan, or after waiting 20 s on a partner who does
 * nothing, it plans for itself alone and goes to its own door if it can.
 *
 * FSM states (the trace records them):
 *   Navigate    walking or jumping along the graph to a key
 *   Wait        standing still until the partner does its part, or a mover settles
 *   HoldButton  standing on a button the plan needs held
 *   PullLever   walking through a lever from the side that sets it as planned
 *   PushBox     pushing a box to the place the plan chose
 *   GoToDoor    walking to its own door and standing in it
 *   Retreat     backing off after making no progress, then planning again
 *
 * Cost and determinism: every decision gets a fixed amount of graph work
 * (nav.ts meter: a node's moves, a search, a new arrangement each cost units,
 * charged once per brain and episode whether computed or found in the shared
 * caches); the plan is a resumable search that goes on over the next frames.
 * So a decision never runs long, and what a brain does depends only on its own
 * inputs and episode, never on what another brain left in the caches (a
 * replay of the bot's keys against the same partner reproduces the run).
 *
 * Fans: a fan that blows is part of the arrangement (lever-driven fans
 * follow their lever); nav.ts lifts a body inside its area, and a fan ride
 * (into the fan, up with it, off to a column) is a move.
 *
 * Constrained partner styles (training and eval partners, never the shipped
 * bot): a reaction delay (its keys reach the game that many frames after it
 * decides them), hesitation at each new decision, jump-timing jitter and idle
 * spells, all from a seeded RNG so an episode replays exactly.
 */
import type { Ported } from "../ported.js";
import { type BotBrain, type Side, FIREBOY } from "./brain.js";
import { COLS, ENTITY_SLOTS, FIRE_HAZARDS, KIND, ROWS, WATER_HAZARDS, buildTable, levelStatic, type Table } from "./state.js";
import {
  type Wind, DEATH, FALL, JUMP, NavGraph, ridden, OUT_OF_WORK, charge, meter, POOL, SDN, SUP, WALL, baseCells, distancesFrom, firstMove, pathNodes, steer, tick,
  type Body, type Edge, type Paths,
} from "./nav.js";

/** Graph work per decision, and how much of it planning may use (nav.ts meter: one unit ~ one node's moves). */
const DECIDE_UNITS = 30;
const PLAN_UNITS = 24;
/** Planner situations expanded per decision at most. */
const PLAN_STEPS = 20;

// ---- seeded RNG ------------------------------------------------------------

/** mulberry32: a small, fast, seedable PRNG. */
export function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ---- options ---------------------------------------------------------------

export interface ScriptedOptions {
  /** Frames between deciding keys and their reaching the game, sampled per episode in [lo, hi]. */
  reactionFrames?: [number, number];
  /** Chance, at each new decision, of standing still for 6-20 frames first. */
  hesitation?: number;
  /** Up to this many frames late on every jump. */
  jumpJitter?: number;
  /** Chance per frame of an idle spell, and its length in frames. */
  idleSpell?: number;
  idleLength?: [number, number];
  seed?: number;
}

export const FSM = ["Navigate", "Wait", "HoldButton", "PullLever", "PushBox", "GoToDoor", "Retreat"] as const;
export type FsmState = typeof FSM[number];

// ---- the level model -------------------------------------------------------

export interface Pose { x: number; y: number; a: number }

export interface Mover {
  slot: number;
  body: Ported;
  joint: Ported;
  rot: boolean;
  /** Levers (myLevers indices) and buttons (myPushers indices) that drive it. */
  levers: number[];
  buttons: number[];
  /** Rest and triggered joint values: translation (slide) or angle (rot). */
  rest: number;
  trig: number;
}

export interface Box { body: Ported; hh: number; places: Pose[] }

export const enum K { Door, Lever, Button, Top, Push, After, Here }

export interface Key {
  kind: K;
  /** Cell indices any of which counts as being at the key. */
  cells: number[];
  /** Lever or button index, mover index (Top), box index (Push/After), side (Door, Here). */
  ref: number;
  /** Top: the pose (0 rest, 1 triggered). Push/After: the box place + 1. Here: -1 for "nowhere". */
  arg: number;
  /** Door: the plate's centre x (doors can sit between two columns). */
  x?: number;
}

export interface Model {
  table: Table;
  base: [Uint8Array, Uint8Array];
  movers: Mover[];
  /** Per lever, the mover it drives (-1: a fan or nothing), and the fan it drives (-1: none). */
  leverMover: number[];
  leverFan: number[];
  /** Every fan: its area and direction, and whether it blows when no lever drives it. */
  fans: { wind: Wind; lever: number; on: boolean }[];
  buttonMover: number[];
  /** Per button, its key index. */
  buttonKey: number[];
  boxes: Box[];
  /** Other non-static bodies that stand in the way (platforms nobody drives, balls, seesaws). */
  others: Ported[];
  /** The swinging (hanging) platforms among them. */
  hanging: Ported[];
  keys: Key[];
  doors: [number, number];
  /** Lever cells: walks avoid crossing them, run-ups never use them. */
  soft: Uint8Array;
  graphs: Map<string, NavGraph>;
  paths: Map<NavGraph, Map<number, Paths>>;
  /** Graphs by arrangement, the loose bodies' cells now, and how many new graphs the current plan may still build. */
  byConfig: Map<string, NavGraph>;
  othersCov: Set<number>;
  othersSig: string;
  boxSig: string[];
  othersAt: number;
  /** Per character, moves by node surroundings, shared by all its graphs. */
  edgeCache: [Map<string, Edge[]>, Map<string, Edge[]>];
}

const MODELS = new WeakMap<object, Model>();

const cellOf = (r: number, c: number): number => (r >= 0 && r < ROWS && c >= 0 && c < COLS ? r * COLS + c : -1);

/** Rest and triggered joint values, by the game's motor rules (game.ts Update). */
function moverValues(joint: Ported, rot: boolean, byLever: boolean): [number, number] {
  if (!rot) return [joint.m_upperTranslation, joint.m_lowerTranslation];
  return byLever ? [joint.m_upperAngle, joint.m_lowerAngle] : [joint.m_lowerAngle, joint.m_upperAngle];
}

const jointValue = (m: Mover): number => (m.rot ? m.joint.GetJointAngle() : m.joint.GetJointTranslation());

/** The pose a mover's body takes at joint value v (translation counts against the axis: body 1 is the platform). */
export function poseAt(m: Mover, v: number): Pose {
  const p = m.body.GetPosition();
  const a = m.body.GetAngle();
  if (!m.rot) {
    const t = m.joint.GetJointTranslation();
    const ax = m.body.GetWorldVector(m.joint.m_localXAxis1);
    return { x: p.x + (t - v) * ax.x, y: p.y + (t - v) * ax.y, a };
  }
  const q = m.joint.GetAnchor1();
  const d = m.joint.GetJointAngle() - v;
  const cs = Math.cos(d), sn = Math.sin(d);
  const rx = p.x - q.x, ry = p.y - q.y;
  return { x: q.x + cs * rx - sn * ry, y: q.y + sn * rx + cs * ry, a: a + d };
}

export const livePose = (b: Ported): Pose => ({ x: b.GetPosition().x, y: b.GetPosition().y, a: b.GetAngle() });

const SAMPLES: [number, number][] = [[-0.25, -0.25], [0.25, -0.25], [-0.25, 0.25], [0.25, 0.25]];

/** Cells a body covers at a pose: at least two of four sample points per cell inside a shape. */
export function raster(body: Ported, pose: Pose, out: Set<number>): void {
  const cs = Math.cos(pose.a), sn = Math.sin(pose.a);
  for (let s = body.GetShapeList(); s; s = s.GetNext()) {
    if (s.IsSensor()) continue;
    const xs: number[] = [], ys: number[] = [];
    let circle: [number, number, number] | null = null;
    if (s.GetType() === 0) {
      const c = s.GetLocalPosition();
      const r = s.GetRadius();
      const wx = pose.x + cs * c.x - sn * c.y, wy = pose.y + sn * c.x + cs * c.y;
      circle = [wx, wy, r];
      xs.push(wx - r, wx + r); ys.push(wy - r, wy + r);
    } else {
      const vs = s.GetVertices();
      for (let i = 0; i < s.m_vertexCount; i++) {
        xs.push(pose.x + cs * vs[i].x - sn * vs[i].y);
        ys.push(pose.y + sn * vs[i].x + cs * vs[i].y);
      }
    }
    const inside = (px: number, py: number): boolean => {
      if (circle) return (px - circle[0]) ** 2 + (py - circle[1]) ** 2 <= circle[2] ** 2;
      let sign = 0;
      for (let i = 0; i < xs.length; i++) {
        const j = (i + 1) % xs.length;
        const cr = (xs[j] - xs[i]) * (py - ys[i]) - (ys[j] - ys[i]) * (px - xs[i]);
        if (cr === 0) continue;
        if (sign === 0) sign = Math.sign(cr);
        else if (Math.sign(cr) !== sign) return false;
      }
      return true;
    };
    const r0 = Math.max(0, Math.round(Math.min(...ys))), r1 = Math.min(ROWS - 1, Math.round(Math.max(...ys)));
    const c0 = Math.max(0, Math.round(Math.min(...xs))), c1 = Math.min(COLS - 1, Math.round(Math.max(...xs)));
    for (let r = r0; r <= r1; r++) {
      for (let c = c0; c <= c1; c++) {
        let n = 0;
        for (const [dx, dy] of SAMPLES) if (inside(c + dx, r + dy)) n++;
        if (n >= 2) out.add(r * COLS + c);
      }
    }
  }
}

/** The cells right above a set of covered cells: where a character stands on it. */
function topCells(covered: Set<number>): number[] {
  const top = new Map<number, number>();
  for (const i of covered) {
    const r = Math.floor(i / COLS), c = i % COLS;
    if (!top.has(c) || r < top.get(c)!) top.set(c, r);
  }
  return [...top].map(([c, r]) => cellOf(r - 1, c)).filter((i) => i >= 0);
}

/** A box's half sizes, from its polygon. */
export function halfSize(body: Ported): [number, number] {
  let hw = 0.5, hh = 0.5;
  for (let s = body.GetShapeList(); s; s = s.GetNext()) {
    if (s.GetType() === 0) { hw = hh = s.GetRadius(); continue; }
    const vs = s.GetVertices();
    for (let i = 0; i < s.m_vertexCount; i++) { hw = Math.max(hw, Math.abs(vs[i].x)); hh = Math.max(hh, Math.abs(vs[i].y)); }
  }
  return [hw, hh];
}

/**
 * Where pushing a box one way could leave it: step half a tile at a time,
 * drop it when nothing is under its middle, stop at a wall or a pool. Kept:
 * the place it stops against a wall, each way. (A box stopped just past a
 * drop sits against the drop's wall with no room behind it to push again.)
 */
export function boxPlaces(cells: Uint8Array, body: Ported, trail?: (pose: Pose) => void, from?: { x: number; y: number }): Pose[] {
  const p = from ?? body.GetPosition();
  const [hw, hh] = halfSize(body);
  const kind = (x: number, y: number): number => {
    const i = cellOf(Math.round(y), Math.round(x));
    return i < 0 ? WALL : cells[i];
  };
  const blocked = (x: number, y: number): boolean => {
    for (let yy = y - hh + 0.15; yy <= y + hh - 0.15; yy += 0.4) {
      if (kind(x - hw + 0.08, yy) === WALL || kind(x + hw - 0.08, yy) === WALL) return true;
    }
    return false;
  };
  const supportAt = (x: number, bottom: number): number => {
    for (let r = Math.round(bottom + 0.4); r < ROWS; r++) {
      for (const sx of [x - 0.3, x, x + 0.3]) {
        const k = kind(sx, r);
        if (k === WALL || k === SUP || k === SDN) return r - 0.5;
        if (k === POOL || k === DEATH) return Infinity;
      }
    }
    return Infinity;
  };
  const out: Pose[] = [];
  for (const d of [-1, 1]) {
    let x = p.x, y = p.y;
    for (let i = 0; i < 80; i++) {
      const nx = x + 0.5 * d;
      if (blocked(nx, y)) { out.push({ x, y, a: 0 }); break; }
      x = nx;
      const s = supportAt(x, y + hh);
      if (s === Infinity) break;
      if (s > y + hh + 0.3) y = s - hh;
      trail?.({ x, y, a: 0 });
    }
  }
  return out.filter((q) => Math.abs(q.x - p.x) > 1.5);
}

/**
 * Where a box (or ball) at (x, y) comes to rest falling straight down through `cells` (boxPlaces' support rule):
 * its centre's y on the first support below its bottom (about y again if it is already supported); null if it
 * falls into a pool or out of the level.
 */
export function boxFall(cells: Uint8Array, body: Ported, x: number, y: number): number | null {
  const [, hh] = halfSize(body);
  for (let r = Math.round(y + hh + 0.4); r < ROWS; r++) {
    for (const sx of [x - 0.3, x, x + 0.3]) {
      const i = cellOf(r, Math.round(sx));
      const k = i < 0 ? WALL : cells[i];
      if (k === WALL || k === SUP || k === SDN) return r - 0.5 - hh;
      if (k === POOL || k === DEATH) return null;
    }
  }
  return null;
}

/** The cell a character stands in next to a box at pose q, on the side away from d. */
const pushCell = (q: Pose, hh: number, d: number, extra = 0): number =>
  cellOf(Math.round(q.y + hh + 0.5) - 1, Math.round(q.x - d * (1.5 + extra)));

export function buildModel(lv: Ported): Model {
  const table = buildTable(lv);
  const info = levelStatic(lv);
  const base: [Uint8Array, Uint8Array] = [
    baseCells(info.grid, info.obstacles, FIRE_HAZARDS), baseCells(info.grid, info.obstacles, WATER_HAZARDS),
  ];
  const movers: Mover[] = [];
  const bySlot = new Map<number, number>();
  const moverOf = (slot: number, joint: Ported, byLever: boolean): number => {
    if (slot < 0 || slot >= ENTITY_SLOTS) return -1;
    const e = table.ents[slot];
    if (!e || (e.kind !== KIND.slide && e.kind !== KIND.rot)) return -1;
    if (!bySlot.has(slot)) {
      const rot = e.kind === KIND.rot;
      const [rest, trig] = moverValues(joint, rot, byLever);
      bySlot.set(slot, movers.length);
      movers.push({ slot, body: e.body, joint, rot, levers: [], buttons: [], rest, trig });
    }
    return bySlot.get(slot)!;
  };
  const leverMover = (lv.myLevers as Ported[]).map((_, i) => moverOf(table.leverLinks[i], lv.myActuateds2[i], true));
  const buttonMover = (lv.myPushers as Ported[]).map((_, i) => moverOf(table.pusherLinks[i], lv.myActuateds[i], false));
  leverMover.forEach((m, i) => { if (m >= 0) movers[m].levers.push(i); });
  const leverFan = (lv.myLevers as Ported[]).map((_, i) => {
    const t = table.leverLinks[i];
    return t >= ENTITY_SLOTS ? t - ENTITY_SLOTS : -1;
  });
  const fans = (lv.myWinds as Ported[]).map((w, j) => ({
    wind: { x0: w.lower.x, y0: w.lower.y, x1: w.upper.x, y1: w.upper.y, dir: w.vertical } as Wind,
    // Update drives a lever's fan every frame (the last such lever wins); the others keep their start state.
    lever: leverFan.lastIndexOf(j), on: !!w.on,
  }));
  buttonMover.forEach((m, i) => { if (m >= 0) movers[m].buttons.push(i); });
  const moved = new Set(movers.map((m) => m.slot));
  const boxes: Box[] = [];
  const others: Ported[] = [];
  const hanging: Ported[] = [];
  table.ents.forEach((e, slot) => {
    if (moved.has(slot) || e.kind === KIND.lever || e.kind === KIND.button) return;
    if (e.kind === KIND.box) boxes.push({ body: e.body, hh: halfSize(e.body)[1], places: [] });
    else others.push(e.body);
    if (e.kind === KIND.hanging) hanging.push(e.body);
  });
  for (const b of boxes) b.places = boxPlaces(base[0], b.body);

  const keys: Key[] = [];
  const door = (who: number, rc: [number, number]): number => {
    let x = rc[1];
    for (let b = lv.m_world.GetBodyList(); b; b = b.GetNext()) if (b.GetUserData()?.name === (who ? "finish2" : "finish1")) x = b.GetPosition().x;
    const c0 = Math.floor(x), c1 = Math.ceil(x);
    const cols = [...new Set([c0, c1, c0 - 1, c1 + 1].filter((c) => Math.abs(c - x) <= 1))];
    keys.push({ kind: K.Door, cells: cols.map((c) => cellOf(rc[0], c)).filter((i) => i >= 0), ref: who, arg: 0, x });
    return keys.length - 1;
  };
  const doors: [number, number] = [door(0, info.fireDoor), door(1, info.waterDoor)];
  // A lever's or button's cell: the free one above the floor it stands on.
  const floorRow = (x: number, y: number): number => {
    const c = Math.round(x);
    for (let r = Math.round(y); r < ROWS - 1; r++) if (base[0][cellOf(r + 1, c)] !== 0 && base[0][cellOf(r, c)] === 0) return r;
    return Math.round(y);
  };
  (lv.myLevers as Ported[]).forEach((j, i) => {
    if (leverMover[i] < 0 && leverFan[i] < 0) return;
    const p = j.GetUserData().GetPosition();
    const r = floorRow(p.x, p.y), c = Math.round(p.x);
    keys.push({ kind: K.Lever, cells: [cellOf(r, c - 1), cellOf(r, c), cellOf(r, c + 1)].filter((k) => k >= 0), ref: i, arg: 0 });
  });
  const buttonKey = (lv.myPushers as Ported[]).map(() => -1);
  (lv.myPushers as Ported[]).forEach((j, i) => {
    if (buttonMover[i] < 0) return;
    const p = j.GetUserData().GetPosition();
    const r = floorRow(p.x, p.y - 0.5);
    const cells = [...new Set([cellOf(r, Math.floor(p.x)), cellOf(r, Math.ceil(p.x))])].filter((k) => k >= 0);
    buttonKey[i] = keys.length;
    keys.push({ kind: K.Button, cells, ref: i, arg: 0 });
  });
  movers.forEach((m, mi) => {
    for (const pose of [0, 1]) {
      const cov = new Set<number>();
      raster(m.body, poseAt(m, pose ? m.trig : m.rest), cov);
      const cells = topCells(cov);
      if (cells.length) keys.push({ kind: K.Top, cells, ref: mi, arg: pose });
    }
  });
  boxes.forEach((b, bi) => {
    const p = livePose(b.body);
    b.places.forEach((q, k) => {
      const d = Math.sign(q.x - p.x);
      keys.push({ kind: K.Push, cells: [pushCell(p, b.hh, d), pushCell(p, b.hh, d, 1)].filter((i) => i >= 0), ref: bi, arg: k + 1 });
      keys.push({ kind: K.After, cells: [pushCell(q, b.hh, d), pushCell(q, b.hh, d, 1)].filter((i) => i >= 0), ref: bi, arg: k + 1 });
    });
  });
  const soft = new Uint8Array(ROWS * COLS);
  for (const k of keys) if (k.kind === K.Lever) for (const c of k.cells) soft[c] = 1;
  return { table, base, movers, leverMover, leverFan, fans, buttonMover, buttonKey, boxes, others, hanging, keys, doors, soft, graphs: new Map(),
    paths: new Map(), byConfig: new Map(), othersCov: new Set(), othersSig: "", boxSig: [], othersAt: -1, edgeCache: [new Map(), new Map()] };
}

// ---- arrangements and graphs ----------------------------------------------

/** One arrangement of the level: lever states, which buttons are held, where each box is (0 live, k place k). */
export interface Config { levers: number; held: number; boxes: number[] }

export function moverTriggered(m: Mover, cfg: Config): boolean {
  if (m.levers.length) return ((cfg.levers >> m.levers[m.levers.length - 1]) & 1) === 1;
  return m.buttons.some((b) => ((cfg.held >> b) & 1) === 1);
}

/** The NavGraph of one character in one arrangement, built once. */
function graphFor(md: Model, who: number, cfg: Config): NavGraph {
  let trig = 0;
  md.movers.forEach((m, i) => { if (moverTriggered(m, cfg)) trig |= 1 << i; });
  // A box where it is now (place 0) goes into the key by the cells it covers.
  const boxKey = cfg.boxes.map((k, i) => (k ? `p${k}` : md.boxSig[i] ?? "")).join(";");
  let fanBits = 0;
  md.fans.forEach((f, j) => { if (f.lever >= 0 ? ((cfg.levers >> f.lever) & 1) === 1 : f.on) fanBits |= 1 << j; });
  const key = `${who}|${trig}|${fanBits}|${boxKey}|${md.othersSig}`;
  // A new arrangement rasterises every mover and box: dearer the more there are.
  charge(`g|${key}`, 1 + Math.ceil((md.movers.length + md.boxes.length) / 2));
  const known = md.byConfig.get(key);
  if (known) return known;
  const cov = new Set<number>(md.othersCov);
  md.movers.forEach((m, i) => raster(m.body, poseAt(m, (trig >> i) & 1 ? m.trig : m.rest), cov));
  md.boxes.forEach((b, i) => raster(b.body, cfg.boxes[i] ? b.places[cfg.boxes[i] - 1] : livePose(b.body), cov));
  const sig = `${who}:${fanBits}:${[...cov].sort((a, b) => a - b).join(",")}`;
  let g = md.graphs.get(sig);
  if (!g) {
    const cells = md.base[who].slice();
    for (const i of cov) cells[i] = WALL;
    g = new NavGraph(cells, md.soft, md.edgeCache[who], md.fans.filter((_, j) => (fanBits >> j) & 1).map((f) => f.wind));
    let h = 2166136261;
    for (let i = 0; i < sig.length; i++) h = Math.imul(h ^ sig.charCodeAt(i), 16777619);
    g.id = `${who}:${cov.size}:${h >>> 0}`;
    if (md.graphs.size > 300) { md.graphs.clear(); md.paths.clear(); md.byConfig.clear(); }
    md.graphs.set(sig, g);
  }
  md.byConfig.set(key, g);
  return g;
}

/** Rasterise the bodies nobody drives (balls, seesaws, pulleys, loose platforms) as they are now. */
export function refreshOthers(md: Model): void {
  const cov = new Set<number>();
  for (const o of md.others) {
    if (!md.hanging.includes(o)) { raster(o, livePose(o), cov); continue; }
    // A hanging platform tips under a character near either end (it hangs from one point): only its middle counts
    // as somewhere to stand.
    const own = new Set<number>();
    raster(o, livePose(o), own);
    const cols = [...own].map((i) => i % COLS);
    const lo = Math.min(...cols), hi = Math.max(...cols);
    for (const i of own) if (hi - lo < 2 || (i % COLS !== lo && i % COLS !== hi)) cov.add(i);
  }
  md.othersCov = cov;
  md.othersSig = [...cov].sort((a, b) => a - b).join(",");
}

/** The boxes' cells as they are now (every frame: pushing moves them). */
function refreshBoxes(md: Model): void {
  md.boxSig = md.boxes.map((b) => {
    const c = new Set<number>();
    raster(b.body, livePose(b.body), c);
    return [...c].sort((x, y) => x - y).join(",");
  });
}

function pathsFrom(md: Model, g: NavGraph, n: number): Paths {
  let m = md.paths.get(g);
  if (!m) { m = new Map(); md.paths.set(g, m); }
  let p = m.get(n);
  const pk = `p|${g.id}|${n}`;
  // The first time this brain needs this search it pays for every node the search expands, in the order it
  // expands them, then one unit for the search: the same charges whether it is computed now or found in the
  // cache (nav.ts meter).
  if (p && meter.on && meter.seen && !meter.seen.has(pk)) for (const i of p.order) g.edges(i);
  if (!p) { p = distancesFrom(g, n); m.set(n, p); }
  charge(pk);
  return p;
}

/** The nodes of a key's cells in a graph (kept per graph and key). */
const KEY_NODES = new WeakMap<NavGraph, WeakMap<Key, number[]>>();
function keyNodes(g: NavGraph, k: Key): number[] {
  let m = KEY_NODES.get(g);
  if (!m) { m = new WeakMap(); KEY_NODES.set(g, m); }
  let v = m.get(k);
  if (!v) { v = k.cells.map((i) => g.nodeAt[i]).filter((n) => n >= 0); m.set(k, v); }
  return v;
}

// ---- the plan ----------------------------------------------------------------

/** A plan step; a flip says which state it leaves the lever in. */
export interface Step { who: number; act: "move" | "flip" | "push"; key: number; on?: boolean }

interface Situation { levers: number; boxes: number[]; at: [number, number] }

/**
 * The cheapest joint plan from a situation to both characters in their doors,
 * or null. `solo` >= 0 plans for that character alone (the other stays put).
 */
/** A small binary min-heap; ties come out in insertion order. */
class Heap<T> {
  private a: { v: T; k: number; i: number }[] = [];
  private n = 0;
  get size(): number { return this.a.length; }
  push(v: T, k: number): void {
    const a = this.a;
    a.push({ v, k, i: this.n++ });
    for (let j = a.length - 1; j > 0;) {
      const p = (j - 1) >> 1;
      if (this.less(a[p], a[j])) break;
      [a[p], a[j]] = [a[j], a[p]];
      j = p;
    }
  }
  peek(): T { return this.a[0].v; }
  pop(): T {
    const a = this.a, top = a[0].v, last = a.pop()!;
    if (a.length) {
      a[0] = last;
      for (let j = 0; ;) {
        const l = 2 * j + 1, r = l + 1;
        let m = j;
        if (l < a.length && this.less(a[l], a[m])) m = l;
        if (r < a.length && this.less(a[r], a[m])) m = r;
        if (m === j) break;
        [a[m], a[j]] = [a[j], a[m]];
        j = m;
      }
    }
    return top;
  }
  private less(x: { k: number; i: number }, y: { k: number; i: number }): boolean { return x.k < y.k || (x.k === y.k && x.i < y.i); }
}

/**
 * The cheapest plan, as a search that can stop and go on: it yields 1 after
 * each expanded situation and 0 when this frame's graph work ran out (the
 * same situation is tried again on resuming), and returns the steps or null.
 */
function* plan(md: Model, keys: Key[], start: Situation, solo: number, owners: number[] = [], budget = 800):
  Generator<number, Step[] | null, void> {
  const heldMemo = new Map<number, number>();
  const held = (at: [number, number]): number => {
    const mk = at[0] * 4096 + at[1];
    const known = heldMemo.get(mk);
    if (known !== undefined) return known;
    let h = 0;
    for (const who of [0, 1]) {
      const cell = keys[at[who]].cells[0];
      if (cell === undefined) continue;
      md.buttonKey.forEach((bk, b) => { if (bk >= 0 && md.keys[bk].cells.includes(cell)) h |= 1 << b; });
    }
    heldMemo.set(mk, h);
    return h;
  };
  const tops = new Map<number, number>();
  keys.forEach((k, i) => { if (k.kind === K.Top) tops.set(k.ref * 2 + k.arg, i); });
  const topKey = (mover: number, pose: number): number => tops.get(mover * 2 + pose) ?? -1;
  /** After an arrangement change, a character standing on a mover's top rides to its other pose. */
  const ride = (before: Config, after: Config, key: number): number => {
    const k = keys[key];
    if (k.kind !== K.Top) return key;
    const m = md.movers[k.ref];
    const b = moverTriggered(m, before) ? 1 : 0, a = moverTriggered(m, after) ? 1 : 0;
    if (b === a || k.arg !== b) return key;
    const t = topKey(k.ref, a);
    return t >= 0 ? t : key;
  };
  const away = [keys.findIndex((k) => k.kind === K.Here && k.ref === 0 && k.arg === -1),
    keys.findIndex((k) => k.kind === K.Here && k.ref === 1 && k.arg === -1)];
  const sid = (s: Situation): string => `${s.levers}|${s.boxes.join(",")}|${s.at[0]}|${s.at[1]}`;
  const goal = (s: Situation): boolean =>
    solo < 0 ? s.at[0] === md.doors[0] && s.at[1] === md.doors[1] : s.at[solo] === md.doors[solo];
  type Item = { s: Situation; cost: number; steps: Step[] };
  const open = new Heap<Item>();
  open.push({ s: start, cost: 0, steps: [] }, 0);
  const seen = new Map<string, number>([[sid(start), 0]]);
  let expanded = 0;
  while (open.size && expanded < budget) {
    const { s, cost, steps } = open.peek();
    if (cost > (seen.get(sid(s)) ?? Infinity)) { open.pop(); continue; }
    if (goal(s)) return steps;
    const found: [Situation, number, Step][] = [];
    try {
      expandOne(s, cost, found);
    } catch (e) {
      if (e !== OUT_OF_WORK) throw e;
      yield 0;
      continue;
    }
    open.pop();
    for (const [n, c, step] of found) {
      const id = sid(n);
      if (c < (seen.get(id) ?? Infinity)) { seen.set(id, c); open.push({ s: n, cost: c, steps: [...steps, step] }, c); }
    }
    expanded++;
    yield 1;
  }
  return null;

  function expandOne(s: Situation, cost: number, found: [Situation, number, Step][]): void {
    const add = (n: Situation, c: number, step: Step): void => { found.push([n, c, step]); };
    for (const who of solo < 0 ? [0, 1] : [solo]) {
      const other = 1 - who;
      const here = keys[s.at[who]];
      const cfgNow: Config = { levers: s.levers, held: held(s.at), boxes: s.boxes };
      // Walking: stepping off a button lets it go, so the walk is planned without it.
      const leaving: [number, number] = [s.at[0], s.at[1]];
      leaving[who] = away[who];
      const cfgMove: Config = { levers: s.levers, held: held(leaving), boxes: s.boxes };
      const g = graphFor(md, who, cfgMove);
      const from = keyNodes(g, here);
      if (from.length) {
        const { dist } = pathsFrom(md, g, from[0]);
        keys.forEach((k, ki) => {
          if (ki === s.at[who] || k.kind === K.Here) return;
          if (k.kind === K.Door && k.ref !== who) return;
          if (k.kind === K.Push && s.boxes[k.ref] !== 0) return;
          if (k.kind === K.After) return;
          let best = Infinity;
          for (const n of keyNodes(g, k)) best = Math.min(best, dist[n]);
          if (best === Infinity) return;
          const at: [number, number] = [s.at[0], s.at[1]];
          at[who] = ki;
          const cfgArrive: Config = { levers: s.levers, held: held(at), boxes: s.boxes };
          at[other] = ride(cfgMove, cfgArrive, ride(cfgNow, cfgMove, at[other]));
          add({ levers: s.levers, boxes: s.boxes, at }, cost + best + 4, { who, act: "move", key: ki });
        });
      }
      if (here.kind === K.Lever) {
        const levers = s.levers ^ (1 << here.ref);
        const at: [number, number] = [s.at[0], s.at[1]];
        at[other] = ride(cfgNow, { levers, held: held(s.at), boxes: s.boxes }, at[other]);
        add({ levers, boxes: s.boxes, at }, cost + 30, { who, act: "flip", key: s.at[who], on: ((levers >> here.ref) & 1) === 1 });
      }
      // Pushing: from the push side of a box still where it started, to any place that way.
      const cell = here.cells[0];
      if (cell !== undefined) {
        keys.forEach((k, ki) => {
          if (k.kind !== K.Push || s.boxes[k.ref] !== 0 || !k.cells.includes(cell)) return;
          // A box someone is already pushing is theirs to finish.
          if (owners[k.ref] >= 0 && owners[k.ref] !== who) return;
          const boxes = s.boxes.slice();
          boxes[k.ref] = k.arg;
          const at: [number, number] = [s.at[0], s.at[1]];
          at[who] = keys.findIndex((a) => a.kind === K.After && a.ref === k.ref && a.arg === k.arg);
          const b = md.boxes[k.ref];
          add({ levers: s.levers, boxes, at }, cost + 40 + 10 * Math.abs(b.places[k.arg - 1].x - b.body.GetPosition().x),
            { who, act: "push", key: ki });
        });
      }
    }
  }
}

/** The joint plan, then (none found, or going it alone) the plan for `side` alone. */
function* planAll(md: Model, keys: Key[], start: Situation, side: number, owners: number[], alone: boolean):
  Generator<number, Step[] | null, void> {
  const joint = alone ? null : yield* plan(md, keys, start, -1, owners);
  if (joint) return joint;
  return yield* plan(md, keys, start, side, owners);
}

// ---- reading the live level -----------------------------------------------

const grounded = (stack: Ported[]): boolean => {
  let y = 0;
  for (const n of stack) if (n.y < y) y = n.y;
  return y < -0.2;
};

export const leverOn = (j: Ported): boolean => {
  const onis = j.GetUserData().GetUserData().onis;
  return onis === "l" ? j.GetJointAngle() > 0 : j.GetJointAngle() < 0;
};
export const buttonDown = (j: Ported): boolean => {
  const b = j.GetUserData();
  return b.GetPosition().y - b.GetUserData().originy > 0.25;
};

/** One character's live state, as the brain reads it. */
interface Me { x: number; y: number; vx: number; vy: number; ground: boolean; latched: boolean }

// ---- the brain -------------------------------------------------------------

export class ScriptedBrain implements BotBrain {
  private md: Model | null = null;
  private side: Side = FIREBOY;
  private lv: Ported = null;
  /** The FSM state now, and the run-length trace of states. */
  state: FsmState = "Wait";
  readonly trace: [FsmState, number][] = [];
  /** The plan the brain is following (for logs and tests). */
  steps: Step[] | null = null;
  private keys: Key[] = [];
  private sigPlanned = "";
  private planAge = 0;
  /** Each character's last node: ours as it will be when our keys land (for steering), and as it is (for planning). */
  private lastNode: [number, number] = [-1, -1];
  private planNode: [number, number] = [-1, -1];
  private edge: Edge | null = null;
  private edgeFrom = -1;
  private airFrames = 0;
  /** The jump we pressed for (a slide or bump off a ledge is not that jump's flight). */
  private launched: Edge | null = null;
  /** Frames spent on the current move from the current node. */
  private edgeTime = 0;
  /** Our character as it is this frame (not as it will be when our keys land). */
  private nowMe: Me = { x: 0, y: 0, vx: 0, vy: 0, ground: false, latched: false };
  private viaDone = false;
  private jumpTries = 0;
  private runup = false;
  /** Frames the partner has stayed within a tile of where it was. */
  private waitedFor = 0;
  private youAt = { x: 0, y: 0 };
  /** Gave up on a partner who stopped moving while we waited on it; until it moves again. */
  private alone = false;
  private cuts = 0;
  /** The plan search under way (resumed frame to frame), the start it is for, and its keys. */
  private search: Generator<number, Step[] | null, void> | null = null;
  private searchId = "";
  private searchKeys: Key[] = [];
  /** Graph work this brain has paid for this episode (nav.ts meter), and its own view of the loose bodies. */
  private seen = new Set<string>();
  private othersAt = -1;
  private othersCov = new Set<number>();
  private othersSig = "";
  private stuck = { x: 0, y: 0, frames: 0 };
  private retreat = 0;
  private retreatDir = 0;
  private through = -1;
  /** The box being pushed (followed over drops even while the plan has lost it), and where to. */
  private pushing = -1;
  private pushTo = 0;
  private shuffle = 0;
  /** Where the pushed box last moved, frames it has not since, frames left of pulling back. */
  private pushLastX = 0;
  private pushStall = 0;
  private rocking = 0;
  /** The joint bits the last frame ran with, and per box who is pushing it. */
  private lastJoint = 0;
  private owners: number[] = [];
  /** Per graph, moves that kept failing this episode. */
  private banned = new Map<string, Set<string>>();
  private misses = new Map<string, number>();
  private doorShut = 0;
  // Styles.
  private readonly opts: Required<ScriptedOptions>;
  private rand: () => number = rng(0);
  private outQueue: number[] = [];
  private hesitate = 0;
  private idle = 0;
  private jumpWait = -1;
  private decided = new Map<string, string>();
  /** Our outputs, newest last, and the env delay learned from them. */
  private sent: number[] = [];
  private delayScore = new Float64Array(5);
  private envDelay = 0;

  constructor(opts: ScriptedOptions = {}) {
    this.opts = {
      reactionFrames: opts.reactionFrames ?? [0, 0], hesitation: opts.hesitation ?? 0, jumpJitter: opts.jumpJitter ?? 0,
      idleSpell: opts.idleSpell ?? 0, idleLength: opts.idleLength ?? [0, 0], seed: opts.seed ?? 0,
    };
  }

  get options(): Readonly<Required<ScriptedOptions>> { return this.opts; }

  /** Reseed: the env server gives each episode its own seed. Takes effect at the next reset. */
  seed(seed: number): void { this.opts.seed = seed >>> 0; }

  reset(lv: Ported, side: Side): void {
    this.lv = lv;
    this.side = side;
    let md = MODELS.get(lv);
    if (!md) { md = buildModel(lv); MODELS.set(lv, md); }
    this.md = md;
    this.state = "Wait";
    this.trace.length = 0;
    this.steps = null;
    this.keys = [];
    this.sigPlanned = "";
    this.planAge = 0;
    this.lastNode = [-1, -1];
    this.planNode = [-1, -1];
    this.edge = null;
    this.edgeFrom = -1;
    this.airFrames = 0;
    this.launched = null;
    this.edgeTime = 0;
    this.jumpTries = 0;
    this.runup = false;
    this.waitedFor = 0;
    this.youAt = { x: 0, y: 0 };
    this.alone = false;
    this.cuts = 0;
    this.search = null;
    this.searchId = "";
    this.searchKeys = [];
    this.seen = new Set();
    this.othersAt = -1;
    this.othersCov = new Set();
    this.othersSig = "";
    this.stuck = { x: 0, y: 0, frames: 0 };
    this.retreat = 0;
    this.through = -1;
    this.pushing = -1;
    this.shuffle = 0;
    this.doorShut = 0;
    this.pushLastX = 0;
    this.pushStall = 0;
    this.rocking = 0;
    this.lastJoint = 0;
    this.owners = [];
    this.banned.clear();
    this.misses.clear();
    this.rand = rng((this.opts.seed ^ (side ? 0x9e3779b9 : 0x85ebca6b)) >>> 0);
    const [lo, hi] = this.opts.reactionFrames;
    this.outQueue = new Array<number>(lo + Math.floor(this.rand() * (hi - lo + 1))).fill(0);
    this.hesitate = 0;
    this.idle = 0;
    this.jumpWait = -1;
    this.decided.clear();
    this.sent = [];
    this.delayScore.fill(0);
    this.envDelay = 0;
  }

  /** The graph this brain navigates now (for debugging and tests). */
  graph(levers?: number, held?: number): NavGraph {
    const cfg = this.liveConfig(this.lv);
    return graphFor(this.md!, this.side, { ...cfg, levers: levers ?? cfg.levers, held: held ?? cfg.held });
  }

  /** Frames of reaction delay this episode. */
  get reaction(): number { return this.outQueue.length; }

  decide(lv: Ported, lastJoint: number): number {
    if (lv !== this.lv || !this.md) this.reset(lv, this.side);
    this.learnDelay(lastJoint);
    this.lastJoint = lastJoint;
    // Each decision gets a fixed amount of graph work (nav.ts meter); out of it, stand still this frame.
    meter.on = true;
    meter.left = DECIDE_UNITS;
    meter.seen = this.seen;
    let bits: number;
    try {
      bits = this.think(lv);
    } catch (e) {
      if (e !== OUT_OF_WORK) throw e;
      bits = 0;
      this.setState("Wait");
    } finally {
      meter.on = false;
      meter.seen = null;
    }
    const last = this.trace[this.trace.length - 1];
    if (last && last[0] === this.state) last[1]++;
    else this.trace.push([this.state, 1]);
    const o = this.opts;
    // Idle spells and hesitation, but never in the middle of a push: a box left at a ledge's lip tips over and
    // lands too close to the wall to push again.
    // Nor in the air or on a run-up: nobody lets go of the keys halfway over a pool.
    const body = this.side ? lv.pers2 : lv.pers1;
    const cl = lv.myContactListener;
    // (In the air as our late keys will have it counts too: a jump on its way is not the moment to let go.)
    const busy = this.pushing >= 0 || this.runup || this.airFrames > 0 || !grounded(this.side ? cl.contactStack2 : cl.contactStack1)
      || Math.abs(body.GetLinearVelocity().y) > 1;
    if (!busy) {
      if (this.idle > 0) { this.idle--; bits = 0; } else if (o.idleSpell > 0 && this.rand() < o.idleSpell) {
        this.idle = o.idleLength[0] + Math.floor(this.rand() * (o.idleLength[1] - o.idleLength[0] + 1));
      }
      if (this.hesitate > 0) { this.hesitate--; bits = 0; }
    }
    let out = bits;
    if (this.outQueue.length) { this.outQueue.push(bits); out = this.outQueue.shift()!; }
    this.sent.push(out);
    if (this.sent.length > 16) this.sent.shift();
    return out;
  }

  /**
   * The env may hold the bot's keys back a few frames (the delay the policy
   * is trained with). Learn it from which of our recent outputs the last
   * frame actually ran with; only frames where those outputs differ tell.
   */
  private learnDelay(lastJoint: number): void {
    const own = (lastJoint >> (this.side * 3)) & 7;
    const n = this.sent.length;
    if (n < 6) return;
    const recent = this.sent.slice(n - 5);
    if (recent.every((v) => v === recent[0])) return;
    for (let k = 0; k < 5; k++) {
      this.delayScore[k] *= 0.95;
      if (this.sent[n - 1 - k] === own) this.delayScore[k] += 1;
    }
    let best = 0;
    for (let k = 1; k < 5; k++) if (this.delayScore[k] > this.delayScore[best] + 0.5) best = k;
    this.envDelay = best;
  }

  /**
   * Where our character will be when the keys decided now take effect: run
   * the keys already on their way (the env's delay, then our own reaction
   * queue) through the predictor from where it is now. A player who knows
   * their own lag aims ahead the same way.
   */
  private ahead(g: NavGraph, me: Me): Me {
    const pending = [...this.sent.slice(this.sent.length - this.envDelay), ...this.outQueue];
    if (!pending.length) return me;
    const b: Body = { x: me.x, y: me.y, vx: me.vx, vy: me.ground ? 0 : me.vy, ground: me.ground, dead: false };
    let latched = me.latched, jumped = false;
    for (const k of pending) {
      const d = k & 1 ? -1 : k & 2 ? 1 : 0;
      const up = (k & 4) !== 0;
      const jump = up && !latched && b.ground;
      if (jump) { latched = true; jumped = true; }
      if (!up) latched = false;
      tick(g.g, b, d, jump, g.winds);
    }
    // Standing on something the cells leave out (a lever, a button, a box edge): the predictor would drop us
    // through it. Without a jump on the way we stay on our feet at our height.
    if (me.ground && !jumped && !b.ground && b.y - me.y < 1.2 && g.locate(me.x, me.y) < 0) {
      return { x: b.x, y: me.y, vx: b.vx, vy: 0, ground: true, latched };
    }
    return { x: b.x, y: b.y, vx: b.vx, vy: b.vy, ground: b.ground, latched };
  }

  private setState(s: FsmState): void { this.state = s; }

  /** A new decision (per kind: the step, the move): the hesitant styles may stand still first. */
  private decision(kind: string, what: string): void {
    if (this.decided.get(kind) === what) return;
    this.decided.set(kind, what);
    if (this.opts.hesitation > 0 && this.rand() < this.opts.hesitation) this.hesitate = 6 + Math.floor(this.rand() * 15);
  }

  private read(lv: Ported, who: number): Me {
    const body = who ? lv.pers2 : lv.pers1;
    const p = body.GetPosition(), v = body.GetLinearVelocity();
    const cl = lv.myContactListener;
    return { x: p.x, y: p.y, vx: v.x, vy: v.y, ground: grounded(who ? cl.contactStack2 : cl.contactStack1),
      latched: !!(who ? lv.prohibjump2 : lv.prohibjump1) };
  }

  /** The live arrangement: lever states, held buttons, boxes as they are. */
  private liveConfig(lv: Ported): Config {
    let levers = 0, held = 0;
    (lv.myLevers as Ported[]).forEach((j, i) => { if (leverOn(j)) levers |= 1 << i; });
    (lv.myPushers as Ported[]).forEach((j, i) => { if (buttonDown(j)) held |= 1 << i; });
    return { levers, held, boxes: this.md!.boxes.map(() => 0) };
  }

  /** Movers still travelling to the pose their triggers ask for. */
  private settling(cfg: Config): Mover[] {
    return this.md!.movers.filter((m) => Math.abs(jointValue(m) - (moverTriggered(m, cfg) ? m.trig : m.rest)) > (m.rot ? 0.05 : 0.12));
  }

  private think(lv: Ported): number {
    const md = this.md!;
    if (lv.pause) { this.setState("Wait"); return 0; }
    const who = this.side, other = 1 - who;
    // Loose bodies (swinging platforms, balls) are re-read twice a second, not every frame: each new
    // arrangement of them is a new graph.
    // (Per brain, so what one brain sees never depends on when the other last looked.)
    if (this.othersAt < 0 || Math.abs(lv.timecount - this.othersAt) >= 13) {
      refreshOthers(md);
      this.othersAt = lv.timecount;
      this.othersCov = md.othersCov;
      this.othersSig = md.othersSig;
    }
    md.othersCov = this.othersCov;
    md.othersSig = this.othersSig;
    refreshBoxes(md);
    const cfg = this.liveConfig(lv);
    const g = graphFor(md, who, cfg)!;
    // Plan from where both characters are (as the partner sees them too); steer from where ours will be
    // when these keys land.
    const now = this.read(lv, who);
    this.nowMe = now;
    const me = this.ahead(g, now), you = this.read(lv, other);
    const gYou = graphFor(md, other, cfg)!;
    const at = (gr: NavGraph, m: Me): number => {
      if (!m.ground) return -1;
      const n = gr.locate(m.x, m.y);
      return n >= 0 ? n : gr.locateBelow(m.x, m.y);
    };
    const myNode = at(g, me);
    const yourNode = at(gYou, you);
    const nowNode = me === now ? myNode : at(g, now);
    if (myNode >= 0) this.lastNode[who] = myNode;
    if (yourNode >= 0) this.lastNode[other] = this.planNode[other] = yourNode;
    if (nowNode >= 0) this.planNode[who] = nowNode;
    if (Math.abs(you.x - this.youAt.x) + Math.abs(you.y - this.youAt.y) > 1) {
      this.youAt = { x: you.x, y: you.y };
      this.waitedFor = 0;
      this.alone = false;
    }

    // Pushing a box: keep after it, over a drop too, until it gets where it was going (unless the partner has it).
    if (this.pushing >= 0) {
      const p = md.boxes[this.pushing].body.GetPosition();
      const d = Math.sign(this.pushTo - p.x);
      if (d !== 0 && Math.abs(this.pushTo - p.x) > 0.3 && (me.x - p.x) * d < 0 && Math.abs(me.x - p.x) < 3.2 && me.y < p.y + 1.2
        && !this.partnerPushes(lv, p, d, me)) {
        this.setState("PushBox");
        const dd = this.rock(p.x, d);
        return this.bits(me.ground ? this.guard(g, me, dd) : dd, false);
      }
      this.pushing = -1;
    }
    // In the air (or still in the air now, though our late keys will land after it): finish the move under way.
    if (!me.ground || !now.ground) {
      this.airFrames++;
      const e = this.edge;
      // A jump edge we never pressed for (we slid or were bumped off our feet): steer for it only if that lands alive.
      const ours = !e || e.kind !== JUMP || this.launched === e;
      // A fan ride steers into the fan until it has lifted us, then off to the target column.
      if (e && e.via !== undefined && !this.viaDone && ridden(this.airFrames, me.vy)) this.viaDone = true;
      const riding = e && e.via !== undefined && !this.viaDone;
      const want = e && (e.kind === JUMP || e.kind === FALL) && (this.airFrames < 90 || e.via !== undefined)
        ? (riding ? steer(me.x, me.vx, e.via!) : this.airFrames <= e.delay ? 0 : steer(me.x, me.vx, e.tc))
        : steer(me.x, me.vx, Math.round(me.x));
      // A move gone wrong (a fall longer than any jump, dropping well below where a jump up took off, or no
      // move at all): steer wherever it lands alive.
      const failed = e && e.kind === JUMP && this.edgeFrom >= 0 && this.edgeFrom < g.nodes.length && e.to < g.nodes.length
        && g.nodes[e.to].y < g.nodes[this.edgeFrom].y + 0.5 && me.y > g.nodes[this.edgeFrom].y + 1.2;
      const jumping = e && (e.kind === JUMP || e.kind === FALL) && (this.airFrames <= 30 || e.via !== undefined) && !failed;
      return this.bits(jumping && ours ? want : this.safeFall(g, me, want), false);
    }
    // Landed from a jump or a fall: somewhere else than planned twice, and that move is off for this episode.
    if (this.airFrames > 3 && this.edge && ((this.edge.kind === JUMP && this.launched === this.edge) || this.edge.kind === FALL) && myNode >= 0 && myNode !== this.edge.to) {
      const k = `${this.edgeFrom}>${this.edge.to}`;
      const n = (this.misses.get(k) ?? 0) + 1;
      this.misses.set(k, n);
      if (n >= 2) {
        let set = this.banned.get(g.id);
        if (!set) { set = new Set(); this.banned.set(g.id, set); }
        set.add(k);
      }
      this.edge = null;
    }
    this.airFrames = 0;
    this.viaDone = false;

    // Perched on a lever (it stands upright under us and we balance there): step off, away from its pivot,
    // unless walking through it is the very thing we are doing.
    if (this.through < 0 && myNode >= 0 && me.y < g.nodes[myNode].y - 0.45) {
      // (Off the side we push it from, when flipping it is what we are about.)
      const mine = this.steps?.find((st) => st.who === who && st.act === "flip");
      let perch = -1;
      (lv.myLevers as Ported[]).forEach((j, i) => {
        const lx = j.GetUserData().GetPosition().x, ly = j.GetUserData().GetPosition().y;
        if (Math.abs(me.x - lx) < 1 && me.y < ly && me.y > ly - 2.5) perch = i;
      });
      if (perch >= 0) {
        const i = perch;
        const j = lv.myLevers[i], lx = j.GetUserData().GetPosition().x;
        const k = mine ? this.keys[mine.key] : undefined;
        const away = k && k.kind === K.Lever && k.ref === i
          ? ((j.GetUserData().GetUserData().onis === "l") === (mine!.on ?? true) ? 1 : -1) : me.x < lx ? -1 : 1;
        this.setState("Retreat");
        return this.bits(this.guard(g, me, away), false);
      }
    }
    // Up on a box that is still on its way somewhere (it landed under us after a drop): get down on the
    // side to push it from, away from the place it is headed for.
    for (const b of md.boxes) {
      const p = b.body.GetPosition();
      const [hw] = halfSize(b.body);
      if (Math.abs(me.x - p.x) > hw + 0.2 || me.y > p.y - b.hh || me.y < p.y - b.hh - 1.2) continue;
      if (b.places.some((q) => Math.abs(q.x - p.x) < 0.4 && Math.abs(q.y - p.y) < 0.4)) continue;
      const to = b.places.reduce((best, q) => (Math.abs(q.x - p.x) < Math.abs(best.x - p.x) ? q : best), b.places[0]);
      if (!to) continue;
      this.setState("Retreat");
      return this.bits(this.guard(g, me, to.x < p.x ? 1 : -1), false);
    }
    if (this.retreat > 0) {
      this.retreat--;
      this.setState("Retreat");
      return this.bits(this.guard(g, me, this.retreatDir), false);
    }

    // Plan again when the arrangement or anyone's place changes, and every second anyway.
    const sig = `${cfg.levers}|${cfg.held}|${this.planNode[0]}|${this.planNode[1]}|` +
      md.boxes.map((b) => `${b.body.GetPosition().x.toFixed(1)},${b.body.GetPosition().y.toFixed(1)}`).join();
    if (sig !== this.sigPlanned || ++this.planAge > 26) {
      this.sigPlanned = sig;
      this.planAge = 0;
      this.replan(lv, cfg, [who === 0 ? g : gYou, who === 1 ? g : gYou]);
    }
    return this.execute(lv, me, cfg, g, myNode);
  }

  private hereKey(w: number, g: NavGraph): Key {
    const n = this.planNode[w];
    return { kind: K.Here, cells: n >= 0 && n < g.nodes.length ? [g.nodes[n].r * COLS + g.nodes[n].c] : [], ref: w, arg: 0 };
  }

  /** The level key a character counts as standing in, or -1. */
  private keyAt(w: number, cell: number | undefined): number {
    const md = this.md!;
    if (cell === undefined) return -1;
    if (md.keys[md.doors[w]].cells.includes(cell)) return md.doors[w];
    return md.keys.findIndex((k) => (k.kind === K.Button || k.kind === K.Lever || k.kind === K.Top) && k.cells.includes(cell));
  }

  private replan(lv: Ported, cfg: Config, graphs: [NavGraph, NavGraph]): void {
    const md = this.md!;
    const here: [Key, Key] = [this.hereKey(0, graphs[0]), this.hereKey(1, graphs[1])];
    // Push sides follow the box as it moves.
    const level = md.keys.map((k): Key => {
      if (k.kind !== K.Push) return k;
      const b = md.boxes[k.ref];
      const live = livePose(b.body), q = b.places[k.arg - 1];
      const d = Math.sign(q.x - live.x);
      if (Math.abs(q.x - live.x) < 0.3) return { ...k, cells: [] };
      return { ...k, cells: [pushCell(live, b.hh, d), pushCell(live, b.hh, d, 1)].filter((i) => i >= 0) };
    });
    const keys: Key[] = [...level, here[0], here[1],
      { kind: K.Here, cells: [], ref: 0, arg: -1 }, { kind: K.Here, cells: [], ref: 1, arg: -1 }];
    // On a mover still travelling: already at the top of the pose it is heading for.
    const moving = this.settling(cfg);
    const riding = (w: number): number => {
      const body = w ? lv.pers2 : lv.pers1;
      const x = body.GetPosition().x, y = body.GetPosition().y;
      for (const m of moving) {
        const cov = new Set<number>();
        raster(m.body, livePose(m.body), cov);
        const tops = topCells(cov);
        const c = Math.round(x), r = Math.round(y);
        if (!tops.includes(cellOf(r, c)) && !tops.includes(cellOf(r + 1, c)) && !tops.includes(cellOf(r - 1, c))) continue;
        const pose = moverTriggered(m, cfg) ? 1 : 0;
        const k = md.keys.findIndex((kk) => kk.kind === K.Top && kk.ref === md.movers.indexOf(m) && kk.arg === pose);
        if (k >= 0) return k;
      }
      return -1;
    };
    const at = (w: number): number => {
      const ride = riding(w);
      if (ride >= 0) return ride;
      const k = this.keyAt(w, here[w].cells[0]);
      return k >= 0 ? k : md.keys.length + w;
    };
    const boxes = md.boxes.map((b) => {
      const p = b.body.GetPosition();
      return b.places.findIndex((q) => Math.abs(q.x - p.x) < 0.4 && Math.abs(q.y - p.y) < 0.4) + 1;
    });
    const start: Situation = { levers: cfg.levers, boxes, at: [at(0), at(1)] };
    this.owners = md.boxes.map((b) => this.boxOwner(lv, b));
    // A partner who has not moved for 20 s is not coming: go it alone if we can, else keep the joint plan.
    // Planning gets PLAN_UNITS of this frame's work (nav.ts meter); a plan that needs more is finished over
    // the next frames (what is worked out stays cached), never in one long stall.
    if (this.waitedFor > 26 * 20) this.alone = true;
    // The same start as the search under way: go on with it; otherwise start afresh.
    const startId = `${start.levers}|${start.boxes}|${start.at}|${keys[start.at[0]].cells}|${keys[start.at[1]].cells}|` +
      `${this.owners}|${this.alone}|${keys.filter((k) => k.kind === K.Push).map((k) => k.cells).join(";")}`;
    if (!this.search || this.searchId !== startId) {
      this.search = planAll(md, keys, start, this.side, this.owners, this.alone);
      this.searchId = startId;
      this.searchKeys = keys;
    }
    const total = meter.left;
    meter.left = Math.min(total, PLAN_UNITS);
    const given = meter.left;
    let done = false, result: Step[] | null = null;
    for (let ticks = 0; ticks < PLAN_STEPS; ticks++) {
      const r = this.search.next();
      if (r.done) { done = true; result = r.value; break; }
      if (r.value === 0) break;
    }
    meter.left = total - (given - meter.left);
    if (!done) {
      // Carry on next frame, keeping the steps we have meanwhile.
      this.planAge = 27;
      return;
    }
    this.search = null;
    this.keys = this.searchKeys;
    this.steps = result;
    // No plan: look again less and less often (a level whose plan is out of reach would cost every frame).
    if (!result) { this.cuts++; this.planAge = -26 * Math.min(8, 1 << Math.min(3, this.cuts - 1)); } else this.cuts = 0;
  }

  /** Bits for this frame from a direction and a jump, with the jump-timing jitter. */
  private bits(d: number, jump: boolean): number {
    let up = jump;
    if (jump && this.opts.jumpJitter > 0) {
      if (this.jumpWait < 0) this.jumpWait = Math.floor(this.rand() * (this.opts.jumpJitter + 1));
      if (this.jumpWait > 0) { this.jumpWait--; up = false; } else this.jumpWait = -1;
    }
    return (d < 0 ? 1 : d > 0 ? 2 : 0) | (up ? 4 : 0);
  }

  /**
   * Never walk into a pool that kills: if holding `d` for a few frames dies,
   * brake instead (against the motion, or nothing).
   */
  private guard(g: NavGraph, me: Me, d: number): number {
    if (!me.ground) return d;
    const safe = (k: number): boolean => {
      const b: Body = { x: me.x, y: me.y, vx: me.vx, vy: 0, ground: true, dead: false };
      for (let i = 0; i < 8; i++) { tick(g.g, b, k, false, g.winds); if (b.dead) return false; }
      return true;
    };
    if (safe(d)) return d;
    const brake = -Math.sign(me.vx);
    for (const k of [brake, 0, -d]) if (k !== d && safe(k)) return k;
    return brake;
  }

  /** In the air: `want` if holding it lands alive, else the first of none/left/right that does. */
  private safeFall(g: NavGraph, me: Me, want: number): number {
    if (me.ground) return want;
    const lands = (h: number): boolean => {
      const b: Body = { x: me.x, y: me.y, vx: me.vx, vy: me.vy, ground: false, dead: false };
      for (let i = 0; i < 60 && !b.ground; i++) {
        tick(g.g, b, i < 3 ? h : (h === want ? steer(b.x, b.vx, this.edge ? this.edge.tc : Math.round(b.x)) : h), false, g.winds);
        if (b.dead) return false;
      }
      for (let i = 0; i < 8; i++) { tick(g.g, b, steer(b.x, b.vx, Math.round(b.x)), false, g.winds); if (b.dead) return false; }
      return true;
    };
    for (const h of [want, 0, -1, 1]) if ((h === want || h !== want) && lands(h)) return h;
    return want;
  }

  /** Stand still on the node we are on (centred). */
  private still(me: Me, g: NavGraph, myNode: number, label: FsmState): number {
    this.setState(label);
    return this.bits(myNode >= 0 ? steer(me.x, me.vx, g.nodes[myNode].c) : 0, false);
  }

  private execute(lv: Ported, me: Me, cfg: Config, g: NavGraph, myNode: number): number {
    const md = this.md!;
    const who = this.side;
    const steps = this.steps;
    const cell = myNode >= 0 ? g.nodes[myNode].r * COLS + g.nodes[myNode].c : undefined;
    const atNow = this.keyAt(who, cell);
    const atKind = atNow >= 0 ? md.keys[atNow].kind : -1;
    if (!steps) return this.still(me, g, myNode, "Wait");
    // A walk to a key the walker already stands in is done (keys can share cells).
    const cellNow = (w: number): number => {
      const gw = w === who ? g : graphFor(md, w, cfg)!;
      const n = this.planNode[w];
      return n >= 0 && n < gw.nodes.length ? gw.nodes[n].r * COLS + gw.nodes[n].c : -1;
    };
    const cells = [cellNow(0), cellNow(1)];
    const todo = steps.filter((s) => !(s.act === "move" && this.keys[s.key].kind !== K.Door && this.keys[s.key].cells.includes(cells[s.who])));
    const mine = todo.findIndex((s) => s.who === who);
    // Blocked on the partner (its step comes first, or only it has steps left): count the wait.
    if (todo.length && (mine !== 0)) this.waitedFor++;
    else this.waitedFor = 0;
    if (mine < 0) {
      // Our part is done: hold the door, or whatever the plan leaves us standing on.
      if (atKind === K.Door) return this.stand(me, md.keys[atNow], g, myNode, "GoToDoor");
      if (atKind === K.Button) return this.stand(me, md.keys[atNow], g, myNode, "HoldButton");
      if (!todo.length) return this.goTo(lv, me, g, myNode, md.keys[md.doors[who]].cells, "GoToDoor");
      return this.still(me, g, myNode, "Wait");
    }
    const step = todo[mine];
    const key = this.keys[step.key];
    const partnerFirst = mine > 0;
    const atKey = myNode >= 0 && key.cells.some((c) => g.nodeAt[c] === myNode);
    // A step that changes the level, or walks off a button, waits for the partner's earlier steps.
    if (partnerFirst && (step.act !== "move" || atKind === K.Button)) {
      if (atKind === K.Button) return this.stand(me, md.keys[atNow], g, myNode, "HoldButton");
      if (!atKey && step.act !== "push") return this.goTo(lv, me, g, myNode, key.cells, "Navigate");
      return this.still(me, g, myNode, "Wait");
    }
    if (step.act === "flip") return this.pullLever(lv, me, g, myNode, key, step.on ?? true);
    if (step.act === "push") return this.pushBox(lv, me, g, myNode, key);
    // Going to a lever to flip it next: go to the side it is flipped from (the key spans both sides, and
    // arriving on the far one sends us back over it).
    const then = todo[mine + 1];
    if (key.kind === K.Lever && then && then.who === who && then.act === "flip" && then.key === step.key) {
      return this.pullLever(lv, me, g, myNode, key, then.on ?? true);
    }
    this.decision("step", `move:${step.key}`);
    if (atKey) {
      if (key.kind === K.Door) return this.stand(me, key, g, myNode, "GoToDoor");
      if (key.kind === K.Button) return this.stand(me, key, g, myNode, "HoldButton");
      return this.still(me, g, myNode, "Wait");
    }
    // A mover still on its way near us: let it arrive first.
    if (this.settling(cfg).some((m) => this.near(m, me))) return this.still(me, g, myNode, "Wait");
    return this.goTo(lv, me, g, myNode, key.cells, key.kind === K.Door ? "GoToDoor" : "Navigate");
  }

  private near(m: Mover, me: Me): boolean {
    const a = poseAt(m, m.rest), b = poseAt(m, m.trig);
    return me.x > Math.min(a.x, b.x) - 4 && me.x < Math.max(a.x, b.x) + 4 && me.y > Math.min(a.y, b.y) - 4 && me.y < Math.max(a.y, b.y) + 4;
  }

  private keyX(key: Key): number {
    if (key.kind === K.Button) return this.lv.myPushers[key.ref].GetUserData().GetPosition().x;
    if (key.kind === K.Door && key.x !== undefined) return key.x;
    return key.cells[0] % COLS;
  }

  /** Go to a key and stand still in it. */
  private stand(me: Me, key: Key, g: NavGraph, myNode: number, label: FsmState): number {
    const atKey = myNode >= 0 && key.cells.some((c) => g.nodeAt[c] === myNode);
    if (!atKey) return this.goTo(this.lv, me, g, myNode, key.cells, label);
    this.setState(label);
    const x = this.keyX(key);
    // The door counts a character in from a contact point that starts touching its plate (game.ts
    // ContactListener: Add sets it, any Remove clears it), so a character standing on it can leave it
    // shut. Shuffle across the plate until it counts, then stand.
    if (key.kind === K.Door && Math.abs(me.x - x) < 1) {
      const cl = this.lv.myContactListener;
      // Give a landing a few frames to count before trying again (our keys may arrive late).
      if ((this.side ? cl.finish2 : cl.finish1) <= 0 && ++this.doorShut > 10) {
        // Off the plate's edge lips and back, or a hop onto its middle: whichever leaves a touch counted.
        const phase = Math.floor(this.shuffle++ / 14) % 4;
        const tx = x + [0, -1.3, 0, 1.3][phase];
        const hop = phase === 0 && Math.abs(me.x - x) < 0.3 && Math.abs(me.vx) < 0.8 && me.ground && !me.latched;
        if (hop) this.doorShut = 0;
        return this.bits(steer(me.x, me.vx, tx), hop);
      }
      if ((this.side ? cl.finish2 : cl.finish1) > 0) { this.shuffle = 0; this.doorShut = 0; }
      return this.bits(Math.abs(me.vx) > 0.5 ? -Math.sign(me.vx) : 0, false);
    }
    return this.bits(steer(me.x, me.vx, x), false);
  }

  /**
   * Follow the graph to the nearest of `cells`: Dijkstra from here, then the
   * first move on the way, executed as the predictor ran it.
   */
  private goTo(lv: Ported, me: Me, g: NavGraph, myNode: number, cells: number[], label: FsmState): number {
    const md = this.md!;
    this.setState(label);
    if (myNode < 0) return this.bits(this.guard(g, me, steer(me.x, me.vx, Math.round(me.x))), false);
    // No progress for a long while: back off and plan again.
    if (Math.abs(me.x - this.stuck.x) + Math.abs(me.y - this.stuck.y) > 0.4) this.stuck = { x: me.x, y: me.y, frames: 0 };
    else ++this.stuck.frames;
    // Or a walk that takes far longer than predicted (a door plate's lip on a slope, say).
    const slow = !!this.edge && this.edge.kind !== JUMP && this.edgeFrom === myNode && this.edgeTime > 2 * this.edge.cost + 40;
    if (this.stuck.frames > 60 || slow) {
      this.edgeTime = 0;
      this.stuck.frames = 0;
      this.retreat = 8 + Math.floor(this.rand() * 6);
      this.retreatDir = this.edge ? -Math.sign(this.edge.tc - me.x) || 1 : (this.rand() < 0.5 ? -1 : 1);
      // The move we were stuck on (something the cells leave out is in the way): off for this episode.
      if (this.edge && this.edgeFrom >= 0) {
        let set = this.banned.get(g.id);
        if (!set) { set = new Set(); this.banned.set(g.id, set); }
        set.add(`${this.edgeFrom}>${this.edge.to}`);
      }
      this.edge = null;
      this.runup = false;
      return 0;
    }
    // Keep a run-up going while we are still on its runway.
    const e0 = this.edge;
    if (this.runup && e0 && e0.kind === JUMP && e0.vx0 !== 0) {
      const from = g.nodes[this.edgeFrom];
      const node = g.nodes[myNode];
      if (from && Math.abs(node.r - from.r) <= 2 && Math.abs(node.c - from.c) <= 3) {
        return this.run(g, me, this.edgeFrom, e0, pathsFrom(md, g, this.edgeFrom), [e0.to]);
      }
      this.runup = false;
    }
    // Moves that kept failing this episode are left out (searched afresh, not cached).
    const banned = this.banned.get(g.id);
    let skip = banned && banned.size ? (from: number, e: Edge): boolean => banned.has(`${from}>${e.to}`) : undefined;
    let paths = skip ? distancesFrom(g, myNode, skip) : pathsFrom(md, g, myNode);
    const nearest = (): number => {
      let best = -1;
      for (const c of cells) {
        const t = g.nodeAt[c];
        if (t >= 0 && paths.dist[t] < Infinity && (best < 0 || paths.dist[t] < paths.dist[best])) best = t;
      }
      return best;
    };
    let goal = nearest();
    // The bans cut off the only ways there: lift them and try those moves again.
    if (goal < 0 && skip) {
      this.banned.delete(g.id);
      skip = undefined;
      paths = pathsFrom(md, g, myNode);
      goal = nearest();
    }
    if (goal < 0) return this.still(me, g, myNode, "Wait");
    if (goal === myNode) return this.bits(steer(me.x, me.vx, g.nodes[goal].c), false);
    const det = this.diamondDetour(lv, g, myNode, goal, paths);
    if (det >= 0) goal = det;
    const e = firstMove(g, paths, myNode, goal, skip);
    if (!e) return this.still(me, g, myNode, "Wait");
    this.decision("edge", `${myNode}>${e.to}`);
    // (A new move: the jump pressed for the last one is no longer ours. Not cleared on landing: with our keys late,
    // a "landing" can be the frame before the jump we pressed takes off.)
    if (this.edgeFrom !== myNode || this.edge !== e) { this.jumpTries = 0; if (this.launched !== e) this.launched = null; }
    this.edgeTime = this.edgeFrom === myNode && this.edge && this.edge.to === e.to ? this.edgeTime + 1 : 0;
    this.edge = e;
    this.edgeFrom = myNode;
    return this.run(g, me, myNode, e, paths, pathNodes(paths, myNode, goal));
  }

  /** The cheapest own-colour diamond within a short detour, or -1. */
  private diamondDetour(lv: Ported, g: NavGraph, here: number, goal: number, paths: Paths): number {
    const md = this.md!;
    const want = this.side === 0 ? "rd" : "bd";
    let best = -1, bestCost = 52;
    for (let b = lv.m_world.GetBodyList(); b; b = b.GetNext()) {
      const name = b.GetUserData()?.name;
      if (name !== want && name !== "gr") continue;
      const p = b.GetPosition();
      const r = Math.round(p.y), c = Math.round(p.x);
      for (const rr of [r, r + 1]) {
        const i = cellOf(rr, c);
        const n = i >= 0 ? g.nodeAt[i] : -1;
        if (n < 0 || n === here || paths.dist[n] === Infinity) continue;
        const back = pathsFrom(md, g, n).dist[goal];
        const extra = paths.dist[n] + back - paths.dist[goal];
        if (extra < bestCost) { bestCost = extra; best = n; }
      }
    }
    return best;
  }

  /** Execute one move from node n; `along` are the path's nodes after n (a landing on any of them is fine). */
  private run(g: NavGraph, me: Me, n: number, e: Edge, paths: Paths, along: number[]): number {
    const node = g.nodes[n];
    if (e.kind !== JUMP) return this.bits(this.guard(g, me, e.d), false);
    if (me.latched) return this.bits(0, false);
    // A landing on a platform that swings: wait until it is nearly still (it is where the cells say only then).
    const to = g.nodes[e.to];
    if (to && this.swinging(cellOf(to.r + 1, to.c))) return this.bits(steer(me.x, me.vx, node.c), false);
    const want = along.indexOf(e.to);
    // Jump now if the predictor lands it on the move's target (or further along the way), and survives a
    // take-off a little off from here: more so the more frames our keys take to arrive.
    const slack = 0.12 + 0.03 * (this.envDelay + this.outQueue.length);
    const J = this.opts.jumpJitter;
    const ok = (hold: number): boolean => {
      const r = this.jumpSim(g, me, e);
      if (r < 0) return false;
      const k = along.indexOf(r);
      if (r !== e.to && !(want >= 0 && k > want)) return false;
      const s = Math.sign(e.tc - me.x) || 1;
      for (const dx of [-slack, slack]) {
        if (g.simulate(me.x + dx * s, me.y, me.vx, true, 0, true, e.tc, e.delay, -1, e.via).node < 0) return false;
      }
      // A jumper whose presses come up to J frames late only goes when late is fine too.
      if (J > 0) {
        const b: Body = { x: me.x, y: me.y, vx: me.vx, vy: 0, ground: true, dead: false };
        for (let i = 0; i < J; i++) tick(g.g, b, hold, false, g.winds);
        if (b.dead || !b.ground || g.simulate(b.x, b.y, b.vx, true, 0, true, e.tc, e.delay, -1, e.via).node < 0) return false;
      }
      return true;
    };
    const giveUp = (): number => {
      let set = this.banned.get(g.id);
      if (!set) { set = new Set(); this.banned.set(g.id, set); }
      set.add(`${n}>${e.to}`);
      this.edge = null;
      this.runup = false;
      this.jumpTries = 0;
      return this.bits(0, false);
    };
    if (e.vx0 === 0) {
      const tx0 = node.c + (e.x0 ?? 0);
      // On a slope there is no standing still to line up: go as soon as the predictor allows (with keys that land
      // late, only while we really are on our feet: a jump pressed in the air is lost).
      const n0 = this.nowMe;
      if (node.slope && (n0.ground || this.envDelay + this.outQueue.length === 0) && ok(steer(me.x, me.vx, tx0))) { this.jumpTries = 0; return this.leap(e, 0); }
      if (Math.abs(me.x - tx0) < 0.25 && Math.abs(me.vx) < 1.5) {
        if (ok(steer(me.x, me.vx, tx0))) { this.jumpTries = 0; return this.leap(e, 0); }
        if (++this.jumpTries > 40) return giveUp();
        return this.bits(steer(me.x, me.vx, tx0), false);
      }
      return this.bits(this.guard(g, me, steer(me.x, me.vx, tx0)), false);
    }
    // A run-up: start from behind the take-off column, run through it, jump when the predictor agrees.
    const d = Math.sign(e.vx0);
    const back = node.c - d * (Math.abs(e.vx0) > 5 ? 2 : 1);
    // A run-up that cannot get going (something in the way): jump as soon as the predictor allows, or give up on it.
    if (++this.jumpTries > 45) {
      this.runup = false;
      if (ok(steer(me.x, me.vx, e.tc))) { this.jumpTries = 0; return this.leap(e, steer(me.x, me.vx, e.tc)); }
      if (this.jumpTries > 120) return giveUp();
      return this.bits(this.guard(g, me, steer(me.x, me.vx, node.c)), false);
    }
    this.runup = true;
    if ((me.x - node.c) * d > 0.4) {
      // Past the take-off: back to the start of the runway.
      this.edgeFrom = n;
      return this.bits(steer(me.x, me.vx, back), false);
    }
    if (me.vx * d < 2 && (me.x - back) * d > 0.3) return this.bits(steer(me.x, me.vx, back), false);
    if (ok(d)) { this.runup = false; return this.leap(e, d); }
    return this.bits(this.guard(g, me, d), false);
  }

  /** True if a hanging platform moving faster than a crawl covers the cell. */
  private swinging(cell: number): boolean {
    for (const b of this.md!.hanging) {
      const v = b.GetLinearVelocity();
      if (Math.abs(v.x) + Math.abs(v.y) < 0.6) continue;
      const cov = new Set<number>();
      raster(b, livePose(b), cov);
      if (cov.has(cell)) return true;
    }
    return false;
  }

  /** Jump for edge e: in the air, only a jump we took steers to its column. */
  private leap(e: Edge, d: number): number {
    this.launched = e;
    return this.bits(d, true);
  }

  /** Where jumping now and steering as edge e does would land. */
  private jumpSim(g: NavGraph, me: Me, e: Edge): number {
    return g.simulate(me.x, me.y, me.vx, true, 0, true, e.tc, e.delay, -1, e.via).node;
  }

  private pullLever(lv: Ported, me: Me, g: NavGraph, myNode: number, key: Key, want: boolean): number {
    const j = lv.myLevers[key.ref];
    this.decision("step", `lever:${key.ref}`);
    // Pushing left turns an "l" lever on: push the way that gives the state the plan wants (fixed by the
    // plan, not read off a lever that may be standing upright and wobbling under us).
    const onis = j.GetUserData().GetUserData().onis;
    const pushDir = (onis === "l") === want ? -1 : 1;
    const lx = j.GetUserData().GetPosition().x, ly = j.GetUserData().GetPosition().y;
    this.setState("PullLever");
    const d = (me.x - lx) * pushDir;
    if (d > 1.4) this.through = -1;
    // On the start side, already walking through, or up on the lever itself: push on through.
    // Up on the handle: higher than the floor we stand over (a lever in a pit sits low, so not its own height).
    const perched = Math.abs(me.x - lx) < 1.2 && me.y < (myNode >= 0 ? g.nodes[myNode].y - 0.45 : ly - 0.3);
    const level = me.y > ly - 2.5 && me.y < ly + 1.3;
    if (level && d <= 1.4 && d > -2.6 && (this.through === key.ref || d < -1.2 || perched)) {
      this.through = key.ref;
      return this.bits(this.guard(g, me, pushDir), false);
    }
    // Where to start from: 2-3 columns back on the start side (a row up or down where the floor slopes), else
    // the column next to it, else the lever's own cells.
    const row = Math.floor(key.cells[0] / COLS);
    let start: number[] = [];
    for (const k of [[2, 3], [1]]) {
      if (start.length) break;
      for (const kk of k) for (const dr of [0, -1, 1]) {
        const i = cellOf(row + dr, Math.round(lx - pushDir * kk));
        if (i >= 0 && g.nodeAt[i] >= 0) start.push(i);
      }
    }
    if (!start.length) {
      if (Math.abs(me.x - lx) < 3 && Math.abs(me.y - ly) < 2) return this.bits(this.guard(g, me, pushDir), false);
      start = key.cells;
    }
    return this.goTo(lv, me, g, myNode, start, "PullLever");
  }

  /**
   * Who is pushing a box right now, as both brains see it: next to it on its
   * floor, holding toward it in the frame that just ran (nearest wins, then
   * Fireboy); -1 if nobody.
   */
  private boxOwner(lv: Ported, b: Box): number {
    const p = b.body.GetPosition();
    let best = -1, bd = Infinity;
    for (const w of [0, 1]) {
      const q = (w ? lv.pers2 : lv.pers1).GetPosition();
      const keys = (this.lastJoint >> (w * 3)) & 7;
      const toward = q.x < p.x ? (keys & 2) !== 0 : (keys & 1) !== 0;
      const dist = Math.abs(q.x - p.x);
      if (toward && dist < 1.8 && Math.abs(q.y + 0.8 - (p.y + b.hh)) < 0.8 && dist < bd) { best = w; bd = dist; }
    }
    return best;
  }

  /**
   * The push direction, rocking a box that will not budge (wedged after tipping over a lip): when pushing
   * has not moved it for 30 frames, pull back the other way for 12, then push again.
   */
  private rock(x: number, d: number): number {
    if (this.rocking > 0) { this.rocking--; return -d; }
    if (Math.abs(x - this.pushLastX) > 0.05) { this.pushLastX = x; this.pushStall = 0; return d; }
    if (++this.pushStall > 30) { this.pushStall = 0; this.rocking = 12; }
    return d;
  }

  /** True if the partner is behind the box, pushing it toward d, and nearer to it than we are (ties: Fireboy pushes). */
  private partnerPushes(lv: Ported, p: { x: number; y: number }, d: number, me: Me): boolean {
    const you = (this.side ? lv.pers1 : lv.pers2).GetPosition();
    const theirs = (you.x - p.x) * d < 0 && Math.abs(you.x - p.x) < 3.2 && you.y < p.y + 1.2;
    if (!theirs) return false;
    const mine = (me.x - p.x) * d < 0 && Math.abs(me.x - p.x) < 3.2 && me.y < p.y + 1.2;
    if (!mine) return true;
    const dy = Math.abs(you.x - p.x) - Math.abs(me.x - p.x);
    return dy < -0.3 || (Math.abs(dy) <= 0.3 && this.side === 1);
  }

  private pushBox(lv: Ported, me: Me, g: NavGraph, myNode: number, key: Key): number {
    const md = this.md!;
    const box = md.boxes[key.ref];
    const target = box.places[key.arg - 1];
    const p = box.body.GetPosition();
    const d = Math.sign(target.x - p.x);
    this.decision("step", `push:${key.ref}`);
    this.setState("PushBox");
    if (Math.abs(target.x - p.x) < 0.3) return 0;
    // Behind the box on its floor and close: push. Once pushing, follow it over a drop and keep going.
    const hw = halfSize(box.body)[0];
    const behind = (me.x - p.x) * d < 0 && Math.abs(me.x - p.x) < hw + 2.3 && Math.abs(me.y + 0.8 - (p.y + box.hh)) < 0.7;
    // Two pushing at once shove it off a ledge spinning: while the partner has it, stand back.
    const v = box.body.GetLinearVelocity();
    const owner = this.boxOwner(lv, box);
    if ((owner >= 0 && owner !== this.side) || (Math.abs(v.x) > 0.3 && this.partnerPushes(lv, p, d, me))) {
      this.pushing = -1;
      return this.still(me, g, myNode, "Wait");
    }
    if (behind) { this.pushing = key.ref; this.pushTo = target.x; return this.bits(this.guard(g, me, this.rock(p.x, d)), false); }
    this.pushing = -1;
    const q = livePose(box.body);
    const cells = [pushCell(q, box.hh, d), pushCell(q, box.hh, d, 1), pushCell(q, box.hh, d, 2)].filter((i) => i >= 0);
    const r = this.goTo(lv, me, g, myNode, cells, "PushBox");
    this.setState("PushBox");
    return r;
  }
}
