/**
 * The map viewer's data and page: one self-contained HTML file (data inlined, opens from disk) showing, per level
 * and character, the navdist map against the real engine, and the routes found.
 *
 *  - cells: the character's own view of the level (walls, slopes, survivable and deadly pools);
 *  - places: navdist's standing places; hollow where the move compiler could not stand a character (a box or
 *    pulley top in a pose it is not in, or a spot the engine won't hold);
 *  - a clicked place: its map moves, green where the engine makes them too (bot/results/navcompile), red where
 *    only the map does, blue where only the engine does;
 *  - routes: both characters' paths, the old search's (bot/runs/search32, the referee) and the planner's
 *    (bot/results/macrosearch), with a time slider.
 *
 *   node engine/dist/bot/navviz.js [level,level] [out.html]   (default: every level with any data)
 */
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { buildLevel, firstFrame, frame } from "./frame.js";
import { COLS, ROWS } from "./state.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const NAV = join(HERE, "..", "..", "..");
const MAIN = join(NAV, "..", "ai-rl-bot");
const LEVELS = [...Array.from({ length: 17 }, (_, i) => `adventure-${i + 1}`),
  ...Array.from({ length: 9 }, (_, i) => `puzzle-${i + 1}`), ...Array.from({ length: 6 }, (_, i) => `speed-${i + 1}`)];

const readJson = (p: string): any => (existsSync(p) ? JSON.parse(readFileSync(p, "utf8")) : null);

/** The level's diamonds from its extracted grid: [kind ("rd" red, "bd" blue, "gd" green), column, row]. */
function gems(level: string): [string, number, number][] {
  const [m, n] = level.split("-");
  const grid = readJson(join(NAV, "extracted", "levels", `${m}-${n.padStart(2, "0")}.json`))?.grid ?? [];
  const out: [string, number, number][] = [];
  grid.forEach((row: unknown[], r: number) => row.forEach((v, c) => { if (typeof v === "string") out.push([v, c, r]); }));
  return out;
}

/**
 * Both characters' positions every 2 frames of a route (joint keys per frame after the first frame), and when each
 * diamond was taken: at each rise of a character's red / blue / green count, the nearest diamond of that colour
 * not yet taken, with the sample index it happened at.
 */
function trajectory(level: string, route: number[], gemList: [string, number, number][]):
  { fire: number[][]; water: number[][]; taken: [number, number][] } {
  const [m, n] = level.split("-");
  const b = buildLevel(m, Number(n));
  firstFrame(b, 0);
  const fire: number[][] = [], water: number[][] = [], taken: [number, number][] = [];
  const r2 = (v: number): number => Math.round(v * 100) / 100;
  const cl = b.lv.myContactListener;
  let last = { rd: cl.RedCount, bd: cl.BlueCount, gd: cl.GreenCount };
  const gone = new Set<number>();
  route.forEach((k, t) => {
    frame(b.lv, k);
    const p = b.lv.pers1.GetPosition(), q = b.lv.pers2.GetPosition();
    const now = { rd: cl.RedCount, bd: cl.BlueCount, gd: cl.GreenCount };
    for (const kind of ["rd", "bd", "gd"] as const) {
      for (let i = last[kind]; i < now[kind]; i++) {
        const near = (who: { x: number; y: number }): [number, number] => gemList.reduce<[number, number]>((best, g, gi) => {
          if (g[0] !== kind || gone.has(gi)) return best;
          const d = (g[1] - who.x) ** 2 + (g[2] - who.y) ** 2;
          return d < best[1] ? [gi, d] : best;
        }, [-1, Infinity]);
        const a = near(p), c = near(q), pick = kind === "rd" ? a : kind === "bd" ? c : (a[1] <= c[1] ? a : c);
        if (pick[0] >= 0) { gone.add(pick[0]); taken.push([pick[0], Math.floor(t / 2)]); }
      }
    }
    last = now;
    if (t % 2 === 0) {
      fire.push([r2(p.x), r2(p.y)]);
      water.push([r2(q.x), r2(q.y)]);
    }
  });
  return { fire, water, taken };
}

function levelData(level: string): unknown {
  const [m, n] = level.split("-");
  const b = buildLevel(m, Number(n));
  firstFrame(b, 0);
  const arr = `${b.nav.arrangement(b.lv)}|0`;
  const compiled = readJson(join(NAV, "bot", "results", "navcompile", `${level}.json`));
  const chars = ([0, 1] as const).map((who) => {
    const f = b.nav.field(who, arr);
    const eng = compiled?.[`${level}:${who ? "water" : "fire"}`]?.edges ?? null;
    return {
      cells: Array.from(f.g.g),
      places: f.g.nodes.map((o, i) => [o.c, +o.y.toFixed(2), f.dist[i] === 0 ? 1 : 0]),
      model: f.next.map((es, i) => [...new Set(es.map(([to]) => to))].filter((to) => to !== i)),
      engine: eng ? Object.fromEntries(Object.entries(eng).map(([k, v]) => [k, Object.keys(v as object).map(Number)])) : null,
    };
  });
  const routes: Record<string, unknown> = {};
  const gemList = gems(level);
  const old = readJson(join(MAIN, "bot", "runs", "search32", "goexplore", level, "demo.json"));
  if (old?.frames) routes.old = { frames: old.frames.length, ...trajectory(level, old.frames, gemList) };
  const plan = readJson(join(NAV, "bot", "results", "macrosearch", `${level}.json`));
  if (plan?.won && plan.route) routes.planner = { frames: plan.route.length, moves: plan.moves, ...trajectory(level, plan.route, gemList) };
  // Both doors where the game has them (finish1 Fireboy's, finish2 Watergirl's).
  const doors: number[][] = [];
  for (let body = b.lv.m_world.GetBodyList(); body; body = body.GetNext()) {
    const nm = body.GetUserData()?.name;
    if (nm === "finish1" || nm === "finish2") { const q = body.GetPosition(); doors[nm === "finish1" ? 0 : 1] = [+q.x.toFixed(2), +q.y.toFixed(2)]; }
  }
  return { level, cols: COLS, rows: ROWS, chars, routes, gems: gemList, doors, compiled: !!compiled };
}

if (process.argv[1]?.endsWith("navviz.js")) {
  const names = process.argv[2]?.split(",") ?? LEVELS.filter((l) =>
    existsSync(join(NAV, "bot", "results", "navcompile", `${l}.json`)) ||
    existsSync(join(NAV, "bot", "results", "macrosearch", `${l}.json`)) ||
    existsSync(join(MAIN, "bot", "runs", "search32", "goexplore", l, "demo.json")));
  const data = names.map((l) => { console.log(l); return levelData(l); });
  const out = process.argv[3] ?? join(NAV, "bot", "results", "viz", "mapviz.html");
  const page = readFileSync(join(HERE, "..", "..", "src", "bot", "mapviz.html"), "utf8")
    .replace("/*DATA*/null", JSON.stringify(data).replace(/</g, "\\u003c"));
  writeFileSync(out, page);
  console.log(`wrote ${out} (${(page.length / 1e6).toFixed(1)} MB, ${data.length} levels)`);
}
