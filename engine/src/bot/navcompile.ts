/**
 * The move compiler (rebuild plan, Phase 2): every move of navdist's map, run in the real engine.
 *
 * For one level and character, in the arrangement the level starts in: the character is placed on each standing
 * place of its navdist graph (b2Body.SetXForm, velocity zero), left 4 idle frames to settle, and the state is
 * snapshotted. Kept only if it then stands on that place (grounded, landing() gives the place back). From there
 * every key pattern runs (MACROS: walks, and jumps after 0-20 frames of running, steered by navdist's PATTERNS),
 * the partner idle, until the character lands, dies, or HORIZON frames pass; the place it lands on is an engine
 * move, with its frames. Walks also count every place they pass while grounded, as navdist's do.
 *
 * Then both directions of map error, per place compared (placed in the engine):
 *   generous  navdist says n -> m in one move; no engine pattern from n reaches m. The map promises what the
 *             game won't do: the costly kind for planning.
 *   strict    an engine pattern reaches m; navdist has no n -> m. The map misses a move.
 * A difference is not always a map error (navdist's moves start at speed off a run-up the place may lack, and
 * the patterns here are a finite set), so the report lists the pairs for a look, not a verdict.
 *
 *   node engine/dist/bot/navcompile.js [level,level] [out.json] [edges|engine]
 */
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { b2Vec2 } from "../box2d/box2d.js";
import { getClock, setClock } from "../game/game.js";
import { Snapshot } from "../net/snapshot.js";
import type { Ported } from "../ported.js";
import { type Built, buildLevel, firstFrame, frame } from "./frame.js";
import { landing } from "./navdist.js";
import { PartnerHistory, STATE_FLOATS, STATE_NAMES, readState } from "./state.js";

const HORIZON = 70;
const SETTLE = 4;
/** Navdist's flight patterns (navdist.ts PATTERNS): [key while airborne for k frames (1 on, 0 off, -1 back), k, then]. */
const PATTERNS: [number, number, number][] = [
  [1, HORIZON, 1], [0, HORIZON, 0], [1, 4, 0], [1, 8, 0], [1, 12, 0], [1, 4, -1], [1, 8, -1], [1, 12, -1], [-1, 6, 1],
  [0, 8, 1], [0, 10, 1], [0, 12, 1], [0, 14, 1],
];
/** Frames of running before a jump: standing jumps and run-ups to about navdist's two run-up speeds. */
const PRE = [0, 3, 6, 12, 20];

/** idle: the pre frames are spent standing (on a slope: sliding back down it) instead of running. */
export interface Macro { d: -1 | 1; jump: boolean; pre: number; pattern: [number, number, number]; idle?: true }
export const MACROS: Macro[] = [];
for (const d of [-1, 1] as const) {
  MACROS.push({ d, jump: false, pre: 0, pattern: [1, HORIZON, 1] });
  for (const pre of PRE) for (const pattern of PATTERNS) MACROS.push({ d, jump: true, pre, pattern });
}
/** On slopes only: slide 2-10 frames, then jump (adventure 14: a jump from a slide off a slope's high end clips the
 * pillar's corner and pops up onto it, 4 rows up, which no run-up from the place makes). */
export const SLOPE_MACROS: Macro[] = [];
for (const d of [-1, 1] as const) for (const pre of [2, 4, 6, 8, 10]) for (const pattern of PATTERNS) SLOPE_MACROS.push({ d, jump: true, pre, pattern, idle: true });

const IDX = Object.fromEntries(STATE_NAMES.map((n, i) => [n, i]));
const WHO = ["fire", "water"] as const;

/** The joint key bits for `who` pressing horizontal h (-1 left, 0, 1 right) and maybe up. */
function bits(who: 0 | 1, h: number, up: boolean): number {
  const b = (h < 0 ? 1 : 0) | (h > 0 ? 2 : 0) | (up ? 4 : 0);
  return who ? b << 3 : b;
}

export interface Compiled {
  level: string; who: 0 | 1; places: number; placed: number;
  /** Per placed place: place -> frames, the engine's one-move reach. */
  edges: Record<number, Record<number, number>>;
  deaths: number; macrosRun: number;
}

/** Run every macro from every place of `who`'s graph in the level's first arrangement. */
export function compileLevel(b: Built, who: 0 | 1): Compiled {
  const { lv, host, table, nav } = b;
  const arr = `${nav.arrangement(lv)}|0`;
  const f = nav.field(who, arr);
  const g = f.g;
  const me: Ported = who ? lv.pers2 : lv.pers1;
  const hist = new PartnerHistory();
  const st = new Float32Array(STATE_FLOATS);
  const read = (): Float32Array => readState(lv, host, table, 0, hist, nav, st);
  const base = new Snapshot().capture([host]);
  const clock0 = getClock();
  const out: Compiled = { level: b.key, who, places: g.nodes.length, placed: 0, edges: {}, deaths: 0, macrosRun: 0 };
  for (let n = 0; n < g.nodes.length; n++) {
    base.restore();
    setClock(clock0);
    const o = g.nodes[n];
    me.SetXForm(new b2Vec2(o.c, o.y - 0.05), 0);
    me.SetLinearVelocity(new b2Vec2(0, 0));
    me.SetAngularVelocity(0);
    me.WakeUp();
    for (let i = 0; i < SETTLE; i++) frame(lv, 0);
    let s = read();
    if (!s[IDX[`${WHO[who]}_grounded`]] || s[IDX.dead_fire] || s[IDX.dead_water]) continue;
    const p0 = me.GetPosition();
    if (landing(g, p0.x, p0.y) !== n) continue;
    out.placed++;
    const at = new Snapshot().capture([host]);
    const clock1 = getClock();
    const reach: Record<number, number> = {};
    const add = (m: number, t: number): void => { if (m >= 0 && m !== n && t < (reach[m] ?? Infinity)) reach[m] = t; };
    for (const mac of o.slope ? [...MACROS, ...SLOPE_MACROS] : MACROS) {
      at.restore();
      setClock(clock1);
      out.macrosRun++;
      let airborne = false;
      for (let t = 0; t < HORIZON; t++) {
        const [a, k, then] = mac.pattern;
        const h = t < mac.pre ? (mac.idle ? 0 : 1) : t - mac.pre < k ? a : then;
        frame(lv, bits(who, h * mac.d, mac.jump && t === mac.pre));
        s = read();
        if (s[IDX.dead_fire] || s[IDX.dead_water]) { out.deaths++; break; }
        const grounded = s[IDX[`${WHO[who]}_grounded`]] > 0;
        if (t < mac.pre) { if (!grounded) break; continue; }
        if (!grounded) { airborne = true; continue; }
        const p = me.GetPosition();
        const m = landing(g, p.x, p.y);
        if (airborne || mac.jump) { if (t > mac.pre) { add(m, t + 1); break; } continue; }
        add(m, t + 1);  // a walk: every place passed
        if (Math.abs(me.GetLinearVelocity().x) < 0.05 && t > 3) break;
      }
    }
    out.edges[n] = reach;
  }
  base.restore();
  setClock(clock0);
  return out;
}

/**
 * Where each level's engine moves are kept (FBWG_EDGES_DIR overrides; "off": none). navcompile_engine since M2 (both
 * files per level, every level); the older bot/results/navcompile (adventure 14's extra moves only) stays as the
 * builds before it read it.
 */
const EDGES_DIR = process.env.FBWG_EDGES_DIR ?? join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..", "bot", "results", "navcompile_engine");
type Edge = [number, number, number, number, number];

/** The engine moves navdist lacks (strict differences) as [r1, c1, r2, c2, frames]. */
export function strictEdges(b: Built, c: Compiled): Edge[] {
  const f = b.nav.field(c.who, `${b.nav.arrangement(b.lv)}|0`);
  const out: Edge[] = [];
  for (const [ns, reach] of Object.entries(c.edges)) {
    const n = Number(ns), model = new Set(f.next[n].map(([m]) => m));
    for (const [ms, t] of Object.entries(reach)) {
      const m = Number(ms);
      if (!model.has(m)) out.push([f.g.nodes[n].r, f.g.nodes[n].c, f.g.nodes[m].r, f.g.nodes[m].c, t]);
    }
  }
  return out;
}

/** Every engine move as [r1, c1, r2, c2, frames], and the places tested as [r, c] (setEngineMoves). */
export function engineMoves(b: Built, c: Compiled): { placed: [number, number][]; edges: Edge[] } {
  const f = b.nav.field(c.who, `${b.nav.arrangement(b.lv)}|0`);
  const edges: Edge[] = [], placed: [number, number][] = [];
  for (const [ns, reach] of Object.entries(c.edges)) {
    const o = f.g.nodes[Number(ns)];
    placed.push([o.r, o.c]);
    for (const [ms, t] of Object.entries(reach)) { const q = f.g.nodes[Number(ms)]; edges.push([o.r, o.c, q.r, q.c, t]); }
  }
  return { placed, edges };
}

/**
 * Gives the level's navdist the engine moves compiled for it, if any: <level>.edges.json (the moves the model
 * lacks, added in every arrangement) and <level>.engine.json (every move from the places tested, which replace the
 * flight model's in the arrangement the level starts in). Returns how many moves.
 */
export function useEngineEdges(b: Built): number {
  if (EDGES_DIR === "off") return 0;
  let n = 0;
  const full = join(EDGES_DIR, `${b.key}.engine.json`);
  if (existsSync(full)) {
    const e: { arrangement: string } & Record<"fire" | "water", { placed: [number, number][]; edges: Edge[] }> =
      JSON.parse(readFileSync(full, "utf8"));
    b.nav.setEngineMoves(0, e.arrangement, e.fire.placed, e.fire.edges);
    b.nav.setEngineMoves(1, e.arrangement, e.water.placed, e.water.edges);
    n += e.fire.edges.length + e.water.edges.length;
  }
  const path = join(EDGES_DIR, `${b.key}.edges.json`);
  if (!existsSync(path)) return n;
  const e: { fire: Edge[]; water: Edge[] } = JSON.parse(readFileSync(path, "utf8"));
  b.nav.setExtraEdges(0, e.fire);
  b.nav.setExtraEdges(1, e.water);
  return n + e.fire.length + e.water.length;
}

/** Both directions of difference between navdist's moves and the engine's, over the placed places. */
export function compare(b: Built, c: Compiled): { generous: number; strict: number; modelEdges: number;
  engineEdges: number; examples: { generous: string[]; strict: string[] } } {
  const f = b.nav.field(c.who, `${b.nav.arrangement(b.lv)}|0`);
  let generous = 0, strict = 0, modelEdges = 0, engineEdges = 0;
  const ex = { generous: [] as string[], strict: [] as string[] };
  const name = (n: number): string => `(${f.g.nodes[n].c},${f.g.nodes[n].r})`;
  for (const [ns, reach] of Object.entries(c.edges)) {
    const n = Number(ns);
    const model = new Set(f.next[n].map(([m]) => m));
    model.delete(n);
    const engine = new Set(Object.keys(reach).map(Number));
    modelEdges += model.size;
    engineEdges += engine.size;
    for (const m of model) if (!engine.has(m)) { generous++; if (ex.generous.length < 12) ex.generous.push(`${name(n)}->${name(m)}`); }
    for (const m of engine) if (!model.has(m)) { strict++; if (ex.strict.length < 12) ex.strict.push(`${name(n)}->${name(m)}`); }
  }
  return { generous, strict, modelEdges, engineEdges, examples: ex };
}

/**
 * The regional comparison planning cares about: from each placed place, the places reachable in any number of
 * moves under navdist's map vs under the engine's moves. Exact one-move pairs overstate the difference (the map
 * lands a drop on every column of a floor; a finite set of key patterns lands on some, and walking does the rest).
 * Returns, summed over places: |model-only|, |engine-only|, |model|, and the places whose door distance is finite
 * in the model but not in the engine (the map says "a way exists" where the game gives none).
 */
export function compareRegions(b: Built, c: Compiled): { modelOnly: number; engineOnly: number; modelReach: number;
  doorPromised: number; doorBoth: number; examples: string[]; blocking: Record<string, number> } {
  const f = b.nav.field(c.who, `${b.nav.arrangement(b.lv)}|0`);
  const N = f.g.nodes.length;
  const engineNext: number[][] = Array.from({ length: N }, () => []);
  for (const [ns, reach] of Object.entries(c.edges)) for (const m of Object.keys(reach)) engineNext[Number(ns)].push(Number(m));
  const closure = (n: number, next: (k: number) => number[]): Set<number> => {
    const seen = new Set([n]);
    const todo = [n];
    while (todo.length) for (const m of next(todo.pop()!)) if (!seen.has(m)) { seen.add(m); todo.push(m); }
    return seen;
  };
  const doors = new Set(Array.from({ length: N }, (_, k) => k).filter((k) => f.dist[k] === 0));
  let modelOnly = 0, engineOnly = 0, modelReach = 0, doorPromised = 0, doorBoth = 0;
  const examples: string[] = [];
  const blocking: Record<string, number> = {};
  const name = (n: number): string => `(${f.g.nodes[n].c},${f.g.nodes[n].r})`;
  for (const ns of Object.keys(c.edges)) {
    const n = Number(ns);
    const rm = closure(n, (k) => f.next[k].map(([m]) => m));
    const re = closure(n, (k) => engineNext[k]);
    modelReach += rm.size;
    for (const m of rm) if (!re.has(m)) modelOnly++;
    for (const m of re) if (!rm.has(m)) engineOnly++;
    const md = [...doors].some((d) => rm.has(d)), ed = [...doors].some((d) => re.has(d));
    if (md && !ed) {
      doorPromised++;
      if (examples.length < 15) examples.push(name(n));
      // Down the map's shortest way to the door, the first move whose landing the engine can't reach from where
      // it starts: the move the map promises and the game won't make.
      for (let k = n, guard = 0; f.dist[k] > 0 && guard < 200; guard++) {
        const step = f.next[k].find(([m, cost]) => Math.abs(cost + f.dist[m] - f.dist[k]) < 1e-6);
        if (!step) break;
        const m = step[0];
        if (!closure(k, (q) => engineNext[q]).has(m)) {
          const key = `${name(k)}->${name(m)}${c.edges[k] ? "" : " (start not placed)"}`;
          blocking[key] = (blocking[key] ?? 0) + 1;
          break;
        }
        k = m;
      }
    }
    if (md && ed) doorBoth++;
  }
  return { modelOnly, engineOnly, modelReach, doorPromised, doorBoth, examples, blocking };
}

if (process.argv[1]?.endsWith("navcompile.js")) {
  const names = process.argv[2]?.split(",") ?? ["adventure-1"];
  const report: Record<string, unknown> = {};
  for (const name of names) {
    const [m, num] = name.split("-");
    const b = buildLevel(m, Number(num));
    firstFrame(b, 0);
    const extra: Record<string, Edge[]> = {};
    const full: Record<string, unknown> = { arrangement: `${b.nav.arrangement(b.lv)}|0` };
    for (const who of [0, 1] as const) {
      const t = performance.now();
      const c = compileLevel(b, who);
      extra[WHO[who]] = strictEdges(b, c);
      full[WHO[who]] = engineMoves(b, c);
      const cmp = compare(b, c);
      const reg = compareRegions(b, c);
      const row = { places: c.places, placed: c.placed, macrosRun: c.macrosRun, deaths: c.deaths,
        seconds: +((performance.now() - t) / 1000).toFixed(1), ...cmp,
        generousRate: +(cmp.generous / Math.max(1, cmp.modelEdges)).toFixed(3),
        strictRate: +(cmp.strict / Math.max(1, cmp.engineEdges)).toFixed(3), regions: reg,
        regionGenerousRate: +(reg.modelOnly / Math.max(1, reg.modelReach)).toFixed(3), edges: c.edges };
      report[`${name}:${WHO[who]}`] = row;
      console.log(`${name} ${WHO[who]}: placed ${c.placed}/${c.places}; one-move generous ${row.generousRate}, strict ` +
        `${row.strictRate}; regions: model-only ${reg.modelOnly}/${reg.modelReach} (${row.regionGenerousRate}), engine-only ` +
        `${reg.engineOnly}; door promised but engine has no way from ${reg.doorPromised} places (both: ${reg.doorBoth}); ${row.seconds}s`);
      if (reg.doorPromised) console.log(`  map moves the engine can't make, on the way to the door: ${JSON.stringify(reg.blocking)}`);
    }
    // argv[4] "edges": keep the moves the map lacks, for useEngineEdges (macrosearch, navplan).
    if (process.argv[4] === "edges") writeFileSync(join(EDGES_DIR, `${name}.edges.json`), JSON.stringify(extra));
    // argv[4] "engine": also every engine move from the places tested, which replace the model's in this arrangement.
    if (process.argv[4] === "engine") {
      writeFileSync(join(EDGES_DIR, `${name}.edges.json`), JSON.stringify(extra));
      writeFileSync(join(EDGES_DIR, `${name}.engine.json`), JSON.stringify(full));
    }
  }
  if (process.argv[3]) writeFileSync(process.argv[3], JSON.stringify(report, null, 1));
}
