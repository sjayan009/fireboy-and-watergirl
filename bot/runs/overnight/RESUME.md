# Overnight resume instructions (2026-12-06)

Read by a scheduled session if the main session stopped (usage limit). Owner: Jayan (asleep). Rules that always
hold: no subagents; never push, open a PR, or merge; no Claude attribution in commits; commit locally per verified
phase; never touch Supabase secrets; ask nothing that blocks — leave questions in the morning report.

1. Check bot/runs/overnight/heartbeat.txt. If it was modified less than 60 minutes ago, another session is
   working: write one line to bot/runs/overnight/resume.log ("skipped, heartbeat fresh") and stop.
2. Otherwise you are the worker now. Write the current time into heartbeat.txt and keep doing so at least every
   30 minutes while you work.
3. Read, in order: bot/HANDOFF.md (newest UPDATE first), bot/results/overnight_2026-12-06.md (the plan and
   progress log; append to it as you go).
4. Two worktrees:
   - C:\Users\jayan\GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot (branch ai-rl-bot):
     the Go-Explore searches (bot/runs/search32, rerun32 queued) run from its engine/dist. NEVER rebuild its
     engine/dist and never change its bot/*.py imports while bot/runs/search32/pid.txt's process is alive
     (schema 10 there; a mismatch kills the search on its next retry).
   - ...\worktrees\ai-rl-bot-nav (branch ai-rl-bot-nav): step 2 (jump-aware door distances, navdist.ts,
     schema 11). Build and test here: `npx tsc -p tsconfig.json` in engine/, Python with
     ..\ai-rl-bot\bot\.venv-train\Scripts\python.exe -m pytest bot/tests.
5. Continue the plan's unchecked items in order. Verify each with tests before committing on its branch.

Already automated (do not redo by hand): the nav worktree's bot/runs/overnight_chain.py (detached) waits for
wp_pilot1, evaluates it (bot/results/eval_wp_pilot1.*), starts wp_pilot2 from its weights (timing-variety arm if
the pilot moved its starts at least halfway back, else 6M more steps of the same), evaluates that, and appends
the numbers to the morning report. Its log: ai-rl-bot-nav/bot/runs/overnight_chain.log. bot/route_watch.py
(detached) checks each new search win into bot/results/route_watch.jsonl. Check both are alive; restart only a
dead one. Then finish the morning report: a short summary at the top of bot/results/overnight_2026-12-06.md.
