/**
 * How the env builds and steps a level, exactly as the website does.
 *
 *   frame:  tickClock(); applyInput(lv, bits); advanceTree(lv); enterFrameTree(lv)
 *           -- embed.ts step and GameHost.step. No extra lv.Update(): the level
 *           registers Update as its ENTER_FRAME listener, so enterFrameTree
 *           already runs it, and LevelHost's second call steps the physics and
 *           timecount twice a frame.
 *   clock:  one module global (getClock/setClock) shared by every level in the
 *           process, which no snapshot reaches. Each level starts from clock 0
 *           and every env saves and restores its own around its frames.
 *   sound:  SoundBus.replaying is set while a frame runs, so nothing queues.
 *
 * envserver.ts, envfacts.ts and envlive.ts all step through here, so the
 * checks run the very code the server runs.
 */
import { level, getClock, tickClock, setClock } from "../game/game.js";
import { hostLevel } from "../game/headless.js";
import { advanceTree, enterFrameTree, SoundBus } from "../flash/flash.js";
import { applyInput } from "../net/hash.js";
import { Snapshot } from "../net/snapshot.js";
import type { Ported } from "../ported.js";
import { type LevelStatic, type Table, buildTable, levelStatic } from "./state.js";
import { type Prepared, prepare } from "./encode.js";
import { NavDistance } from "./navdist.js";

/** One simulation frame, silent, as the website runs it. */
export function frame(lv: Ported, bits: number): void {
  const was = SoundBus.replaying;
  SoundBus.replaying = true;
  tickClock();
  applyInput(lv, bits);
  advanceTree(lv);
  enterFrameTree(lv);
  SoundBus.replaying = was;
}

/** A built level, its snapshot before the first frame, and what never changes in it. */
export interface Built {
  key: string;
  lv: Ported;
  host: Ported;
  snap: Snapshot;
  /** The clock the snapshot goes with: every level starts from 0. */
  clock: number;
  table: Table;
  info: LevelStatic;
  prepared: Prepared;
  /** The distances to the doors the state reads (navdist.ts). */
  nav: NavDistance;
}

/**
 * Build a level and capture it before its first frame; every reset is a
 * restore plus firstFrame. A just-built level is not a state play ever shows
 * (levers at +-90 degrees, every fan on until the first Update), so the bot
 * never sees it. Throws if the level overflows any slot table.
 */
export function buildLevel(mode: string, num: number): Built {
  const key = `${mode}-${num}`;
  const lv: Ported = new (level as Ported)(mode, num);
  const host = hostLevel(lv);
  const table = buildTable(lv, key);
  const info = levelStatic(lv);
  const snap = new Snapshot().capture([host]);
  // The distances come from the level after its first frame (before it every fan reads on): run it here, build
  // them, and put the level back as captured.
  const clock = getClock();
  setClock(0);
  frame(lv, 0);
  const nav = new NavDistance(lv, key);
  const prepared = prepare(info, [nav.plane(lv, 0), nav.plane(lv, 1)]);
  snap.restore();
  setClock(clock);
  return { key, lv, host, snap, clock: 0, table, info, prepared, nav };
}

/**
 * Run the level's first frame with `keys`, on a level just built or just
 * restored from its snapshot: the human's keys, since on the website the bot
 * sends nothing in it. Leaves the global clock at the clock after that frame.
 */
export function firstFrame(b: Built, keys: number): void {
  setClock(b.clock);
  frame(b.lv, keys);
}
