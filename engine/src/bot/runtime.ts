/**
 * The partner bot in the browser: Local Play -> Solo + AI.
 *
 * `GameView.step` calls `beforeStep` right before each solo step, and that one
 * call writes the whole frame's input: the player's three bits to the player's
 * character and the brain's three bits to the bot's, through `applyInput`, the
 * same writer the netcode uses. The view stops forwarding movement keys into
 * `Game.keyPressed` while a bot is attached, so nothing else writes those six
 * flags between steps except a release (blur, `clearInput`), and the next
 * `beforeStep` writes them again -- which is all "re-send after a blur" needs.
 *
 * - A new level object (a map pick, R on the game-over board, Retry on the
 *   pause tray: every path ends in `Game.StartGame`, which builds a new
 *   `level`) resets the brain before its first decision.
 * - While `lv.pause` is true (the pause tray, a death, a win) nothing is
 *   written and the brain is not asked: the game owns the flags then, and any
 *   key clears them (`game.ts` keyPressed).
 */
import { applyInput } from "../net/hash.js";
import { toJoint, type BotBrain, type Side } from "./brain.js";
import type { Ported } from "../ported.js";

/** The brains a build can name with `FBWG_SOLO_AI_POLICY` live in brains.ts, shared with the env server. */
export { BRAINS, HoldRightBrain, brainFor } from "./brains.js";

export class SoloBot {
  /** Decisions made. None are made while the level is paused. */
  decided = 0;
  /** The level the brain was last reset for. */
  private level: Ported = null;
  /** The joint six bits the previous frame ran with. */
  private lastJoint = 0;

  constructor(private readonly brain: BotBrain, readonly side: Side) {}

  /** The player's character: whichever one the bot is not. */
  get human(): Side { return (1 - this.side) as Side; }

  onLevelStart(lv: Ported): void {
    this.level = lv;
    this.lastJoint = 0;
    this.brain.reset(lv, this.side);
  }

  /**
   * Write this frame's six flags: `humanBits` (one character's three bits,
   * from either key scheme) for the player and the brain's for the bot.
   *
   * What is written here is exactly what the step runs with, since nothing
   * runs between this call and the step, so it is recorded as the next
   * decision's `lastJoint` without reading the flags back.
   */
  beforeStep(lv: Ported, humanBits: number): void {
    const first = lv !== this.level;
    if (first) this.onLevelStart(lv);
    if (lv.pause) return;
    // The level's first frame runs the player's keys alone, as the env trains
    // it (`reset(..., first)`): the brain never sees the constructor's state,
    // which no frame of play shows, and decides from the state after it.
    if (first) { this.lastJoint = toJoint(this.human, humanBits); applyInput(lv, this.lastJoint); return; }
    const own = this.brain.decide(lv, this.lastJoint);
    this.decided++;
    this.lastJoint = toJoint(this.human, humanBits) | toJoint(this.side, own);
    applyInput(lv, this.lastJoint);
  }
}
