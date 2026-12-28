# What could SYNC contribute?

## A narrow question with a meaningful negative result

**When two teammates look equally successful right now, which one leaves its partner more ways to finish after a mistake?** Then ask a harder question. Can an agent use that difference before it knows what the partner intends?

Consider a platform moving under a player. Two actions can leave the bot standing on the same switch at the same time. One leaves the rider enough time to board despite being late. The other leaves only one frame that works. Measuring the bot's landing, button state or final reward on a clean replay merges those cases. A solver may learn a brittle preference even with perfect supervision on its stated target.

The December plan already proposes slack. The November blueprint already proposes branching simulation, belief and repairing conventions. A useful advance over both would be a **controlled test of who can still repair a coordination error, using only information available before the decision**. Make it possible to separate physical fragility, recoverability, hidden intent and failure to choose a known response. Test whether training on those distinctions improves collaboration under the same compute budget.

## What is already known

| Neighbor | What it rules out as a stand-alone claim | Remaining question to test |
|---|---|---|
| [Collaborative robustness tests](https://arxiv.org/abs/2101.05507) and [OvercookedV2](https://proceedings.iclr.cc/paper_files/paper/2025/hash/9d521f48cd3a9b218290a274af16905a-Abstract-Conference.html) | A suite of surprising partners and edge cases | Can matched interventions say which agent could have repaired each failure, and by when? |
| [Who Is Helping Whom?](https://arxiv.org/abs/2502.06976) and [Coordination Matters](https://arxiv.org/abs/2605.06557) | Cooperation diagnostics beyond reward and action interdependence | Does the set of successful future responses predict resilience among states with identical current task predicates? |
| [Temporal execution in human–robot teams](https://cdn.aaai.org/ocs/1105/1105-5946-1-PB.pdf) and [robust multi-agent path finding](https://cdn.aaai.org/ojs/18445/18445-77-21961-1-2-20210717.pdf) | Robust schedules, waiting and bounded delay tolerance | Can an agent compensate through a different physical action when waiting fails, including loss of contact or momentum? |
| [Shared autonomy under uncertainty](https://arxiv.org/abs/1706.00155) and [Assistance via Empowerment](https://arxiv.org/abs/2006.14796) | Acting under ambiguity or preserving options | Which options retain a specific shared outcome under a responding partner? A large action set can contain many equivalent failures. |
| [Strategy-conditioned cooperation](https://papers.neurips.cc/paper_files/paper/2025/hash/020973f2093a6053261da93cac30ab71-Abstract-Conference.html), [human–robot mutual adaptation](https://pmc.ncbi.nlm.nih.gov/articles/PMC7449140/) and [NestRL](https://arxiv.org/html/2602.17737) | Inferring strategy or training against adaptive partners | How much of a loss occurs before intent is observable, and how much remains after a useful cue? |
| [An existing cooperative platformer project](https://github.com/AyushG225/FireboyWatergirlRL) | The game theme, joint control, imitation and PPO as novelty claims | Can one-sided intervention and repair generalize to unfamiliar responsive partners? Treat repository claims as self-reported. |

This is a candidate contribution. The search was targeted. There may be prior work under dynamic controllability, shared autonomy, viability kernels, regret, intention recognition, adaptive execution or counterfactual credit assignment that subsumes some of it. The value-of-information calculation below is standard decision theory. The proposed contribution is the experimental construction, the test of its predictive power and, only if it works, a learned decision rule.

## Build a test before a new architecture

1. **Find a genuine dependency.** Start with A2's button crossing, A3's pulley and A11's releases. Include S5 as a fragile control and P1 as a relatively tolerant one. Use planner witnesses on development maps. Detect events from actual switch, support, rider and clearance state. Confirm a dependency by removing the support action in a cloned state. Retain unchanged-outcome cases as negative controls.
2. **Make matched forks.** Save engine state, clock, action history, controller memory, random streams, partner memory and pending requests. Prove an unmodified fork reproduces the baseline digest and events. Independently verify final candidate wins from restart. Pair nearby arrivals that satisfy the same coarse predicate. Log residual position, velocities, contacts, latch, platform phase and both players' actions. Never give a deployed model future keys.
3. **Intervene on one role.** Vary early/late starts, missed jump, shortened hold, surprise release and switching roles. Test both signs of time shift, including zero. Distinguish input delay from a player stopping or changing their mind. Record when the disturbance first becomes observable. A predetermined shift of an idle stream can be invisible for many frames.
4. **Offer the other role responses.** Continue, wait, reposition, re-engage, take the complementary role or execute a short feedback correction. Include a matched same-role repair arm and a both-roles diagnostic upper bound. Only one role is controlled in the prospective bot. Equalize lookahead, action count and simulated frames. A planner timeout is unknown. Enumerating a finite set rules out only that set.
5. **Evaluate two different worlds.** For mechanics, freeze the remaining keys. For behavior, run a partner policy from the same pre-intervention memory that observes each branch and can react. Couple randomness by episode and time index. Replayed human inputs show what happened under the recorded policy. They cannot identify the response of a human who saw a different action.
6. **Define success twice.** First require the next shared event within a fixed window, no death, no loss of required support and no unsafe transfer of control. Then require both exits from spawn within the same episode limit. A checkpoint can be reached while silently making the next one impossible.

## Quantify how much information matters

For a fixed observed history h, draw plausible partner continuations z with prespecified weights. Define a small menu of response policies a, each allowed to react to later observations. Let W(z,a) be completion under identical budgets. Use expected completion across matched random streams for stochastic partners.

- **Continue** is mean W under the original continuation.
- **Best common response** is max over a of mean W across z. It must choose the same policy for all histories that look identical. Include continuing among its choices.
- **Informed bound** is mean over z of max W over a. This bound sees the hidden continuation. It is an analysis tool.
- **Deployed score** is the candidate's performance without future information.

Subtract continue from best common to estimate the gain available without resolving intent. Subtract best common from informed to estimate the value of revealing intent for this menu. Compare the deployed score to the common bound only when it uses that same menu and information. Fit the selector on separate samples. Maximizing noisy estimated returns on the evaluation samples biases the bound upward.

A simple illustration uses two equally likely partners and two possible responses. If the rows are [1,0] and [0,1], a clairvoyant choice gets 100% and an uninformed one gets 50%. A new response [1,1] across those partners closes the gap without predicting anyone. If the responses all fail, spend effort on control or on an earlier intervention. If a cue is visible in time, learning to read it is justified. Repeat at several decision times. Report a curve because moving platforms can reopen a window after it closes.

## A testable algorithm

Use successful paths to propose multiple handoff states that currently satisfy the same objective. Roll a small, fixed set of partner deviations forward from each. Estimate which deviations admit a successful continuation by the bot alone. During search, prefer the arrival with higher recoverable completion among paths within the same time allowance. Train a small model to predict success for each response from observable state and prefix history. Use exact simulation as teacher offline. At runtime let the bot reconsider on meaningful contact changes, projected missed windows or large disagreement. Keep a frame budget and a safe default. Never synthesize the human's controls.

Train on the **difference between responses to the same event**. Give high weight to examples where a bounded intervention changes the outcome. Preserve examples where continuing is best, otherwise the policy will interrupt unnecessarily. A successful student move that differs from the teacher is a positive example if it preserves viable continuations. Compare against a classifier trained on action identity and one trained on landing alone.

## Preregister the decision before scaling

| Question | Comparison | What would falsify the idea? |
|---|---|---|
| Is anything recoverable by the partner? | Continue vs bounded partner-only response search on failures. Report same-role and both-role arms too. | Almost all gains require editing the person or looking into the future. Move intervention earlier or focus on motor recovery. |
| Does the richer target predict outcomes? | Arrival alone, velocity/contact features, scalar slack, response matrix. Match maps and event types. Score calibration and paired success on new disturbances. | Geometry or simple slack explains the same performance at lower cost. Keep that baseline. |
| Is adaptation doing work? | Fixed, reactive and adaptive partners. Compare no history, shuffled history, real history and oracle cue. | Shuffling has no effect, or improvement only occurs with frozen keys. Drop the adaptation claim. |
| Does it transfer? | Freeze all choices. Evaluate on held-out partner implementations and timing distributions, then a second small cooperative simulator with different physics. | Gains require per-map rules or a particular simulator. Report a local engineering finding. |

Use fixed task, side, event, partner and seed manifests. Allocate equal tuning and execution budgets. Report paired completion differences, harm to previously successful cases, intervention frequency, time to restore the dependency, p95 latency and timeouts. Keep censored recoveries in the denominator. Report each map. Resample independent partners or people with their paired trials intact. Treat repeated events in a route as clustered. Pilot for variance before setting sample size and a minimum meaningful gain. Use fresh evaluation draws after selecting a method.

**First deliverable.** A replayable collection of matched failures with response tables and a small evaluator that rejects incomplete manifests. Include negative results and the simplest working response. A player study would be a later, separate decision. Without responsive humans, use “adaptive simulated partners” in the claim. Without a second domain, limit the claim to the tested setting.
