/**
 * Loads the RL policy for Local Play -> Solo + AI: the manifest, then a Web
 * Worker running the network (policy.worker.ts), warmed up before it is used.
 * Import this module dynamically from where the brain is chosen; nothing of
 * onnxruntime loads until `loadRlBrain` starts the worker.
 *
 * The policy is pinned by content hash: POLICY names the manifest
 * (models/<POLICY>.json), the manifest names the model file and its sha256,
 * and the worker checks that hash before it makes a session. Shipping a new
 * policy is putting its two files in app/public/models and changing POLICY.
 */
import type { BotBrain } from "@engine/bot/brain.js";
import { RlBrain, manifestProblem, type PolicyAnswer, type PolicyClient, type PolicyManifest } from "@engine/bot/rlbrain.js";
import { ScriptedBrain } from "@engine/bot/scripted.js";
/** Plays any frame the policy answers late, so the bot never stalls. */
const Fallback = ScriptedBrain;

/** The first 16 hex chars of the model's sha256. 91b4bb89893c881a is UNTRAINED (random weights), for tests only. */
export const POLICY = "91b4bb89893c881a";
const WARMUP_TIMEOUT_MS = 30_000;

/** PolicyClient over the worker: answers are kept until a later id is polled. */
export class WorkerPolicyClient implements PolicyClient {
  /** Fires on a worker error after warm-up; every later frame is then played by the fallback. */
  onError: (message: string) => void = (message) => console.warn(`policy worker: ${message}`);
  private sent = new Map<number, number>();
  private answers = new Map<number, PolicyAnswer>();

  constructor(readonly worker: Worker) {
    worker.addEventListener("message", (e: MessageEvent) => {
      const m = e.data;
      if (m.type === "error") { this.onError(m.message); return; }
      if (m.type !== "answer") return;
      const t0 = this.sent.get(m.id);
      // Cleared or already passed over: nobody will poll it.
      if (t0 === undefined) return;
      this.sent.delete(m.id);
      this.answers.set(m.id, { action: m.action, ms: performance.now() - t0 });
    });
  }

  request(id: number, grid: Float32Array, vec: Float32Array): void {
    this.sent.set(id, performance.now());
    this.worker.postMessage({ type: "infer", id, grid, vec }, [grid.buffer, vec.buffer]);
  }

  poll(id: number): PolicyAnswer | null {
    for (const k of this.sent.keys()) if (k < id) this.sent.delete(k);
    for (const k of this.answers.keys()) if (k < id) this.answers.delete(k);
    return this.answers.get(id) ?? null;
  }

  clear(): void {
    this.sent.clear();
    this.answers.clear();
  }
}

/** Start the worker on `manifest` and resolve once it has answered a warm-up inference. */
export async function startPolicyWorker(manifest: PolicyManifest, modelUrl: string): Promise<{ client: WorkerPolicyClient; threads: number; warmMs: number }> {
  const worker = new Worker(new URL("./policy.worker.ts", import.meta.url), { type: "module" });
  try {
    const ready = await new Promise<{ threads: number; warmMs: number }>((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error("policy worker did not warm up in time")), WARMUP_TIMEOUT_MS);
      worker.onmessage = (e: MessageEvent) => {
        if (e.data.type === "ready") { clearTimeout(timer); resolve(e.data); }
        if (e.data.type === "error") { clearTimeout(timer); reject(new Error(e.data.message)); }
      };
      worker.onerror = (e) => { clearTimeout(timer); reject(new Error(e.message || "policy worker failed to start")); };
      worker.postMessage({ type: "init", modelUrl, sha256: manifest.sha256, grid: manifest.inputs.grid, vec: manifest.inputs.vec });
    });
    worker.onmessage = null;
    worker.onerror = null;
    return { client: new WorkerPolicyClient(worker), ...ready };
  } catch (err) {
    worker.terminate();
    throw err;
  }
}

let loading: Promise<RlBrain> | null = null;

/**
 * The RL brain, with the scripted bot covering any frame whose answer is late.
 * Rejects (and the caller should play the scripted bot) if the manifest does
 * not match this build, the model's hash is wrong, or the worker fails to warm
 * up. One worker per page: later calls share the first one's brain.
 */
export function loadRlBrain(delay = 1): Promise<BotBrain> {
  loading ??= (async () => {
    const base = new URL(`${import.meta.env.BASE_URL}models/`, location.href);
    const res = await fetch(new URL(`${POLICY}.json`, base));
    if (!res.ok) throw new Error(`policy manifest: HTTP ${res.status}`);
    const manifest = await res.json() as PolicyManifest;
    if (!manifest.sha256?.startsWith(POLICY)) throw new Error(`policy manifest is for ${manifest.sha256}, not ${POLICY}`);
    if (manifest.untrained && !import.meta.env.DEV) throw new Error("refusing the untrained test policy outside development");
    const problem = manifestProblem(manifest, delay);
    if (problem) throw new Error(`policy refused: ${problem}`);
    const { client } = await startPolicyWorker(manifest, new URL(manifest.file, base).href);
    return new RlBrain(client, new Fallback(), manifest, delay);
  })();
  loading.catch(() => { loading = null; });
  return loading;
}
