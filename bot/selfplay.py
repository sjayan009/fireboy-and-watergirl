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
from sampling import SelfPlayEnv, levels, make_selfplay_env  # noqa: E402


def parse_args(argv=None):
    p = ppo.make_parser(__doc__)
    p.add_argument("--levels", default="train", help="sampling.levels name or list, e.g. adventure-1,adventure-2")
    p.add_argument("--p-unconstrained", type=float, default=0.2, help="episodes whose constrained side gets no style")
    p.add_argument("--time-limit", type=int, default=TIME_LIMIT, help="frames")
    p.add_argument("--shaping-scale", type=float, default=1.0, help="multiplies the BFS potential (reward_spec.md)")
    p.add_argument("--progress-shaping", action="store_true", help="shaping = Phi(s') - Phi(s), no discount or terminal zero")
    p.add_argument("--final-eval-episodes", type=int, default=2, help="greedy episodes per level and side at the end")
    p.add_argument("--plot-run", default=None, help="only plot this run dir (or label=dir,label=dir) to --plot")
    p.set_defaults(env="fireboy", num_envs=16, async_envs=True, action_repeat=3, out="bot/runs/selfplay",
                   ckpt_fracs="0.1,0.25,0.5,0.75,1.0", stage_name="stage0")
    return p.parse_args(argv)


def agent_space(space):
    """The vector env's per-env Dict (leading axis 2) -> one agent's."""
    return gym.spaces.Dict({k: gym.spaces.Box(s.low[0], s.high[0], s.shape[1:], s.dtype) for k, s in space.items()})


def flat(obs):
    """{grid: (N, 2, ...), vec: (N, 2, V)} -> agent-major batch of 2N: agent 2i is env i's Fireboy, 2i+1 Watergirl."""
    return {k: v.reshape((-1,) + v.shape[2:]) for k, v in obs.items()}


def env_kwargs(args):
    return dict(level_set=args.levels, action_repeat=args.action_repeat, time_limit=args.time_limit, shaping=True,
                gamma=args.gamma, p_unconstrained=args.p_unconstrained, shaping_scale=args.shaping_scale,
                shaping_progress=args.progress_shaping)


def greedy_eval(actor, args, device, episodes):
    """Both characters greedy, neither constrained (delay 0), `episodes` per level and server side."""
    env = SelfPlayEnv(**{**env_kwargs(args), "p_unconstrained": 1.0})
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

    make = functools.partial(make_selfplay_env, env_kwargs(args))
    envs = ppo.make_vec_env(args, make)
    space = agent_space(envs.single_observation_space)
    actor, critic, params, opt = ppo.build_nets(space, len(ACTIONS), args, device)

    def tens(obs):
        return tuple(t.to(device) for t in obs_tensors(flat(obs)))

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
    obs_buf = [torch.zeros((T,) + t.shape, device=device) for t in next_obs_t]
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
                dist = Categorical(logits=actor(*next_obs_t))
                action = dist.sample()
                logp_buf[t] = dist.log_prob(action)
                val_buf[t] = critic(*next_obs_t).flatten()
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
                    v = critic(*[t_.to(device) for t_ in obs_tensors(info["final_obs"][i])]).flatten()
                boot[2 * i:2 * i + 2] += args.gamma * v.cpu().numpy()
            for i in np.flatnonzero(ended):
                ep = {"global_step": global_step, "level": names[int(fin["level"][i])], "won": fin["won"][i],
                      "dead_fire": fin["dead_fire"][i], "dead_water": fin["dead_water"][i],
                      "frames": int(fin["frames"][i]), "constrained": int(fin["constrained"][i]),
                      "style": int(fin["style"][i]), "return_fire": ep_ret[2 * i], "return_water": ep_ret[2 * i + 1],
                      "progress_fire": fin["progress_fire"][i], "progress_water": fin["progress_water"][i],
                      "doors": fin["doors"][i], "base_fire": fin["base_fire"][i], "base_water": fin["base_water"][i]}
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
            adv, ret = ppo.gae(rew_buf, val_buf, done_buf, critic(*next_obs_t).flatten(), next_done, args.gamma,
                               args.gae_lambda)
        stats = ppo.ppo_update(actor, critic, opt, params, [b.reshape((batch,) + b.shape[2:]) for b in obs_buf],
                               act_buf.reshape(-1), logp_buf.reshape(-1), adv.reshape(-1), ret.reshape(-1),
                               val_buf.reshape(-1), args, critic_only=update <= args.critic_warmup,
                               b_mask=mask_buf.reshape(-1))
        if device.type == "cuda":
            torch.cuda.synchronize()
        update_s += time.time() - t1
        sps = int(global_step / (time.time() - start))
        le = np.array(last_eps) if last_eps else np.full((1, 3), np.nan)
        row = dict(global_step=global_step, update=update, return_mean=float(np.mean(recent)) if recent else np.nan,
                   episodes=episodes, completion=float(le[:, 0].mean()), dead_fire=float(le[:, 1].mean()),
                   dead_water=float(le[:, 2].mean()), sps=sps, rollout_sps=int(T * M / (t1 - t0)),
                   env_frac=round(env_s / (t1 - t0), 3), actor_frac=round(float(mask_buf.mean()), 3), lr=lr, **stats)
        log.write(row)
        for pct in ckpts.get(update, ()):
            torch.save(ppo.cpu_state(actor), os.path.join(run_dir, f"actor_{pct:03d}.pt"))
        ppo.write_status(run_dir, args.stage_name, global_step, num_updates * batch, sps,
                         {"update": update, "return_mean": row["return_mean"], "completion": row["completion"],
                          "episodes": episodes})
        if time.time() - last_ckpt >= 60 * args.ckpt_minutes or update == num_updates:
            ppo.save_atomic(dict(actor=actor.state_dict(), critic=critic.state_dict(), opt=opt.state_dict(),
                                 rng=ppo.rng_state(), recent=list(recent), last_eps=list(last_eps), episodes=episodes,
                                 global_step=global_step, rollout_s=rollout_s, update_s=update_s,
                                 elapsed=time.time() - start, update=update), os.path.join(run_dir, "resume.pt"))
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


def main(argv=None):
    args = parse_args(argv)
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
