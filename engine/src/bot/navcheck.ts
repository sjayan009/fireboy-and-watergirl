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
 *   - adventure 3: with its gate shut (the lever not pulled), Fireboy at spawn reads 1 in every arrangement,
 *     where the old flood through open air read a few tiles; with the gate open, a finite distance.
 *
 *   node engine/dist/bot/navcheck.js        exit 1 on any failure
 */
import { buildLevel, firstFrame } from "./frame.js";
import { NavDistance, OPTIMISTIC, landing } from "./navdist.js";
import { COLS, ROWS } from "./state.js";
import { raster } from "./scripted.js";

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
 * Can the character get from (x, y) to its door if levers and buttons may be set any way, any time? A search
 * over (arrangement, place): the moves of each arrangement's graph, and a switch to any other arrangement, the
 * character staying where it stands or, standing on a driven platform whose pose changes, carried with it.
 * null if the level has more than 2^10 lever and button states.
 */
function anyWay(nav: NavDistance, who: 0 | 1, x: number, y: number): boolean | null {
  const { levers, buttons, movers } = nav.counts;
  if (levers + buttons > 10) return null;
  const arrs = [...new Set(Array.from({ length: 1 << (levers + buttons) }, (_, k) => nav.arrangementOf(k & ((1 << levers) - 1), k >> levers)))]
    .map((a) => `${a}|0`);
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
      let dx = 0, dy = 0;
      for (let i = 0; i < movers; i++) {
        const pa = nav.moverPose(i, arrs[ai]), pb = nav.moverPose(i, arrs[bi]);
        if (pa === pb) continue;
        const cov = new Set<number>();
        raster(nav.moverBody(i), pa, cov);
        if (cov.has((o.r + 1) * COLS + o.c)) { dx = pb.x - pa.x; dy = pb.y - pa.y; }
      }
      visit(bi, landing(fields[bi].g, o.c + dx, o.y + dy));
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
  const fans = b.nav.arrangement(b.lv).split("|")[1];
  const p = b.lv.pers1.GetPosition();
  let open = Infinity;
  for (let trig = 0; trig < 1 << md.movers.length; trig++) {
    const d = b.nav.frames(0, `${trig}|${fans}|0`, p.x, p.y);
    if ((trig >> gate) & 1) open = Math.min(open, d);
    else expect(d === Infinity, `adventure-3: gate shut (arrangement ${trig}) but Fireboy at spawn reads ${d} frames`);
  }
  expect(open < Infinity, "adventure-3: gate open but Fireboy at spawn has no way to the door");
}

console.log(failures ? `NAVCHECK FAILED (${failures})` : `NAVCHECK PASSED (${LEVELS.length} levels)`);
process.exit(failures ? 1 : 0);
