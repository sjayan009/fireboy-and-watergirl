/**
 * What a level finished with the Solo + AI bot may change in the save.
 *
 * The owner's rule: a bot-helped finish opens the adjacent levels and records
 * no medal and no best time. `Recuent` (game.ts) writes all three into the
 * game's save, so the play screen runs every confirmed snapshot through this
 * while a bot is attached and writes the result back into the game, so the
 * map shows no medal from the bot either.
 *
 * `confirmed` is the save before the run, `played` what the game holds now.
 * Only a node going from locked (-1) to open is taken, and it is taken as open
 * and unplayed (0); everything else, the played node included, stays as it was.
 */
import type { ProgressArrays } from "./outbox.js";

export function botFiltered(confirmed: ProgressArrays, played: ProgressArrays): ProgressArrays {
  return {
    stats: confirmed.stats.map((was, i) => was === -1 && played.stats[i] >= 0 ? 0 : was),
    times: confirmed.times.slice(),
    timesString: confirmed.timesString.slice(),
  };
}
