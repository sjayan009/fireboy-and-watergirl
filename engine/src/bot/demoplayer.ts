/**
 * Dev tool: plays a recorded joint-key sequence for BOTH characters in the live game, through the same
 * per-step hook Solo + AI uses. The sequence is Go-Explore's demo.json `frames`: the env runs the level's
 * first frame with no keys, then frames[i] for each frame after, so this does the same.
 */
import { applyInput } from "../net/hash.js";
import { FIREBOY, IdleBrain } from "./brain.js";
import { SoloBot } from "./runtime.js";
import type { Ported } from "../ported.js";

export class DemoPlayer extends SoloBot {
  private playing: Ported = null;
  private t = -1;

  constructor(private readonly frames: readonly number[]) {
    super(new IdleBrain(), FIREBOY);
  }

  /** Frames of the recording played so far in this level. */
  get played(): number { return Math.max(0, this.t); }

  override beforeStep(lv: Ported, _humanBits: number): void {
    if (lv !== this.playing) { this.playing = lv; this.t = -1; }
    if (lv.pause) return;
    applyInput(lv, this.t < 0 ? 0 : (this.frames[this.t] ?? 0));
    this.t++;
  }
}
