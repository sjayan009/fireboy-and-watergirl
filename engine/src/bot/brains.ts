/**
 * Every brain by name: the one registry the browser runtime (runtime.ts,
 * FBWG_SOLO_AI_POLICY) and the env server (OP_RESET's `partner` and `bot`
 * bytes) both read. Browser-safe: no Node imports.
 *
 * On the wire a brain is its index in BRAIN_IDS plus one; 0 means Python
 * sends that character's bits itself. Append new brains at the end so old ids
 * keep their meaning.
 */
import { type BotBrain, IdleBrain } from "./brain.js";
import { ScriptedBrain, type ScriptedOptions } from "./scripted.js";

/** Holds right every frame. A probe that shows the bot's keys reach its character. */
export class HoldRightBrain implements BotBrain {
  reset(): void {}
  decide(): number { return 2; }
}

/**
 * The constrained partner styles (scripted brains with human-like limits),
 * for training and evaluating learned bots; never the shipped bot. Reaction
 * frames are sampled per episode: 4-10 frames is about 150-400 ms at 26 Hz.
 */
export const STYLES: Readonly<Record<string, ScriptedOptions>> = {
  "partner-quick": { reactionFrames: [4, 5], hesitation: 0.02, jumpJitter: 1, idleSpell: 0.0005, idleLength: [10, 20] },
  "partner-slow": { reactionFrames: [9, 10], hesitation: 0.05, jumpJitter: 2, idleSpell: 0.001, idleLength: [15, 30] },
  "partner-hesitant": { reactionFrames: [5, 7], hesitation: 0.3, jumpJitter: 1, idleSpell: 0.003, idleLength: [20, 50] },
  "partner-sloppy-jumper": { reactionFrames: [4, 6], hesitation: 0.03, jumpJitter: 4, idleSpell: 0.001, idleLength: [10, 20] },
  /** Held out: used only in eval, never for training or tuning. */
  "partner-heldout": { reactionFrames: [7, 8], hesitation: 0.12, jumpJitter: 2, idleSpell: 0.002, idleLength: [30, 70] },
};
export const HELDOUT_STYLES: readonly string[] = ["partner-heldout"];
export const TRAINING_STYLES: readonly string[] = Object.keys(STYLES).filter((s) => !HELDOUT_STYLES.includes(s));

/** Name -> a new brain; `seed` drives the styles' RNG (the plain brains ignore it). */
export const BRAINS: Readonly<Record<string, (seed?: number) => BotBrain>> = {
  idle: () => new IdleBrain(),
  "hold-right": () => new HoldRightBrain(),
  scripted: (seed = 0) => new ScriptedBrain({ seed }),
  ...Object.fromEntries(Object.entries(STYLES).map(([name, o]) => [name, (seed = 0) => new ScriptedBrain({ ...o, seed })])),
};

/** Wire order: brain id k is BRAIN_IDS[k - 1]. */
export const BRAIN_IDS: readonly string[] = Object.keys(BRAINS);

/** The brain a policy names; one that is not registered stands still. */
export function brainFor(policy: string, seed = 0): BotBrain {
  return (Object.hasOwn(BRAINS, policy) ? BRAINS[policy] : BRAINS.idle)(seed);
}

/** The brain a wire id names, or null for 0 or an unknown id. */
export function brainById(id: number, seed = 0): BotBrain | null {
  const name = BRAIN_IDS[id - 1];
  return id > 0 && name ? BRAINS[name](seed) : null;
}
