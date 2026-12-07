/**
 * A Local Play recording (`GameView.onLocalAttempt`) replays exactly.
 *
 * Plays a level the way the local loop does -- key flags written between
 * frames, as the keyboard handlers write them, and a pause in the middle --
 * keeping one byte per unpaused frame as `GameView.record` does. Then replays
 * those bytes through `applyInput` on a fresh build, one frame each, and
 * checks the level ends on the same hash. A recording that did not would be
 * useless for training: the states are rebuilt from the keys.
 */
import { Game, resetClock, tickClock } from "./game/game.js";
import { advanceTree, enterFrameTree } from "./flash/flash.js";
import { GameHost } from "./net/gamehost.js";
import { applyInput } from "./net/hash.js";
import { attemptHash } from "./attempthash.js";
import type { Ported } from "./ported.js";

function frame(game: Ported): void {
  tickClock();
  advanceTree(game);
  enterFrameTree(game);
}

function fresh(mode: string, num: number): Ported {
  resetClock();
  const game: Ported = new (Game as Ported)();
  new GameHost(game).start(mode, num);
  return game;
}

let seed = 7;
const rand = () => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff);

// While both are still alive: unpausing a level the game paused itself (a death) is not a thing a player can do.
const PAUSE_AT = 100;
let bad = 0;
for (const [mode, num] of [["adventure", 1], ["puzzle", 3], ["speed", 2]] as const) {
  const game = fresh(mode, num);
  const lv = game.m_level;
  const rec: number[] = [];
  let keys = 0;
  for (let f = 0; f < 900; f++) {
    if (f % 9 === 0) keys = Math.floor(rand() * 64);
    // The pause tray for 80 frames; the game also pauses itself on a death or a win, and that stays.
    if (f === PAUSE_AT) lv.pause = true;
    if (f === PAUSE_AT + 80) lv.pause = false;
    // Between frames, as the handlers would; a paused level ignores the keyboard.
    applyInput(lv, lv.pause ? 0 : keys);
    if (!lv.pause) rec.push(keys);
    frame(game);
  }
  lv.pause = true; // and left from the pause tray, as most attempts that are not won or lost are
  const want = attemptHash(lv);

  const again = fresh(mode, num);
  for (const b of rec) {
    applyInput(again.m_level, b);
    frame(again);
  }
  const got = attemptHash(again.m_level);
  const ok = got === want;
  if (!ok) bad++;
  console.log(`  ${mode}-${num}: ${rec.length} frames recorded, replay ${got} ${ok ? "ok" : `EXPECTED ${want}`}`);
}
if (bad) {
  console.error(`recordtest: ${bad} recording(s) did not replay`);
  process.exit(1);
}
console.log("recordtest: ok");
