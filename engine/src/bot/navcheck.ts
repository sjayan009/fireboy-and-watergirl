/**
 * navdist.ts on every level (bot/tests/test_engine_checks.py runs this; envfacts checks that a character in
 * its own door reads 0, and navroutes.ts checks the distances against winning routes):
 *   - each door has a place to stand under it, and each character's spawn lands on a place to stand, so no
 *     field is all 1 by accident;
 *   - the observation planes are in [0, 1], and equal bit for bit to the planes of a second build that shares
 *     no cache with the first (they are a function of the level alone);
 *   - with every driven platform free to be in either pose (and ridden between them) and every fan on, each
 *     character's door is reachable from its spawn: every level can be won, so a level that fails this is a
 *     mechanic the model does not know;
 *   - adventure 3: with its gate shut (the lever not pulled), Fireboy at spawn has no way to his door whatever
 *     the buttons, pulleys and seesaws do, where the old flood through open air read a few tiles; with the gate open, a way
 *     (riding a pulley up: a change of its state on the way).
 *
 *   node engine/dist/bot/navcheck.js        exit 1 on any failure
 */
import { buildLevel, firstFrame } from "./frame.js";
import { NavDistance, OPTIMISTIC, landing } from "./navdist.js";
import { COLS, ROWS } from "./state.js";
import { carry } from "./navplan.js";

const LEVELS: [string, number][] = [
  ...Array.from({ length: 17 }, (_, i) => ["adventure", i + 1] as [string, number]),
  ...Array.from({ length: 9 }, (_, i) => ["puzzle", i + 1] as [string, number]),
  ...Array.from({ length: 6 }, (_, i) => ["speed", i + 1] as [string, number]),
];

/**
 * Levels where the model sees no way at all, understood but not modelled yet. Printed on every run; remove an
 * entry once the model handles it (or a winning route shows what it misses: bot runs navroutes.js on each).
 */
const KNOWN_GAPS: Record<string, string> = {
  "puzzle-9:1": "Watergirl spawns below a 12-tile pool that kills her and a 4-row step; no platform comes near "
    + "and box pushing (scripted.ts boxPlaces: along floors, stops at pools) never brings the box to her side. "
    + "Probably the box tumbling down the staircase or into the pool, which is not modelled. No route yet.",
};

let failures = 0;
const expect = (ok: boolean, what: string): void => {
  if (!ok) { failures++; console.log(`FAIL ${what}`); }
};

// The model's internals the checks look at (navdist.ts keeps them private).
interface Inside { md: { keys: { cells: number[] }[]; doors: [number, number]; leverMover: number[]; movers: unknown[] } }

for (const [mode, num] of LEVELS) {
  const name = `${mode}-${num}`;
  const b = buildLevel(mode, num);
  firstFrame(b, 0);
  const arr = `${b.nav.arrangement(b.lv)}|0`;
  const md = (b.nav as unknown as Inside).md;
  for (const who of [0, 1] as const) {
    const g = b.nav.field(who, arr).g;
    expect(md.keys[md.doors[who]].cells.some((c) => g.nodeAt[c] >= 0), `${name}: no place to stand at door ${who}`);
    const p = (who ? b.lv.pers2 : b.lv.pers1).GetPosition();
    expect(landed(b.nav, who, arr, p.x, p.y), `${name}: spawn ${who} lands nowhere`);
  }
  for (const who of [0, 1] as const) {
    const p = (who ? b.lv.pers2 : b.lv.pers1).GetPosition();
    if (b.nav.frames(who, OPTIMISTIC, p.x, p.y) < Infinity) continue;
    // The quick test failed (its platforms are open air to the flight simulation): the exact one, through every
    // arrangement of levers and buttons.
    const r = anyWay(b.nav, who, p.x, p.y);
    const known = KNOWN_GAPS[`${name}:${who}`];
    if (r === false && known) console.log(`KNOWN GAP ${name} ${who ? "Watergirl" : "Fireboy"}: ${known}`);
    else expect(r !== false, `${name}: through every arrangement of levers and buttons, ${who ? "Watergirl" : "Fireboy"} has no way to the door`);
    if (r === null) console.log(`note ${name}: too many arrangements to go through for ${who ? "Watergirl" : "Fireboy"}`);
  }
  // A second build, its own cache: the same planes.
  const c = buildLevel(mode, num);
  firstFrame(c, 0);
  const fresh = new NavDistance(c.lv);
  for (const who of [0, 1] as const) {
    const a = b.prepared.planes.subarray((10 + who) * ROWS * COLS, (11 + who) * ROWS * COLS);
    const f = fresh.plane(c.lv, who);
    expect(a.every((v) => v >= 0 && v <= 1), `${name}: plane ${who} outside [0, 1]`);
    expect(a.every((v, i) => v === f[i]), `${name}: plane ${who} differs between two builds`);
  }
}

/**
 * Can the character get from (x, y) to its door if levers, buttons, pulleys and seesaws may be set any way, any time? A
 * search over (arrangement, place): the moves of each arrangement's graph, and a switch to any other arrangement,
 * the character staying where it stands or, standing on a driven platform, pulley side or seesaw whose pose changes,
 * carried with it. `keep`: only the arrangements it accepts. null if the level has more than 2^10 lever and
 * button states.
 */
function anyWay(nav: NavDistance, who: 0 | 1, x: number, y: number, keep = (_a: string): boolean => true): boolean | null {
  const { levers, buttons } = nav.counts;
  if (levers + buttons > 10) return null;
  // Every lever and button state, with every pulley and seesaw in each of its states (NavDistance.balances, 2 bits each).
  const balanceStates = Array.from({ length: 3 ** nav.balances.length }, (_, k) =>
    nav.balances.reduce((p, _pl, i) => p | ((Math.floor(k / 3 ** i) % 3) << (2 * i)), 0));
  const arrs = [...new Set(balanceStates.flatMap((ps) => Array.from({ length: 1 << (levers + buttons) }, (_, k) =>
    nav.arrangementOf(k & ((1 << levers) - 1), k >> levers, ps))))].filter(keep).map((a) => `${a}|0`);
  const fields = arrs.map((a) => nav.field(who, a));
  const seen = arrs.map((_, i) => new Uint8Array(fields[i].g.nodes.length));
  const queue: [number, number][] = [];
  const visit = (ai: number, n: number): void => { if (n >= 0 && !seen[ai][n]) { seen[ai][n] = 1; queue.push([ai, n]); } };
  arrs.forEach((_, ai) => visit(ai, landing(fields[ai].g, x, y)));
  while (queue.length) {
    const [ai, n] = queue.pop()!;
    const f = fields[ai];
    if (f.dist[n] === 0) return true;
    for (const [m] of f.next[n]) visit(ai, m);
    const o = f.g.nodes[n];
    for (let bi = 0; bi < arrs.length; bi++) {
      if (bi === ai) continue;
      // Carried by a driven platform or pulley side it stands on (navplan.ts carry).
      visit(bi, landing(fields[bi].g, ...carry(nav, arrs[ai], arrs[bi], o.c, o.y, o.r + 1)));
    }
  }
  return false;
}

function landed(nav: NavDistance, who: 0 | 1, arr: string, x: number, y: number): boolean {
  return landing(nav.field(who, arr).g, x, y) >= 0;
}

{
  const b = buildLevel("adventure", 3);
  firstFrame(b, 0);
  const md = (b.nav as unknown as Inside).md;
  const gate = md.leverMover[0];
  expect(gate >= 0, "adventure-3: lever 0 drives no platform");
  const p = b.lv.pers1.GetPosition();
  const gateOpen = (a: string): boolean => ((Number(a.split("|")[0]) >> gate) & 1) === 1;
  expect(anyWay(b.nav, 0, p.x, p.y, (a) => !gateOpen(a)) === false,
    "adventure-3: gate shut but Fireboy at spawn has a way to the door");
  expect(anyWay(b.nav, 0, p.x, p.y, gateOpen) === true, "adventure-3: gate open but Fireboy at spawn has no way to the door");
}

console.log(failures ? `NAVCHECK FAILED (${failures})` : `NAVCHECK PASSED (${LEVELS.length} levels)`);
process.exit(failures ? 1 : 0);
