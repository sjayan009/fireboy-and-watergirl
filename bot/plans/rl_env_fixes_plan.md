# RL env fixes for Local Play: Opus subagents build, I verify

## Context

The training env on branch `ai-rl-bot` (`bot/*.py`, `engine/src/bot/envserver.ts`, `envfacts.ts`) passes its 15 checks. But it was designed for online play, and the bot will only ship under **Local Play → Solo + AI** on the hosted site. Local Play runs with no network session (`embed.ts` `step()`), so there is no input delay. The env's audit found:

- the hard-coded 4-frame delay
- a raw, page-global clock in the observation
- an invisible seesaw base (adventure 10, speed 5)
- hidden door progress, fan phase, grounded state and the jump latch
- a memory ceiling of about 18 envs per Node process
- no Python requirements and no CI

The goal is to fix those env gaps and update the docs for Local Play. **Out of scope** (yours to write): the Gymnasium wrapper, reward, termination and scripted partner.

Decisions already made: env fixes only; training delay random 0–2 per episode, passed at reset; rewrite both docs; land as verified commits on `ai-rl-bot`, pushed, with no PR.

## Ground rules for every subagent

- Model **opus**, `general-purpose`, working in `C:\Users\jayan\GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot`.
- **Never touch** `engine/src/{game,flash,box2d,net}`: they are hashed into ENGINE_VERSION. Bot code stays in `engine/src/bot/` and `bot/`.
- **No commits, no pushes, no git stash.** I commit after verifying.
- **Build:** `cd engine && node scripts/version.mjs && node C:/Users/jayan/GeorgiaTech/Research/fireboy-and-watergirl/node_modules/typescript/bin/tsc -p tsconfig.json`. The worktree has no node_modules; never link one in.
- **Python:** run plainly, without `-I`, because numpy lives in the user site-packages.
- Keep the existing style: plain functions, comments that explain why, no new dependencies.
- **Report back:** files changed, each new STATE field and protocol byte, each new check, and the full `check_env.py` output.

## Step 0: me, before any agent

- Bring `ai-rl-bot` up to date with `origin/main`, which is 12 commits ahead. The only `game.ts` change is to the menus. Use `sync_with_base_branch` if the app made this worktree, otherwise `git merge origin/main`.
- Rebuild, run `python bot/check_env.py`, and confirm 15/15 still pass as the baseline.

## Step 1: two agents in parallel

### Agent A1: observation and protocol (`envserver.ts`, `envfacts.ts`, `bot/fbwg_env.py`, `bot/check_env.py`)

1. **Delay per reset.** `OP_RESET` gains a trailing `u8 delay`, and the queue is sized from it. `EnvClient.reset(env, mode, num, delay=0)`. Remove the `DELAY` constant from both files. The delay check is parametrised over 0, 1 and 2: the first move happens exactly at step `delay`, and reset clears the queue.
2. **Level time instead of the global clock.** The `clock` STATE field becomes `timecount` (`lv.timecount`, frames since the level started, the same counter the fans use). In `encode()`, scale it by a named constant and append `sin(timecount/10)` and `cos(timecount/10)` for the fan cycle (game.ts:2041 uses `detSin(this.timecount / 10)`). The clock-isolation check keeps its purpose by asserting on `timecount`. Setting the global clock per env (`setClock`) stays, because the medal timer still reads it.
3. **Grounded and jump latch.** New fields `fire_grounded`, `water_grounded`, `fire_jump_latched`, `water_jump_latched`, from `lv.allowjump1/2` and `lv.prohibjump1/2` (game.ts:1824, 1971). Holding Up doesn't jump again, so the agent needs the latch.
4. **Door progress.** `fire_door_open` and `water_door_open`: the `finish1`/`finish2` clip's `currentFrame` mapped from 1..22 to 0..1 (game.ts:2085–2125).
5. **Diamond counts.** `red_count`, `blue_count`, `green_count` from `myContactListener.{RedCount,BlueCount,GreenCount}`.
6. **Rounding.** Add a `cell(x, y)` helper in `fbwg_env.py` using `floor(v + 0.5)` to match JS `Math.round`, and use it everywhere `round()` turns a position into a cell.
7. Bump `SCHEMA_VERSION` to 3, update `STATE_FIELDS` and the envserver.ts header doc, and keep the TS and Python constants matching.
8. **New checks in `envfacts.ts`:**
   - Standing on the floor reads grounded, and mid-air does not.
   - Holding Up sets the latch.
   - A character placed in its door drives door progress to 1 before level-complete fires.
   - Collecting a diamond increments the right count.

### Agent C: docs (`docs/AI_BOT_ROADMAP.md`, `docs/AI_BOT_TWO_WEEK_PLAN.md` only; no builds)

Rewrite for **Local Play → Solo + AI** and keep everything else. Facts to use, each with a file:line I'll check:

- Local Play has no NetSession and no input delay (`embed.ts` `step()`, the tick's else-branch). The bot's lag is its own decision time, so training randomises the delay over 0–2.
- The live clock is global since page load. The env uses `timecount`.
- Local games never reach the leaderboard. `leaderboard()` reads only `pair_progress` (`supabase/migrations/0011_leaderboard.sql`), and solo saves go to `sync_solo_progress` (`app/src/solosave.ts:98`). So the Day 2 leaderboard flag and its database test are dropped. The "zero desyncs / replays verify / leaderboard" bars become notes for a possible online future.
- BotTransport, the session input path and the 4-frame lead become "online only, not planned".
- **New open items:**
  - Bot-helped games write medals, best times and level unlocks to the player's save (`Recuent` → cookie → `sync_solo_progress`). Decide whether to mark them.
  - The human's WASD and arrow keys write the same flags (`Game.keyPressed`, game.ts:4726), so the bot character's keys must be blocked.
  - A TypeScript copy of the encoder and BFS, with a test that it matches the Python one, is needed in the browser.
  - Which character the bot plays must be in the observation once the wrapper exists.

## Step 2: Agent A2, after A1 is verified (same files)

1. **Static obstacles outside the grid.** `OP_INFO` gains a second `ROWS*COLS` byte mask: cells whose centre lies inside a non-sensor shape on a static body that isn't the ground, a diamond or a door (use the shape's point test, not its bounding box). Today that means `RomanBase`.
   - `LevelInfo` gets an `obstacles` field.
   - `encode()` ORs it into the `solid` channel, and `bfs_field` treats it as wall. Pass it in, don't re-derive it.
   - The grid-equals-level-file check stays on `grid`.
   - New check: adventure 10 and speed 5 have mask cells and every other level has none.
2. **Level cache cap.** A per-env LRU of built levels, cap from `argv[3]`, default 4. A miss rebuilds, which costs about 20 ms. Comment the measured cost of about 242 MB per env holding all 32 levels, against Node's 4.5 GB heap.
   - New check: an env cycling 10 levels with cap 2 still restores exactly.
3. Update `view_env.py` for the obstacles mask and the new reset signature.

## Step 3: Agent D, after A2 is verified

- `bot/requirements.txt`: numpy and matplotlib, pinned to the versions that work on Python 3.15.
- Time `python bot/check_env.py` (default episodes) on this machine.
- If it runs under about 3 minutes, add a step to `.github/workflows/fast.yml` after the engine build: set up Python 3.15, install numpy, run the check. Otherwise report the time and add nothing.

## How I verify, independently of each agent's report

For every agent:

1. **Read the whole diff myself.** Check `git diff --stat` only touches the files allowed, and that `engine/src/{game,flash,box2d,net}` and ENGINE_VERSION are unchanged.
2. **Rebuild from clean** and run `check_env.py` and then `check_env.py --episodes 1000`. Every check must pass.
3. **My own probes**, not the agent's tests (scratchpad `probe.mjs`, `bodies.mjs`, `cells.py`, extended):
   - **A1:**
     - Step a server env after burning thousands of global-clock frames: `timecount` reads level-relative.
     - Delay 0, 1 and 2 each first move at the exact step.
     - During random play, the grounded field equals `allowjump` read straight from a parallel headless level.
     - Door progress hits 1 before `complete`.
     - Schema constants match between TS and Python.
   - **A2:**
     - The mask covers exactly the RomanBase triangles found by `bodies.mjs`, and BFS distances route around them.
     - 32 envs rotating through all levels with cap 4 stay well under the heap limit (RSS sampled).
   - **C:** check every factual claim against the cited file:line, and confirm nothing about the wrapper or reward got designed beyond open items.
   - **D:** install from `requirements.txt` into a fresh venv, run the check, and check the workflow syntax.
4. **Mutation test: make sure each new check can fail.** Break the code on purpose (off-by-one delay, door progress unscaled, mask skipped, LRU never evicts), confirm the matching check fails, then restore with `git checkout -- <file>`.
5. **Commit and push.** Once a unit passes, I commit it to `ai-rl-bot` with a message in the repo's style, no Claude trailers, and authored as the repo's git user. After the last unit I push and read that push's `fast` run once. If I find something wrong, I send the agent back with the exact failure, or fix it myself if it's small, and verify again.

**Order:** Step 0 → A1 and C in parallel → verify both, commit → A2 → verify, commit → D → verify, commit → push → final full `check_env --episodes 1000` and report.
