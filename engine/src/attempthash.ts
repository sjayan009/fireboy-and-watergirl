/**
 * The hash a Local Play recording ends on (`LocalAttempt.finalHash`):
 * `hashLevel` with the level's `pause` and `ended` flags cleared.
 *
 * Those two are not world state a replay can reproduce -- an attempt is often
 * left from the pause tray, and a replay never pauses -- while everything the
 * keys moved is. Anything that checks a recording hashes its replay this way.
 */
import { hashLevel } from "./net/hash.js";
import type { Ported } from "./ported.js";

export function attemptHash(lv: Ported): string {
  const { pause, ended } = lv;
  lv.pause = false;
  lv.ended = false;
  try {
    return hashLevel(lv);
  } finally {
    lv.pause = pause;
    lv.ended = ended;
  }
}
