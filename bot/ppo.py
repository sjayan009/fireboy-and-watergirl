"""Single-file PPO, CleanRL style (ppo.py), with separate actor and critic networks.

  python bot/ppo.py --env cartpole --seeds 3 --total-steps 500000 --out bot/runs/cartpole --plot bot/results/cartpole.png
  python bot/ppo.py --env fireboy --init-actor bc_actor.pt --env-kwargs '{"levels": "train"}' --device cuda

Follows the CleanRL implementation details: vectorised envs, orthogonal init, Adam eps 1e-5, linear LR anneal,
GAE, minibatch updates over several epochs, advantage normalisation, clipped surrogate, clipped value loss,
entropy bonus, global grad-norm clipping. One change from CleanRL: a time-limit truncation is not a termination.
The step's reward gets gamma * V(final_obs) added, so the return bootstraps through the cut, and GAE stops at
the boundary as for any episode end.

Per update, progress.csv gets global_step, return_mean (mean of the last 20 finished episodes), SPS, losses,
approx_kl and clipfrac. The actor is saved at every --save-every-frac of training (actor_025.pt ... actor_100.pt,
plain state_dicts, the same format --init-actor loads) as Fictitious Co-Play partners.
"""
import argparse
import collections
import csv
import json
import math
import os
import sys
import time

import gymnasium as gym
import numpy as np
import torch
from torch import nn, optim
from torch.distributions import Categorical

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nets import make_actor, make_critic, obs_tensors  # noqa: E402


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--env", choices=["cartpole", "fireboy"], default="cartpole")
    p.add_argument("--env-kwargs", default="{}", help="JSON kwargs for FireboyEnv(...)")
    p.add_argument("--reset-options", default="{}", help="JSON options for the first reset (autoreset passes none)")
    p.add_argument("--seed", type=int, default=1, help="first seed")
    p.add_argument("--seeds", type=int, default=1, help="run seeds seed .. seed+N-1, one after another")
    p.add_argument("--total-steps", type=int, default=500_000)
    p.add_argument("--num-envs", type=int, default=4)
    p.add_argument("--num-steps", type=int, default=128, help="rollout length per env per update")
    p.add_argument("--lr", type=float, default=2.5e-4)
    p.add_argument("--anneal-lr", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--gamma", type=float, default=0.99)
    p.add_argument("--gae-lambda", type=float, default=0.95)
    p.add_argument("--num-minibatches", type=int, default=4)
    p.add_argument("--update-epochs", type=int, default=4)
    p.add_argument("--norm-adv", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--clip-coef", type=float, default=0.2)
    p.add_argument("--clip-vloss", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--ent-coef", type=float, default=0.01)
    p.add_argument("--vf-coef", type=float, default=0.5)
    p.add_argument("--max-grad-norm", type=float, default=0.5)
    p.add_argument("--target-kl", type=float, default=None)
    p.add_argument("--init-actor", default=None, help="actor state_dict to warm start from (behaviour clone)")
    p.add_argument("--save-every-frac", type=float, default=0.25)
    p.add_argument("--track-csv", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--target-return", type=float, default=None, help="report steps to reach it (cartpole: 475)")
    p.add_argument("--eval-episodes", type=int, default=10, help="greedy episodes after training")
    p.add_argument("--out", default="bot/runs/ppo")
    p.add_argument("--plot", default=None, help="write a return curve of all seeds to this png")
    p.add_argument("--device", default="cpu")
    p.add_argument("--threads", type=int, default=1, help="torch CPU threads; small nets run fastest on 1")
    a = p.parse_args(argv)
    if a.env == "cartpole" and a.target_return is None:
        a.target_return = 475.0
    return a


def env_fn(args):
    if args.env == "cartpole":
        return lambda: gym.make("CartPole-v1")
    from fbwg_env import FireboyEnv  # lazy: only the fireboy run needs the env server
    kwargs = json.loads(args.env_kwargs)
    return lambda: FireboyEnv(**kwargs)


def clipped_surrogate(ratio, adv, clip):
    """PPO policy loss: mean of max(-A r, -A clip(r, 1-e, 1+e)), i.e. minus the clipped objective."""
    return torch.max(-adv * ratio, -adv * torch.clamp(ratio, 1 - clip, 1 + clip)).mean()


def batch_one(obs):
    """One env's obs (from final_obs) -> a batch of 1."""
    return {k: v[None] for k, v in obs.items()} if isinstance(obs, dict) else np.asarray(obs)[None]


def greedy_returns(policy, make_env, seeds):
    """Episode returns of policy(batched_obs) -> int action, one episode per seed."""
    out = []
    for s in seeds:
        env = make_env()
        obs, _ = env.reset(seed=int(s))
        total, done = 0.0, False
        while not done:
            obs, r, term, trunc, _ = env.step(policy(batch_one(obs)))
            total += float(r)
            done = term or trunc
        env.close()
        out.append(total)
    return out


def torch_greedy(actor, device="cpu"):
    def act(obs):
        with torch.no_grad():
            return int(actor(*[t.to(device) for t in obs_tensors(obs)]).argmax(1)[0])
    return act


def train(args, seed):
    run_dir = os.path.join(args.out, f"seed{seed}")
    os.makedirs(run_dir, exist_ok=True)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.set_num_threads(args.threads)
    device = torch.device(args.device)

    make_env = env_fn(args)
    envs = gym.vector.SyncVectorEnv([make_env for _ in range(args.num_envs)],
                                    autoreset_mode=gym.vector.AutoresetMode.SAME_STEP)
    assert isinstance(envs.single_action_space, gym.spaces.Discrete)
    envs.action_space.seed(seed)
    actor = make_actor(envs.single_observation_space, int(envs.single_action_space.n)).to(device)
    critic = make_critic(envs.single_observation_space).to(device)
    if args.init_actor:
        actor.load_state_dict(torch.load(args.init_actor, map_location=device))
    params = list(actor.parameters()) + list(critic.parameters())
    opt = optim.Adam(params, lr=args.lr, eps=1e-5)

    def tens(obs):
        return tuple(t.to(device) for t in obs_tensors(obs))

    T, N = args.num_steps, args.num_envs
    batch = T * N
    mb_size = batch // args.num_minibatches
    num_updates = args.total_steps // batch
    n_ckpt = round(1 / args.save_every_frac)
    ckpts = {math.ceil(k * num_updates / n_ckpt): round(100 * k / n_ckpt) for k in range(1, n_ckpt + 1)}

    next_obs, _ = envs.reset(seed=seed, options=json.loads(args.reset_options) or None)
    next_obs_t = tens(next_obs)
    next_done = torch.zeros(N, device=device)
    obs_buf = [torch.zeros((T,) + t.shape, device=device) for t in next_obs_t]
    act_buf = torch.zeros((T, N), dtype=torch.long, device=device)
    logp_buf, rew_buf, done_buf, val_buf = (torch.zeros((T, N), device=device) for _ in range(4))

    ep_ret = np.zeros(N)
    recent = collections.deque(maxlen=20)
    episodes, steps_to_target, global_step = 0, None, 0
    rows, start = [], time.time()
    writer = None
    if args.track_csv:
        fh = open(os.path.join(run_dir, "progress.csv"), "w", newline="")

    for update in range(1, num_updates + 1):
        lr = args.lr * (1 - (update - 1) / num_updates) if args.anneal_lr else args.lr
        for g in opt.param_groups:
            g["lr"] = lr

        for t in range(T):
            global_step += N
            for b, x in zip(obs_buf, next_obs_t):
                b[t] = x
            done_buf[t] = next_done
            with torch.no_grad():
                dist = Categorical(logits=actor(*next_obs_t))
                action = dist.sample()
                logp_buf[t] = dist.log_prob(action)
                val_buf[t] = critic(*next_obs_t).flatten()
            act_buf[t] = action
            next_obs, reward, term, trunc, info = envs.step(action.cpu().numpy())
            reward = np.asarray(reward, dtype=np.float64)
            ep_ret += reward
            boot = reward.copy()
            for i in np.flatnonzero(trunc & ~term):  # bootstrap through a time-limit cut
                with torch.no_grad():
                    boot[i] += args.gamma * float(critic(*tens(batch_one(info["final_obs"][i]))))
            for i in np.flatnonzero(term | trunc):
                recent.append(ep_ret[i])
                episodes += 1
                ep_ret[i] = 0.0
            rew_buf[t] = torch.as_tensor(boot, dtype=torch.float32, device=device)
            next_obs_t = tens(next_obs)
            next_done = torch.as_tensor(term | trunc, dtype=torch.float32, device=device)

        with torch.no_grad():  # GAE
            next_value = critic(*next_obs_t).flatten()
            adv = torch.zeros_like(rew_buf)
            last = 0
            for t in reversed(range(T)):
                nonterminal = 1.0 - (next_done if t == T - 1 else done_buf[t + 1])
                nv = next_value if t == T - 1 else val_buf[t + 1]
                delta = rew_buf[t] + args.gamma * nv * nonterminal - val_buf[t]
                adv[t] = last = delta + args.gamma * args.gae_lambda * nonterminal * last
            ret = adv + val_buf

        b_obs = [b.reshape((batch,) + b.shape[2:]) for b in obs_buf]
        b_act, b_logp, b_adv = act_buf.reshape(-1), logp_buf.reshape(-1), adv.reshape(-1)
        b_ret, b_val = ret.reshape(-1), val_buf.reshape(-1)
        clipfracs = []
        for _ in range(args.update_epochs):
            perm = torch.randperm(batch, device=device)
            for s in range(0, batch, mb_size):
                mb = perm[s:s + mb_size]
                mb_obs = [b[mb] for b in b_obs]
                dist = Categorical(logits=actor(*mb_obs))
                logratio = dist.log_prob(b_act[mb]) - b_logp[mb]
                ratio = logratio.exp()
                with torch.no_grad():
                    approx_kl = ((ratio - 1) - logratio).mean()
                    clipfracs.append(((ratio - 1).abs() > args.clip_coef).float().mean().item())
                mb_adv = b_adv[mb]
                if args.norm_adv:
                    mb_adv = (mb_adv - mb_adv.mean()) / (mb_adv.std() + 1e-8)
                pg_loss = clipped_surrogate(ratio, mb_adv, args.clip_coef)
                v = critic(*mb_obs).flatten()
                if args.clip_vloss:
                    v_clip = b_val[mb] + torch.clamp(v - b_val[mb], -args.clip_coef, args.clip_coef)
                    v_loss = 0.5 * torch.max((v - b_ret[mb]) ** 2, (v_clip - b_ret[mb]) ** 2).mean()
                else:
                    v_loss = 0.5 * ((v - b_ret[mb]) ** 2).mean()
                entropy = dist.entropy().mean()
                loss = pg_loss - args.ent_coef * entropy + args.vf_coef * v_loss
                opt.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(params, args.max_grad_norm)
                opt.step()
            if args.target_kl is not None and approx_kl > args.target_kl:
                break

        var_y = b_ret.var()
        ret_mean = float(np.mean(recent)) if recent else float("nan")
        if steps_to_target is None and args.target_return is not None and len(recent) == recent.maxlen \
                and ret_mean >= args.target_return:
            steps_to_target = global_step
        row = dict(global_step=global_step, update=update, return_mean=ret_mean, episodes=episodes,
                   sps=int(global_step / (time.time() - start)), lr=lr, pg_loss=pg_loss.item(),
                   v_loss=v_loss.item(), entropy=entropy.item(), approx_kl=approx_kl.item(),
                   clipfrac=float(np.mean(clipfracs)),
                   explained_var=float("nan") if var_y == 0 else float(1 - (b_ret - b_val).var() / var_y))
        rows.append(row)
        if args.track_csv:
            if writer is None:
                writer = csv.DictWriter(fh, fieldnames=list(row))
                writer.writeheader()
            writer.writerow(row)
            fh.flush()
        if update in ckpts:
            torch.save(actor.state_dict(), os.path.join(run_dir, f"actor_{ckpts[update]:03d}.pt"))

    envs.close()
    if args.track_csv:
        fh.close()
    wall = time.time() - start
    greedy = greedy_returns(torch_greedy(actor, device), make_env, range(10_000 + seed * 100,
                                                                         10_000 + seed * 100 + args.eval_episodes))
    summary = dict(seed=seed, total_steps=global_step, steps_to_target=steps_to_target, target=args.target_return,
                   final_return_mean=rows[-1]["return_mean"], greedy_mean=float(np.mean(greedy)) if greedy else None,
                   greedy_returns=greedy, wall_s=round(wall, 1), sps=rows[-1]["sps"])
    with open(os.path.join(run_dir, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary))
    return summary, rows, actor


def plot(path, curves, target):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 4))
    for seed, rows in curves.items():
        ax.plot([r["global_step"] for r in rows], [r["return_mean"] for r in rows], label=f"seed {seed}", lw=1.5)
    if target is not None:
        ax.axhline(target, color="0.5", ls="--", lw=1, label=f"{target:g}")
    ax.set_xlabel("environment steps")
    ax.set_ylabel("episodic return (mean of last 20)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False)
    fig.tight_layout()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fig.savefig(path, dpi=120)


def main(argv=None):
    args = parse_args(argv)
    curves = {}
    for seed in range(args.seed, args.seed + args.seeds):
        _, rows, _ = train(args, seed)
        curves[seed] = rows
    if args.plot:
        plot(args.plot, curves, args.target_return)


if __name__ == "__main__":
    main()
