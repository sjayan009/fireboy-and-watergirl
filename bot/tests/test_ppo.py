"""bot/ppo.py checks. The full 3-seed CartPole curve (~6 min) is skipped unless FBWG_SLOW=1:

  FBWG_SLOW=1 bot/.venv/Scripts/python.exe -m pytest bot/tests/test_ppo.py -q
"""
import math
import os
import sys

import gymnasium as gym
import numpy as np
import pytest
import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ppo  # noqa: E402

slow = pytest.mark.skipif(not os.environ.get("FBWG_SLOW"), reason="slow: set FBWG_SLOW=1")


def run(tmp_path, *flags):
    args = ppo.parse_args(["--env", "cartpole", "--out", str(tmp_path), *flags])
    return ppo.train(args, args.seed)


def test_clipped_surrogate_hand_values():
    # (ratio, advantage, expected loss) with clip 0.2; loss = max(-A r, -A clip(r, 0.8, 1.2))
    cases = [
        (1.1, 1.0, -1.1),   # inside the clip, A > 0
        (1.5, 1.0, -1.2),   # above the clip, A > 0: gain capped at 1.2
        (0.5, 1.0, -0.5),   # below the clip, A > 0: unclipped term is the pessimistic one
        (0.9, -2.0, 1.8),   # inside the clip, A < 0
        (0.5, -1.0, 0.8),   # below the clip, A < 0: capped at 0.8
        (1.5, -1.0, 1.5),   # above the clip, A < 0: unclipped term is the pessimistic one
    ]
    for r, a, want in cases:
        got = ppo.clipped_surrogate(torch.tensor([r]), torch.tensor([a]), 0.2).item()
        assert got == pytest.approx(want), (r, a)
    r, a, want = (torch.tensor(x) for x in zip(*cases))
    assert ppo.clipped_surrogate(r, a, 0.2).item() == pytest.approx(want.mean().item())


def test_cartpole_smoke(tmp_path):
    summary, rows, _ = run(tmp_path, "--total-steps", "20000", "--eval-episodes", "0")
    for row in rows:
        for k in ("pg_loss", "v_loss", "entropy", "approx_kl", "clipfrac"):
            assert math.isfinite(row[k]), (row["update"], k)
    assert rows[-1]["return_mean"] > rows[0]["return_mean"] + 20
    d = tmp_path / "seed1"
    assert (d / "progress.csv").exists() and (d / "summary.json").exists()
    assert sorted(p.name for p in d.glob("actor_*.pt")) == [f"actor_{p:03d}.pt" for p in (25, 50, 75, 100)]


def test_deterministic_given_seed(tmp_path):
    _, a, actor_a = run(tmp_path / "a", "--total-steps", "2048", "--eval-episodes", "0")
    _, b, actor_b = run(tmp_path / "b", "--total-steps", "2048", "--eval-episodes", "0")
    drop = lambda rows: [{k: v for k, v in r.items() if k != "sps"} for r in rows]  # noqa: E731
    assert drop(a) == drop(b)
    for (k, x), y in zip(actor_a.state_dict().items(), actor_b.state_dict().values()):
        assert torch.equal(x, y), k


def test_init_actor_warm_start(tmp_path):
    _, _, actor = run(tmp_path / "a", "--total-steps", "2048", "--eval-episodes", "0")
    _, rows, _ = run(tmp_path / "b", "--total-steps", "512", "--eval-episodes", "0",
                     "--init-actor", str(tmp_path / "a" / "seed1" / "actor_100.pt"), "--lr", "0")
    warm = torch.load(tmp_path / "b" / "seed1" / "actor_100.pt")
    for k, v in actor.state_dict().items():
        assert torch.equal(v, warm[k]), k  # lr 0: the loaded weights come out unchanged


class FakeFireboy(gym.Env):
    """Dict obs and Discrete(6), the shape the Fireboy env will have; reward 1 for pressing action 2.
    Truncates at 20 steps so the final_obs bootstrap runs on Dict observations."""
    observation_space = gym.spaces.Dict({"grid": gym.spaces.Box(0, 1, (18, 29, 39), np.float32),
                                         "vec": gym.spaces.Box(-1, 1, (300,), np.float32)})
    action_space = gym.spaces.Discrete(6)

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.t = 0
        return self.observation_space.sample(), {}

    def step(self, action):
        self.t += 1
        return self.observation_space.sample(), float(action == 2), False, self.t >= 20, {}


def test_dict_obs_env(tmp_path, monkeypatch):
    monkeypatch.setattr(ppo, "env_fn", lambda args: FakeFireboy)
    args = ppo.parse_args(["--env", "fireboy", "--out", str(tmp_path), "--total-steps", "2048", "--num-steps", "64",
                           "--lr", "1e-3", "--eval-episodes", "2"])
    summary, rows, _ = ppo.train(args, 1)
    assert all(math.isfinite(r["v_loss"]) for r in rows)
    assert rows[-1]["return_mean"] > rows[0]["return_mean"]


@slow
def test_cartpole_three_seeds_reach_475(tmp_path):
    args = ppo.parse_args(["--env", "cartpole", "--out", str(tmp_path), "--total-steps", "500000"])
    for seed in (1, 2, 3):
        summary, _, _ = ppo.train(args, seed)
        assert summary["steps_to_target"] is not None, summary
