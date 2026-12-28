# Reproduction and scope

Run from the project root on this device with Node 24 and Python 3. The audit writes local outputs in sync-audit. No training, live data access, package installation or server is needed. Keep existing compiled artifacts. The worktree at .claude/worktrees/ai-rl-bot contains the saved side builds and model. A clean Git checkout alone is insufficient. Check the saved hashes before re-running. Use a copy of this folder for new results if preserving the original files.

```powershell
python sync-audit/check.py
node sync-audit/probe.mjs
node sync-audit/coverage.mjs
node sync-audit/events.mjs
node sync-audit/response.mjs
node sync-audit/control.mjs
node sync-audit/splice.mjs
node sync-audit/stop-control.mjs
node sync-audit/repair.mjs
node sync-audit/fresh.mjs
python sync-audit/summarize.py
python sync-audit/verify.py
```

* check.py reads the local evaluator's gate function in isolation and calls it on the original baseline and a summary restricted to its own Adventure 1 scripted group. No agent is trained or changed. The code also inventories notes by content hash. sources.tsv includes duplicate versions, background and run status files. It is a discovery manifest, not a claim to have manually read every byte or every file on the PC.
* probe.mjs reads the four gate directories. It replays each main-pass winner in dist-m5. It selects ON before ALT, one witness per covered level. The cut uses floor(q times macro count) for q in {0.25,0.5,0.75}, and the midpoint uses floor(length/2). Insert 12 neutral frames on the indicated stream and shift its remaining inputs. Continue the other stream on schedule, padding the end with neutral keys, or shift both. Success is the engine win flag during the resulting sequence. No catch-up grace period beyond the insertion. The match condition is shared across two role comparisons at each cut.
* coverage.mjs checks search32 controls separately. A split i counts a level if the first ON win occurred by i or the first ALT win by 1500 minus i. This models independent fixed-prefix searches with no exchange or dynamic reassignment. Some algorithms depend on remaining budget. Treat these as projections, not executed trials.
* events.mjs reads five winning input sequences on dist-m5. Frame 1 is the first route byte after the neutral initialization. Lever on means normalized value above zero, pusher down means at least 0.5. Logs are sensor changes, not assertions about intent or which body caused an event.
* response.mjs tests only unresolved boundary cases for extra response lengths. The list in response.json is incomplete by design on already successful cases. It cannot estimate the unconditional success rate of waiting three frames.
* control.mjs runs the existing dist-m1c evaluation CLI with round3.json, 250 starts on each of four maps, random seed 121226. It reuses the existing cached canonical moves. No per-frame timing claim in this audit includes the whole browser. This is a fresh draw from the same four maps. The 939 unique level/role/source/target tuples include repeated moves at different perturbations. Exact start vectors are not in this CLI output.
* splice.mjs exposes the local compiled Mover helpers in memory. It replays the selected M2 routes on dist-m5. The compiled movectl.js hashes match dist-m1c. Each trial starts from a saved real prefix, with the clock restored too. The endpoint and its lever/button signature come from the original move. One active side receives learned keys until first satisfying the Mover test, then idle until the original boundary. The other side follows its original input. The original suffix runs until win, death or end of tape. This is a fixed-duration replacement with oracle endpoint guidance. No full chained controller is implemented. The original route must still win after all restores. stop-control.mjs follows the same protocol with the original keys until first hit. JSON indices i and k are zero-based macro and start offset. changed counts frames with a different three-bit action on that side.
* repair.mjs replays the 36 one-frame discrepancies with endpoint success and suffix failure. It saves the post-substitution state before the suffix and tries all six legal actions on one side at a time on the very next tick. The other role and all later keys remain unchanged. A no-edit control must lose. The response set has hindsight knowledge and is a finite diagnostic. Actor 0 is fire and 1 water. Actions 0–2 are left, neutral, right and 3–5 add jump.
* summarize.py and verify.py regenerate the tables and cross-check counts. Determinism tests apply to these saved variants. No fresh 32-level search, CI verification, live browser profiling, external artifact inspection or human trial was performed.

## Source map

Primary local base is [the bot worktree](../.claude/worktrees/ai-rl-bot/). Within it, start with [handoff](../.claude/worktrees/ai-rl-bot/bot/HANDOFF.md), [v2](../.claude/worktrees/ai-rl-bot/bot/results/plan_v2_2026-12-07.md), [v3](../.claude/worktrees/ai-rl-bot/bot/results/plan_v3_2026-12-07.md), the [core inventory](../.claude/worktrees/ai-rl-bot/bot/results/core_rebuild_plan_2026-12-06.md), [holds diagnosis](../.claude/worktrees/ai-rl-bot/bot/results/holds_diagnosis_2026-12-07.md), [M1 findings](../.claude/worktrees/ai-rl-bot/bot/results/m1_findings_2026-12-07.md), [overnight results](../.claude/worktrees/ai-rl-bot/bot/results/overnight_2026-12-07.md), [training history](../.claude/worktrees/ai-rl-bot/bot/results/training.md), [M1c](../.claude/worktrees/ai-rl-bot/bot/results/m1c_spike.md) and the [November blueprint](../docs/SYNC_RL_Research_Blueprint_2026-11-14.md). The Downloads branch audit, academy curriculum, playbook, local decision memories and older roadmaps serve different purposes. A dated proposal or teaching exercise carries less evidentiary weight than a trace. The attached v3 was read in full. Larger collections were searched, indexed and reviewed selectively for SYNC evidence. Other projects, private chat histories, unrelated game assets and credentials were outside scope.

