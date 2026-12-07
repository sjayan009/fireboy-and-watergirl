/**
 * Solo + AI, with no browser: the real `GameView.step` and `keyDown` run on a
 * view built without a canvas (the same trick app/test/progress-isolation.mjs
 * uses), over a real Game on adventure 1.
 *
 *  * the bot's brain drives the bot's character;
 *  * either key scheme drives the player's character, and the bot's
 *    character's keys never reach it;
 *  * P still pauses, and no decision is made while paused;
 *  * R on the game-over board resets the brain, with a clean `lastJoint`;
 *  * with no bot attached, the keys reach `Game.keyPressed` as before.
 */
import { Game } from "./game/game.js";
import { SoundBus } from "./flash/flash.js";
import { ShellInput } from "./game/shellinput.js";
import { GameHost } from "./net/gamehost.js";
import { GameView } from "./embed.js";
import { FIREBOY, IdleBrain, WATERGIRL, type BotBrain, type Side } from "./bot/brain.js";
import { HoldRightBrain, SoloBot, brainFor } from "./bot/runtime.js";
import type { Ported } from "./ported.js";

let failures = 0;
function check(what: string, got: unknown, want: unknown): void {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  if (!ok) failures++;
  console.log(`  ${ok ? "ok  " : "FAIL"} ${what}: ${JSON.stringify(got)}` +
              (ok ? "" : ` (expected ${JSON.stringify(want)})`));
}

/** A brain that remembers what it was told. */
class Spy implements BotBrain {
  resets = 0;
  joints: number[] = [];
  constructor(private bits = 0) {}
  reset(): void { this.resets++; this.joints = []; }
  decide(_lv: Ported, lastJoint: number): number { this.joints.push(lastJoint); return this.bits; }
}

/** A GameView over a fresh adventure 1, minus the canvas, the loop and the art. */
function view(bot: SoloBot | null, onLocalAttempt: ((a: unknown) => void) | null = null): Ported {
  const game: Ported = new (Game as Ported)();
  new GameHost(game).start("adventure", 1);
  const v: Ported = Object.create(GameView.prototype);
  Object.assign(v, {
    game, shell: new ShellInput(game, game.stage), held: new Set<string>(), inputEnabled: true,
    visuals: { inputChanged() {} }, session: null, watching: false, frame: 0, captureVisuals() {},
    soloBot: null, onLocalAttempt, recLevel: null, recMode: "", recNum: 0, recBits: [], recBot: false,
  });
  v.setSoloBot(bot);
  return v;
}
const key = (k: string) => ({ key: k, repeat: false, defaultPrevented: false, target: null, preventDefault() {} });
const step = (v: Ported, n = 1) => { for (let i = 0; i < n; i++) { v.step(); SoundBus.drain(); } };
const xs = (v: Ported): [number, number] => [v.level.pers1.GetPosition().x, v.level.pers2.GetPosition().x];
/** Step until `moved` holds, up to `limit` frames; how many it took, or -1. */
function until(v: Ported, moved: () => boolean, limit = 60): number {
  for (let i = 1; i <= limit; i++) { step(v); if (moved()) return i; }
  return -1;
}

console.log("brains by policy name");
check("hold-right is registered", brainFor("hold-right") instanceof HoldRightBrain, true);
check("an unregistered name stands still", brainFor("no-such-brain") instanceof IdleBrain, true);
check("and so does an Object.prototype name", brainFor("toString") instanceof IdleBrain, true);

for (const side of [WATERGIRL, FIREBOY] as Side[]) {
  const name = side === WATERGIRL ? "Watergirl" : "Fireboy";
  const b = side, h = 1 - side;
  console.log(`\nthe bot plays ${name}`);
  {
    const v = view(new SoloBot(new HoldRightBrain(), side));
    step(v, 30);
    const start = xs(v);
    const took = until(v, () => xs(v)[b] > start[b] + 0.6);
    check("its brain moves its character right", took > 0, true);
    check("and the player's character stays put", Math.abs(xs(v)[h] - start[h]) < 0.01, true);
  }
  for (const k of ["ArrowRight", "d"]) {
    const v = view(new SoloBot(new IdleBrain(), side));
    step(v, 30);
    const start = xs(v);
    v.keyDown(key(k));
    const took = until(v, () => xs(v)[h] > start[h] + 0.6);
    v.keyUp(key(k));
    check(`${k} moves the player's character`, took > 0, true);
    check(`${k} leaves the bot's character where it was`, Math.abs(xs(v)[b] - start[b]) < 0.01, true);
  }
  {
    const v = view(new SoloBot(new IdleBrain(), side));
    step(v, 30);
    // The bot's own key, pressed between two steps: no flag of its character is set.
    v.keyDown(key(side === WATERGIRL ? "d" : "ArrowRight"));
    const lv = v.level;
    check("the bot's key writes nothing between steps", side === WATERGIRL ? lv.r_pressed2 : lv.r_pressed, false);
    step(v);
    check("and the step gives it to the player", side === WATERGIRL ? lv.r_pressed : lv.r_pressed2, true);
  }
}

console.log("\npause, death and R");
{
  const spy = new Spy(2);
  const bot = new SoloBot(spy, WATERGIRL);
  const v = view(bot);
  step(v, 10);
  check("one reset before the first decision", spy.resets, 1);
  check("the first decision sees the first frame, nothing held", spy.joints[0], 0);
  v.keyDown(key("ArrowRight"));
  step(v, 2);
  check("lastJoint is the frame that ran (Fireboy right + Watergirl right)", spy.joints.at(-1), 2 | 16);
  v.keyUp(key("ArrowRight"));

  v.keyDown(key("p"));
  v.keyUp(key("p"));
  check("P pauses in bot mode", until(v, () => v.level.pause === true) > 0, true);
  const before = bot.decided;
  step(v, 30);
  check("no decision while paused", bot.decided, before);
  v.keyDown(key("p"));
  v.keyUp(key("p"));
  check("P resumes", until(v, () => v.level.pause === false, 90) > 0, true);
  step(v, 2);
  check("and the bot decides again", bot.decided > before, true);

  v.level.myContactListener.deadFire = true;
  step(v, 80);
  check("death brings the game-over board", v.game.children.some((c: Ported) => c.symbol === "GameOvero"), true);
  const dead = bot.decided;
  step(v, 10);
  check("and the bot is still while it is up", bot.decided, dead);
  const old = v.level;
  v.keyDown(key("r"));
  v.keyUp(key("r"));
  step(v);
  check("R builds a new level", v.level !== old, true);
  check("which resets the brain", spy.resets, 2);
  check("the level's first frame asks the brain nothing", spy.joints, []);
  step(v);
  check("then it decides from that frame, with a clean lastJoint", spy.joints, [0]);
}

console.log("\nrecordings (#/contribute): a bot-driven attempt is never handed over");
{
  // Ends the attempt in progress, as leaving or rebuilding the level does.
  const attempts = (bot: SoloBot | null, play: (v: Ported) => void): number => {
    const got: unknown[] = [];
    const v = view(bot, (a) => got.push(a));
    play(v);
    v.finishAttempt();
    return got.length;
  };
  check("two players: the attempt is recorded", attempts(null, (v) => step(v, 60)), 1);
  check("the bot from the start: nothing", attempts(new SoloBot(new IdleBrain(), WATERGIRL), (v) => step(v, 60)), 0);
  check("the bot attached mid-level: nothing", attempts(null, (v) => {
    step(v, 30); v.setSoloBot(new SoloBot(new IdleBrain(), WATERGIRL)); step(v, 30);
  }), 0);
  check("the bot detached mid-level: nothing", attempts(new SoloBot(new IdleBrain(), WATERGIRL), (v) => {
    step(v, 30); v.setSoloBot(null); step(v, 30);
  }), 0);
  check("and the next attempt without it is recorded", attempts(new SoloBot(new IdleBrain(), WATERGIRL), (v) => {
    step(v, 30); v.setSoloBot(null); step(v, 30); v.finishAttempt(); step(v, 60);
  }), 1);
}

console.log("\nno bot: two players on one keyboard, unchanged");
{
  const v = view(null);
  step(v, 30);
  v.keyDown(key("d"));
  check("D reaches Game.keyPressed at once", v.level.r_pressed2, true);
  check("and nothing else", v.level.r_pressed, false);
  v.keyUp(key("d"));
  check("its release too", v.level.r_pressed2, false);
}

console.log("\n" + (failures === 0 ? "SOLO BOT TEST PASSED" : `SOLO BOT TEST FAILED (${failures})`));
process.exit(failures === 0 ? 0 : 1);
