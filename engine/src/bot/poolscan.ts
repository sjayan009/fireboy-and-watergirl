/**
 * Pool-edge scan: every frame of a route, is either character overlapping a pool deadly to it while alive? Prints
 * each such stretch with how deep the feet went past the liquid's surface, so an edge touch (legal: the game kills
 * on its liquid sensor, not the pool's rim) is told apart from standing in it (a bug, if it ever shows).
 *
 *   node engine/dist/bot/poolscan.js <level> <route.json>   (route: {frames} or {route}, keys after the first frame)
 */
import { readFileSync } from "node:fs";
import { buildLevel, firstFrame, frame } from "./frame.js";
import { DEATH } from "./nav.js";
import { PartnerHistory, STATE_FLOATS, STATE_NAMES, COLS, ROWS, readState } from "./state.js";

const HALF_W = 0.35, FEET = 0.8;  // the character's half width and centre-to-feet, in tiles
const SURFACE = 0.4;              // the liquid's top within its cell (navdist/mapviz draw it there)

export function scan(level: string, keys: number[]): { frames: number; touches: { who: string; from: number; to: number; depth: number; cell: string }[]; died: boolean } {
  const [m, n] = level.split("-");
  const b = buildLevel(m, Number(n));
  firstFrame(b, 0);
  const I = Object.fromEntries(STATE_NAMES.map((k, i) => [k, i]));
  const st = new Float32Array(STATE_FLOATS);
  const cells = [b.nav.field(0, `${b.nav.arrangement(b.lv)}|0`).g.g, b.nav.field(1, `${b.nav.arrangement(b.lv)}|0`).g.g];
  const touches: { who: string; from: number; to: number; depth: number; cell: string }[] = [];
  const open: ({ who: string; from: number; to: number; depth: number; cell: string } | null)[] = [null, null];
  let died = false;
  keys.forEach((k, t) => {
    frame(b.lv, k);
    readState(b.lv, b.host, b.table, k, new PartnerHistory(), b.nav, st);
    if (st[I.dead_fire] || st[I.dead_water]) died = true;
    for (const who of [0, 1] as const) {
      const p = (who ? b.lv.pers2 : b.lv.pers1).GetPosition();
      let depth = -1, at = "";
      for (let c = Math.floor(p.x - HALF_W + 0.5); c <= Math.floor(p.x + HALF_W + 0.5); c++) {
        for (let r = Math.floor(p.y + 0.5); r <= Math.floor(p.y + FEET + 0.5); r++) {
          if (c < 0 || c >= COLS || r < 0 || r >= ROWS || cells[who][r * COLS + c] !== DEATH) continue;
          const d = p.y + FEET - (r - 0.5 + SURFACE);  // feet below the liquid's top (cell r spans r-0.5..r+0.5)
          if (d > depth) { depth = d; at = `(${c},${r})`; }
        }
      }
      const name = who ? "water" : "fire";
      if (depth > -0.05) {
        if (open[who]) { open[who]!.to = t; open[who]!.depth = Math.max(open[who]!.depth, depth); }
        else open[who] = { who: name, from: t, to: t, depth, cell: at };
      } else if (open[who]) { touches.push(open[who]!); open[who] = null; }
    }
    if (st[I.won]) return;
  });
  for (const o of open) if (o) touches.push(o);
  return { frames: keys.length, touches, died };
}

if (process.argv[1]?.endsWith("poolscan.js")) {
  const j = JSON.parse(readFileSync(process.argv[3], "utf8"));
  const r = scan(process.argv[2], j.frames ?? j.route);
  console.log(`${process.argv[2]}: ${r.frames} frames, died ${r.died}, ${r.touches.length} stretches overlapping a deadly pool`);
  for (const t of r.touches) console.log(`  ${t.who} frames ${t.from}-${t.to} (${((t.from) / 26).toFixed(1)} s) at ${t.cell}: feet up to ${t.depth.toFixed(2)} tiles below the surface`);
}
