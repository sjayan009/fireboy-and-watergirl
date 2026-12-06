/**
 * The causal plan of every level, from navdist.ts: per character, the fewest changes of lever and button states
 * that take it from its spawn to its door, and which settings it passes through. A 0-1 search over (arrangement,
 * place): moves within an arrangement cost 0, switching to another arrangement costs 1 (the character stays where
 * it stands, or is carried on a driven platform whose pose changes), as navcheck.ts's anyWay. Each arrangement
 * is named by the lever states and held buttons that give it (several can; the one with fewest held buttons and
 * levers on).
 *
 * Not a joint plan: each character is planned alone, with the levers and buttons free to be set by anyone (no
 * check that anyone can reach them); a button "held" means someone stands on it. So: which settings open each
 * character's way, and in what order; a switch may change several settings at once.
 *
 *   node engine/dist/bot/navplan.js [out.md]      (default bot/results/navplan.md under the current directory)
 */
import { writeFileSync } from "node:fs";
import { buildLevel, firstFrame } from "./frame.js";
import { type NavDistance, landing } from "./navdist.js";
import { raster } from "./scripted.js";
import { COLS } from "./state.js";

const LEVELS: [string, number][] = [
  ...Array.from({ length: 17 }, (_, i) => ["adventure", i + 1] as [string, number]),
  ...Array.from({ length: 9 }, (_, i) => ["puzzle", i + 1] as [string, number]),
  ...Array.from({ length: 6 }, (_, i) => ["speed", i + 1] as [string, number]),
];

const bits = (n: number): number => { let c = 0; for (; n; n &= n - 1) c++; return c; };

/** Fewest switches from (x, y) to the door, and the arrangements passed through; null if none, undefined if too many states. */
export function plan(nav: NavDistance, who: 0 | 1, x: number, y: number): { switches: number; path: string[] } | null | undefined {
  const { levers, buttons, movers } = nav.counts;
  if (levers + buttons > 10) return undefined;
  const name = new Map<string, string>();
  const rank = new Map<string, number>();
  for (let k = 0; k < 1 << (levers + buttons); k++) {
    const l = k & ((1 << levers) - 1), h = k >> levers;
    const key = `${nav.arrangementOf(l, h)}|0`;
    const r = bits(l) + bits(h);
    if (!rank.has(key) || r < rank.get(key)!) {
      rank.set(key, r);
      const on = Array.from({ length: levers }, (_, i) => ((l >> i) & 1 ? `lever ${i} on` : "")).filter(Boolean);
      const held = Array.from({ length: buttons }, (_, i) => ((h >> i) & 1 ? `button ${i} held` : "")).filter(Boolean);
      name.set(key, [...on, ...held].join(", ") || "nothing on or held");
    }
  }
  const arrs = [...name.keys()];
  const fields = arrs.map((a) => nav.field(who, a));
  const dist = arrs.map((_, i) => new Int32Array(fields[i].g.nodes.length).fill(-1));
  const prev = arrs.map((_, i) => new Int32Array(fields[i].g.nodes.length).fill(-1));
  const deque: [number, number][] = [];
  const push = (ai: number, n: number, d: number, from: number, front: boolean): void => {
    if (n < 0 || (dist[ai][n] >= 0 && dist[ai][n] <= d)) return;
    dist[ai][n] = d;
    prev[ai][n] = from;
    if (front) deque.unshift([ai, n]); else deque.push([ai, n]);
  };
  // Start in the first-frame arrangement only (index of the key with nothing on or held, if present).
  const start = arrs.findIndex((a) => rank.get(a) === 0);
  push(start >= 0 ? start : 0, landing(fields[start >= 0 ? start : 0].g, x, y), 0, -1, true);
  while (deque.length) {
    const [ai, n] = deque.shift()!;
    const d = dist[ai][n], f = fields[ai];
    if (f.dist[n] === 0) {
      const path: string[] = [];
      let a = ai, m = n;
      while (m >= 0) {
        if (!path.length || path[0] !== name.get(arrs[a])!) path.unshift(name.get(arrs[a])!);
        const p = prev[a][m];
        if (p < 0) break;
        a = Math.floor(p / 100000); m = p % 100000;
      }
      return { switches: d, path };
    }
    for (const [m] of f.next[n]) push(ai, m, d, ai * 100000 + n, true);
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
      push(bi, landing(fields[bi].g, o.c + dx, o.y + dy), d + 1, ai * 100000 + n, false);
    }
  }
  return null;
}

if (process.argv[1]?.endsWith("navplan.js")) {
  const lines = ["# Causal plans (navdist.ts, engine/src/bot/navplan.ts)", "",
    "Per level and character: the fewest changes of lever/button settings from spawn to door, and the settings on",
    "the way. Each character alone, anyone may set the levers and stand on the buttons (not checked that anyone",
    "can reach them), and one change may set several at once: which settings open the way, not who works them.", "",
    "| level | Fireboy | Watergirl |", "|---|---|---|"];
  for (const [mode, num] of LEVELS) {
    const b = buildLevel(mode, num);
    firstFrame(b, 0);
    const cell = (who: 0 | 1): string => {
      const p = (who ? b.lv.pers2 : b.lv.pers1).GetPosition();
      const r = plan(b.nav, who, p.x, p.y);
      if (r === undefined) return "too many lever/button states";
      if (r === null) return "**no way found**";
      return `${r.switches}: ${r.path.join(" → ")}`;
    };
    lines.push(`| ${mode}-${num} | ${cell(0)} | ${cell(1)} |`);
    console.log(lines[lines.length - 1]);
  }
  writeFileSync(process.argv[2] ?? "bot/results/navplan.md", lines.join("\n") + "\n");
}
