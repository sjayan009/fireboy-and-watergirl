/**
 * Dev only: watch a Go-Explore winning route in the real game. Open http://localhost:5174/#/play and run
 * in the browser console:  __fbwgDemo("adventure-2")   (or "adventure-1"; a second argument names the run).
 * Reads bot/runs/<run>/goexplore/<level>/demo.json straight off disk through Vite's /@fs/ route.
 */
import type { GameView } from "@engine/embed.js";
import { DemoPlayer } from "@engine/bot/demoplayer.js";

export async function playDemo(view: GameView, hideCards: () => void, level: string, run: string): Promise<void> {
  const res = await fetch(`/@fs/${__REPO_ROOT__}/bot/runs/${run}/goexplore/${level}/demo.json`);
  if (!res.ok) { console.warn(`demo: no route for ${level} in ${run} (${res.status})`); return; }
  const demo = (await res.json()) as { frames: number[]; demo_seconds: number; verified: boolean };
  const num = Number(level.split("-").pop());
  const mode = level.slice(0, level.lastIndexOf("-"));
  hideCards();
  view.setSoloBot(new DemoPlayer(demo.frames));
  view.openMap();
  (view as unknown as { handleIntent(i: { kind: "start"; mode: string; num: number }): boolean })
    .handleIntent({ kind: "start", mode, num });
  console.info(`demo: ${level}, ${demo.frames.length} frames (${demo.demo_seconds} s), verified ${demo.verified}`);
}
