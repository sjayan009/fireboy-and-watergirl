# bot/

## Browser runtime

The trained actor plays Local Play -> Solo + AI as `RlBrain` (`engine/src/bot/rlbrain.ts`). The network runs in a Web
Worker (`app/src/bot/policy.worker.ts`) on onnxruntime-web, WASM execution provider only, pinned in
`app/package.json`. `loadRlBrain()` (`app/src/bot/policy.ts`) fetches the manifest, starts the worker, checks the model's
sha256, warms up with one inference, and resolves to an `RlBrain` whose late frames are played by the scripted bot.
Nothing of onnxruntime is in the main bundle; it loads with the worker.

**Timing.** `decide` for frame f sees the state after frame f-1 and sends that observation every `action_repeat` frames.
It plays the answer to an observation sent `delay` frames earlier (default 1), the same thing the env's delay queue
trains. With delay 1 the worker has one 38 ms frame to answer; a frame whose answer is not back is played by the
fallback and counted in `late`. `delay` must be in the manifest's `delays_trained`.

**Refusal.** `RlBrain` throws, so the caller plays the scripted bot, unless the manifest's `obs_schema` equals
`SCHEMA_VERSION` (state.ts), `engine_version` equals `ENGINE_VERSION`, the input shapes and action count match, and the
delay was trained. `schema_version` in the manifest is export.py's manifest format (1), not the observation schema.
export.py writes `obs_schema` (fbwg_env.SCHEMA_VERSION, now 10) for `--env fireboy`.

**Shipping a policy.** Export it with `bot/export.py --out app/public/models` (bot/train.py's export stage does
this into `<run>/export`), and set `POLICY` in `app/src/bot/policy.ts` to the first 16 hex chars of its sha256.

**Training.** `bot/RUNBOOK.md` (start, watch, stop, resume) and `bot/results/training.md` (the pipeline).

**The test model.** `app/public/models/91b4bb89893c881a.*` holds random weights (`"untrained": true`). It exists for the
runtime and parity tests only; `loadRlBrain` refuses it outside the dev server. `engine/test/rlparity.json` holds
numpy_forward's logits for four formula inputs, which `engine/src/rlbraintest.ts` compares with onnxruntime-web.

**Hosting.** WebAssembly needs `'wasm-unsafe-eval'` in the CSP's `script-src` (`headers.json`). The site sends no
COOP/COEP, so the page is not cross-origin isolated and the worker runs single-threaded; it uses threads only if the
page is isolated. The download, once: worker 78 kB (26 kB gzip), `ort-wasm-simd-threaded.wasm` 14.8 MB (3.8 MB gzip),
the model under 1 MB.
