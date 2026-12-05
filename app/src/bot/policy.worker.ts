/**
 * The RL policy's network, off the main thread: onnxruntime-web, WASM
 * execution provider only. Started by `loadRlBrain` (policy.ts), so neither
 * this file nor onnxruntime reaches the main bundle.
 *
 *   in  {type: "init", modelUrl, sha256, grid, vec}  -> {type: "ready", threads, warmMs} | {type: "error", message}
 *   in  {type: "infer", id, grid, vec}               -> {type: "answer", id, action, ms}
 *
 * The model is fetched by its content-hashed URL and its sha256 checked
 * before a session is made. Threads only when the page is cross-origin
 * isolated (SharedArrayBuffer); the site is not, so it runs single-threaded.
 */
import * as ort from "onnxruntime-web/wasm";
import wasmUrl from "onnxruntime-web/ort-wasm-simd-threaded.wasm?url";

type Init = { type: "init"; modelUrl: string; sha256: string; grid: number[]; vec: number[] };
type Infer = { type: "infer"; id: number; grid: Float32Array; vec: Float32Array };

let session: ort.InferenceSession | null = null;
let gridShape: number[] = [];
let vecShape: number[] = [];
/** One run at a time: the session is not re-entrant. */
let queue: Promise<void> = Promise.resolve();

const hex = (b: ArrayBuffer): string => Array.from(new Uint8Array(b), (x) => x.toString(16).padStart(2, "0")).join("");

function argmax(v: ArrayLike<number>): number {
  let best = 0;
  for (let i = 1; i < v.length; i++) if (v[i] > v[best]) best = i;
  return best;
}

async function run(grid: Float32Array, vec: Float32Array): Promise<number> {
  const out = await session!.run({
    grid: new ort.Tensor("float32", grid, gridShape),
    vec: new ort.Tensor("float32", vec, vecShape),
  });
  return argmax(out.logits.data as Float32Array);
}

async function init(m: Init): Promise<void> {
  ort.env.wasm.wasmPaths = { wasm: wasmUrl };
  ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.min(4, navigator.hardwareConcurrency || 1) : 1;
  ort.env.wasm.proxy = false;
  const res = await fetch(m.modelUrl);
  if (!res.ok) throw new Error(`model ${m.modelUrl}: HTTP ${res.status}`);
  const bytes = await res.arrayBuffer();
  const got = hex(await crypto.subtle.digest("SHA-256", bytes));
  if (got !== m.sha256) throw new Error(`model sha256 ${got} is not the manifest's ${m.sha256}`);
  session = await ort.InferenceSession.create(new Uint8Array(bytes), {
    executionProviders: ["wasm"], graphOptimizationLevel: "all",
  });
  gridShape = [1, ...m.grid];
  vecShape = [1, ...m.vec];
  const t0 = performance.now();
  await run(new Float32Array(m.grid.reduce((a, b) => a * b, 1)), new Float32Array(m.vec[0]));
  self.postMessage({ type: "ready", threads: ort.env.wasm.numThreads, warmMs: performance.now() - t0 });
}

self.onmessage = (e: MessageEvent<Init | Infer>) => {
  const m = e.data;
  if (m.type === "init") {
    init(m).catch((err) => self.postMessage({ type: "error", message: String(err?.message ?? err) }));
    return;
  }
  queue = queue.then(async () => {
    const t0 = performance.now();
    const action = await run(m.grid, m.vec);
    self.postMessage({ type: "answer", id: m.id, action, ms: performance.now() - t0 });
  }).catch((err) => self.postMessage({ type: "error", message: String(err?.message ?? err) }));
};
