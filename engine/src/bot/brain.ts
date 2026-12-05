/**
 * The one contract every partner-bot brain meets, so the same brain runs in
 * the headless env server (as the bot or as a training partner) and in the
 * browser under Local Play -> Solo + AI.
 *
 * Bits: left = 1, right = 2, up = 4 for one character. Joint bits put
 * Fireboy in bits 0-2 and Watergirl in bits 3-5 (`packInput`, net/hash.ts).
 */
import type { Ported } from "../ported.js";

export const FIREBOY = 0;
export const WATERGIRL = 1;
export type Side = typeof FIREBOY | typeof WATERGIRL;

/** The six actions per character: idle, left, right, up, left+up, right+up. */
export const ACTIONS = [0, 1, 2, 4, 5, 6] as const;

/** One character's three bits placed in the joint six-bit word. */
export const toJoint = (side: Side, own: number): number => (own & 7) << (side * 3);
/** One character's three bits taken out of the joint six-bit word. */
export const fromJoint = (side: Side, joint: number): number => (joint >> (side * 3)) & 7;

export interface BotBrain {
  /** Called on every level start, retry and env reset, before the first decision. */
  reset(lv: Ported, side: Side): void;
  /**
   * The bot's three bits for the next frame. `lastJoint` is the joint six
   * bits the previous frame actually ran with (captured right after the step,
   * never read back from the level's `*_pressed` flags).
   */
  decide(lv: Ported, lastJoint: number): number;
}

/** Stands still. The floor every brain must beat, and the runtime's safe default. */
export class IdleBrain implements BotBrain {
  reset(): void {}
  decide(): number { return 0; }
}
