"""Stage 0: self-play. One shared policy plays BOTH characters (the side flag is in the observation); the
constrained copy gets human-like limits (sampling.HumanConstraints) so the policy learns to cope with imperfect
partners. FCP's stage 1 (bot/train.py) then trains against frozen checkpoints of this run.

  python bot/selfplay.py --out bot/runs/sp --levels train --total-steps 20000000 --device cuda
  python bot/selfplay.py --out bot/runs/sp --resume ...           # continue after a kill
  python bot/selfplay.py --plot-run bot/runs/sp/seed1 --plot bot/results/pilot_selfplay.png

Each vector env (sampling.SelfPlayEnv, one Node server each) contributes TWO agent slots per step, Fireboy and
Watergirl, both acting with the same actor from their own side's observation; "steps" count agent-steps (2 per
env step). Rewards are per character (fbwg_env.Reward, team terms shared); GAE runs per agent slot. The critic sees
what the actor sees and trains on both slots; the actor's loss leaves out the constrained slot in episodes where a
human style rewrites its actions (they are not the policy's samples; info["mask"], ppo_update's b_mask).
PPO's update, GAE, checkpointing and resume are bot/ppo.py's.

Outputs in <out>/seed<seed>/: progress.csv (per update), episodes.csv (per finished episode: level, won, deaths,
frames, which side was constrained and its style, both shaped returns, both unshaped returns base_*, best progress
toward each door, characters in their doors at the end), actor_010.pt ... actor_100.pt at --ckpt-fracs
(the FCP pool), critic_100.pt, final_eval.json (greedy, both sides unconstrained, per level), resume.pt, done.json.
"""
import collections
import functools
import json
import os
import sys
import time

import gymnasium as gym
import numpy as np
import torch
from torch.distributions import Categorical

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ppo  # noqa: E402
from fbwg_env import ACTIONS, LEVELS, TIME_LIMIT  # noqa: E402
from nets import obs_tensors  # noqa: E402
from sampling import SelfPlayEnv, levels, make_selfplay_env, training_levels  # noqa: E402


def parse_args(argv=None):
    p = ppo.make_parser(__doc__)
    p.add_argument("--levels", default="train", help="sampling.levels name or list, e.g. adventure-1,adventure-2")
    p.add_argument("--p-unconstrained", type=float, default=0.2, help="episodes whose constrained side gets no style")
    p.add_argument("--time-limit", type=int, default=TIME_LIMIT, help="frames")
    p.add_argument("--shaping-scale", type=float, default=1.0, help="multiplies the BFS potential (reward_spec.md)")
    p.add_argument("--progress-shaping", action="store_true", help="shaping = Phi(s') - Phi(s), no discount or terminal zero")
    p.add_argument("--final-eval-episodes", type=int, default=2, help="greedy episodes per level and side at the end")
    p.add_argument("--demos", default=None, help="backward curriculum (sampling.BackwardCurriculum) from the "
                   "bot/goexplore.py wins under this dir; needs --envs-per-server or --no-async-envs")
    p.add_argument("--bc-start-frac", type=float, default=0.1, help="first starts this fraction from a demo's end")
    p.add_argument("--bc-step-frac", type=float, default=0.05, help="each move back, as a fraction of the demo")
    p.add_argument("--bc-threshold", type=float, default=0.3, help="win rate over --bc-window that moves it back")
    p.add_argument("--bc-window", type=int, default=40, help="demo-start episodes per decision, per level")
    p.add_argument("--bc-p-spawn", type=float, default=0.15, help="episodes that start at the spawn anyway")
    p.add_argument("--door-shaping", type=float, default=0.0, help="team potential on both door playheads (0-1 each)")
    p.add_argument("--bc-review", type=float, default=0.0, help="share of demo starts drawn from the already solved "
                   "part, [t_cur, first start], against forgetting")
    p.add_argument("--bc-retreat", action="store_true", help="move the start one step toward the door when the "
                   "frontier's win rate stays under half --bc-threshold for 3 windows")
    p.add_argument("--bc-time-mult", type=float, default=3.0, help="a demo start may run this x the demo's rest")
    p.add_argument("--waypoint-scale", type=float, default=0.0, help="team reward for waypoint progress (0-1 an "
                   "episode, bot/waypoints.py), from the waypoints.json files under --demos")
    p.add_argument("--segment-frames", type=int, default=0, help="segment curriculum (sampling.SegmentCurriculum) "
                   "instead of the backward one: starts all along each route, success = the next this-many route "
                   "frames' waypoints reached; needs --waypoint-scale. 0 = off")
    p.add_argument("--segment-bins", type=int, default=20, help="parts of each route the segment curriculum tracks")
    p.add_argument("--bc-aux", default=None, help="route imitation beside PPO (RouteAux): a bot/bc.py routes file; "
                   "cross-entropy toward the routes' keys after every update, fading to 0")
    p.add_argument("--bc-aux-coef", type=float, default=1.0, help="its weight at the start: the imitation steps' "
                   "learning rate is this x PPO's")
    p.add_argument("--bc-aux-frac", type=float, default=0.5, help="share of training over which the weight fades to 0")
    p.add_argument("--bc-aux-steps", type=int, default=4, help="imitation minibatches after each PPO update")
    p.add_argument("--bc-aux-batch", type=int, default=512)
    p.add_argument("--compact", action="store_true", help="envs send the dyn bits and level, the trainer builds the "
                   "grids on its device (Compact): ~200x less data a step, no grid building in Python")
    p.add_argument("--env-procs", type=int, default=0, help="spread the envs over this many worker processes "
                   "(procvec.ProcVecEnv, each with its own servers of --envs-per-server); 0 = one process")
    p.add_argument("--sticky", type=float, default=0.0, help="chance each character repeats its last action")
    p.add_argument("--start-jitter", type=int, default=0, help="route starts up to this many frames earlier")
    p.add_argument("--plot-backward", default=None, help="only plot this train.py run dir's Go-Explore and "
                   "backward-curriculum curves to --plot")
    p.add_argument("--plot-run", default=None, help="only plot this run dir (or label=dir,label=dir) to --plot")
    p.set_defaults(env="fireboy", num_envs=16, async_envs=True, action_repeat=3, out="bot/runs/selfplay",
                   ckpt_fracs="0.1,0.25,0.5,0.75,1.0", stage_name="stage0")
    return p.parse_args(argv)


def agent_space(space):
    """The vector env's per-env Dict (leading axis 2) -> one agent's."""
    return gym.spaces.Dict({k: gym.spaces.Box(s.low[0], s.high[0], s.shape[1:], s.dtype) for k, s in space.items()})


class Compact(torch.nn.Module):
    """A (grid, vec) net fed compact observations (SelfPlayEnv compact=True: the dyn bits, the level index, the
    vec): it builds each grid on the device from that level's planes (bot/bc.py grid_batch, EnvClient.observe's
    layout and values). Holds no parameters of its own; save and export the wrapped net."""

    def __init__(self, net, planes: torch.Tensor):
        super().__init__()
        import bc
        self.net, self.grid_batch, self.static = net, bc.grid_batch, planes.shape[1] - 2
        self.register_buffer("planes", planes, persistent=False)

    def grid(self, dyn, level):
        return self.grid_batch(torch, self.planes, level, dyn, self.static)

    def forward(self, dyn, level, vec):
        return self.net(self.grid(dyn, level), vec)


def level_planes(level_set: str) -> np.ndarray:
    """(len(LEVELS), planes, ROWS, COLS) float32: each level's static planes (EnvClient.info), zeros for levels
    outside `level_set`; row LEVELS.index(level) as the compact observations index it."""
    from fbwg_env import EnvClient
    c = EnvClient(1, cache=1)
    try:
        out = None
        for mode, num in levels(level_set):
            c.reset(0, mode, num)
            p = c.info(0).planes
            if out is None:
                out = np.zeros((len(LEVELS),) + p.shape, np.float32)
            out[LEVELS.index((mode, num))] = p
        return out
    finally:
        c.close()


def compact_tensors(obs, device):
    """Compact vector obs {dyn (N, R, C), level (N,), vec (N, 2, V)} -> (dyn, level, vec) per agent, agent-major as
    flat(): agent 2i is env i's Fireboy, 2i+1 its Watergirl (both see the same grid)."""
    dyn = torch.as_tensor(obs["dyn"], device=device).repeat_interleave(2, 0)
    level = torch.as_tensor(obs["level"], dtype=torch.long, device=device).repeat_interleave(2, 0)
    vec = torch.as_tensor(obs["vec"], dtype=torch.float32, device=device)
    return dyn, level, vec.reshape((-1,) + vec.shape[2:])


def flat(obs):
    """{grid: (N, 2, ...), vec: (N, 2, V)} -> agent-major batch of 2N: agent 2i is env i's Fireboy, 2i+1 Watergirl."""
    return {k: v.reshape((-1,) + v.shape[2:]) for k, v in obs.items()}


def env_kwargs(args, backward=None):
    training_levels(args.levels)  # raises on a held-out level (wp_pilot1 trained on adventure 7 this way)
    return dict(level_set=args.levels, action_repeat=args.action_repeat, time_limit=args.time_limit, shaping=True,
                gamma=args.gamma, p_unconstrained=args.p_unconstrained, shaping_scale=args.shaping_scale,
                shaping_progress=args.progress_shaping, backward=backward, door_shaping=args.door_shaping,
                waypoints=waypoints_of(args), waypoint_scale=args.waypoint_scale, sticky=args.sticky,
                start_jitter=args.start_jitter, compact=getattr(args, "compact", False))


def waypoints_of(args):
    """The waypoints.json files under --demos, when --waypoint-scale asks for them."""
    if not (args.demos and args.waypoint_scale > 0):
        return None
    from sampling import load_waypoints
    w = load_waypoints(args.demos, args.levels)
    if not w:
        raise SystemExit(f"--waypoint-scale needs waypoints.json under {args.demos} (python bot/waypoints.py)")
    return w


def backward_curriculum(args):
    """The shared BackwardCurriculum of --demos, or None."""
    if not args.demos:
        return None
    from sampling import BackwardCurriculum, load_demos
    # The env servers started after this keep route checkpoints (envserver.ts): resets along a demo restore
    # the nearest one instead of replaying the whole prefix, ~16x faster, the same records.
    os.environ["FBWG_ROUTE_CHECKPOINTS"] = "1"
    demos = load_demos(args.demos, args.levels)
    if args.segment_frames > 0:
        from sampling import SegmentCurriculum
        if args.waypoint_scale <= 0:
            raise SystemExit("--segment-frames needs --waypoint-scale (its success is waypoints reached)")
        print(f"segment curriculum: demos for {sorted(demos)} from {args.demos}", flush=True)
        return SegmentCurriculum(demos, args.segment_frames, args.segment_bins, args.bc_p_spawn, args.bc_time_mult,
                                 args.bc_window, repeat=args.action_repeat)
    print(f"backward curriculum: demos for {sorted(demos)} from {args.demos}", flush=True)
    return BackwardCurriculum(demos, args.bc_start_frac, args.bc_step_frac, args.bc_threshold, args.bc_window,
                              args.bc_p_spawn, args.bc_time_mult, review=args.bc_review, retreat=args.bc_retreat,
                              repeat=args.action_repeat)


class RouteAux:
    """Route imitation beside PPO (--bc-aux): key-by-key cloning alone wins nothing (93% accuracy, 0 wins: a
    route's timing is exact and a clone's small slips compound), but as an extra loss it hands PPO the hard moves
    (the climbs and pool jumps every pilot stalled at) while RL fixes the timing; the weight fades to 0 so the
    finished policy is PPO's. Data: bot/bc.py routes (both characters' observation and keys before every route
    frame), on `device` whole. Its own Adam over the actor (sharing PPO's would mix the two losses' moments), its
    learning rate the weight x PPO's: Adam cancels any constant scale on a loss, so the weight scales the step."""

    def __init__(self, path: str, space, actor, device, batch: int, seed: int = 0):
        import bc
        d = np.load(path)
        want = bc.obs_space(d)
        if want["grid"].shape != space["grid"].shape or want["vec"].shape != space["vec"].shape:
            raise SystemExit(f"--bc-aux {path}: observations {want['grid'].shape}/{want['vec'].shape}, the policy's "
                             f"{space['grid'].shape}/{space['vec'].shape} (re-record with bc.py routes)")
        self.bc, self.batch, self.static = bc, batch, d["planes"].shape[1] - 2
        self.planes = torch.as_tensor(d["planes"], device=device)
        self.vec, self.dyn = torch.as_tensor(d["vec"], device=device), torch.as_tensor(d["dyn"], device=device)
        self.lvl = torch.as_tensor(d["level"].astype(np.int64), device=device)
        self.y = torch.as_tensor(d["label"].astype(np.int64), device=device)
        self.gen = torch.Generator(device=device).manual_seed(seed)
        self.actor = actor
        self.opt = torch.optim.Adam(actor.parameters(), lr=0.0, eps=1e-5)

    def step(self, lr: float, max_grad_norm: float) -> tuple[float, float]:
        """One imitation minibatch at learning rate `lr`; (cross-entropy, accuracy) before the step."""
        idx = torch.randint(len(self.y), (self.batch,), device=self.y.device, generator=self.gen)
        logits = self.actor(self.bc.grid_batch(torch, self.planes, self.lvl[idx], self.dyn[idx], self.static),
                            self.vec[idx])
        loss = torch.nn.functional.cross_entropy(logits, self.y[idx])
        for g in self.opt.param_groups:
            g["lr"] = lr
        self.opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(self.actor.parameters(), max_grad_norm)
        self.opt.step()
        return loss.item(), float((logits.detach().argmax(1) == self.y[idx]).float().mean())


def aux_coef(args, update: int, num_updates: int) -> float:
    """--bc-aux-coef fading linearly to 0 at --bc-aux-frac of the updates."""
    end = max(1, args.bc_aux_frac * num_updates)
    return args.bc_aux_coef * max(0.0, 1.0 - (update - 1) / end)


def greedy_eval(actor, args, device, episodes):
    """Both characters greedy, neither constrained (delay 0), `episodes` per level and server side."""
    env = SelfPlayEnv(**{**env_kwargs(args), "p_unconstrained": 1.0, "compact": False})
    out = {}
    try:
        for mode, num in levels(args.levels):
            won = []
            for k in (0, 1):
                for e in range(episodes):
                    obs, _ = env.reset(seed=e, options={"level": (mode, num), "constrained": k, "delay": 0})
                    done = False
                    while not done:
                        with torch.no_grad():
                            a = actor(*[t.to(device) for t in obs_tensors(obs)]).argmax(1).cpu().numpy()
                        obs, _, term, trunc, info = env.step(a)
                        done = term or trunc
                    won.append(info["won"])
            out[f"{mode}-{num}"] = float(np.mean(won))
    finally:
        env.close()
    return out


def train(args):
    seed = args.seed
    run_dir = os.path.join(args.out, f"seed{seed}")
    os.makedirs(run_dir, exist_ok=True)
    done_path = os.path.join(run_dir, "done.json")
    if args.resume and os.path.exists(done_path):
        with open(done_path) as f:
            return json.load(f)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.set_num_threads(args.threads)
    device = torch.device(args.device)
    resume = ppo.load_resume(run_dir) if args.resume else None

    backward = backward_curriculum(args)
    make = functools.partial(make_selfplay_env, env_kwargs(args, backward))
    if args.env_procs:
        from procvec import ProcVecEnv
        envs = ProcVecEnv([make] * args.num_envs, procs=args.env_procs, envs_per_server=args.envs_per_server or 4)
    else:
        envs = ppo.make_vec_env(args, make)
    from goexplore import no_throttle
    no_throttle()
    for s in getattr(envs, "servers", ()):  # FireboyVecEnv's Node servers
        no_throttle(s.client.proc._handle)
    if args.compact:
        planes = torch.as_tensor(level_planes(args.levels), device=device)
        v = envs.single_observation_space["vec"]
        space = gym.spaces.Dict({"grid": gym.spaces.Box(0.0, 1.0, (planes.shape[1] + 8,) + planes.shape[2:], np.float32),
                                 "vec": gym.spaces.Box(-np.inf, np.inf, v.shape[1:], np.float32)})
    else:
        space = agent_space(envs.single_observation_space)
    actor, critic, params, opt = ppo.build_nets(space, len(ACTIONS), args, device)
    aux = RouteAux(args.bc_aux, space, actor, device, args.bc_aux_batch, seed) if args.bc_aux else None
    # pi, vf: what the rollout and the update call. With --compact they build the grids on the device; the nets
    # themselves (saved, exported) are unchanged.
    pi, vf = (Compact(actor, planes), Compact(critic, planes)) if args.compact else (actor, critic)

    def tens(obs):
        if args.compact:
            return compact_tensors(obs, device)
        return tuple(t.to(device) for t in obs_tensors(flat(obs)))

    def tens_one(o):
        """One env's obs (an autoreset's final_obs) -> its two agents' tensors."""
        return tens({k: np.asarray(x)[None] for k, x in o.items()})

    T, N = args.num_steps, args.num_envs
    M = 2 * N  # agent slots
    batch = T * M
    num_updates = args.total_steps // batch
    ckpts = ppo.ckpt_updates(num_updates, ppo.ckpt_fracs(args))
    names = [f"{m}-{n}" for m, n in LEVELS]

    ep_ret = np.zeros(M)
    recent = collections.deque(maxlen=40)       # per-agent episodic returns
    last_eps = collections.deque(maxlen=100)    # (won, dead_fire, dead_water) per finished episode
    episodes, global_step, first_update = 0, 0, 1
    rollout_s = update_s = elapsed0 = 0.0
    reset_seed = seed
    if resume:
        actor.load_state_dict(resume["actor"])
        critic.load_state_dict(resume["critic"])
        opt.load_state_dict(resume["opt"])
        ppo.set_rng_state(resume["rng"])
        recent.extend(resume["recent"])
        if backward is not None and resume.get("backward"):
            backward.load_state_dict(resume["backward"])
        last_eps.extend(resume["last_eps"])
        episodes, global_step = resume["episodes"], resume["global_step"]
        rollout_s, update_s, elapsed0 = resume["rollout_s"], resume["update_s"], resume["elapsed"]
        first_update = resume["update"] + 1
        reset_seed = seed + 1000 * first_update
        print(f"resumed {run_dir} at update {resume['update']} (step {global_step})", flush=True)
    start = time.time() - elapsed0
    log = ppo.CsvLog(os.path.join(run_dir, "progress.csv"), resume is not None)
    eplog = ppo.CsvLog(os.path.join(run_dir, "episodes.csv"), resume is not None)
    last_ckpt = time.time()

    next_obs, _ = envs.reset(seed=reset_seed)
    next_obs_t = tens(next_obs)
    next_done = torch.zeros(M, device=device)
    obs_buf = [torch.zeros((T,) + t.shape, dtype=t.dtype, device=device) for t in next_obs_t]
    act_buf = torch.zeros((T, M), dtype=torch.long, device=device)
    logp_buf, rew_buf, done_buf, val_buf, mask_buf = (torch.zeros((T, M), device=device) for _ in range(5))

    for update in range(first_update, num_updates + 1):
        lr = args.lr * (1 - (update - 1) / num_updates) if args.anneal_lr else args.lr
        for g in opt.param_groups:
            g["lr"] = lr
        t0 = time.time()
        env_s = 0.0
        for t in range(T):
            global_step += M
            for b, x in zip(obs_buf, next_obs_t):
                b[t] = x
            done_buf[t] = next_done
            with torch.no_grad():
                dist = Categorical(logits=pi(*next_obs_t))
                action = dist.sample()
                logp_buf[t] = dist.log_prob(action)
                val_buf[t] = vf(*next_obs_t).flatten()
            act_buf[t] = action
            a_np = action.reshape(N, 2).cpu().numpy()
            te = time.time()
            next_obs, _, term, trunc, info = envs.step(a_np)
            env_s += time.time() - te
            ended = term | trunc
            reward = np.zeros((N, 2))
            mask = np.ones((N, 2), np.float32)
            if "mask" in info:
                mask[info["_mask"]] = info["mask"][info["_mask"]]
            if "rewards" in info:
                reward[info["_rewards"]] = info["rewards"][info["_rewards"]]
            fin = info.get("final_info", {})
            for i in np.flatnonzero(ended):
                reward[i] = fin["rewards"][i]
                mask[i] = fin["mask"][i]
            reward = reward.reshape(-1)
            ep_ret += reward
            boot = reward.copy()
            for i in np.flatnonzero(trunc & ~term):  # bootstrap both slots through a time-limit cut
                with torch.no_grad():
                    v = vf(*tens_one(info["final_obs"][i])).flatten()
                boot[2 * i:2 * i + 2] += args.gamma * v.cpu().numpy()
            for i in np.flatnonzero(ended):
                ep = {"global_step": global_step, "level": names[int(fin["level"][i])], "won": fin["won"][i],
                      "dead_fire": fin["dead_fire"][i], "dead_water": fin["dead_water"][i],
                      "frames": int(fin["frames"][i]), "constrained": int(fin["constrained"][i]),
                      "style": int(fin["style"][i]), "return_fire": ep_ret[2 * i], "return_water": ep_ret[2 * i + 1],
                      "progress_fire": fin["progress_fire"][i], "progress_water": fin["progress_water"][i],
                      "doors": fin["doors"][i], "base_fire": fin["base_fire"][i], "base_water": fin["base_water"][i]}
                if backward is not None:
                    ep["start"] = fin["start"][i]
                eplog.write(ep)
                recent.extend(ep_ret[2 * i:2 * i + 2])
                last_eps.append((ep["won"], ep["dead_fire"], ep["dead_water"]))
                episodes += 1
                ep_ret[2 * i:2 * i + 2] = 0.0
            rew_buf[t] = torch.as_tensor(boot, dtype=torch.float32, device=device)
            mask_buf[t] = torch.as_tensor(mask.reshape(-1), device=device)
            next_obs_t = tens(next_obs)
            next_done = torch.as_tensor(np.repeat(ended, 2), dtype=torch.float32, device=device)

        t1 = time.time()
        rollout_s += t1 - t0
        with torch.no_grad():
            adv, ret = ppo.gae(rew_buf, val_buf, done_buf, vf(*next_obs_t).flatten(), next_done, args.gamma,
                               args.gae_lambda)
        stats = ppo.ppo_update(pi, vf, opt, params, [b.reshape((batch,) + b.shape[2:]) for b in obs_buf],
                               act_buf.reshape(-1), logp_buf.reshape(-1), adv.reshape(-1), ret.reshape(-1),
                               val_buf.reshape(-1), args, critic_only=update <= args.critic_warmup,
                               b_mask=mask_buf.reshape(-1))
        if aux is not None:  # the columns on every row: CsvLog fixes them at the first
            coef = aux_coef(args, update, num_updates) if update > args.critic_warmup else 0.0
            got = [aux.step(coef * lr, args.max_grad_norm) for _ in range(args.bc_aux_steps)] \
                if coef > 0 else [(np.nan, np.nan)]
            stats = {**stats, "bc_aux_coef": coef, "bc_aux_loss": float(np.mean([g[0] for g in got])),
                     "bc_aux_acc": float(np.mean([g[1] for g in got]))}
        if device.type == "cuda":
            torch.cuda.synchronize()
        update_s += time.time() - t1
        sps = int(global_step / (time.time() - start))
        le = np.array(last_eps) if last_eps else np.full((1, 3), np.nan)
        row = dict(global_step=global_step, update=update, return_mean=float(np.mean(recent)) if recent else np.nan,
                   episodes=episodes, completion=float(le[:, 0].mean()), dead_fire=float(le[:, 1].mean()),
                   dead_water=float(le[:, 2].mean()), sps=sps, rollout_sps=int(T * M / (t1 - t0)),
                   env_frac=round(env_s / (t1 - t0), 3), actor_frac=round(float(mask_buf.mean()), 3), lr=lr, **stats)
        cur = backward.summary() if backward is not None else {}
        for lv, c in cur.items():  # per level: the demo start (t / L), the win rate from it, wins from the spawn
            row.update({f"start_{lv}": round(c["start"], 4), f"success_{lv}": c["success"], f"spawn_{lv}": c["spawn"]})
        log.write(row)
        for pct in ckpts.get(update, ()):
            torch.save(ppo.cpu_state(actor), os.path.join(run_dir, f"actor_{pct:03d}.pt"))
        ppo.write_status(run_dir, args.stage_name, global_step, num_updates * batch, sps,
                         {"update": update, "return_mean": row["return_mean"], "completion": row["completion"],
                          "episodes": episodes, **({"curriculum": cur} if cur else {})})
        if time.time() - last_ckpt >= 60 * args.ckpt_minutes or update == num_updates:
            ppo.save_atomic(dict(actor=actor.state_dict(), critic=critic.state_dict(), opt=opt.state_dict(),
                                 rng=ppo.rng_state(), recent=list(recent), last_eps=list(last_eps), episodes=episodes,
                                 global_step=global_step, rollout_s=rollout_s, update_s=update_s,
                                 elapsed=time.time() - start, update=update,
                                 backward=backward.state_dict() if backward is not None else None),
                          os.path.join(run_dir, "resume.pt"))
            last_ckpt = time.time()

    envs.close()
    log.close()
    eplog.close()
    torch.save(ppo.cpu_state(critic), os.path.join(run_dir, "critic_100.pt"))
    final = greedy_eval(actor, args, device, args.final_eval_episodes) if args.final_eval_episodes else {}
    ppo.write_json_atomic(final, os.path.join(run_dir, "final_eval.json"))
    summary = dict(seed=seed, total_steps=global_step, episodes=episodes, wall_s=round(time.time() - start, 1),
                   sps=int(global_step / max(1e-9, time.time() - start)), rollout_s=round(rollout_s, 1),
                   update_s=round(update_s, 1), final_eval=final)
    ppo.write_json_atomic(summary, done_path)
    print(json.dumps(summary), flush=True)
    return summary


def plot_run(runs, path, window=100):
    """Learning curves of one run dir, or of several ({label: run_dir}, drawn with one line style each): episodic
    return, completion per level, episode end by cause, progress toward the doors per level, SPS."""
    import csv

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    if isinstance(runs, str):
        runs = {"": runs}
    col = lambda rows, k: np.array([float(r[k]) for r in rows])  # noqa: E731

    def roll(x):  # trailing mean over up to `window` episodes
        c = np.cumsum(np.insert(x, 0, 0.0))
        i = np.arange(1, len(x) + 1)
        lo = np.maximum(0, i - window)
        return (c[i] - c[lo]) / (i - lo)

    colors = {"adventure-1": "#3b6fb6", "adventure-2": "#d0542c", "adventure-3": "#3c9a5f"}
    styles = ["-", "--", ":", "-."]
    fig, axes = plt.subplots(2, 3, figsize=(15, 7.5))
    for n, (label, run_dir) in enumerate(runs.items()):
        ls, tag = styles[n % len(styles)], f"{label} " if label else ""
        with open(os.path.join(run_dir, "progress.csv")) as f:
            prog = list(csv.DictReader(f))
        with open(os.path.join(run_dir, "episodes.csv")) as f:
            eps = list(csv.DictReader(f))
        step = col(eps, "global_step") / 1e6
        axes[0, 0].plot(step, roll((col(eps, "return_fire") + col(eps, "return_water")) / 2), ls=ls, lw=1.5,
                        color="0.25", label=label or None)
        levels_ = sorted({e["level"] for e in eps})
        for lv in levels_:
            m = np.array([e["level"] == lv for e in eps])
            c = colors.get(lv)
            axes[0, 1].plot(step[m], roll(col(eps, "won")[m]), ls=ls, lw=1.5, color=c, label=f"{tag}{lv}")
            if "progress_fire" in eps[0]:
                prog_lv = (col(eps, "progress_fire") + col(eps, "progress_water"))[m] / 2
                axes[1, 1].plot(step[m], roll(prog_lv), ls=ls, lw=1.5, color=c, label=f"{tag}{lv}")
        timeout = 1 - np.maximum(col(eps, "won"), np.maximum(col(eps, "dead_fire"), col(eps, "dead_water")))
        for k, lab, c in (("dead_fire", "Fireboy died", "#d0542c"), ("dead_water", "Watergirl died", "#3b6fb6")):
            axes[0, 2].plot(step, roll(col(eps, k)), ls=ls, lw=1.5, color=c, label=f"{tag}{lab}")
        axes[0, 2].plot(step, roll(timeout), ls=ls, lw=1.5, color="0.5", label=f"{tag}timed out")
        axes[1, 0].plot(step, roll(col(eps, "doors")) if "doors" in eps[0] else np.full(len(eps), np.nan), ls=ls,
                        lw=1.5, color="0.25", label=label or None)
        axes[1, 2].plot(col(prog, "global_step") / 1e6, col(prog, "sps"), ls=ls, lw=1.5, color="0.25",
                        label=f"{tag}overall")
    titles = [[f"episodic return per agent (rolling {window} episodes)", "completion per level (rolling)",
               "episode end by cause (rolling)"],
              ["characters in their door at the end (0-2)", "best progress toward the door per level\n"
               "(BFS units, 1 = the level's longest path)", "agent-steps per second"]]
    for (r, c), ax in np.ndenumerate(axes):
        ax.set_title(titles[r][c], fontsize=10)
        ax.set_xlabel("agent-steps (millions)")
        ax.spines[["top", "right"]].set_visible(False)
        if ax.get_legend_handles_labels()[0]:
            ax.legend(frameon=False, fontsize=7)
    axes[0, 1].set_ylim(-0.02, 1.02)
    axes[0, 2].set_ylim(-0.02, 1.02)
    fig.tight_layout()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fig.savefig(path, dpi=110)


def plot_backward(run, path, window=100):
    """A Go-Explore + backward-curriculum run (train.py stages explore, 0 --backward-curriculum): phase 1 cells and
    best progress over search time per level; phase 2 demo start (t / L), win rate from the demo starts, and win
    rate from the spawn, per level, over agent-steps."""
    import csv
    import glob

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 3, figsize=(15, 7.5))
    for f in sorted(glob.glob(os.path.join(run, "goexplore", "*", "stats.json"))):
        with open(f) as fh:
            st = json.load(fh)
        h = st["history"]
        t = np.array([x["t"] for x in h]) / 60
        line, = ax[0, 0].plot(t, [x["cells"] for x in h], lw=1.5, label=st["level"])
        ax[0, 1].plot(t, [x["best_progress"] for x in h], lw=1.5, color=line.get_color(), label=st["level"])
        if st.get("first_win_s"):
            for a in ax[0, :2]:
                a.axvline(st["first_win_s"] / 60, color=line.get_color(), ls=":", lw=1)
        ax[0, 2].plot(t, [x["dps"] for x in h], lw=1.5, color=line.get_color(), label=st["level"])
    eps_path = os.path.join(run, "stage0", "seed1", "episodes.csv")
    if os.path.exists(eps_path):
        with open(eps_path) as fh:
            eps = list(csv.DictReader(fh))
        with open(os.path.join(run, "stage0", "seed1", "progress.csv")) as fh:
            prog = list(csv.DictReader(fh))
        step = np.array([float(r["global_step"]) for r in prog]) / 1e6
        for k in [k for k in prog[0] if k.startswith("start_")]:
            lv = k[len("start_"):]
            line, = ax[1, 0].plot(step, [float(r[k]) for r in prog], lw=1.5, label=lv)
            for a, spawn in ((ax[1, 1], False), (ax[1, 2], True)):
                rows = [e for e in eps if e["level"] == lv and (float(e["start"]) < 0) == spawn]
                if rows:
                    won = np.array([float(e["won"]) for e in rows])
                    c = np.cumsum(np.insert(won, 0, 0.0))
                    i = np.arange(1, len(won) + 1)
                    lo = np.maximum(0, i - window)
                    a.plot(np.array([float(e["global_step"]) for e in rows]) / 1e6, (c[i] - c[lo]) / (i - lo),
                           lw=1.5, color=line.get_color(), label=lv)
    titles = [["phase 1: cells archived", "phase 1: best progress in the archive\n(dotted: first win)",
               "phase 1: decisions per second"],
              ["phase 2: demo start (fraction of the demo replayed;\n0 = the spawn)",
               f"phase 2: wins from the demo starts (rolling {window})", f"phase 2: wins from the spawn (rolling {window})"]]
    for (r, c), a in np.ndenumerate(ax):
        a.set_title(titles[r][c], fontsize=10)
        a.set_xlabel("search minutes" if r == 0 else "agent-steps (millions)")
        a.spines[["top", "right"]].set_visible(False)
        if a.get_legend_handles_labels()[0]:
            a.legend(frameon=False, fontsize=8)
    for a in (ax[1, 0], ax[1, 1], ax[1, 2]):
        a.set_ylim(-0.02, 1.02)
    fig.tight_layout()
    fig.savefig(path, dpi=110)


def main(argv=None):
    args = parse_args(argv)
    if args.plot_backward:
        plot_backward(args.plot_backward, args.plot or os.path.join(args.plot_backward, "backward.png"))
        return
    if args.plot_run:  # a run dir, or label=dir,label=dir to overlay runs
        runs = dict(p.split("=", 1) if "=" in p else ("", p) for p in args.plot_run.split(","))
        plot_run(runs, args.plot or os.path.join(list(runs.values())[0], "curves.png"))
        return
    ppo.keep_awake()
    train(args)
    if args.plot:
        plot_run(os.path.join(args.out, f"seed{args.seed}"), args.plot)


if __name__ == "__main__":
    main()
