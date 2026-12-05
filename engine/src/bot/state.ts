/**
 * What the bot sees of a level: the STATE floats, the dyn grid, the typed
 * entity table and the trigger links, the static facts OP_INFO sends, and the
 * constants bot/fbwg_env.py must agree with.
 *
 * Browser-safe (no Node APIs): the Solo + AI runtime reads the same state as
 * the env server. Stepping lives in frame.ts and the observation in encode.ts.
 * Every field's meaning is in bot/contract.md.
 */
import { b2AABB, b2Vec2 } from "../box2d/box2d.js";
import { Ball, ButtonBox, LeverMc, MovingBox, Platform1, PlatformBox, PlatformPulleyBox, Roman } from "../flash/symbols.js";
import type { Ported } from "../ported.js";

/**
 * Bump whenever a field, the dyn grid, a channel or a meaning changes; the
 * server's OP_HELLO sends it and the client refuses any other.
 */
export const SCHEMA_VERSION = 10;

export const ROWS = 29;
export const COLS = 39;
export const LEVER_SLOTS = 12;
export const PUSHER_SLOTS = 12;
/** Puzzle 4 has the most non-static bodies besides the characters, 22. */
export const ENTITY_SLOTS = 24;
export const ENTITY_FIELDS: readonly string[] = ["kind", "x", "y", "angle", "vx", "vy", "spin", "w", "h"];
/** Adventure 17 and speed 4 have the most fans, 5. */
export const FAN_SLOTS = 6;
export const FAN_FIELDS: readonly string[] = ["x0", "y0", "x1", "y1", "dx", "dy", "on"];
/** Frames of the partner's keys and position the state carries, oldest first. */
export const HISTORY = 16;
export const HISTORY_FIELDS: readonly string[] = ["left", "right", "up", "x", "y"];

/**
 * Entity kinds, by the library class the factory gives the body's user data
 * (game.ts Create*). 0 is an empty slot. A slot's kind never changes.
 */
export const KIND = {
  empty: 0, slide: 1, rot: 2, hanging: 3, pulley: 4, seesaw: 5, box: 6, ball: 7, lever: 8, button: 9, other: 10,
} as const;
export const KIND_COUNT = 11;

/**
 * A lever's or button's link: the slot of the one thing it drives. Entity slot
 * k is k, fan slot j is ENTITY_SLOTS + j, none is -1. The game drives exactly
 * one actuator per trigger (Update: myActuateds[i] / myActuateds2[i]); a
 * platform answering several triggers shows up as several links to it.
 */
export const LINK_TARGETS = ENTITY_SLOTS + FAN_SLOTS;

export const DYN_MOVING = 1;
export const DYN_RED = 2;
export const DYN_BLUE = 4;
export const DYN_GREEN = 8;
export const DYN_WIND_UP = 16;
export const DYN_WIND_RIGHT = 32;
export const DYN_WIND_DOWN = 64;
export const DYN_WIND_LEFT = 128;
/** The dyn bit for a fan's `vertical`, 1 up, 2 right, 3 down, 4 left (game.ts). */
export const DYN_WIND = [0, DYN_WIND_UP, DYN_WIND_RIGHT, DYN_WIND_DOWN, DYN_WIND_LEFT];
/** The unit push each wind bit stands for, in world units (y grows down). */
export const WIND_PUSH: Readonly<Record<number, [number, number]>> = {
  [DYN_WIND_UP]: [0, -1], [DYN_WIND_RIGHT]: [1, 0], [DYN_WIND_DOWN]: [0, 1], [DYN_WIND_LEFT]: [-1, 0],
};

/** Tile codes in LevelArray. */
export const SOLID = 1;
export const SLOPES: readonly number[] = [-1, -2, -3, -4];
/** Pool tile codes, by kind: middles and edges. */
export const POOLS: Readonly<Record<string, readonly number[]>> = {
  water: [5, 51, 52], lava: [6, 61, 62], goo: [7, 71, 72],
};
export const FIRE_HAZARDS: readonly number[] = [...POOLS.water, ...POOLS.goo];
export const WATER_HAZARDS: readonly number[] = [...POOLS.lava, ...POOLS.goo];

const slots = (n: number, fields: readonly string[], prefix: string): string[] =>
  Array.from({ length: n }, (_, i) => fields.map((f) => `${prefix}${i}_${f}`)).flat();

/** The STATE floats, in wire order: the one place the order is written down. */
export const STATE_NAMES: readonly string[] = [
  "fire_x", "fire_y", "fire_vx", "fire_vy",
  "water_x", "water_y", "water_vx", "water_vy",
  "fire_grounded", "water_grounded", "fire_jump_latched", "water_jump_latched",
  "dead_fire", "dead_water", "finish1", "finish2",
  "fire_door_open", "water_door_open",
  "red_count", "blue_count", "green_count",
  "timecount", "complete", "game_over", "won",
  "fire_left", "fire_right", "fire_up", "water_left", "water_right", "water_up",
  "fire_bfs", "water_bfs", "fire_button", "water_button",
  ...Array.from({ length: LEVER_SLOTS }, (_, i) => `lever${i}`),
  ...Array.from({ length: LEVER_SLOTS }, (_, i) => `lever${i}_link`),
  ...Array.from({ length: PUSHER_SLOTS }, (_, i) => `pusher${i}`),
  ...Array.from({ length: PUSHER_SLOTS }, (_, i) => `pusher${i}_link`),
  ...slots(ENTITY_SLOTS, ENTITY_FIELDS, "ent"),
  ...slots(FAN_SLOTS, FAN_FIELDS, "fan"),
  ...slots(HISTORY, HISTORY_FIELDS, "hist"),
];
export const STATE_FLOATS = STATE_NAMES.length;
const IDX: Readonly<Record<string, number>> = Object.fromEntries(STATE_NAMES.map((n, i) => [n, i]));
export const stateIndex = (name: string): number => IDX[name];

/** How far a button sinks before the game counts it as pressed. */
const PRESSED = 0.25;
/** The door clips' last frame: fully open. */
const DOOR_OPEN = 22;

/** The fire and water door clips. Restores keep the same objects. */
export function doorClips(lv: Ported): Ported[] {
  return ["finish1", "finish2"].map((n) => lv.SlidersAndRots.getChildByName(n));
}

/** One typed slot: the body, its kind, and its local bounding box size. */
export interface Entity { body: Ported; kind: number; w: number; h: number }

/** Everything readState needs about a level that never changes while it plays. */
export interface Table {
  ents: Entity[];
  /** Per lever (myLevers order), its LINK target; -1 past the level's levers. */
  leverLinks: number[];
  pusherLinks: number[];
  doors: Ported[];
}

/** The kind of a non-static, non-character body, by what built it. */
export function kindOf(body: Ported): number {
  const u = body.GetUserData();
  if (u instanceof Platform1) return u.name === "rot" ? KIND.rot : u.name === "slide" ? KIND.slide : KIND.other;
  if (u instanceof PlatformBox) return KIND.hanging;
  if (u instanceof PlatformPulleyBox) return KIND.pulley;
  if (u instanceof Roman) return KIND.seesaw;
  if (u instanceof MovingBox) return KIND.box;
  if (u instanceof Ball) return KIND.ball;
  if (u instanceof LeverMc) return KIND.lever;
  if (u instanceof ButtonBox) return KIND.button;
  return KIND.other;
}

/** The size of the box around all of a body's shapes, in its own frame. */
function localSize(body: Ported): [number, number] {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (let s = body.GetShapeList(); s; s = s.GetNext()) {
    if (s.GetType() === 0) {
      const c = s.GetLocalPosition();
      const r = s.GetRadius();
      x0 = Math.min(x0, c.x - r); x1 = Math.max(x1, c.x + r);
      y0 = Math.min(y0, c.y - r); y1 = Math.max(y1, c.y + r);
    } else {
      const vs = s.GetVertices();
      for (let i = 0; i < s.m_vertexCount; i++) {
        x0 = Math.min(x0, vs[i].x); x1 = Math.max(x1, vs[i].x);
        y0 = Math.min(y0, vs[i].y); y1 = Math.max(y1, vs[i].y);
      }
    }
  }
  return x0 <= x1 ? [x1 - x0, y1 - y0] : [0, 0];
}

const isCharacter = (b: Ported): boolean => {
  const name: string | undefined = b.GetUserData()?.name;
  return name === "pers1" || name === "pers2";
};

/**
 * The typed entity table and the trigger links of a just-built level. Throws
 * if the level overflows any slot table.
 *
 * Slot order: by KIND id, then by creation order (the reverse of Box2D's
 * body list, which prepends). Play creates and destroys no body and a restore
 * keeps the same objects, so a slot is the same body for the level's life;
 * within a kind, levers and buttons come out in myLevers / myPushers order.
 */
export function buildTable(lv: Ported, key = "level"): Table {
  const created: Ported[] = [];
  for (let b = lv.m_world.GetBodyList(); b; b = b.GetNext()) {
    if (!b.IsStatic() && !isCharacter(b)) created.unshift(b);
  }
  const ents = created
    .map((body, i) => ({ body, kind: kindOf(body), i }))
    .sort((a, b) => a.kind - b.kind || a.i - b.i)
    .map(({ body, kind }) => {
      const [w, h] = localSize(body);
      return { body, kind, w, h };
    });
  const counts = [lv.myLevers.length, lv.myPushers.length, ents.length, lv.myWinds.length];
  if (counts.some((n, i) => n > [LEVER_SLOTS, PUSHER_SLOTS, ENTITY_SLOTS, FAN_SLOTS][i])) {
    throw new Error(`${key} has ${counts.join(" / ")} levers / buttons / entities / fans`);
  }
  const slotOf = new Map<Ported, number>(ents.map((e, i) => [e.body, i]));
  const link = (target: Ported): number => {
    if (!target) return -1;
    const fan = (lv.myWinds as Ported[]).indexOf(target);
    if (fan >= 0) return ENTITY_SLOTS + fan;
    const slot = slotOf.get(target.GetUserData?.());
    if (slot === undefined) throw new Error(`${key}: a trigger drives something with no slot`);
    return slot;
  };
  const links = (n: number, count: number, targets: Ported[]): number[] =>
    Array.from({ length: n }, (_, i) => (i < count ? link(targets[i]) : -1));
  return {
    ents,
    leverLinks: links(LEVER_SLOTS, lv.myLevers.length, lv.myActuateds2),
    pusherLinks: links(PUSHER_SLOTS, lv.myPushers.length, lv.myActuateds),
    doors: doorClips(lv),
  };
}

/**
 * The static bodies the characters collide with that the tile grid leaves out:
 * today only the seesaw's triangular base (game.ts CreatRoman), twice in
 * adventure 10 and once in speed 5. Matched by what they are, not by class:
 * left out are the world's ground body, "ground" (the tiles LevelArray has),
 * and the doors, whose plates sit in the floor tile under the door cell.
 * Diamonds are static too, but their only shape is a sensor.
 */
export function obstacleBodies(lv: Ported): Ported[] {
  const out: Ported[] = [];
  const world = lv.m_world.GetGroundBody();
  for (let b = lv.m_world.GetBodyList(); b; b = b.GetNext()) {
    const name: string | undefined = b.GetUserData()?.name;
    if (!b.IsStatic() || b === world || name === "ground" || name === "finish1" || name === "finish2") continue;
    out.push(b);
  }
  return out;
}

/**
 * Row-major, 1 for every cell whose centre lies inside a non-sensor shape of
 * an obstacleBodies body: the shape's own point test, not its bounding box.
 */
export function obstacleMask(lv: Ported): Uint8Array {
  const out = new Uint8Array(ROWS * COLS);
  const p = new b2Vec2(0, 0);
  for (const b of obstacleBodies(lv)) {
    for (let s = b.GetShapeList(); s; s = s.GetNext()) {
      if (s.IsSensor()) continue;
      for (let r = 0; r < ROWS; r++) {
        for (let c = 0; c < COLS; c++) {
          p.Set(c, r);
          if (s.TestPoint(b.GetXForm(), p)) out[r * COLS + c] = 1;
        }
      }
    }
  }
  return out;
}

/** What never changes in a level, as OP_INFO sends it and encode.prepare takes it. */
export interface LevelStatic {
  /** Row-major tile codes; diamonds (strings in LevelArray) as 0, since they travel in dyn. */
  grid: Int8Array;
  obstacles: Uint8Array;
  fireDoor: [number, number];
  waterDoor: [number, number];
}

export function levelStatic(lv: Ported): LevelStatic {
  if (lv.LevelArray.length !== ROWS || lv.LevelArray[0].length !== COLS) throw new Error(`not ${ROWS}x${COLS}`);
  const grid = new Int8Array(ROWS * COLS);
  for (let r = 0; r < ROWS; r++) {
    for (let c = 0; c < COLS; c++) {
      const v: unknown = lv.LevelArray[r][c];
      grid[r * COLS + c] = typeof v === "number" ? v : 0;
    }
  }
  const door = (name: string): [number, number] => {
    for (let b = lv.m_world.GetBodyList(); b; b = b.GetNext()) {
      if (b.GetUserData()?.name !== name) continue;
      const p = b.GetPosition();
      return [Math.round(p.y), Math.round(p.x)];
    }
    throw new Error(`no ${name} body`);
  };
  return { grid, obstacles: obstacleMask(lv), fireDoor: door("finish1"), waterDoor: door("finish2") };
}

const EDGE = 1e-6;

/** OR `bit` into every cell the box overlaps, edges touching aside. */
function paint(out: Uint8Array, bit: number, x0: number, y0: number, x1: number, y1: number): void {
  // Bounds often sit on half-cells (a tile is c-0.5..c+0.5), and Math.round
  // takes c+0.5 up into the next cell; nudge both ends inward.
  const r0 = Math.max(0, Math.round(y0 + EDGE));
  const r1 = Math.min(ROWS - 1, Math.round(y1 - EDGE));
  const c0 = Math.max(0, Math.round(x0 + EDGE));
  const c1 = Math.min(COLS - 1, Math.round(x1 - EDGE));
  for (let r = r0; r <= r1; r++) {
    for (let c = c0; c <= c1; c++) out[r * COLS + c] |= bit;
  }
}

const DIAMONDS: Record<string, number> = { rd: DYN_RED, bd: DYN_BLUE, gr: DYN_GREEN };
const aabb = new b2AABB();

/**
 * The ROWS*COLS dyn grid, row-major: DYN_MOVING over each non-static,
 * non-character shape's bounding box, a diamond bit over each uncollected
 * diamond, and a fan's wind bit over its area while it is on.
 */
export function readDyn(lv: Ported, out = new Uint8Array(ROWS * COLS)): Uint8Array {
  out.fill(0);
  for (let b = lv.m_world.GetBodyList(); b; b = b.GetNext()) {
    const name: string | undefined = b.GetUserData()?.name;
    const bit = DIAMONDS[name ?? ""] ?? (b.IsStatic() || isCharacter(b) ? 0 : DYN_MOVING);
    if (!bit) continue;
    for (let s = b.GetShapeList(); s; s = s.GetNext()) {
      s.ComputeAABB(aabb, b.GetXForm());
      paint(out, bit, aabb.lowerBound.x, aabb.lowerBound.y, aabb.upperBound.x, aabb.upperBound.y);
    }
  }
  for (const w of lv.myWinds as Ported[]) {
    if (w.on) paint(out, DYN_WIND[w.vertical], w.lower.x, w.lower.y, w.upper.x, w.upper.y);
  }
  return out;
}

/**
 * The last HISTORY frames of the partner's three key bits and position, oldest
 * first; empty frames read 0. Clear it on every reset, retry and level start,
 * and push once after every frame, the first one included.
 */
export class PartnerHistory {
  private buf = new Float64Array(HISTORY * HISTORY_FIELDS.length);
  private n = 0;
  clear(): void { this.buf.fill(0); this.n = 0; }
  /** After a frame: the partner's own three bits it ran with, and where it is now. */
  push(bits: number, x: number, y: number): void {
    const k = HISTORY_FIELDS.length;
    this.buf.copyWithin(0, k);
    this.buf.set([bits & 1 ? 1 : 0, bits & 2 ? 1 : 0, bits & 4 ? 1 : 0, x, y], (HISTORY - 1) * k);
    this.n++;
  }
  /** Frames pushed since the last clear. */
  get frames(): number { return this.n; }
  /** A copy of the ring, for envserver.ts's route checkpoints; `load` puts one back. */
  save(): { buf: Float64Array; n: number } { return { buf: this.buf.slice(), n: this.n }; }
  load(s: { buf: Float64Array; n: number }): void { this.buf.set(s.buf); this.n = s.n; }
  write(out: Float32Array, at: number): void { out.set(this.buf, at); }
}

/** Push the partner's frame onto `hist`: `side` is the bot's (0 Fireboy, 1 Watergirl). */
export function pushPartner(hist: PartnerHistory, lv: Ported, side: number, keys: number): void {
  const p = (side ? lv.pers1 : lv.pers2).GetPosition();
  hist.push((keys >> ((1 - side) * 3)) & 7, p.x, p.y);
}

/**
 * 1 if the next frame's jump check will find ground under this character: the
 * game's own rule (Update, allowjump1/2), the most negative contact normal y
 * in its stack under -0.2. Not lv.allowjump1/2, which Update computes at its
 * top, so after a frame they describe its start.
 */
function grounded(stack: Ported[]): number {
  let y = 0;
  for (const n of stack) if (n.y < y) y = n.y;
  return y < -0.2 ? 1 : 0;
}

/** True if the two bodies have a touching contact. */
function touching(a: Ported, b: Ported): boolean {
  for (let e = a.m_contactList; e; e = e.next) if (e.other === b && e.contact.m_manifoldCount > 0) return true;
  return false;
}

/** BFS value at the character's cell, 1 off the grid. */
function bfsAt(field: Float32Array, x: number, y: number): number {
  const r = Math.round(y);
  const c = Math.round(x);
  return r >= 0 && r < ROWS && c >= 0 && c < COLS ? field[r * COLS + c] : 1;
}

/** The two BFS fields the state reads distances from (encode.ts prepare). */
export interface Bfs { fire: Float32Array; water: Float32Array }

/**
 * The STATE_FLOATS numbers for one level, in STATE_NAMES order, written into
 * `out` (a Float32Array, so the values are the ones that cross the wire).
 *
 * `keys` is the 6-bit input the last frame ran with, captured by the caller
 * right after that frame, never re-read from the level's *_pressed flags,
 * which the browser's key handlers change between frames.
 */
export function readState(lv: Ported, host: Ported, table: Table, keys: number, hist: PartnerHistory, bfs: Bfs,
  out = new Float32Array(STATE_FLOATS)): Float32Array {
  const cl = lv.myContactListener;
  const p1 = lv.pers1.GetPosition();
  const v1 = lv.pers1.GetLinearVelocity();
  const p2 = lv.pers2.GetPosition();
  const v2 = lv.pers2.GetLinearVelocity();
  const { doors } = table;
  const pushers: Ported[] = lv.myPushers;
  // The game's own rule for a pressed button (Update: sunk more than PRESSED), and this character touching it.
  const sunk = (i: number): number => {
    const body: Ported = pushers[i]?.GetUserData();
    return body ? body.GetPosition().y - body.GetUserData().originy : 0;
  };
  const pressing = (me: Ported): number => {
    for (let i = 0; i < pushers.length; i++) if (sunk(i) > PRESSED && touching(me, pushers[i].GetUserData())) return i;
    return -1;
  };
  let k = 0;
  const put = (...v: number[]): void => { for (const x of v) out[k++] = x; };
  put(
    p1.x, p1.y, v1.x, v1.y, p2.x, p2.y, v2.x, v2.y,
    grounded(cl.contactStack1), grounded(cl.contactStack2),
    // Set by a jump and cleared once Up is up, both within the frame.
    lv.prohibjump1 ? 1 : 0, lv.prohibjump2 ? 1 : 0,
    cl.deadFire ? 1 : 0, cl.deadWater ? 1 : 0, cl.finish1, cl.finish2,
    (doors[0].currentFrame - 1) / (DOOR_OPEN - 1), (doors[1].currentFrame - 1) / (DOOR_OPEN - 1),
    cl.RedCount, cl.BlueCount, cl.GreenCount,
    lv.timecount, host.recuents > 0 ? 1 : 0, host.gameOvers > 0 ? 1 : 0,
    // The "ender" stairs clip is added in the frame both doors are open, only
    // on a win; Recuent fires when it finishes, 34 frames on.
    lv.getChildByName("ender") ? 1 : 0,
    ...[1, 2, 4, 8, 16, 32].map((bit) => (keys & bit ? 1 : 0)),
    bfsAt(bfs.fire, p1.x, p1.y), bfsAt(bfs.water, p2.x, p2.y),
    pressing(lv.pers1), pressing(lv.pers2),
  );
  const levers: Ported[] = lv.myLevers;
  for (let i = 0; i < LEVER_SLOTS; i++) {
    const j = levers[i];
    // +1 always means on: the game calls a lever on when its angle is on its
    // `onis` side. Clamped: a lever resting on its limit reads ~6% past it.
    const side = j && j.GetUserData().GetUserData().onis === "l" ? 1 : -1;
    put(j ? Math.max(-1, Math.min(1, side * j.GetJointAngle() / j.m_upperAngle)) : 0);
  }
  put(...table.leverLinks);
  for (let i = 0; i < PUSHER_SLOTS; i++) put(Math.min(1, Math.max(0, sunk(i) / PRESSED)));
  put(...table.pusherLinks);
  for (let i = 0; i < ENTITY_SLOTS; i++) {
    const e = table.ents[i];
    if (!e) {
      put(0, 0, 0, 0, 0, 0, 0, 0, 0);
      continue;
    }
    const p = e.body.GetPosition();
    const v = e.body.GetLinearVelocity();
    put(e.kind, p.x, p.y, e.body.GetAngle(), v.x, v.y, e.body.GetAngularVelocity(), e.w, e.h);
  }
  const fans: Ported[] = lv.myWinds;
  for (let i = 0; i < FAN_SLOTS; i++) {
    // Off fans too: a lever can switch one on. Their bounds never change.
    const w = fans[i];
    if (!w) {
      put(0, 0, 0, 0, 0, 0, 0);
      continue;
    }
    const [dx, dy] = WIND_PUSH[DYN_WIND[w.vertical]];
    put(w.lower.x, w.lower.y, w.upper.x, w.upper.y, dx, dy, w.on ? 1 : 0);
  }
  hist.write(out, k);
  return out;
}
