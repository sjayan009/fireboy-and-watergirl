/**
 * A survey of navdist.ts over all 32 levels (not a test): per level and character, the frames from spawn to its
 * door in the first-frame arrangement and in every arrangement of the driven platforms, nodes, and build time.
 *
 *   node engine/dist/bot/navsurvey.js
 */
import { buildLevel, firstFrame } from "./frame.js";
import { NavDistance } from "./navdist.js";

const LEVELS: [string, number][] = [
  ...Array.from({ length: 17 }, (_, i) => ["adventure", i + 1] as [string, number]),
  ...Array.from({ length: 9 }, (_, i) => ["puzzle", i + 1] as [string, number]),
  ...Array.from({ length: 6 }, (_, i) => ["speed", i + 1] as [string, number]),
];

for (const [mode, num] of LEVELS) {
  const b = buildLevel(mode, num);
  firstFrame(b, 0);
  const t0 = Date.now();
  const nav = new NavDistance(b.lv, b.key);
  const arr = nav.arrangement(b.lv);
  const p = [b.lv.pers1.GetPosition(), b.lv.pers2.GetPosition()];
  const spawn = ([0, 1] as const).map((w) => nav.frames(w, arr, p[w].x, p[w].y));
  const t1 = Date.now();
  const movers = (nav as unknown as { poses: unknown[] }).poses.length;
  const fanBits = arr.split("|")[1];
  const any = ([0, 1] as const).map((w) => {
    let best = Infinity;
    for (let trig = 0; trig < 1 << Math.min(movers, 6); trig++) best = Math.min(best, nav.frames(w, `${trig}|${fanBits}`, p[w].x, p[w].y));
    return best;
  });
  const t2 = Date.now();
  const nodes = ([0, 1] as const).map((w) => nav.field(w, arr).g.nodes.length);
  console.log(`${mode}-${num}\tmovers ${movers}\tnodes ${nodes.join(",")}\tspawn ${spawn.join(",")}\tbest-any ${any.join(",")}\tfirst ${t1 - t0}ms all ${t2 - t1}ms`);
}
