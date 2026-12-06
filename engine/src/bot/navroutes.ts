/**
 * navdist.ts against winning routes: a route is proof of the way it takes, so wherever it shows a character
 * getting to its door without the levers and buttons changing again, the distance must not read "no way" (1).
 *
 * Per route (a demo.json from bot/goexplore.py: per-frame joint bits "frames", the level from "level" or else the
 * folder it is in) and character:
 * replay it as the env does; take the frame the character enters its door (finish1 Fireboy, finish2 Watergirl);
 * every frame before that, on the ground, after the last change of arrangement before it, must read under 1
 * (a violation otherwise), and the door frame itself must read 0. The same holds inside every stretch of frames
 * with one arrangement, door or not: a frame on the ground before the stretch's last frame that reads under 1
 * must read under 1 too (the route walked from one to the other with nothing changed). Also reported: how many
 * frames were checked and the median of distance frames / frames the route still took (how tight the estimate
 * is, on the door stretch).
 *
 *   node engine/dist/bot/navroutes.js <demo.json> [...]     prints one JSON line per route; exit 1 on a violation
 */
import { readFileSync } from "node:fs";
import { basename, dirname } from "node:path";
import { buildLevel, firstFrame, frame } from "./frame.js";
import { PartnerHistory, STATE_NAMES, readState } from "./state.js";

const at = (n: string): number => STATE_NAMES.indexOf(n);
const WHO = ["fire", "water"] as const;

export interface RouteCheck {
  level: string; frames: number;
  fire: CharCheck; water: CharCheck;
}
interface CharCheck { door: number; checked: number; violations: number[]; atDoor: number; ratio: number | null }

export function checkRoute(level: string, bits: number[]): RouteCheck {
  const [mode, num] = [level.slice(0, level.lastIndexOf("-")), Number(level.slice(level.lastIndexOf("-") + 1))];
  const b = buildLevel(mode, num);
  firstFrame(b, 0);
  const rows: { s: Float32Array; arr: string; d: [number, number] }[] = [];
  const hist = new PartnerHistory();
  const record = (keys: number): void => {
    const s = readState(b.lv, b.host, b.table, keys, hist, b.nav);
    const arr = b.nav.key0(b.nav.arrangement(b.lv), b.table);
    const d = ([0, 1] as const).map((w) => b.nav.framesAt(b.lv, b.table, w, s[at(`${WHO[w]}_x`)], s[at(`${WHO[w]}_y`)])) as [number, number];
    rows.push({ s, arr, d });
  };
  record(0);
  for (const k of bits) { frame(b.lv, k); record(k); }
  const out = { level, frames: bits.length } as RouteCheck;
  ([0, 1] as const).forEach((w) => {
    const fin = at(w ? "finish2" : "finish1"), gr = at(`${WHO[w]}_grounded`), bf = at(`${WHO[w]}_bfs`);
    let door = rows.findIndex((r) => r.s[fin] > 0);
    if (door < 0) door = rows.length - 1;
    let from = door;
    while (from > 0 && rows[from - 1].arr === rows[door].arr) from--;
    const violations: number[] = [];
    const ratios: number[] = [];
    let checked = 0;
    for (let t = from; t < door; t++) {
      if (!(rows[t].s[gr] > 0)) continue;
      checked++;
      if (!(rows[t].s[bf] < 1)) violations.push(t);
      else ratios.push(rows[t].d[w] / (door - t));
    }
    // Every earlier stretch with one arrangement: up to its last frame on the ground that reads under 1.
    for (let s = 0; s < from;) {
      let e = s;
      while (e + 1 < from && rows[e + 1].arr === rows[s].arr) e++;
      let last = -1;
      for (let t = e; t >= s && last < 0; t--) if (rows[t].s[gr] > 0 && rows[t].s[bf] < 1) last = t;
      for (let t = s; t < last; t++) {
        if (!(rows[t].s[gr] > 0)) continue;
        checked++;
        if (!(rows[t].s[bf] < 1)) violations.push(t);
      }
      s = e + 1;
    }
    violations.sort((x, y) => x - y);
    ratios.sort((x, y) => x - y);
    out[WHO[w]] = { door, checked, violations, atDoor: rows[door].s[bf], ratio: ratios.length ? Number(ratios[ratios.length >> 1].toFixed(3)) : null };
  });
  return out;
}

if (process.argv[1]?.endsWith("navroutes.js")) {
  let bad = false;
  for (const p of process.argv.slice(2)) {
    const j = JSON.parse(readFileSync(p, "utf8")) as { level?: string; frames: number[] };
    // Older demo.json files name no level: their folder does (<goexplore>/<level>/demo.json).
    const r = checkRoute(j.level ?? basename(dirname(p)), j.frames);
    for (const w of WHO) if (r[w].violations.length || r[w].atDoor !== 0) bad = true;
    console.log(JSON.stringify({ ...r, fire: { ...r.fire, violations: r.fire.violations.length, firstViolation: r.fire.violations[0] }, water: { ...r.water, violations: r.water.violations.length, firstViolation: r.water.violations[0] } }));
  }
  process.exit(bad ? 1 : 0);
}
