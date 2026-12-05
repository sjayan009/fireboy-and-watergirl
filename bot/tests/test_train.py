"""The training pipeline: level split, curriculum sampling, BC record/train, the frozen-policy partner, PPO on the
real env. The full smoke run (BC record on 4 levels x 2 seeds, BC train, the gate, 50k PPO steps from the clone)
is skipped unless FBWG_SLOW=1:

  FBWG_SLOW=1 bot/.venv/Scripts/python.exe -m pytest bot/tests/test_train.py -q
"""
import json
import os
import sys

import gymnasium as gym
import numpy as np
import pytest
import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import bc  # noqa: E402
import ppo  # noqa: E402
import sampling  # noqa: E402
from fbwg_env import ACTIONS, F, LEVELS, STATE_FLOATS, FireboyEnv, State  # noqa: E402

slow = pytest.mark.skipif(not os.environ.get("FBWG_SLOW"), reason="slow: set FBWG_SLOW=1")


def test_level_split():
    assert len(sampling.TRAIN_LEVELS) == 28 and not set(sampling.TRAIN_LEVELS) & set(sampling.HELD_OUT)
    assert set(sampling.TRAIN_LEVELS) | set(sampling.HELD_OUT) == set(LEVELS)
    assert {m for m, _ in sampling.HELD_OUT} == {"adventure", "puzzle", "speed"}
    assert ("adventure", 1) in sampling.TRAIN_LEVELS
    assert sampling.levels("adventure-1,speed-6") == (("adventure", 1), ("speed", 6))


def test_parse_pool():
    assert sampling.parse_pool("partner-quick,partner-slow:2") == [("partner-quick", 1.0), ("partner-slow", 2.0)]
    assert sampling.parse_pool(r"C:\runs\actor_025.pt:0.5,C:\runs\actor_050.pt") == [
        (r"C:\runs\actor_025.pt", 0.5), (r"C:\runs\actor_050.pt", 1.0)]
    for bad in ("partner-heldout", "idle", "partner-quick,hold-right:1"):
        with pytest.raises(ValueError):
            sampling.parse_pool(bad)


def state(**fields) -> State:
    v = np.zeros(STATE_FLOATS, np.float32)
    for k, x in fields.items():
        v[F[k]] = x
    return State(v, 0, np.zeros((29, 39), np.uint8))


def test_bot_action_and_joint_bits():
    assert sampling.bot_action(state(), 0) == 0
    assert sampling.bot_action(state(fire_left=1, fire_up=1), 0) == ACTIONS.index(5)
    assert sampling.bot_action(state(fire_left=1, fire_right=1), 0) == ACTIONS.index(2)  # left+right is right
    assert sampling.bot_action(state(water_left=1, water_right=1, water_up=1, fire_left=1), 1) == ACTIONS.index(6)
    assert sampling.joint_bits(state(fire_right=1, water_up=1)) == 2 | 32


class FakeEnv(gym.Env):
    observation_space = gym.spaces.Box(0, 1, (1,), np.float32)
    action_space = gym.spaces.Discrete(6)

    def __init__(self):
        self.seen = []

    def reset(self, *, seed=None, options=None):
        self.seen.append(options)
        self.state, self.frames, self.side = state(), 0, options["side"]
        return np.zeros(1, np.float32), {}

    def step(self, a):
        return np.zeros(1, np.float32), 0.0, False, False, {}


def test_curriculum_never_samples_held_out(tmp_path):
    bank = tmp_path / "bank.npz"
    runs = [np.arange(1, 50, dtype=np.uint8), np.arange(1, 9, dtype=np.uint8)]
    np.savez(bank, level_names=np.array(["adventure-1"]), prefix_bits=np.concatenate(runs),
             prefix_offsets=np.cumsum([0] + [len(r) for r in runs]), prefix_level=np.array([0, 0], np.int16),
             prefix_side=np.array([0, 0], np.int8))
    env = sampling.Curriculum(FakeEnv(), pool="partner-quick:3,partner-slow:1", p_prefix=0.5,
                              prefix_bank=str(bank), seed=0)
    for _ in range(2000):
        env.reset()
    seen = env.env.seen
    assert {(o["mode"], o["num"]) for o in seen} == set(sampling.TRAIN_LEVELS)
    assert {o["delay"] for o in seen} == {0, 1, 2}
    assert abs(np.mean([o["side"] for o in seen]) - 0.5) < 0.05
    assert abs(np.mean([o["partner"] == "partner-quick" for o in seen]) - 0.75) < 0.05
    pre = [o["prefix"] for o in seen if o["mode"] == "adventure" and o["num"] == 1 and o["side"] == 0]
    assert pre and any(pre) and all(len(p) < 49 and bytes(p) == bytes(range(1, len(p) + 1)) for p in pre)
    assert not any(o["prefix"] for o in seen if (o["mode"], o["num"], o["side"]) != ("adventure", 1, 0))
    env.reset(options={"mode": "speed", "num": 3, "side": 1})  # explicit options pass through (eval)
    assert seen[-1] == {"mode": "speed", "num": 3, "side": 1}


def test_paired_ci():
    a, b = np.array([1, 1, 1, 0] * 25), np.array([1, 0, 1, 0] * 25)
    mean, lo, hi = bc.paired_ci(a, b)
    assert mean == pytest.approx(0.25) and lo < 0.25 < hi and lo > 0


# ---- on the real env -------------------------------------------------------

@pytest.fixture(scope="module")
def recorded(tmp_path_factory, server):
    out = str(tmp_path_factory.mktemp("bc") / "data.npz")
    summary = bc.record(out, "adventure-1", 1, 3, 2)
    return out, summary


def test_record_pairs_and_grid_rebuild(recorded):
    out, summary = recorded
    d = dict(np.load(out))
    assert summary["episodes"] == 2 and len(d["label"]) == len(d["vec"]) == len(d["dyn"]) == summary["pairs"] > 100
    assert set(np.unique(d["label"])) <= set(range(len(ACTIONS))) and len(np.unique(d["label"])) >= 3
    # The batch grid equals EnvClient.observe's for the same state.
    env = FireboyEnv("adventure", 1)
    try:
        obs, _ = env.reset(options={"partner": "partner-quick", "seed": 3})
        for _ in range(30):
            obs, *_ = env.step(2)
        i = d["level_names"].tolist().index("adventure-1")
        g = bc.grid_batch(torch, torch.as_tensor(d["planes"]), torch.tensor([i]),
                          torch.as_tensor(env.state.dyn[None]), d["planes"].shape[1] - 2)
        assert np.array_equal(g[0].numpy(), obs["grid"])
    finally:
        env.close()


def test_policy_partner_history_is_exact_at_repeat_one(tmp_path, server):
    env = FireboyEnv("adventure", 1, side=0)
    try:
        actor = bc.fit({"planes": np.zeros((1, 12, 29, 39), np.float32), "vec": np.zeros((4, 424), np.float32),
                        "dyn": np.zeros((4, 29, 39), np.uint8), "label": np.zeros(4, np.int8),
                        "level": np.zeros(4, np.int16), "seed": np.arange(4)}, 1, False, "cpu", log=lambda s: None)[0]
        path = str(tmp_path / "a.pt")
        torch.save(actor.state_dict(), path)
        partner = sampling.PolicyPartner(path, env.observation_space)
        env.reset(options={"partner": partner})
        partner.start(env)
        rng = np.random.default_rng(0)
        states = [env.state]
        for _ in range(20):
            env.step(int(rng.integers(6)))
            states.append(env.state)
        o = partner.observation()
        hist = o["vec"][sampling._HIST]  # positions are scaled by observe; compare the key bits and the side flag
        want = [(ACTIONS[sampling.bot_action(s, 0)] >> b) & 1 for s in states[-16:] for b in range(3)]
        assert hist.reshape(16, 5)[:, :3].ravel().tolist() == want
        assert o["vec"][-1] == 1  # the partner's side
        # The server keeps the partner side's history of the bot itself (OP_ENCODE with a side): exact positions.
        assert np.allclose(hist.reshape(16, 5)[-1, 3:], [states[-1]["fire_x"] / 39, states[-1]["fire_y"] / 29])
        assert np.array_equal(o["vec"], env.client.encode_ts(0, 1)["vec"])
        assert 0 <= partner() < 6
    finally:
        env.close()


def test_ppo_on_real_env_with_curriculum(tmp_path, recorded):
    out, _ = recorded
    d = dict(np.load(out))
    actor, report = bc.fit(d, 1, False, "cpu", log=lambda s: None)
    path = str(tmp_path / "bc.pt")
    torch.save(actor.state_dict(), path)
    cur = {"pool": f"partner-quick,{path}", "level_set": "adventure-1", "p_prefix": 0.5, "prefix_bank": out}
    args = ppo.parse_args(["--env", "fireboy", "--out", str(tmp_path), "--total-steps", "512", "--num-envs", "2",
                           "--num-steps", "64", "--init-actor", path, "--curriculum", json.dumps(cur),
                           "--action-repeat", "3", "--eval-episodes", "1", "--critic-warmup", "2"])
    summary, rows, _ = ppo.train(args, 1)
    assert all(np.isfinite(r["v_loss"]) for r in rows) and summary["total_steps"] == 512


@slow
def test_smoke_pipeline(tmp_path, server):
    """BC record (4 levels x 2 seeds x both sides), BC train, the gate, 50k PPO steps from the clone."""
    data = str(tmp_path / "bc" / "data.npz")
    lv = "adventure-1,adventure-2,puzzle-1,speed-1"
    rec = bc.record(data, lv, 2, 3, 8)
    assert rec["episodes"] == 16
    r = bc.train(data, str(tmp_path / "bc" / "actor.pt"), 5, False, "cpu", 3, lv, 1, 8)
    assert r["val_acc"] > 0.4 and "passed" in r["gate"]
    cur = {"pool": ",".join(sampling.TRAINING_STYLES), "level_set": lv, "p_prefix": 0.3, "prefix_bank": data}
    args = ppo.parse_args(["--env", "fireboy", "--out", str(tmp_path / "ppo"), "--total-steps", "50000",
                           "--num-envs", "8", "--async-envs", "--init-actor", str(tmp_path / "bc" / "actor.pt"),
                           "--curriculum", json.dumps(cur), "--action-repeat", "3", "--eval-episodes", "2",
                           "--critic-warmup", "5", "--eval-every", "20", "--eval-levels", "heldout"])
    summary, rows, _ = ppo.train(args, 1)
    print(json.dumps({"record": {k: v for k, v in rec.items() if k != "per_level"}, "bc_val_acc": r["val_acc"],
                      "gate": {k: v for k, v in r["gate"].items() if k != "per_config"}, "ppo": summary}))
    assert summary["total_steps"] >= 49_000 and all(np.isfinite(x["v_loss"]) for x in rows)
