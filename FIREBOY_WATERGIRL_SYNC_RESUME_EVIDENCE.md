# Fireboy & Watergirl + SYNC: Resume Evidence Report

**Subject:** Jayan Sirikonda, CS undergraduate, Georgia Tech
**Repository:** https://github.com/sjayan009/fireboy-and-watergirl (public, `main` at `0cb096c`/`f3f84d7`, 225 commits on `main`, 74 merged PRs)
**Research spec:** `SYNC_RL_Research_Blueprint_2026-11-14.md` (the only copy found on this machine, in `Downloads/`; no "(2)" variant exists locally, so this file was treated as authoritative)
**Prepared:** 2026-11-25
**Method:** source reading on `main`, `ai-rl-bot`, `ai-rl-research` and the deleted env at commit `0a37180`; GitHub Actions logs; Supabase project metadata (aggregate counts only); and three measurements taken for this report (listed in §21, marked **MEASURED-2026-11-25**).

> **Evidence labels used throughout**
> - **CI** — appears in a GitHub Actions log, with the date
> - **MEASURED-2026-11-25** — run on this machine for this report (Intel Core Ultra 9 185H, 22 logical CPUs, Windows 11, Node v24.22.1)
> - **DOC** — stated in repo documentation or code comments and not re-measured here
> - **LOCAL-ONLY DOC** — the document exists on disk but has been gitignored since the 2026-10-14 public-history rewrite, so a reader of the public repo cannot see it
> - **CALC** — derived arithmetically from other numbers
> - **PROPOSED** — appears only in the SYNC blueprint or roadmap

---

## 1. Executive Summary

This repository is not a browser clone. It started as one 2 MB compiled Flash binary with **no source code**. It is now:

1. **A deterministic, headless TypeScript game engine.** It was recovered from AVM2 bytecode through a custom Python toolchain. The simulation is a pure function of `(mode, level, input log)`. All 32 levels are pinned by state digests, and Chromium, Firefox and WebKit produce the same bit-exact digest `aba863c1` after 600 frames (**CI, 2026-11-24**).
2. **A production rollback-netcode multiplayer system.** Two peers exchange only 3 input bits each per frame, over WebRTC data channels deliberately configured unreliable and unordered. Packets are at most 65 bytes and carry 32 frames of redundancy. A reflective in-place world snapshot, desync detection over exact IEEE-754 bits, and automatic replay-based resynchronization complete the design. It was validated across **768 seeded network scenarios with zero desyncs** (**CI, 2026-11-24**).
3. **A deployed full-stack product.** It runs on Cloudflare Workers static assets with Supabase (Postgres + RLS, Auth with MFA and recovery codes, Realtime). A **deployed** authenticated Edge Function brokers short-lived Cloudflare TURN credentials. A session-preserving PathManager migrates a live game between direct RTC and the relay. A replay verifier re-simulates leaderboard submissions in isolated worker threads.
4. **The foundation for SYNC.** SYNC is a cooperative human–AI RL research program. **Status today:** the research specification, a 24-week learning curriculum, an 870-line implementation roadmap and a first RL-environment prototype exist. The prototype was a Node env server with a binary IPC protocol, a schema-versioned handshake, a 241-float state vector plus an 18-channel tile tensor, and **21/21 invariant checks passing in CI at ~6.8K frames/s**. That prototype was **deliberately deleted on 2026-11-14 to be rebuilt as a learning exercise**. **No RL policy has been trained. No partner model, ontology, planner, or human study exists.** Solo + AI is a disabled "soon" card in the UI.

The completed systems engineering supports strong SWE, networking and performance bullets on its own. SYNC is best presented as **active research engineering**: a formalized research design, a characterized and verified simulator, and a working environment prototype. It should not be presented as results.

---

## 2. Five Strongest Findings

| # | Finding | Why it is rare | Evidence |
|---|---|---|---|
| 1 | **Determinism engineered end to end.** Seeded scenery RNG, deterministic trig replacing `Math.sin/cos/atan2`, a frame-driven clock replacing `getTimer()`, hashing of exact float bits. Identical digests across 3 JS engines. | Most web games are not bit-reproducible across engines, and none of this existed in the original | `engine/src/box2d/dettrig.ts`, `net/rng.ts`, `game/game.ts:138-167`, `net/hash.ts`, `test/crossengine.mjs`; CI 2026-11-24 |
| 2 | **Measurement-driven rollback design.** A go/no-go threshold was set *before* building (snapshot under 4 ms: ring; 4–15 ms: single snapshot; over 15 ms: lockstep). The result landed in the middle band, which produced an unusual "one snapshot + resimulate" architecture: 1.4 MB vs 17 MB memory (DOC), and 1.18 MB constant over 3,400 frames (CI). | Shows engineering judgment, not just implementation | `engine/src/snapbench.ts:1-23`, `net/session.ts:29-41,1360-1410` |
| 3 | **Reflective, allocation-light, reference-preserving snapshot** of a ~26K-object / ~108K-field live object graph. Optimized 11.3 to 4.7 ms (DOC) using typed-array storage, non-enumerable generation stamps instead of `Map` lookups, and `for…in` into cached key lists instead of `Object.keys`. Measured today at 3.8 ms capture / 2.4 ms restore on adventure 1. | Profiling-driven systems optimization inside a JS VM | `engine/src/net/snapshot.ts` (header lines 1-70 document the census); MEASURED-2026-11-25 |
| 4 | **Fault-tolerant multi-path transport.** Unreliable/unordered RTCDataChannel, Cloudflare TURN via an authenticated broker (deployed, v8 ACTIVE), and a Supabase Realtime emergency relay. Live migration between paths keeps the same NetSession, generation and run serial (local: relay fallback 19.7 ms, fresh RTC 817 ms). | Real distributed-systems failure handling: nonces, generations, dedup, bounded retries | `engine/src/net/webrtc.ts`, `app/src/net/pathmanager.ts`, `supabase/functions/turn-credentials/handler.ts`; LOCAL-ONLY DOC `docs/benchmarks/NETWORK_ROLLOUT_BENCHMARK.md` |
| 5 | **RL environment prototype with correctness-first design** (now superseded). 25 invariant checks, including "the env equals the whole Game in hash, state and grid before and after a restore on every level". Binary length-prefixed IPC, N envs per Node process, schema/engine-version handshake. 21/21 passed in CI at 6,796 frames/s (8 envs, random agent). | Unusually rigorous for a first RL env; it found real engine traps (below) | commit `0a37180` (`bot/`, `engine/src/bot/`); CI run 42447686293 (2026-11-08) |

**Hidden finding worth knowing before any RL work** (MEASURED-2026-11-25): `LevelHost.step` runs the level's physics **twice per frame**: once through the level's own `ENTER_FRAME` listener inside `enterFrameTree`, and once through an explicit `lv.Update()`. After 100 frames, `timecount` is **200** under `LevelHost` vs **100** under the website loop. The SYNC blueprint's sample adapter wraps `LevelHost` directly, so it would train on double-speed physics that do not match the shipped game. The roadmap on `ai-rl-bot` already documents this and prescribes stepping the way `embed.ts` does.

---

## 3. Project History and Ownership

**Timeline** (from `git log`; history was rewritten on 2026-10-14, so early dates reflect the squashed initial import):

| Date | Milestone |
|---|---|
| 2026-08-27 | Archive dump (SWF + Internet Archive metadata) is the only input |
| 2026-08-30 | `9051ee0`: engine, rollback session, snapshot, WebRTC, soak and net matrix in the first public commit |
| 2026-09-04 | `eceaac5`: full-shell replay verifier (`engine/src/verified.ts`) |
| 2026-09-11 | Workers deployment verified; renderer and network benchmarks recorded |
| 2026-09-12 | PRs #22–#27: clock sync, 2× rollback window, TURN broker, relay edge publishing, PathManager migration, presentation smoothing |
| 2026-10-04/05 | Two security-audit runs; PRs #35, #40, #41, #42 close findings |
| 2026-10-07 | PR #49: frozen spectators, relay deadlocks and level-start lurch fixed (3 production bugs) |
| 2026-10-14 | Repo made public; history rewritten to remove copyrighted SWF and decompiled AS3 |
| 2026-10-24 → 11-08 | `ai-rl-research` / `ai-rl-bot`: ML notes, roadmap, RL environment v1 (schema 8) |
| 2026-11-14 | `4d71ca5`: env v1 deleted for a from-scratch rebuild; `0122ec6`: roadmap rewritten around the SYNC curriculum |

**Ownership classification**

| Category | Components |
|---|---|
| **Third-party, not claimable** | Game design, levels, art, audio (Oslo Albet, 2009); Box2DFlash 2.0.2 physics algorithms (zlib) |
| **Generated from third-party code by Jayan's tooling** | `engine/src/box2d/box2d.ts` (10,924 lines), `game/game.ts` (5,137), `flash/symbols.ts` (3,646), all emitted by `tools/as3_to_ts.py`, `gen_game.py`, `gen_symbols.py`. Claimable: **the translation toolchain and its verification**. Not claimable: the physics. |
| **Engineering implemented or directed by Jayan** | `tools/` (3,482 lines Python: AVM2 parser, bytecode level extractor, asset export), ~13.7K handwritten engine lines (Flash shim, netcode, snapshot, hashing, renderer, tests), `app/` (13.4K lines), 46 SQL migrations (6.9K lines), Edge Functions, CI, the verifier worker, and the RL env v1 |
| **AI-assisted** | Development used AI coding assistants under Jayan's direction (commits are authored under Jayan's accounts). Resume wording should use "built/designed", and Jayan should be ready to explain every design decision in §33 from memory. |
| **Collaborative** | No other human contributors appear in the history |
| **Learning artifacts written by hand** | `ML-Research/ml_from_scratch.py` (fill-in-the-blanks CS231n-style practice), weight-space research notes |

Do **not** claim: inventing the game, designing levels, writing Box2D, or "first Fireboy & Watergirl RL agent" (the blueprint cites prior RL attempts).

---

## 4. Complete System Architecture

```mermaid
flowchart TB
  classDef done fill:#d4edda,stroke:#2e7d32,color:#111
  classDef dev fill:#fff3cd,stroke:#b8860b,color:#111
  classDef prop fill:#e3e8f7,stroke:#3f51b5,color:#111,stroke-dasharray:5 4

  subgraph REC["Recovery (offline, Python)"]
    SWF["2 MB SWF"]:::done --> TOOLS["tools/: AVM2 parser, level extractor x2,<br/>as3_to_ts, gen_game, asset export"]:::done
  end
  TOOLS --> ENG
  subgraph ENG["engine/ (Node + browser)"]
    BOX["box2d.ts (generated Box2DFlash 2.0.2)<br/>+ dettrig.ts"]:::done
    GAME["game.ts (generated) + flash.ts shim<br/>frame clock, seeded RNG"]:::done
    HASH["hash.ts: FNV-1a over IEEE-754 bits"]:::done
    SNAP["snapshot.ts: reflective in-place snapshot"]:::done
    SESS["session.ts: rollback + lockstep,<br/>time sync, adaptive delay, resync"]:::done
    PROTO["protocol.ts: 65-byte packets,<br/>epochs, 32-frame redundancy"]:::done
    REND["renderer: Canvas, interpolation,<br/>cached rasters"]:::done
    HOSTS["GameHost (website) / LevelHost (tests)"]:::done
  end
  subgraph NET["Transports"]
    RTC["RTCDataChannel unreliable+unordered"]:::done
    TURN["Cloudflare TURN via<br/>turn-credentials Edge Fn (deployed)"]:::done
    RELAY["Supabase Realtime emergency relay"]:::done
    PM["PathManager live migration"]:::done
  end
  subgraph APP["app/ + Supabase"]
    AUTH["Auth: email codes, Google, MFA,<br/>recovery codes, Turnstile"]:::done
    DB["Postgres: 46 migrations, RLS,<br/>monotonic pair_progress merge"]:::done
    QM["Quick Match, friends, spectating"]:::done
    VER["Replay verifier (worker threads, Docker)"]:::done
    CF["Cloudflare Workers static deploy<br/>+ deployed.yml version gate"]:::done
    SOLO["Solo + AI card ('soon')"]:::dev
  end
  subgraph SYNC["SYNC research"]
    ENV1["RL env v1 (deleted 2026-11-14,<br/>recoverable at 0a37180)"]:::dev
    ENV2["research/env rebuild (Module 03)"]:::dev
    CURR["Curriculum + roadmap + blueprint"]:::dev
    SCRIPT["Scripted partner / buddy"]:::prop
    PPO["PPO motor policy, options"]:::prop
    BELIEF["Partner-belief model"]:::prop
    ONT["Typed task graph + provenance"]:::prop
    CF2["Isolated counterfactual rollouts"]:::prop
    HUM["Opt-in human study"]:::prop
  end
  SESS --> SNAP & HASH & PROTO
  HOSTS --> GAME --> BOX
  SESS --> HOSTS
  PROTO --> RTC & RELAY
  RTC --> TURN
  PM --> RTC & RELAY
  APP --> ENG
  ENV1 --> GAME
  ENV2 -.-> GAME
  SCRIPT -.-> SOLO
  PPO -.-> ENV2
  BELIEF -.-> PPO
  ONT -.-> CF2
  CF2 -.-> SNAP
```

Legend: green = completed; yellow = currently developing (or existed and is being rebuilt); dashed blue = proposed by SYNC only.

**Hardest problems solved and their trade-offs**

| Problem | Decision | Trade-off |
|---|---|---|
| No source code | Generate TS from AVM2 bytecode; never hand-edit generated files; recover level grids by two independent routes (bytecode stack machine and decompiled-source scanner) and cross-check them | Generated code is ugly but auditable as a diff; physics stays on the exact Box2DFlash 2.0.2 solver |
| Cross-engine float drift | Replace trig, seed `Math.random`, drive the timer from frames, hash exact bits | One deliberate divergence from the original: `getTimer()` is frame-driven (`game.ts:138-149`) |
| Snapshot is 100× dearer than a frame | One snapshot at the settled frontier, refreshed every `snapLag=8` frames; corrections rewind further and resimulate | Longer resims (deepest 23 frames in CI) in exchange for 8× fewer captures |
| Unreliable networks | No ACKs, no retransmission, no ordering; every packet repeats 32 frames | About 16 extra bytes per packet buys immunity to loss and head-of-line blocking |
| Rollback re-runs side effects | `step(…, replaying)` suppresses sound and save writes; durable progress is released only from the confirmed frontier | Host code must keep machinery outside the walked graph (closures) |
| Deploy-time version skew | Trailer outside the body's Fletcher-16, so old clients ignore new fields | Trailer needs its own checksum |

---

## 5. Deterministic Simulation

**How identical joint inputs reproduce identical states.** Each frame runs `tickClock(); applyInput(lv, bits); advanceTree(lv); enterFrameTree(lv)` (`embed.ts:816-821`, `net/gamehost.ts:51-60`). Every nondeterminism source has been removed:
- **Trig:** `box2d/dettrig.ts` replaces `Math.sin/cos/atan2/acos`. `trigcheck.ts` bounds the error against `Math.*` (max 0.704 ulp sin/cos, 1.0 atan2, 1.956 acos; CI log).
- **Randomness:** `level.as` calls `Math.random()` 10 times per level for scenery. `net/rng.ts` seeds mulberry32 from FNV-1a(mode, level) using only 32-bit integer ops. An earlier LCG multiplied past 2^53 and produced host-dependent numbers (documented bug).
- **Time:** `getTimer()` becomes `round(frames·1000/26)`, so medals are deterministic.
- **Order:** bodies are hashed in Box2D world-list (creation) order.

**State fields in the hash** (`net/hash.ts:51-79`): every body's position x/y, angle, linear velocity x/y and angular velocity (as raw IEEE-754 bits); the body count; contact-listener `finish1/finish2`, `Red/Blue/GreenCount`, `deadFire/deadWater`; level `RDcount/BDcount`, `ended`, `pause`; and both exit doors' `currentFrame`. **Not hashed:** the module clock and `lv.timecount`. Divergence in those surfaces only indirectly, for example through fan forces in body velocities, or the medal award. Hash cost is ~0.004 ms per level (MEASURED-2026-11-25), and the doc states 8 µs.

**How snapshots preserve object references** (`net/snapshot.ts`): a breadth-first, non-recursive walk from the host records every own enumerable field into typed arrays. Object refs become integer ids, and restore writes values **back into the same instances**. Identity survives, objects created after the snapshot become unreachable, objects destroyed after it come back, and keys added after the snapshot are deleted. Functions and host objects (`FOREIGN`: images, audio, RTC, DOM) are opaque references.

**How physics state is restored:** Box2D state is ordinary JS object fields reached by the same walk. There is no special serializer. The module clock is saved beside the snapshot (`LevelHost.save/load`, `levelhost.ts:57-66`).

**How deterministic replay is validated:**
- `determinism.ts`: 600 frames reach `aba863c1` (CI)
- `leveldigests.ts`: 32 levels × 3,000 frames pinned (CI)
- `soak.ts`: 32 levels × 10,000 frames run twice and compared every 1,000 frames, with `verify(true)` cross-checking the snapshot field cache. **640K frames in 132.3 s on a GitHub runner** (CI 2026-11-24)
- `test/crossengine.mjs`: Chromium, Firefox and WebKit reach the same digest (CI)
- `snapbench.ts`: restore, then the next 30 frames must hash identically, on every level (CI and local)
- Replay verifier: `verified.ts` re-simulates through the full `Game` shell

**How generated code is isolated:** generated files live in `engine/src/{game,flash,box2d}`, which are hashed into `ENGINE_VERSION` (`temple-ff69815e…`). Peers on different builds refuse to pair, and the verifier refuses unknown engine versions.

**Module-level clocks and parallel environments** (MEASURED-2026-11-25): two levels stepped alternately in one process produce the **same state hash** as one level alone (`954ba038`), but the shared clock reaches 6,000 instead of 3,000 and `getTimer()` reports 230,769 ms instead of 115,385 ms. **The state hash cannot detect clock contamination**, and a contaminated clock awards the wrong medal. Other process-global state: `SoundBus.frame/replaying` and the save-store factory (`setSaveStore`). **Separate level instances do run independently** (separate Box2D worlds; 2.18 MB heap each, MEASURED), provided the clock is saved and restored per instance. Env v1 did exactly that, and its "envs in one process stay isolated" check passed in CI.

**Blueprint claims verified**

| Blueprint claim | Verdict |
|---|---|
| 32 levels | **Verified:** adventure 17 + puzzle 9 + speed 6 (`verified.ts:43`, `soak.ts:28-32`). These are 32 hand-designed levels, **not** 32 independent task families. |
| ~26 Hz simulation | **Verified:** `TIME_STEP = 1/26` (`embed.ts:42`), session `timeStep` default; 38.46 ms budget |
| ~0.04 ms resimulation | **DOC only:** no harness in the repo measures it. MEASURED-2026-11-25 website-loop step: **median 0.083 ms** (0.048–0.152) on the 14 levels still live after 1,000 scripted frames; `LevelHost.step` median 0.150 ms (2 physics updates). The roadmap (`ai-rl-bot`) separately states 0.0135 ms (DOC). Same order of magnitude; workload-dependent. |
| ~4.7 ms snapshot | **DOC.** Measured today on adventure 1: **3.805 ms capture / 2.365 ms restore** (engine suite). Across all 32 levels (scratch bench, after 1,000 frames): capture median 6.4 ms (4.1–11.8 ms), restore median 2.8 ms (2.2–4.9 ms). |
| 3 bits per character, 6 per frame | **Verified:** `packInput`/`applyInput` (`hash.ts:82-97`) |
| Reference-preserving snapshot is not an independent branch | **Verified, and correctly stated in the blueprint.** Restore mutates one world, so two snapshots cannot be stepped concurrently. |

---

## 6. Physics and Game Engine

- **Physics:** Box2DFlash 2.0.2 machine-translated (`tools/as3_to_ts.py`) to keep the original solver's behaviour. `engine/PORT.md` lists the places where AS3 → TS is *not* a syntactic rewrite (int/uint wrapping via `i32/u32`, etc.).
- **Flash platform shim** (`flash/flash.ts`, 631 handwritten lines): display list, real playheads (exit-door `currentFrame` gates completion, so frame counts recovered from the SWF are simulation state), `ENTER_FRAME` dispatch, `SoundBus`.
- **Mechanics** (all inherited, running unmodified): character forces and jump latches, water/lava/goo hazards, levers, pushers (pressure plates), doors, fans with a `detSin(timecount/10)` strength cycle, seesaws, ropes and pulleys, boxes, diamonds, 29×39 tile grids plus 316 entity placements (`extracted/entities/`).
- **Headless execution:** `game/headless.ts` replaces the `Game` parent with a counter for `GameOver`/`Recuent`, so death and completion are assertable in Node.
- **Newly implemented vs inherited:** inherited covers level logic, physics and contact rules. New: the platform shim, determinism fixes, the hosts, snapshot, hashing, netcode, renderer, headless harness, verifier and tests.
- **Level transitions / save:** `game/save.ts` `SaveStore` interface, a `MemorySave` for the verifier, and per-pair cloud progress via `app/src/pairsave.ts`.

---

## 7. Multiplayer and WebRTC

| Component | Problem | How it works | Files |
|---|---|---|---|
| Transport interface | Three link types, one session | `send/onMessage/onClosed/rttMs/pacingMs`; `onClosed` separates "dead" from "slow" | `engine/src/net/transport.ts` |
| RTCDataChannel | Low latency without head-of-line blocking | `ordered:false, maxRetransmits:0` (`webrtc.ts:317-319`); signalling over the existing rendezvous channel; bounded ICE queue (50) and SDP size (64 KB) against hostile peers | `engine/src/net/webrtc.ts` |
| STUN/TURN | NAT traversal | Public STUN fallback; Cloudflare TURN credentials (4 h TTL) from `turn-credentials`, which validates the user (`getUser`), charges a per-user DB budget (`spend_turn_credential`), allowlists response fields and never logs secrets. **Deployed: ACTIVE, version 8** (Supabase project listing, 2026-11-25). Static TURN URLs in builds are rejected. | `supabase/functions/turn-credentials/handler.ts`, `app/src/net/turn.ts` |
| Forced relay | Test relay-only behaviour | `?forceTurn=1` (dev only) sets `iceTransportPolicy:"relay"`; `FBWG_FORCE_RELAY=1 node app/test/twopeople.mjs` | `webrtc.ts:250-262` |
| Emergency relay | Both RTC routes fail | Supabase Realtime carries input; changed bits publish immediately, held input coalesces onto a 115 ms heartbeat. Regional queue p95 **219.13 → 48.33 ms** (LOCAL-ONLY DOC). | `app/src/net/realtime.ts` |
| PathManager | Switch paths without restarting the game | Fresh nonce and generation per attempt; `PATH_HELLO/ACK/READY/ACTIVE`; bounded dual-send overlap with byte-exact cross-path dedup; up to 6 retries per outage, reset after 30 s healthy; 6 s silent-failure heartbeat. Local Chromium: relay in **19.7 ms**, fresh RTC in **817.1 ms** from failure, same hash `86fe42ec` (LOCAL-ONLY DOC). | `app/src/net/pathmanager.ts` (541 lines) |
| Pair channel / rooms | Invitations, presence, signalling lanes | Per-lane reconnect buffers, so signalling cannot evict gameplay history; per-attempt scoping prefix (`net/scope.ts`) drops stale traffic before decoding | `app/src/net/pairchannel.ts` (1,072 lines), `app/src/lobby.ts` |
| Spectating | Watch with zero cost to players | Observer session takes both inputs, never predicts, follows Start/Retry by epoch | `session.ts` `observer`, `app/src/screens/watch.ts` |
| Auth on channels | Only friends or consented watchers | Realtime private topics gated by accepted friendship or a withdrawable consent | migrations `0010`, `20260906000000_watch_topic_contract.sql` |

**Not built:** webcam/mic. Real NAT traversal across two physical networks is untested. The CI-scheduled hosted-network workflow (`network-hosted.yml`) has no run history visible after the history rewrite. Commit `4cfc19e` (2026-09-23) added `app/test/hosted-network.mjs` "verify disposable hosted TURN and path migration", but no surviving run artifact was found.

---

## 8. Rollback and State Synchronization

**Production configuration** (`embed.ts:688-707`): `rollback:true, timeSync:true, adaptiveDelay:true`; `maxRollback = min(30, HISTORY-2) = 30` frames (~1.15 s window); `snapLag = hashEvery = 8`.

| Question | Answer (with code) |
|---|---|
| How late inputs are detected | Every input packet carries the newest 32 frames. On receipt, gaps are filled, and any frame already run on a guess is compared: `if (g !== undefined && g !== p.bits[i]) this.owe(f)` (`session.ts:~1270`). |
| How wrong predictions are identified | The prediction is "repeat last confirmed remote input" (`session.ts` `runFrame`). The guess is stored per frame in `this.guess[f]`. |
| How history is recovered | `settle()` (once per tick, so 3 packets cost 1 rewind) restores the **single** snapshot, then `continueRecovery()` re-runs frames under a time budget (≤260 frames per slice), with `replaying=true`. |
| How desync is detected | Every 8 settled frames (only frames decided by real input, never guesses), the state hash is recorded and sent piggybacked on input packets; `checkHash` compares them. 64 digests are retained. |
| Recovery | `resync()` rebuilds the level and replays the entire log ("hundreds of times realtime"). This path also handles a correction older than the snapshot (`owe` → `rebuilds++`). |
| How much history | 32 frames per packet (16 body + 16 trailer); 30-frame rollback window; one snapshot; 64 hashes; command outbox capped at 64 |
| Bandwidth | 3 bits × 32 frames plus header: **≤65 bytes per packet** (`MAX_PACKET`); ~52 msgs/s; **3,331 B/s for both players** on direct links (LOCAL-ONLY DOC), consistent with "~1.7 kB/s per session" (DOC) |
| Duplicate / out-of-order | First copy wins (`if (this.input[...][f] !== undefined) continue`); commands deduplicated and sorted canonically so arrival order cannot change outcomes; epochs discard packets from a previous level build |
| Deterministic correction | Yes. Tests assert each peer's state equals a straight re-simulation of its own final log (`rollbacktest`, `netmatrix`). |
| Clock drift | GGPO-style: a 26-frame advantage window; only the peer ahead dilates time, by ≤5%, past a 50 ms deadband. CI: **without sync 27 frames apart / 344 stalls; with sync 4 frames / 3 stalls** (`drifttest`, CI 2026-11-24). |
| Stalls | A stalled peer resends every 200 ms; a gap > HISTORY is declared dead after 3 s; a start barrier waits for the peer's first input |
| Real transport or mocks? | Engine netcode tests use the **production `NetSession` + real `LevelHost` simulation** over `netlink.ts`, a seeded virtual-clock link with latency, jitter, loss, batching, damage, duplication and blackholes. `test/webrtc.mjs`, `twotabs.mjs` and `app/test/pathmanager-webrtc.mjs` use **real Chromium RTCDataChannels and BroadcastChannels**. |

**Measured outcomes:** rollback answers on the **next frame vs 5 frames under lockstep, "154 ms of input lag removed"** (`rollbacktest`, CI). One hostile run had 653 corrections, deepest 11 frames, 147 snapshots over 1,212 frames. The 768-cell matrix's deepest rewind was 23 frames (CI).

---

## 9. Performance Engineering

| Optimization | Bottleneck | Before → after | Why it works | Evidence |
|---|---|---|---|---|
| Snapshot storage layout | ~105 ns overhead per field across ~107K fields | **11.3 → 4.7 ms** per capture | Removed 26K `Object.keys` arrays per capture; generation stamps replace `Map.get`; typed arrays and payload-free tags for bool/null/undefined | DOC (`snapshot.ts:34-52`); today 3.8 ms (MEASURED) |
| Single snapshot vs ring | Capture is ~100× a frame | **17 MB → 1.4 MB**; 1 capture per 8 frames | Rewind further and resimulate | DOC; 1.18 MB flat over 3,400 frames (CI) |
| Static terrain raster cache, glow pose tiles | Hundreds of mask tiles per draw; 640×480 canvas reallocations | Render p50 **17.9 → 4.3 ms**; rAF p50 **50.0 → 16.7 ms**; draw calls p95 **434 → 65**; GC cumulative **64.7 → 16.0 ms**; long tasks >50 ms **320 → 1** | Cache immutable results; reuse fixed-size tiles | LOCAL-ONLY DOC `BENCHMARKS.md` (one headless Chromium run per side) |
| Relay edge publishing | 230 ms batching queue | Queue p95 **219 → 48 ms** | Publish key edges immediately; coalesce holds | LOCAL-ONLY DOC |
| Asset pipeline | PNG and decoded WAV | Sprites **72–80% smaller** (WebP q80 effort 4); audio **1.90 → 0.34 MB** | Picked effort 4 after measuring effort 6 at 19× the encode time for 4% gain | DOC `RECOVERY.md` |
| Bundle budget | Growth | ~910 kB JS+CSS against a 925 kB gate | `check.mjs` fails the build | DOC |

**Theoretical simulation-only acceleration (CALC):** 38.46 ms ÷ 0.04 ms ≈ **960×** real time per core at the documented figure. At today's measured median website step (0.083 ms) it is ≈ **460×** (range ≈ 250×–800×, ≈ 12K frames/s single-thread). **This is not RL throughput.**

**Measured end-to-end environment throughput:** **6,796 frames/s** (8 envs in one Node process driven from Python over a pipe, random agent, `repeat=4` so ≈1,700 decisions/s, 64 episodes / 99,456 frames, GitHub-hosted runner; CI run 42447686293, env v1). The soak runs at ~4.8K frames/s with `verify(true)` on (CI).

**Not present:** Web Workers or worker threads for simulation (only the verifier uses worker threads), object pooling, GPU, multi-process env scaling, and profiling of the env. Benchmark candidates are in §31.

---

## 10. Frontend and Backend Engineering

- **Frontend:** TypeScript + Vite single-page app with hash routing (`app/src/router.ts`), Canvas 2D renderer with renderer-only interpolation (simulation stays 26 Hz while display runs at 60/120/144/240 Hz, verified by schedule tests), responsive "mode cards", accessibility fixes (main landmark, h1 order; PR #74). No React; it is DOM utilities (`app/src/ui/dom.ts`).
- **Backend:** Supabase Postgres with **46 migrations** (6,947 lines). "Writes go through functions, not tables": security-definer RPCs, RLS that requires `has_profile() AND assurance_satisfied()` (MFA enforced in the database, not only the UI), bounded rows and request budgets (friend requests, username probes, TURN credentials), Quick Match matchmaking (`20261010000000_quick_match.sql`), support tickets with an admin view.
- **Progress sync between two peers on one row:** both peers compute identical results (thanks to determinism), so the merge is **idempotent and monotonic** (medal = max, time = min) rather than electing a writer. An IndexedDB outbox is owned per account and acknowledged by revision (`app/src/pairsave.ts`, `sync_progress()`).
- **Ranked play:** the leaderboard accepts only results re-derived by the verifier worker (`worker/`, `play_private` jobs, 2 slots, 60 s deadline, 256 MB heap, lease renewal, at most 3 attempts). `engine_versions` is intentionally empty until an operator enables a build, so **ranked play is not live**.
- **Mode transitions:** Local (one keyboard, guest, no NetSession), Online (friends, Quick Match), Watch. **Solo + AI: not built.** It is a disabled card, `"With a robot buddy · soon"` (`app/src/ui/modecards.ts:239`, PR #71). The roadmap scopes it to Local Play only and lists unbuilt runtime input-handling requirements.

---

## 11. Cloud Infrastructure and Security

| Technology | Status |
|---|---|
| Cloudflare Workers Static Assets | **Deployed** (`fireboy-and-watergirl.sjayan009.workers.dev`); Git-integrated builds; `edge.mjs` serves 404s only |
| Cloudflare TURN | **Configured and deployed** via the broker (`turn-credentials` ACTIVE v8) |
| Supabase (Postgres, Auth, Realtime, Edge Functions) | **Deployed**; Edge Functions `turn-credentials`, `ci-credentials` (v6), `support-ticket` ACTIVE |
| GitHub Actions | **7 workflows**: `fast` (every push), `full` (Tue/Fri), `deployed` (polls `/version.txt` until the new commit is live, then runs production checks), `keepalive`, `network-hosted`, `network-remote` (dormant), `play-release` |
| CI secret broker | `ci-credentials` hands the DB password/secret key only to jobs on `main` (pinned repo ID) |
| Docker | Verifier worker `Dockerfile` + `compose.yaml`, **configured, not deployed by CI** |
| Vercel | Paused and disconnected (formerly preview host) |
| Playwright | Used across engine, app and DB browser suites (Chromium, Firefox, WebKit) |
| Security hardening | CSP `default-src 'self'`, frame-ancestors none, secret scanning of build output, Windows backslash path-traversal fix (`safepath.mjs`), two audit runs closed in PRs #35, #40–#42 |
| AWS / EKS / OpenSearch / Bedrock / GCP / Kubernetes | **Not present.** Do not list them. |

---

## 12. Testing and Reliability

**Test inventory** (`engine/package.json`): fast tier, 17 stages; full tier, 30 stages; plus app (27 files, 7.8K lines), DB (RLS, MFA matrix, races, realtime, Quick Match), servers, docs and verifier.

| Executed result | Value | Source |
|---|---|---|
| Engine fast suite | **All stages passed, 2 min 42 s** | MEASURED-2026-11-25 |
| Level digests | 32 levels × 3,000 frames pinned | CI 2026-11-24 |
| Soak | 640K frames, 2 runs compared | CI 2026-11-24 |
| Cross-engine | Chromium/Firefox/WebKit `aba863c1` | CI 2026-11-24 |
| Net matrix | **768 combinations × 900 frames**, 0 desyncs, deepest rewind 23 | CI 2026-11-24 (README's "192" is stale) |
| Hostile network | Damaged, duplicated and stale packets; snapshot memory flat | CI |
| Real WebRTC / two tabs | Passed | CI |
| Env v1 invariants | 21/21 passed | CI 2026-11-08 |
| `fast.yml` | Green on latest pushes | CI |
| **`full.yml`** | **Failing since 2026-10-05.** Every engine stage through cross-engine passes; it then fails at `transport-failover.mjs` ("relay peers disagree"), and the app job fails `passkeys` (selector timeout) | CI 2026-11-24 |

**Hard bugs found and fixed (good interview stories):**
1. A **65-byte packet filtered by a `<= 64` literal** froze spectators for good (PR #49).
2. **Stalled-peer silence deadlock:** both peers waiting forever after a relay blip; fixed with 200 ms resends (PR #49).
3. **Level-start lurch:** the faster machine ran ~1 s ahead and stuttered for 20 s; fixed with a start barrier.
4. **Test monkeypatch captured in the rollback snapshot**, so a restore resurrected it on one peer ("desync at frame 8").
5. **LCG overflow past 2^53** produced host-dependent scenery.
6. **Retry epoch:** in-flight packets from the old level replayed as new input.
7. **Snapshot key cache keyed by constructor** missed `head` on character clips (caught by `verify`).
8. **Windows `..%5C` path traversal** served `.env.local` from the dev server.

---

## 13. SYNC Research Overview

SYNC (Symbolically Grounded, Yield-Aware, Network-Robust Collaboration) asks whether a physically grounded AI partner can **infer an unfamiliar human's coordination strategy, act legibly, yield when appropriate, and recover from convention shifts**. The formulation separates deterministic physics `s_{t+1} = F(s_t, aH_t, aB_t)` from an endogenous, possibly changing human policy `aH_t ~ πH(·|o, bot history, zH_t)`. It proposes a ~26 Hz motor loop with ~1 Hz role selection, partner belief, a provenance-tagged task graph, bounded counterfactual rollouts, and clarification gated by value of information.

| Component | Engine support today | Implemented | Status |
|---|---|---|---|
| 26 Hz motor control | Fixed step, 6-bit joint input, headless | Env v1 step API (deleted) | Rebuilding |
| 1 Hz role selection | none | none | PROPOSED |
| Partner belief | Partner's last keys in observation (v1 schema) | none | PROPOSED |
| Symbolic grounding | Entity JSON, lever/pusher/door state, tile codes | none | PROPOSED |
| Yield-aware cooperation | none | none | PROPOSED |
| Network robustness | Full rollback/latency harness (for humans) | none for agents | Infrastructure only |
| Counterfactual planning | Snapshot/restore and hash verification | none | PROPOSED |
| Human-correctable knowledge | none | none | PROPOSED |

**Related learning program:** the SYNC Research Academy (24 modules, ~168 h, `Downloads/SYNC_Academy/`, not in the repo) and `docs/AI_BOT_ROADMAP.md` §15 on `ai-rl-bot`. The current position is roughly Module 01–03 (practice file `ML-Research/ml_from_scratch.py` with TODOs; the env rebuild is Module 03).

---

## 14. SYNC Workstream A — RL Environment

**On `main`:** no `research/` directory, no env, no Gym/PettingZoo.
**On `ai-rl-bot` HEAD (`0122ec6`):** roadmap and two-week plan only.
**At `0a37180` (deleted 2026-11-14, recoverable):** a complete env v1.

| Aspect | Env v1 implementation |
|---|---|
| Architecture | `node engine/dist/bot/envserver.js <N> [cache]`: N envs per process; Python `EnvClient` over stdin/stdout |
| Protocol | `u32` length-prefixed little-endian frames; `OP_HELLO/RESET/STEP/INFO`; HELLO returns `{schema, engine, state-names}` and the client refuses a mismatch even at equal record size |
| Reset | `reset(env, mode, num, delay, side, first)`: restore a cached pre-first-frame snapshot (LRU cache per env; a level plus snapshot is ~7.5 MB), run the first frame with the partner's keys only |
| Step | One byte (6 bits) per env; `repeat` for action repeat; bot-only input delay queue 0–2 frames |
| Observation (privileged state) | `vec` 244 floats (241 state: positions, velocities, grounded, jump latch, deaths, finish, door openness, diamond counts, timecount, won/complete/game_over, 6 last-frame key bits for **both** characters, 12 lever, 12 pusher, 24 movers × 6, 6 fans × 7; plus sin/cos fan phase and side); `tiles` 18×29×39 one-hot; `bfs` 2×29×39 distance-to-door fields |
| Not in observation | Pixels, occlusion masks, previous role assignments, explicit partner intent. **Privileged-state track only.** |
| Termination | `won` (the game's own end signal, 34 frames before `complete`), deaths; time limit treated as truncation (roadmap) |
| Reward | Specified in the roadmap (BFS potential Δ, diamonds, door, both doors, death −10, −0.001/step), **not implemented in v1 code** |
| Checks (25 at `0a37180`, 21 run in CI at `01fde9a`) | Same actions → same digests; restore = rebuild; observation survives snapshot round-trip; exact delay; partner first-frame keys; only the bot's side delayed; every jump follows a state that said Up would jump; `repeat=3` equals 3× `repeat=1`; envs isolated in one process; the env equals the whole `Game` (`GameHost`) before and after restore; schema handshake refuses mismatches |
| API style | Custom, not Gymnasium/PettingZoo (simultaneous 6-bit joint action, which maps naturally to a Parallel API) |

**Engine facts the env work uncovered** (roadmap §4, with commits): "grounded" lags a frame (`9fc6fcb`); seesaw bases are invisible to the grid (`09ce376`); end on `won`, not `complete` (`c8da76b`); `LevelHost` double-steps physics; the module clock is shared and not in the snapshot; a 32-level × 18-env cache exhausted Node's heap.

**Correctness guarantees vs blueprint list:** same seed/inputs → same hash (v1, passed); independent resets (passed); death/finish handling (passed, using the game's own signals); snapshot round trip (passed); no future partner input (v1 shows only last-frame keys); audio/storage side effects (the SoundBus is shared and global; v1 did not assert silence, which is a gap); parallel isolation (in-process check passed; multi-process not built).

---

## 15. SYNC Workstream B — Motor Competence

**No RL training has occurred.** No PyTorch, SB3, RLlib or neural policy exists anywhere in the repo or its branches. Env v1's only dependency was `numpy` (and `matplotlib` for the viewer). The only agent ever run is a **uniform random agent** (64 episodes in CI). There is no scripted controller, behavior cloning, PPO, options or skills (`NavigateTo`, `HoldPlate`, etc.). The roadmap specifies the method order: scripted BFS bot → BC → PPO with action repeat 2–4 → partner diversity, with acceptance bars (e.g. ≥99% completion over 100 seeded episodes per level, inference p95 < 5 ms). None of these hyperparameters exist as running configs yet.

---

## 16. SYNC Workstream C — Partner Modeling

**Nothing implemented.** There are no synthetic partner populations, belief inference, embeddings, recurrent policies, or mid-episode switching. Supporting assets: (1) the observation design exposes the partner's last-frame keys, which is the raw signal for intent inference; (2) the roadmap specifies a partner set (scripted, cloned humans, held-out human traces split **by player**, idle, key-masher) and a convention-switch adaptation metric (frames until useful again); (3) online play already produces canonical replay records `{version, engine, mode, num, frames, inputs, commands}`, a potential human-trajectory format. Collecting it requires opt-in consent and, for research, IRB review, as the blueprint and roadmap both note. No human data has been collected for research.

---

## 17. SYNC Workstream D — Symbolic Grounding

**Not implemented.** No graph types, dependency extraction, or provenance labels (`engine-verified`, `tested-by-counterfactual`, `human-declared`, `learned-inference` exist only in the blueprint). Raw material exists: `extracted/entities/*.json` (levers, pushers, platforms, wind, pulleys, boxes, doors), `extracted/LEVEL_FORMAT.md`, and an offline "all-level dependency oracle" that generates `levels.json` for **asset** dependencies (`RECOVERY.md`). That oracle is **not** a puzzle-causality graph. No Databricks integration; do not claim one.

---

## 18. SYNC Workstream E — Counterfactual Planning

**Not implemented.** What exists: deterministic `F(s, aH, aB)` for specified joint action sequences, snapshot/restore with tested 30-frame future equivalence, and hash verification. Limits: the snapshot restores **one** mutable world in place, so branching means save → probe → restore sequentially, or separate processes. The module clock and `SoundBus` must be handled. Nothing currently runs off the critical path: there is no Web Worker for planning. Exact physics gives **no** human counterfactuals; the blueprint's distinction should be preserved in any description. Deterministic replay is infrastructure, not a novel RL algorithm.

---

## 19. Scientific Evaluation and Baselines

| Track | Supporting components today | Experiments run |
|---|---|---|
| 1 Unseen teammates | none (no partners) | none |
| 2 Convention shift | Metric defined in the roadmap | none |
| 3 Layout transfer | 32 levels; held-out split possible; **no procedural generator** | none |
| 4 Network adversity | 768-scenario network harness, seeded latency/jitter/loss, real-RTC tests, all **for human play** | none for agents (and the roadmap scopes the bot to Local Play, which reduces Track 4's near-term relevance) |

**Baselines** (rule-based planner, PPO + 1 scripted partner, PPO + diversity, MAPPO, UPD-style, SYNC ablations): **none implemented.** **Evaluation methodology designed** (roadmap §7): ≥100 seeded episodes × 32 levels, IQM with bootstrap CIs (rliable), multiple training seeds, held-out partner styles, preregistered hypotheses H1–H3, ablations, and a regression gate in CI. The blueprint's **+15 pp completion / 30% faster adaptation are stretch targets and must not appear as results.**

---

## 20. Research Implementation Status Matrix

| Phase | Completed | Partial | Missing | Files | Tests / metrics | Blocker | Next milestone | Resume wording today |
|---|---|---|---|---|---|---|---|---|
| 0 Engine integrity | Determinism, 32 digests, soak, cross-engine, snapshot round-trips, step/snapshot cost characterized; env v1 with 25 invariant checks (deleted) | `research/env` rebuild in progress (Module 03); frozen obs schema existed as v8 | Env on `main`, CI digest gate for env, multi-process isolation, silence assertion | `engine/src/*`, `0a37180:bot/`, `engine/src/bot/` | CI soak/digests; env 21/21 at 6.8K fps | Rebuild (by choice, as a learning exercise) | Restore a `research/env` passing the v1 checks, stepped like `embed.ts` | "Built and verified a deterministic simulator and an env prototype" |
| 1 Scripted buddy | — | — | Scripted BFS bot, Solo + AI runtime | `app/src/ui/modecards.ts` (disabled card) | — | Phase 0 | Scripted partner finishing N simple levels with a human | "Designing…" only |
| 2 Baseline learning | — | — | PPO, configs, seeds, curves | — | — | Phases 0–1 | PPO on single-agent segments with a scripted partner | Do not claim |
| 3 Partner adaptation | Design only | — | Partner population, belief, switch tests | roadmap §6–7 | — | Phase 2 | Partner pool + mid-episode switch metric | "Investigating…" (design) |
| 4 Grounded planning | — | — | Ontology, counterfactual planner | blueprint | — | Phase 2 | Typed graph for one lever level | Do not claim |
| 5 Human evaluation | Consent/IRB requirement identified | — | Study | roadmap §7–8 | — | Phases 1–3 | IRB inquiry | Do not claim |
| 6 Network/stretch | Netcode adversity harness exists (human play) | — | Agent-under-latency evaluation | `engine/src/netmatrix.ts` | 768 cells (netcode only) | Phases 2–3 | — | Netcode bullets only |

---

## 21. Comprehensive Quantitative Evidence

| Metric | Value | Source | Conditions | Type | Attributable |
|---|---|---|---|---|---|
| Levels | 32 (17/9/6) | `verified.ts`, `soak.ts` | — | Verified | Recovery: yes; level design: no |
| Simulation rate | 26 Hz (38.46 ms) | `embed.ts:42` | — | Verified | Inherited rate |
| Re-sim per frame | ~0.04 ms | NETCODE.md | unknown | DOC | yes |
| Website-loop step | median 0.083 ms (0.048–0.152), 14 live levels; 0.054 ms mean over all 32 incl. paused | scratch bench | 1,000 scripted frames per level, Node 24, Core Ultra 9 | MEASURED-2026-11-25 | yes |
| `LevelHost` step | median 0.150 ms (2 physics updates/frame) | scratch bench | same | MEASURED | — |
| Single-thread sim rate | ≈12K frames/s (≈460× real time) | CALC from median | sim only | CALC | yes |
| Snapshot capture / restore (adv-1) | 3.805 / 2.365 ms | engine suite | after 300 frames, JIT warm | MEASURED | yes |
| Snapshot across 32 levels | capture median 6.4 ms (4.1–11.8); restore 2.8 (2.2–4.9) | scratch bench | after 1,000 frames | MEASURED | yes |
| Snapshot optimization | 11.3 → 4.7 ms | `snapshot.ts` comments | adventure 1 | DOC | yes |
| Object graph | 26,227 objects / 107,913 fields (adv-1); median 27.4K objects | suite / bench | — | MEASURED | — |
| Snapshot memory | 1.18 MB flat (400 → 3,400 frames); 1.4 MB vs 17 MB ring | CI / DOC | — | CI / DOC | yes |
| Hash cost | ~0.004 ms | bench | — | MEASURED | yes |
| Level build (env reset without cache) | median 11.5 ms (7.4–22.2) | bench | — | MEASURED | — |
| Heap per built level | ~2.2 MB | bench | `--expose-gc` | MEASURED | — |
| Bits per frame | 3 per player / 6 joint | `hash.ts` | — | Verified | yes |
| Max packet | 65 bytes, 32-frame history | `protocol.ts` | — | Verified | yes |
| Direct traffic | 52 msgs/s, 3,331 B/s (both players) | NETWORK_BENCHMARK | virtual network | LOCAL-ONLY DOC | yes |
| Input lag | 1 frame vs 5 (154 ms removed) | `rollbacktest` | — | CI | yes |
| Rollback window | 30 frames (~1.15 s); deepest observed 23 | session.ts / CI | 768 cells | CI | yes |
| Network scenarios | 768 × 900 frames, 0 desyncs | `netmatrix` | 0–150 ms one-way, 0/30 jitter, 0–20% loss, 0/230 ms batching, 1.03 clock ratio | CI 2026-11-24 | yes |
| Network bench cells | 32 (24 legacy + 8 edge), up to 600 ms RTT, ±100 ms jitter, 20% loss | NETWORK_ROLLOUT | virtual 20 s/cell | LOCAL-ONLY DOC | yes |
| Clock drift | 27 frames / 344 stalls → 4 / 3 | `drifttest` | — | CI | yes |
| Relay queue p95 | 219.13 → 48.33 ms | rollout bench | — | LOCAL-ONLY DOC | yes |
| Path migration | relay 19.7 ms; fresh RTC 817.1 ms | rollout bench | local Chromium | LOCAL-ONLY DOC | yes |
| Soak | 640K frames / 132.3 s | CI | GitHub runner, verify on | CI | yes |
| Cross-engine | 3/3 engines `aba863c1` | CI | 600 frames | CI | yes |
| Render p50 | 17.9 → 4.3 ms; rAF p50 50 → 16.7 ms | BENCHMARKS.md | 1 headless run each | LOCAL-ONLY DOC | yes |
| Env throughput | 6,796 frames/s (~1.7K decisions/s) | CI run 42447686293 | 8 envs, Python ↔ Node pipe, random agent, repeat 4 | CI | yes |
| Env observation | 244 floats + 18×29×39 + 2×29×39 | `0a37180` | schema 8 | Verified (code) | yes |
| Action space | 6 useful actions/character (8 raw); 64 joint raw | roadmap §2 | — | Verified | — |
| Training timesteps / params / reward / completion | **none** | — | — | — | — |
| Handwritten engine LOC | ~13.7K (33.4K minus 19.7K generated) | `git ls-files` | — | CALC | yes |
| App / tests / SQL / tools | 13.4K / ~15.5K / 6.9K / 3.5K lines | `git ls-files` | — | Measured | yes |
| Commits / PRs | 225 on main (264 all) / 74 merged | git, gh | — | Measured | yes |
| CI workflows | 7 | `.github/workflows` | — | Verified | yes |
| Accounts with profiles | 12 (13 auth users) | Supabase aggregate | includes developer/test accounts | Measured | **Not a traction metric** |

---

## 22. Hidden Engineering Accomplishments

1. **Pre-registered engineering decision.** Rollback thresholds were set before measuring (`snapbench.ts:1-23`). Interviewers value this kind of discipline.
2. **Inverted textbook rollback** (single snapshot + longer resim), justified by a 100:1 measured cost ratio.
3. **Reflective snapshot as a generic "save anything" primitive**, covering Box2D, display playheads and contact counters, which a hand serializer would have missed.
4. **Deploy-skew-tolerant wire protocol** (trailer outside the checksum), so mixed-version peers keep playing through a deploy.
5. **Determinism used as a security primitive.** Leaderboard results are re-derived by re-simulating untrusted replays in sandboxed worker threads instead of trusting clients.
6. **Monotonic CRDT-like merge for co-op progress**, made safe by determinism.
7. **A recovered-binary toolchain with independent cross-validation** of level data.
8. **Env-vs-game equivalence testing**, the strongest correctness test an RL env can have, plus discovery of the LevelHost double step and clock contamination.
9. **Formal research framing.** An explicit MDP/POMDP separation of exact physics from endogenous human behavior, with a privilege flag separating full-state from pixel tracks.

---

## 23. Existing Resume Claims Assessment

The README and docs make claims a resume might copy. Status:

| Claim | Status |
|---|---|
| "Verified across V8, SpiderMonkey and JavaScriptCore" | **True** (CI, via Playwright Chromium/Firefox/WebKit) |
| "192 combinations" (README) | **Stale.** It is now 768 (full) / 16 (quick). Use 768. |
| "~0.04 ms resim" | Documented only. Today's measurement gives 0.05–0.15 ms, so say "<0.1 ms median" or cite the measured range |
| "~4.7 ms snapshot" | Documented; 3.8 ms today on the same level, 4–12 ms across levels |
| "640,000-frame soak, ~7 h of play" | **True** (CI) |
| "Production acceptance of TURN" | NETCODE.md says *not claimed*. The broker **is** deployed; hosted forced-relay run evidence was not found |
| "Ranked leaderboard" | Verifier built and tested locally; **not enabled** (`engine_versions` empty) |
| "Full CI green" | **False for `full.yml`** since 2026-10-05; `fast.yml` green |

---

## 24. Company-Specific Resume Bullet Candidates

### Google / Meta / Apple SWE
1. Reconstructed a 2009 Flash co-op platformer from its 2 MB compiled binary into a deterministic TypeScript engine (32 levels), bit-identical across V8, SpiderMonkey and JavaScriptCore and pinned by per-level state digests in CI.
2. Built rollback netcode that predicts the remote player and re-simulates on misprediction, cutting local input latency from 5 frames to 1 (154 ms) while staying desync-free across 768 seeded latency, jitter, loss and clock-drift scenarios.
3. Designed a reflective, reference-preserving snapshot of a 26K-object live simulation graph and cut capture cost 2.4× (11.3→4.7 ms) with typed-array storage, generation stamps and allocation-free field enumeration.
4. Made co-op progress conflict-free by exploiting determinism: both peers write identical results through an idempotent, monotonic Postgres merge, with a revision-acknowledged IndexedDB outbox.

### NVIDIA / Performance Engineering
5. Profiled snapshot capture at ~105 ns overhead per field across 108K fields and redesigned storage to remove 26K per-frame allocations, cutting capture time 2.4× and making rollback viable within a 38.5 ms frame.
6. Replaced a per-frame snapshot ring with a single snapshot plus re-simulation after measuring a 100:1 snapshot-to-frame cost ratio, reducing rollback memory from 17 MB to 1.4 MB (flat over 3,400 frames).
7. Cut median render time 17.9→4.3 ms and GC time 4× in a Canvas renderer by caching immutable terrain rasters and reusing fixed-size glow tiles, reaching display-rate presentation over a fixed 26 Hz simulation.
8. Characterized headless simulation at ~0.05–0.15 ms per frame (≈250–800× real time per core) and measured 6.8K frames/s end-to-end through a Python↔Node multi-environment pipe.

### Google DeepMind / Meta AI
9. Built a multi-instance RL environment over an exact physics simulator: binary IPC, schema-versioned handshake, 244-D state plus 18-channel tile tensor, and 25 invariant checks, including environment-vs-full-game equivalence across all 32 levels.
10. Identified simulator traps that would silently corrupt RL training, among them a host that double-stepped physics and a process-global clock that state hashes cannot detect, and turned each into an environment requirement and test.
11. Designing SYNC, a hierarchical cooperative-RL architecture (26 Hz motor control, ~1 Hz role selection, partner belief) with four preregistered evaluation tracks and matched ablations.

### OpenAI / Anthropic
12. Formalizing reciprocal human–AI adaptation as a partially observed cooperative game that separates exact deterministic physics from an endogenous, changing human policy, with a privileged-state vs pixel observation flag to keep comparisons fair.
13. Designing a human-centered evaluation protocol for an AI teammate: player-split held-out human traces, mid-episode convention switches, intervention burden, legibility vs predictability conditions, and consent/IRB gating before any human data.
14. Shipped server-side replay verification that re-simulates untrusted client inputs in sandboxed worker threads (60 s deadline, 256 MB heap, no DB handle), so leaderboard results are derived by the engine rather than reported by clients.

### Cloudflare / Stripe / SpaceX
15. Designed an ACK-free wire protocol of ≤65-byte packets with 32-frame redundancy over unreliable, unordered WebRTC data channels, tolerating loss, duplication and reordering without retransmission or head-of-line blocking (~1.7 kB/s per player).
16. Built a session-preserving transport manager that migrates a live game between direct WebRTC, Cloudflare TURN and a Supabase relay using nonces, generations and byte-exact deduplication (19.7 ms relay fallback in local tests).
17. Deployed an authenticated Edge Function brokering 4-hour Cloudflare TURN credentials with per-user database budgets, response allowlisting and secret-free logs; static TURN credentials are rejected at build time.
18. Built a CI deploy gate that polls the live origin until it serves the exact commit before running production assertions, so a failed edge build cannot pass against the previous release.

### General Software Engineering
19. Built and deployed a full-stack multiplayer game platform (TypeScript, Supabase Postgres with 46 RLS migrations, Cloudflare Workers) with database-enforced MFA, friends, Quick Match, spectating and 7 CI workflows.
20. Wrote a Python toolchain that parses AVM2 bytecode and generates ~19.7K lines of TypeScript, recovering level data through two independent routes that cross-validate each other.
21. Found and fixed production netcode failures in a two-player suite: spectator freezes from a mis-sized packet filter, mutual-silence deadlocks, and a level-start desync; each fix landed with a regression test.

---

## 25. Present-Tense SYNC Research Bullet Candidates

1. Developing SYNC, a cooperative human–AI reinforcement-learning research platform built on a deterministic 26 Hz physics simulator, targeting AI teammates that infer, yield to and adapt to unfamiliar human partners.
2. Designing a hierarchical multi-agent control architecture that pairs a 26 Hz motor policy with ~1 Hz role selection and partner-belief inference, evaluated against rule-based, PPO, MAPPO and partner-diversity baselines with matched ablations.
3. Rebuilding a verified two-agent RL environment around a simultaneous 6-bit joint-action interface, after a first prototype passed 21/21 determinism and game-equivalence checks at 6.8K frames/s in CI.
4. Building a reproducible evaluation framework for unseen-partner cooperation, convention shifts mid-episode, held-out layouts and network adversity, with seeded episodes, IQM bootstrap confidence intervals and preregistered hypotheses.
5. Investigating bounded counterfactual planning over exact physics, keeping deterministic physical rollouts separate from uncertain human-response hypotheses, and gating clarification requests on value of information.
6. Extending a deterministic game engine into a research instrument by characterizing per-frame simulation cost, snapshot/restore cost and process-isolation hazards before policy training.

---

## 26. Ranked Top Accomplishments

1. Rollback netcode + single-snapshot design (768-scenario CI, 5→1 frame lag)
2. Cross-engine bit-exact determinism from a recovered binary
3. Snapshot optimization (11.3→4.7 ms, 17→1.4 MB)
4. Multi-path transport with live migration plus the deployed TURN broker
5. Env v1 with game-equivalence tests (6.8K fps, CI)
6. Replay verifier as an anti-cheat primitive
7. Bytecode-to-TypeScript recovery toolchain
8. Full-stack Supabase/RLS/MFA platform, deployed
9. Renderer performance work
10. SYNC research design

---

## 27. Recommended Primary SWE Resume (Version A)

**Plain text**
- Reconstructed a 2009 Flash co-op game from its 2 MB compiled binary into a deterministic TypeScript engine (32 levels), bit-identical across V8, SpiderMonkey and JavaScriptCore and verified by per-level state digests and a 640K-frame CI soak.
- Built rollback netcode over unreliable, unordered WebRTC data channels exchanging 3 input bits per player per frame in ≤65-byte packets, cutting input lag from 5 frames to 1 with zero desyncs across 768 simulated network scenarios.
- Developing SYNC, a cooperative human–AI RL research platform on this engine; designed its partner-adaptation experiments and prototyped a schema-versioned multi-env simulator passing 21/21 determinism and game-equivalence checks at 6.8K frames/s.

**LaTeX**
```latex
\item Reconstructed a 2009 Flash co-op game from its 2\,MB compiled binary into a \textbf{deterministic TypeScript engine} (32 levels), \textbf{bit-identical across V8, SpiderMonkey and JavaScriptCore} and verified by per-level state digests and a 640K-frame CI soak.
\item Built \textbf{rollback netcode} over unreliable, unordered \textbf{WebRTC} data channels exchanging 3 input bits per player per frame in $\le$65-byte packets, cutting input lag from \textbf{5 frames to 1} with \textbf{zero desyncs across 768} simulated network scenarios.
\item Developing \textbf{SYNC}, a cooperative human--AI \textbf{RL research platform} on this engine; designed its partner-adaptation experiments and prototyped a schema-versioned multi-env simulator passing \textbf{21/21 determinism and game-equivalence checks} at 6.8K frames/s.
```

## 28. Recommended AI/ML Research Resume (Version B)

**Plain text**
- Engineered a deterministic, headless 26 Hz physics simulator for two-agent cooperation research, with exact-state hashing, in-place snapshot/restore verified on all 32 levels, and bit-identical results across three JavaScript engines.
- Prototyped a multi-instance RL environment (binary IPC, 244-D state plus 18-channel tile observations, schema-versioned handshake) whose 21/21 invariant checks, including environment-vs-full-game equivalence, passed in CI at 6.8K frames/s.
- Developing SYNC to study reciprocal human–AI adaptation: formalized exact physics vs endogenous human behavior, a hierarchical 26 Hz/1 Hz control design, and four preregistered tracks (unseen partners, convention shift, layout transfer, network adversity).

**LaTeX**
```latex
\item Engineered a \textbf{deterministic, headless 26\,Hz physics simulator} for two-agent cooperation research, with exact-state hashing, in-place snapshot/restore verified on all 32 levels, and \textbf{bit-identical results across three JavaScript engines}.
\item Prototyped a \textbf{multi-instance RL environment} (binary IPC, 244-D state plus 18-channel tile observations, schema-versioned handshake) whose \textbf{21/21 invariant checks}, including environment-vs-full-game equivalence, passed in CI at \textbf{6.8K frames/s}.
\item Developing \textbf{SYNC} to study \textbf{reciprocal human--AI adaptation}: formalized exact physics vs endogenous human behavior, a \textbf{hierarchical 26\,Hz/1\,Hz control} design, and four \textbf{preregistered evaluation tracks}.
```

## 29. Recommended NVIDIA Resume (Version C)

**Plain text**
- Profiled a 26K-object simulation snapshot at ~105 ns overhead per field and redesigned it with typed-array storage, generation stamps and allocation-free enumeration, cutting capture time 2.4× (11.3→4.7 ms) to make rollback fit a 38.5 ms frame.
- Replaced a per-frame snapshot ring with one snapshot plus re-simulation after measuring a 100:1 cost ratio, cutting rollback memory 17→1.4 MB and sustaining 768 adversarial network scenarios with rewinds up to 23 frames.
- Cut median Canvas render time 17.9→4.3 ms and GC time 4× via raster caching and buffer reuse; characterized headless simulation at ≈250–800× real time per core and 6.8K frames/s through a multi-env RL pipe.

**LaTeX**
```latex
\item Profiled a 26K-object simulation snapshot at $\sim$105\,ns overhead per field and redesigned it with \textbf{typed-array storage}, generation stamps and allocation-free enumeration, cutting capture time \textbf{2.4$\times$ (11.3$\to$4.7\,ms)} to make rollback fit a 38.5\,ms frame.
\item Replaced a per-frame snapshot ring with one snapshot plus re-simulation after measuring a \textbf{100:1 cost ratio}, cutting rollback memory \textbf{17$\to$1.4\,MB} and sustaining \textbf{768 adversarial network scenarios}.
\item Cut median Canvas render time \textbf{17.9$\to$4.3\,ms} and GC time 4$\times$ via raster caching and buffer reuse; characterized headless simulation at \textbf{$\approx$250--800$\times$ real time} per core and 6.8K frames/s through a multi-env RL pipe.
```

## 30. Recommended Condensed Two-Bullet Version (Version D)

**Plain text**
- Rebuilt a 2009 Flash co-op game from its compiled binary into a deterministic TypeScript engine with rollback WebRTC netcode (3 bits per player per frame, 5→1 frame input lag), verified bit-identical across 3 JS engines and desync-free across 768 network scenarios.
- Developing SYNC, a human–AI cooperative RL platform on this engine; designed hierarchical partner-adaptation experiments and prototyped a verified multi-env simulator (21/21 game-equivalence checks, 6.8K frames/s).

**LaTeX**
```latex
\item Rebuilt a 2009 Flash co-op game from its compiled binary into a \textbf{deterministic TypeScript engine} with \textbf{rollback WebRTC netcode} (3 bits per player per frame, \textbf{5$\to$1 frame} input lag), verified bit-identical across 3 JS engines and \textbf{desync-free across 768} network scenarios.
\item Developing \textbf{SYNC}, a human--AI \textbf{cooperative RL} platform on this engine; designed hierarchical partner-adaptation experiments and prototyped a verified multi-env simulator (\textbf{21/21} game-equivalence checks, 6.8K frames/s).
```

Caveat for every version: the renderer and snapshot-optimization "before" numbers and the network benchmark tables live in gitignored files. Recommit sanitized copies (P0) so any public claim is checkable.

---

## 31. Missing Measurements

- A committed per-frame step benchmark (website loop vs `LevelHost`), per level, with fixed input. This would replace the undocumented 0.04 ms figure.
- Snapshot cost across all 32 levels (today's scratch numbers: 4–12 ms) in the committed `snapbench`.
- End-to-end env steps/s on the rebuilt env, with 1/2/4/8/16 envs per process and multiple processes (scaling curve), plus memory per env.
- Rollback overhead per frame in real sessions (corrections/s × depth) from QoE logs.
- Hosted forced-TURN session evidence (run `network-hosted.yml`, keep the artifact).
- A green `full.yml` (fix `transport-failover` and `passkeys`) so the public CI badge is defensible.
- Input-to-photon latency (hardware needed; not claimable now).
- Any RL result: none exists yet.

---

## 32. High-Value Research and Engineering Milestones

### P0 — Existing evidence
| What | Why | Files | Benchmark | Resume payoff |
|---|---|---|---|---|
| Recommit sanitized `BENCHMARKS.md` and network benchmark docs (no third-party assets) | Public verifiability | `docs/benchmarks/` (gitignored) | — | Makes §24 bullets 3, 5–7, 15–16 checkable |
| Fix stale README numbers (192 → 768) | Consistency | `README.md` | — | Credibility |
| Get `full.yml` green | A red badge undercuts reliability claims | `engine/test/transport-failover.mjs`, `app/test/passkeys.mjs` | CI | "All 30 engine stages green" |
| Commit a step-cost microbenchmark | Replace DOC with measured numbers | new `engine/src/stepbench.ts` | ms/frame per level | Measured throughput bullet |

### P1 — Research infrastructure
| What | Why | Prereq | Benchmark | Payoff |
|---|---|---|---|---|
| `research/env` rebuild: `embed.ts`-style stepping, per-env clock save/restore, PettingZoo Parallel wrapper, port v1's 25 checks | The foundation for every SYNC claim | none (v1 at `0a37180` is the reference) | Env steps/s, determinism checks | "Built a PettingZoo-compatible two-agent env…" |
| Assert silence: no SoundBus/save effects during env steps | Blueprint requirement | env | Test | Correctness bullet |
| Scripted BFS buddy + Solo + AI runtime (input gaps listed in the roadmap) | Phase 1, a playable baseline | env | Completion on N levels with a human | "Shipped a scripted AI teammate…" |

### P2 — Learning experiments
PPO on a single-character segment curriculum with a scripted partner, action repeat swept 2–4, ≥3 seeds, IQM with CIs. Payoff: the first honest RL result ("trained PPO motor policy reaching X% completion on Y held-out segments").

### P3 — Research differentiation
Synthetic partner pool (≥5 styles, train/test split), mid-episode convention switch, adaptation-time metric; then a typed graph for one lever level; then sequential snapshot-based counterfactual probes, each with an ablation. Payoff: "reduced adaptation time by X vs the PPO+diversity baseline (95% CI)", once measured.

### P4 — Infrastructure scaling
Multi-process env pool (one Node process per core; the module clock makes processes the clean isolation unit), checkpoint/config tracking, and GPU training only once PPO runs exceed CPU budget. No cloud services are needed until then.

---

## 33. Technical Interview Talking Points

1. **Why unreliable + unordered?** SCTP retransmission would block new input behind stale input; 32-frame redundancy makes every packet self-healing.
2. **Why one snapshot?** Capture ≈ 4 ms vs frame ≈ 0.05 ms. Rewinding further is cheaper than saving every frame. Mention the pre-set 4/15 ms thresholds.
3. **Why hash raw float bits?** Rounding hides the one-ulp drift you are hunting.
4. **Epochs:** retry resets frame numbers; generations stop old packets from being replayed as new input.
5. **Restore in place:** identity preservation, vanished and resurrected objects, deleting added keys, why setters are bypassed (`mask`).
6. **The monkeypatch-in-snapshot bug:** "anything hung off the Game is simulation state."
7. **Time sync:** only the leader slows down, by half the gap, with a deadband; the CI numbers.
8. **LevelHost double step:** how it was found (env-vs-game equivalence test), why it was not "fixed" (moving the netcode test digests), and why it matters for RL.
9. **Clock contamination:** a state hash can be clean while the medal is wrong, so test the outputs that matter, not just the digest.
10. **Exact physics ≠ human counterfactuals:** why SYNC needs sampled human-response hypotheses and lower-tail objectives.
11. **Determinism as anti-cheat:** the verifier re-derives results; trust the engine, not the client.
12. **Honest limits:** no trained policy yet; TURN production acceptance unclaimed; `full.yml` red; no physical-NAT testing.

---

## 34. Evidence References

- Engine: `engine/src/net/{levelhost,hash,snapshot,session,protocol,webrtc,rng}.ts`, `engine/src/replay.ts` (legacy CLI: one `Update`, no `enterFrameTree`/clock, so not the authoritative verifier), `engine/src/verified.ts`, `engine/src/{alllevels,soak,snapbench,netmatrix,netlink,determinism,leveldigests}.ts`, `engine/src/game/{game,headless}.ts`, `engine/src/embed.ts:688-707,816-821`
- App/DB: `app/src/net/{pathmanager,pairchannel,realtime,turn}.ts`, `app/src/ui/modecards.ts:239`, `app/src/pairsave.ts`, `supabase/migrations/` (46), `supabase/functions/turn-credentials/handler.ts`, `worker/`
- Docs (public): `docs/DEEP_DIVE/{ENGINE,NETCODE,RECOVERY,TESTING_AND_CI,TURN,APP_AND_DATABASE}.md`, `README.md`
- Docs (local-only): `BENCHMARKS.md`, `docs/benchmarks/*.md|json`, `docs/AI_BOT_FEASIBILITY.md`, `FREE_TIER_BUDGET.md`
- Research: `ai-rl-bot:docs/AI_BOT_ROADMAP.md` (870 lines), `ai-rl-bot:docs/AI_BOT_TWO_WEEK_PLAN.md`, env v1 at `0a37180` (`bot/fbwg_env.py`, `bot/check_env.py`, `engine/src/bot/env{server,state,facts,live}.ts`), deletion `4d71ca5`, `ML-Research/`
- Commits/PRs: `9051ee0` (initial), `eceaac5` (verifier), PRs #22–#27 (netcode rollout), #35/#40–#42 (security), #49 (`0351ff5`, netcode bug fixes), #71 (Solo + AI card), `4cfc19e` (hosted-network test), `9fc6fcb`/`09ce376`/`c8da76b`/`740b3da`/`58a8f07`/`0a37180` (env lessons)
- CI: `full.yml` run of 2026-11-24 (engine stages through cross-engine pass; fails at transport-failover and passkeys); `fast.yml` run 42447686293 (env 21/21, 6,796 frames/s)
- Measurements for this report: `npm --prefix engine test` (passed, 2:42) and a scratch benchmark (`simbench.mjs`, outside the repo) for step cost, snapshot spread, update count, repeatability (`823f0f20` twice) and clock isolation
- Supabase (metadata/aggregates only): Edge Functions `turn-credentials` v8, `ci-credentials` v6, `support-ticket` v1 ACTIVE; 12 profiles
