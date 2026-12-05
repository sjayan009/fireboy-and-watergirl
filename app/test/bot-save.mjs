/** Solo + AI's save filter (app/src/botsave.ts), then the real finish sequence through it. No browser, no requests. */
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
import { MemorySave, setSaveStore } from '../../engine/dist/game/save.js';
import { Game } from '../../engine/dist/game/game.js';
import { GameHost } from '../../engine/dist/net/gamehost.js';
import { advanceTree, enterFrameTree, SoundBus } from '../../engine/dist/flash/flash.js';

const source = await readFile(new URL('../src/botsave.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { botFiltered } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

const save = () => {
  const stats = new Array(32).fill(-1), times = new Array(32).fill(0), timesString = new Array(32).fill('');
  stats[0] = 0; stats[9] = 2; times[9] = 55; timesString[9] = '00:55';
  return { stats, times, timesString };
};

// A first finish on node 1: medal, time and two unlocks in what the game wrote.
{
  const before = save(), played = save();
  played.stats[0] = 3; played.times[0] = 40; played.timesString[0] = '00:40';
  played.stats[1] = 0; played.stats[2] = 0;
  const kept = botFiltered(before, played);
  assert.equal(kept.stats[0], 0, 'the played node keeps no medal');
  assert.deepEqual([kept.times[0], kept.timesString[0]], [0, ''], 'and no time');
  assert.deepEqual(kept.stats.slice(1, 3), [0, 0], 'the adjacent nodes open');
  assert.deepEqual([kept.stats[9], kept.times[9], kept.timesString[9]], [2, 55, '00:55'], 'earlier progress is untouched');
  assert.equal(kept.stats.filter(s => s === -1).length, 28, 'nothing else opens');
  assert.equal(before.stats[0], 0, 'the inputs are not written to');
  assert.notEqual(kept.stats, before.stats, 'and the result is a copy');
}

// Replaying a node with a medal: a bot run can neither raise nor lower it, nor beat its time.
{
  const before = save(), played = save();
  played.stats[9] = 3; played.times[9] = 20; played.timesString[9] = '00:20';
  assert.deepEqual(botFiltered(before, played), before, 'the old medal and time stand');
}

// The real finish on adventure 1, filtered the way the play screen filters it.
setSaveStore(() => new MemorySave());
const game = new Game();
new GameHost(game).start('adventure', 1);
const confirmed = save();
Object.assign(game.The_cookie.data, save());
const frame = () => { advanceTree(game); enterFrameTree(game); SoundBus.drain(); Object.assign(game.The_cookie.data, botFiltered(confirmed, game.The_cookie.data)); };
for (let i = 0; i < 52; i++) frame();
for (let i = 0; i < 140; i++) { game.m_level.myContactListener.finish1 = 1; game.m_level.myContactListener.finish2 = 1; frame(); }
for (let i = 0; i < 45; i++) frame();
assert(game.children.some(c => c.symbol === 'Recuento'), 'the results board is up');
const data = game.The_cookie.data;
assert.deepEqual([data.stats[0], data.times[0], data.timesString[0]], [0, 0, ''], 'no medal and no time reach the game save');
assert.equal(data.stats[1], 0, 'and the next node is open');
assert.deepEqual([data.stats[9], data.timesString[9]], [2, '00:55'], 'with the earlier progress kept');
game.dispose();
console.log('PASS bot save filter: unlocks only, no medal or time, through the real finish sequence');
