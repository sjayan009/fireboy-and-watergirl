# SYNC: A Research Blueprint for Human–AI Cooperative Reinforcement Learning
**Prepared:** November 14, 2026  
**Repository:** https://github.com/sjayan009/fireboy-and-watergirl  
**Status:** Research proposal, not a completed experiment or verified originality claim.

## Executive decision
Do not optimize for “the first Fireboy & Watergirl RL bot.” Optimize for an independently verifiable contribution to **reciprocal human–AI adaptation**: whether a physically grounded AI partner can infer how an unfamiliar human is coordinating, act in ways that help the human predict the AI, and recover as the partner changes strategy. Deterministic replay is the repository’s differentiating asset; it is not, by itself, a novel RL algorithm. The strongest outcome is a reusable research environment, rigorous baselines, controlled tests with previously unseen partners, and an opt-in human study.

Working name **SYNC**: *Symbolically Grounded, Yield-Aware, Network-Robust Collaboration*. “Yield-aware” means the agent can recognize when to wait, defer, or preserve the human’s preferred role rather than maximizing its own immediate progress.

## Source-confirmed engineering assessment
The inspected repository is not a starter game clone. Its recovered 2009 Flash game contains 32 levels, authored deterministic TypeScript simulation, headless Node execution, repeatable input logs, exact-state hashing, reflective snapshots, a rollback network session, local and online multiplayer, and a deployed static application. The code includes:
- `engine/src/net/levelhost.ts`: `LevelHost.start`, `step`, `hash`, `save`, and `load`; exposes the running level as `lv` and a headless host that counts game-over and results signals.
- `engine/src/net/hash.ts`: `applyInput` and `packInput`; three control bits per character (left/right/up), six bits per frame across the pair. Positions and velocities are available from the physics objects.
- `engine/src/net/snapshot.ts`: reference-preserving, in-place graph snapshots; these are **not** independent or immutable branches of the world.
- `engine/src/net/session.ts`: rollback, transport, input prediction and correction, and one shared `SessionHost` interface for real and test play.
- `engine/src/replay.ts`: input-sequence replay to inspect final state hashes and positions.
- `engine/src/alllevels.ts` and `extracted/levels/`: 32-level verification and extracted geometry.
- `app/src/ui/modecards.ts` and merged PR #71: Solo + AI entry explicitly marked “Coming soon”; a finished RL partner does not yet exist in this UI.

The project’s documentation reports 26 Hz simulation, about 0.04 ms to resimulate a frame, about 4.7 ms for a snapshot. Those figures are repo-reported, not independently re-benchmarked here. The source’s generated game assets, levels, and designs retain third-party rights; handwritten source/docs are MIT. A distributable procedural benchmark should use rights-cleared original level art/designs and confirm dependencies’ licensing.

**Entry points:** https://github.com/sjayan009/fireboy-and-watergirl/blob/main/docs/DEEP_DIVE/ENGINE.md ; https://github.com/sjayan009/fireboy-and-watergirl/blob/main/engine/src/net/levelhost.ts ; https://github.com/sjayan009/fireboy-and-watergirl/blob/main/engine/src/net/hash.ts ; https://github.com/sjayan009/fireboy-and-watergirl/blob/main/engine/src/net/snapshot.ts ; https://github.com/sjayan009/fireboy-and-watergirl/pull/71 .

## Scientific formulation
Let `s_t` be the physically simulated world, `aH_t` the human input, `aB_t` the bot input, `zH_t` an unobserved and potentially changing human goal/convention, and `G` the puzzle dependency graph. The simulator implements `s_(t+1)=F(s_t,aH_t,aB_t)`, with determinism conditional on fully specified joint inputs. Crucially, the human’s response is endogenous: `aH_t ~ piH(. | observations, bot history, zH_t)` and `zH_t` may itself change in response to the bot. Exact physical branching does not provide exact human counterfactuals. Use an uncertainty-aware sampled partner-response model to evaluate candidate actions, preferably with robust lower-tail scores over human-behavior hypotheses.

Bot policy `piB(aB_t | o_t, belief(zH_t), G, memory)`. Separate high-rate execution from low-rate strategy: ~26 Hz motor policy, ~1 Hz role/goal selection. The fast loop must run without remote API latency. Higher-level language interactions, if present, stay asynchronous and never interrupt basic control.

Research variables include team success, time, deaths, fraction of unnecessary waiting, intervention burden, handoff failures, and subjective human predictability/legibility. Do not optimize only points or reward since it encourages unhelpful dominance of the human teammate.

## Five linked workstreams

### A. Instrument an RL-compatible environment
Create `research/` without editing generated game code. Wrap `LevelHost` with `reset(mode,level)`, `step(action_h,action_b)`, `observe()`, `terminated`, `truncated`, `reward`, and `info`. Define two-agent simultaneous control (PettingZoo Parallel API is a suitable design) and a human-plus-bot adapter. Use typed observations: positions, velocities, hazards, contacts, movable objects, switches, doors, other character’s last actions, previous goal assignments, and optional occlusion masks. Keep an **observation privilege flag**: full game state is an easier control baseline, pixels-only is a distinct hard research track; do not pretend they are equivalent.

At minimum, test: same seed and input bits yield exact hash; independent resets; correct death/finish; snapshot/save/load round trips; no audio/storage side effects during training; no observation of future partner input; speed benchmark; multiple parallel environments without module-scope clock or shared-state contamination. Existing `LevelHost` uses a module-level clock, so parallelization requires isolation/validation.

Possible TypeScript adapter skeleton (concept only, not tested against the repository):
```ts
import { LevelHost } from "../engine/src/net/levelhost.js";

type Action = 0 | 1 | 2 | 3 | 4 | 5;
const actions = [0, 1, 2, 4, 1 | 4, 2 | 4] as const;

function jointBits(fire: Action, water: Action): number {
  return actions[fire] | (actions[water] << 3);
}

export class CooperationEnv {
  private host = new LevelHost();
  private frame = 0;
  reset(mode = "adventure", level = 1) {
    this.host.start(mode, level);
    this.frame = 0;
    return this.observe();
  }
  step(fire: Action, water: Action) {
    this.host.step(jointBits(fire, water), this.frame++, false);
    const ended = !!this.host.lv?.ended;
    const died = (this.host.shell?.gameOvers ?? 0) > 0;
    const finished = (this.host.shell?.recuents ?? 0) > 0;
    return { observation: this.observe(), ended, died, finished,
             stateHash: this.host.hash() };
  }
  observe() {
    const lv = this.host.lv;
    if (!lv) throw new Error("Call reset first");
    return {
      firePosition: lv.pers1.GetPosition(),
      waterPosition: lv.pers2.GetPosition(),
      fireVelocity: lv.pers1.GetLinearVelocity(),
      waterVelocity: lv.pers2.GetLinearVelocity(),
      contacts: lv.myContactListener,
    };
  }
}
```
This is a prototype interface to refine; direct object references must be copied into serializable observations before leaving a worker. Completion counters, pauses, action semantics, module state and level mode all require tests before relying on them as research ground truth.

### B. Establish motor competence
Start with a handcrafted or search-based controller to traverse uncomplicated sections, use its trajectories for behavior cloning if helpful, then train PPO or an equivalent stable controller. Expose skills such as `NavigateTo`, `HoldPlate`, `JumpGap`, `Wait`, `Follow`, `Retreat`, `GoToExit`. Model each skill as an option with initiation/termination/failure conditions. Avoid requiring every skill to emerge from sparse win/loss reward alone. Record performance in held-out puzzle segments.

### C. Build the partner model
Construct synthetic partner types: independent goal pursuer, cautious waiter, switch-focused participant, poor jumper, convention-switcher, erratic/noisy actor, and human-demonstration imitator. Avoid equating synthetic partner diversity with real human variation. Infer a belief over a small interpretable strategy set or a learned embedding with calibrated uncertainty. Track skill separately from intention: repeated failed jumps should not necessarily imply a different goal.

Train on a population or dynamically generated partner repertoire (compare to UPD). Evaluate **mid-episode** convention switches, not only new partners at episode boundaries. Ensure the human partners in the test set never contributed examples to training or tuning. Collect real human trajectories only through an explicit opt-in with a clear retention policy, and check research ethics approval requirements if publishing a formal human-subjects study.

### D. Human-correctable task semantics
Build a typed dependency graph of characters, objects, regions, switches, doors, hazards, and prerequisites. Tag knowledge provenance: `engine-verified`, `tested-by-counterfactual`, `human-declared`, `learned-inference`. This is inspired by Databricks Genie Ontology’s separation of learned knowledge from human-governed definitions, not a requirement to install Databricks. Prefer small local schemas at first.

Example: `PressurePlate A --opens--> Door B`; `Door B --blocks--> Region C`; `Human --prefers--> SwitchRole`; `Fireboy --goal--> Region C`. A planner may compare holding A, crossing B, waiting, and requesting a role clarification. Never let a learned social inference override explicit human instructions.

### E. Bounded counterfactual reasoning and communication
Use snapshots for isolated short rollouts of alternative actions and sampled human responses; don't mutate the real online session to simulate counterfactuals. Snapshot is reference-based and module state can be shared, so start with dedicated worker instances or sequential offline evaluation and rigorous restoration tests. At 26 Hz, heavy planning should run off the simulation’s critical path. Use lookahead only when it materially improves high-level decisions.

Prompting the human is costly. A `clarify` decision is justified when the expected gain from receiving an answer outweighs the interruption cost, rather than at every uncertain state. Action legibility is also a communication channel: positions, repeated conventions, and the choice to wait tell the human what the bot intends. An important historical distinction: **predictability** means actions match expectation, while **legibility** means actions convey the intended goal; these are not synonyms.

## Novelty audit and prior work
- ICLR 2025 Interaction-Aware Synthesis (INS) uses a *simplified* Fireboy & Watergirl gridworld illustration, not an implementation of the original game: https://arxiv.org/ (find by title) .
- 2025 WeaveHacks Fireboy & Watergirl Collaborative RL team project already experimented with DQN, actor-critic, LLM controls. Thus “first game-playing RL agent” is not safely claimable.
- ICML 2026 ICRL4AHT reports disappointing adaptation of in-context methods under held-out partners/layouts: https://proceedings.mlr.press/v306/jing26d.html
- ICML 2026 Unsupervised Partner Design (UPD) improves both benchmark metrics and human ratings: https://proceedings.mlr.press/v306/ruhdorfer26a.html
- October 2026 MATE promotes grounded joint attention for zero-shot teammates: https://arxiv.org/abs/2610.06025
- October 2026 CASTLE uses counterfactual semantic-social world models: https://arxiv.org/abs/2610.07704 . **It directly narrows novelty claims around “counterfactual + semantics.”** Distinguish exact game physics, reciprocal adaptation with live humans, calibrated uncertainty, causal tests, and new benchmark conditions.
- 2013 Dragan et al., legibility vs predictability: https://publications.ri.cmu.edu/legibility-and-predictability-of-robot-motion
- October 2026 Apple, minimal vs complex harnesses: https://machinelearning.apple.com/research/harness-autonomous-ml-engineering . Always run ablations.
- 2026 Microsoft Agent Lightning v1.0: https://www.microsoft.com/en-us/research/publication/agent-lightning-v1-0-towards-harnessed-agentic-rl/ . It is designed around LLM-agent trajectories, not continuous 26 Hz platforming control.
- 2025 DreamerV3 Nature: https://www.nature.com/articles/s41586-025-08744-2 . A learned world model is a stretch track; the existing exact physics is a strong model-based control baseline already.
- 2026 Databricks Genie Ontology: https://www.databricks.com/blog/announcing-ga-genie-ontology
- 2026 Value of Information for human-agent communication: https://arxiv.org/abs/2601.06407

No credible researcher can certify globally unique work without a systematic literature survey and reproducible comparison to strongest prior techniques. Originality is a hypothesis to validate, not a marketing promise.

## Pre-registered tests and outcome measures
Four tracks:
1. **Unseen teammate:** train with generated partner policies; evaluate on unseen synthetic policies and held-out humans.
2. **Convention shift:** during episode, switch which player goes to which button, or switch cooperation style; measure adaptation time, failed coordination attempts and task completion.
3. **Layout transfer:** test held-out original levels; separately design original rights-cleared procedural layouts rather than claim the existing game supports a random layout generator.
4. **Network adversity:** delayed or dropped updates, rollback corrections, uncertainty spikes, and recovery; evaluate end-to-end paired gameplay rather than only local inference.

Compare strong rule-based planner; PPO plus one scripted partner; PPO with partner diversity; multi-agent PPO or other strong decentralized/centralized training baseline; UPD-style diverse partners; and proposed SYNC with ablations for belief, ontology, counterfactual plan, legibility reward, and clarifications. Include same observation access, training budget, compute, human participants and experiment seeds where applicable.

Primary end points: held-out human pair completion, reduction in coordination breakdowns, ticks needed to reestablish convention, total task completion time, human-rated predictability and perceived control. Secondary: deaths, reward, latency p50/p95/p99, number of clarifications, bot overrides, calibration of partner-belief confidence, and memory usage. Report confidence intervals; don't treat anecdotes as statistical evidence. Stretch targets are +15 percentage points completion and 30% faster adaptation versus strongest appropriate baseline—targets, not predictions.

## A staged implementation path
**Phase 0 — engine integrity:** create `research/env`, verify deterministic reset/step and benchmark acceleration, profile memory, confirm audio/storage disabled in simulations. Define a frozen observation/action schema and CI digest regressions.

**Phase 1 — useful AI buddy:** implement scripted motion and a coarse navigation/plate/door solver for limited levels, integrate with the disabled Solo + AI UI. Make it playable and measurable before deep RL.

**Phase 2 — baseline learning:** build gym/PettingZoo-style simultaneous controls, train PPO motor policy, log results on deterministic scripted partners, use holdout seeds, track runs with reproducible configs.

**Phase 3 — partner adaptation:** build belief-model inputs, training partner diversity, runtime switching, tests that intentionally falsify assumed conventions.

**Phase 4 — grounded planning:** add proof-of-condition ontology, isolated counterfactual simulation and safety/legibility objective; show matched ablations.

**Phase 5 — human evaluation:** opt-in participants, matched baseline sessions, anonymous metrics, failure-case analysis, video demonstrations with consent.

**Phase 6 — stretch work:** network jitter/rollback-aware cooperation, held-out new game layouts, pixel-only observation with learned world models, transfer to a second domain (e.g., Overcooked/PettingZoo), preprint only after evidence warrants.

## Risks and mitigations
**Reward hacking:** instrument causal events and test exploit scenarios; do not reward holding a switch forever without team progress.  
**Counterfactual model error:** physics exact only given action sequences, human response uncertain; use robust sampling and holdout calibration.  
**Simulation branch contamination:** snapshots restore mutable references and module clock; isolate workers/test restore rather than infer copyability.  
**Sample-efficiency illusion:** 32 hand-designed levels are not 32 independent task families; declare generalization limits.  
**Unfair comparisons:** privileged full state and known scripted human intention are not available in the same way to real deployed agents; separate oracle and partial-observation tracks.  
**Human inconvenience:** on-screen roles, low-friction opt-out, minimum prompts, override control and consent.  
**Copyright:** MIT code does not grant rights to republish original game's extracted art/designs as unrestricted research assets.  
**Excessive complexity:** add ontology, planner and LLM narration only if their ablations demonstrate value.

## Terms to know
- **RL:** learn policies from interaction and feedback.
- **DRL:** reinforcement learning with deep neural networks as function approximators.
- **MARL:** multi-agent RL; cooperative teammates' policies may change simultaneously.
- **ε (epsilon):** in ε-greedy exploration, the probability of taking a random exploratory action, not the mathematical constant `e`.
- **e:** Euler’s number (~2.718) in exponentials/softmax; if referring to a different “e” from a specific paper, inspect the equation.
- **PPO:** a broadly used policy-gradient RL baseline.
- **MAPPO:** a PPO-based cooperative multi-agent approach with centralized training assumptions.
- **World model:** predicts environment transitions; your exact deterministic simulator is an unusually strong model of *physics* but not a world model of human intentions.
- **Option:** a reusable skill extending over multiple simulation steps.
- **Ablation:** removing one model component to measure whether it contributes.
- **Ad-hoc teamwork:** coordination with unfamiliar partners without jointly training with that exact partner.

## Proposed paper title
**“When Your Teammate Learns You: Reciprocal Adaptation and Grounded Counterfactual Control in Human–AI Cooperative Games.”**

A publishable contribution would be a *method + reproducible benchmark + strong baselines + held-out human evidence*, not simply a neural net winning the game.
