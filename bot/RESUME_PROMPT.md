Resume the Fireboy & Watergirl RL partner bot work in the worktree
C:\Users\jayan\GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot (branch ai-rl-bot).

First read bot\HANDOFF.md in that worktree (state, decisions, running processes, unfinished work, how to
verify) and the memory file rl-bot-ship-plan.md. If HANDOFF.md starts with "STATUS: COMPLETE", do nothing.

Otherwise: restart any unfinished, dead training run with
`powershell -NoProfile -ExecutionPolicy Bypass -File bot\start_run.ps1 -Run <name>` (never kill a live one);
continue the unfinished items in HANDOFF.md (you may use subagents); verify with `npm --prefix engine test`
(version.ts and leveldigests.json unchanged), `bot\.venv\Scripts\python.exe -m pytest bot/tests -q` and
`cd app; npx tsc --noEmit -p tsconfig.json`; commit each verified phase locally with no Claude attribution;
do not push, open PRs, or enable FBWG_SOLO_AI in production. If bot\runs\full\eval\gate.json shows the gate
passed, export the policy into app\public\models, wire policy 'rl', verify and commit locally, then leave a
note asking the owner to push. Update bot\HANDOFF.md at the end of every run.
