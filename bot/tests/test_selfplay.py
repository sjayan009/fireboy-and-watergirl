"""Stage 0 self-play and the stage 1 pieces: the two-slot env, parameter sharing, the human-constraint wrapper, the
FCP level restriction, the resumable pipeline and the schema 10 manifest."""
import json
import os
import sys

import numpy as np
import pytest
import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ppo  # noqa: E402
import sampling  # noqa: E402
import selfplay  # noqa: E402
import train  # noqa: E402
from envtools import node  # noqa: E402
from fbwg_env import ACTIONS, F, LEVELS, ROOT, SCHEMA_VERSION, STATE_FLOATS, State  # noqa: E402


def state(**fields) -> State:
    v = np.zeros(STATE_FLOATS, np.float32)
    for k, x in fields.items():
        v[F[k]] = x
    return State(v, 0, np.zeros((29, 39), np.uint8))


# ---- the human-constraint wrapper ------------------------------------------

def run_constraints(seed, actions, p_none=0.0, queue=False, airborne_every=0):
    c = sampling.HumanConstraints(np.random.default_rng(seed), 3, p_none, queue_reaction=queue)
    out = []
    for i, a in enumerate(actions):
        air = airborne_every and i % airborne_every == 0
        out.append(c(int(a), state(fire_grounded=0.0 if air else 1.0, fire_vy=0.0), 0))
    return c, out


def test_constraints_are_deterministic_given_a_seed():
    acts = np.random.default_rng(0).integers(0, 6, 2000)
    for queue in (False, True):
        c1, a = run_constraints(7, acts, queue=queue, airborne_every=5)
        c2, b = run_constraints(7, acts, queue=queue, airborne_every=5)
        assert a == b and c1.style == c2.style and c1.reaction == c2.reaction
    styles = {sampling.HumanConstraints(np.random.default_rng(s), 3).style for s in range(200)}
    assert styles == set(sampling.TRAINING_STYLES) | {None}  # never the held-out style
    assert any(run_constraints(s, acts)[1] != run_constraints(7, acts)[1] for s in range(8, 12))


def test_constraints_change_actions_like_a_human():
    acts = np.random.default_rng(1).integers(0, 6, 3000)
    c, out = run_constraints(3, acts)
    assert c.style in sampling.TRAINING_STYLES and 4 <= c.reaction <= 10
    lo, hi = sampling.STYLE_PARAMS[c.style]["reactionFrames"]
    assert lo <= c.reaction <= hi
    changed = [a != b for a, b in zip(acts, out)]
    assert 0 < np.mean(changed) < 0.9
    assert all(b == 0 or b == a or ACTIONS[b] == ACTIONS[a] & ~4 for a, b in zip(acts, out))  # idle, or Up dropped
    assert run_constraints(3, acts, p_none=1.0)[1] == list(acts)  # no style: untouched
    # The reaction queue (Python partners): the output lags round(reaction / repeat) decisions behind.
    c, q = run_constraints(5, [2] * 50, queue=True)
    lag = round(c.reaction / 3)
    assert q[:lag] == [0] * lag


def test_style_params_are_brains_ts():
    ts = json.loads(node("""
        const b = await import(dist + "/bot/brains.js");
        console.log(JSON.stringify(b.STYLES));"""))
    for name, o in sampling.STYLE_PARAMS.items():
        assert ts[name] == o, name
    assert set(ts) - set(sampling.STYLE_PARAMS) == {"partner-heldout"}
    assert sampling.HELDOUT_STYLE_PARAMS == {"partner-heldout": ts["partner-heldout"]}  # eval only, same numbers


# ---- FCP: scripted partners only where the scripted bot works ---------------

def test_scripted_partners_only_on_their_levels(monkeypatch, tmp_path):
    from test_train import FakeEnv
    monkeypatch.setattr(sampling.Curriculum, "partner_for", lambda self, name: name)
    env = sampling.Curriculum(FakeEnv(), pool="partner-quick:1,ckpt/actor_050.pt:1", seed=0,
                              scripted_levels="adventure-1,puzzle-1")
    for _ in range(1000):
        env.reset()
    seen = env.env.seen
    scripted = {(o["mode"], o["num"]) for o in seen if o["partner"] == "partner-quick"}
    assert scripted == {("adventure", 1), ("puzzle", 1)}
    assert {(o["mode"], o["num"]) for o in seen if o["partner"] != "partner-quick"} == set(sampling.TRAIN_LEVELS)
    none = sampling.Curriculum(FakeEnv(), pool="partner-quick:1,ckpt/actor_050.pt:1", scripted_levels="")
    assert [p[0] for p in none.pool] == ["ckpt/actor_050.pt"]


def test_scripted_ok_levels_reads_the_baseline(tmp_path):
    base = {"summary": {"levels": {"adventure-1": {"scripted": {"completion": 1.0}},
                                   "adventure-2": {"scripted": {"completion": 0.45}},
                                   "adventure-7": {"scripted": {"completion": 0.9}},
                                   "speed-1": {"scripted": {"completion": 0.5}}}}}
    p = tmp_path / "b.json"
    p.write_text(json.dumps(base))
    assert train.scripted_ok_levels(str(p), "train", 0.5) == "adventure-1,speed-1"  # adventure 7 is held out
    real = train.scripted_ok_levels(train.BASELINE, "train", 0.5)
    assert real and not set(sampling.levels(real)) & set(sampling.HELD_OUT)


def test_test_model_manifest_speaks_this_schema():
    m = json.loads((ROOT / "app" / "public" / "models" / "91b4bb89893c881a.json").read_text())
    assert m["obs_schema"] == SCHEMA_VERSION == 11


# ---- the two-slot env and the trainer --------------------------------------

@pytest.fixture
def sp_env(server):
    env = sampling.SelfPlayEnv(level_set="adventure-1", action_repeat=3, seed=0)
    yield env
    env.close()


def test_selfplay_env_gives_each_side_its_exact_observation(sp_env):
    obs, _ = sp_env.reset(seed=1, options={"constrained": 1, "p_unconstrained": 0.0})
    c, v = len(sp_env.client.channels), sp_env.client.vec_floats
    assert obs["grid"].shape == (2, c, 29, 39) and obs["vec"].shape == (2, v)
    assert sp_env.observation_space.contains(obs)
    rng = np.random.default_rng(0)
    for _ in range(40):
        obs, r, term, trunc, info = sp_env.step(rng.integers(0, 6, 2))
        assert info["rewards"].shape == (2,) and r == pytest.approx(info["rewards"].mean())
        if term or trunc:
            break
        for side in (0, 1):  # the server's own encode.ts for each side, its own partner history included
            ts = sp_env.client.encode_ts(0, side)
            assert np.array_equal(obs["vec"][side], ts["vec"]) and np.array_equal(obs["grid"][side], ts["grid"])
    assert obs["vec"][0, -1] == 0 and obs["vec"][1, -1] == 1  # the side flag


def test_selfplay_delay_holds_only_the_constrained_side(sp_env):
    sp_env.reset(seed=2, options={"constrained": 0, "p_unconstrained": 1.0, "delay": 2})
    _, _, _, _, _ = sp_env.step([ACTIONS.index(2), ACTIONS.index(2)])  # 3 frames, right for both
    s = sp_env.states[0]
    assert s["water_right"] == 1 and s["fire_right"] == 1  # frame 3: Fireboy's first press has arrived
    sp_env.reset(seed=2, options={"constrained": 0, "p_unconstrained": 1.0, "delay": 5})
    sp_env.step([ACTIONS.index(2), ACTIONS.index(2)])
    assert sp_env.states[0]["water_right"] == 1 and sp_env.states[0]["fire_right"] == 0


def test_constrained_slot_is_masked_from_the_actor_only_under_a_style(sp_env):
    sp_env.reset(seed=3, options={"constrained": 1, "p_unconstrained": 0.0})
    *_, info = sp_env.step([0, 0])
    assert info["mask"].tolist() == [1.0, 0.0]
    sp_env.reset(seed=3, options={"constrained": 1, "p_unconstrained": 1.0})
    *_, info = sp_env.step([0, 0])
    assert info["mask"].tolist() == [1.0, 1.0]


def test_masked_samples_do_not_move_the_actor():
    """ppo_update with b_mask: samples masked out change neither the policy loss nor the actor's gradient."""
    import argparse
    from nets import make_actor, make_critic
    space = gym_box_space()
    torch.manual_seed(0)
    obs = [torch.randn(8, 5)]
    act, logp = torch.randint(0, 6, (8,)), torch.full((8,), -1.79)
    adv, ret, val = torch.randn(8), torch.randn(8), torch.zeros(8)
    args = argparse.Namespace(num_minibatches=1, update_epochs=1, clip_coef=0.2, norm_adv=True, clip_vloss=False,
                              ent_coef=0.01, vf_coef=0.5, max_grad_norm=1e9, target_kl=None)
    mask = torch.tensor([1, 1, 1, 1, 0, 0, 0, 0], dtype=torch.float32)
    grads = []
    for junk in (0.0, 100.0):  # wildly different advantages on the masked-out half
        torch.manual_seed(1)
        actor, critic = make_actor(space, 6), make_critic(space)
        opt = torch.optim.SGD(list(actor.parameters()) + list(critic.parameters()), lr=0.0)
        a2 = adv.clone()
        a2[4:] += junk
        ppo.ppo_update(actor, critic, opt, list(actor.parameters()) + list(critic.parameters()), obs, act, logp, a2,
                       ret, val, args, b_mask=mask)
        grads.append(torch.cat([p.grad.flatten() for p in actor.parameters()]))
    assert torch.allclose(grads[0], grads[1])


def gym_box_space():
    import gymnasium as gym
    return gym.spaces.Box(-1, 1, (5,), np.float32)


def test_flat_interleaves_sides_and_one_actor_plays_both():
    obs = {"grid": np.zeros((3, 2, 20, 29, 39), np.float32), "vec": np.zeros((3, 2, 424), np.float32)}
    obs["vec"][:, 1, -1] = 1
    f = selfplay.flat(obs)
    assert f["vec"].shape == (6, 424) and f["vec"][:, -1].tolist() == [0, 1, 0, 1, 0, 1]
    import gymnasium as gym
    space = gym.spaces.Dict({"grid": gym.spaces.Box(0, 1, (2, 20, 29, 39), np.float32),
                             "vec": gym.spaces.Box(-np.inf, np.inf, (2, 424), np.float32)})
    a = selfplay.agent_space(space)
    assert a["grid"].shape == (20, 29, 39) and a["vec"].shape == (424,)


def test_selfplay_train_resume_and_pipeline_skip(tmp_path, server):
    out = str(tmp_path / "run")
    common = ["--stages", "0", "--levels", "adventure-1", "--num-envs", "2", "--no-async-envs", "--resume",
              "--selfplay", "--num-steps 32 --time-limit 120 --final-eval-episodes 1 --ckpt-minutes 0"]
    train.main(["--out", out, "--stage0-steps", "256", *common])
    run = os.path.join(out, "stage0", "seed1")
    assert sorted(p for p in os.listdir(run) if p.startswith("actor_")) == [
        f"actor_{k:03d}.pt" for k in (10, 25, 50, 75, 100)]
    for f in ("critic_100.pt", "resume.pt", "done.json", "final_eval.json", "episodes.csv", "status.json"):
        assert os.path.exists(os.path.join(run, f)), f
    first = open(os.path.join(run, "progress.csv")).read()
    assert len(first.splitlines()) == 1 + 2  # 256 agent-steps = 2 updates of 2 envs x 2 slots x 32
    # Finished: a rerun skips. Then pretend a kill after update 2 of a longer run: --resume continues at 3.
    train.main(["--out", out, "--stage0-steps", "256", *common])
    assert open(os.path.join(run, "progress.csv")).read() == first
    os.remove(os.path.join(run, "done.json"))
    train.main(["--out", out, "--stage0-steps", "512", *common])
    rows = open(os.path.join(run, "progress.csv")).read().splitlines()
    assert [r.split(",")[1] for r in rows[1:]] == ["1", "2", "3", "4"]
    # One actor plays both slots: the saved state_dict is the single-agent network FCP's partners and export load.
    import gymnasium as gym
    space = gym.spaces.Dict({"grid": gym.spaces.Box(0, 1, (20, 29, 39), np.float32),
                             "vec": gym.spaces.Box(-np.inf, np.inf, (424,), np.float32)})
    sampling.PolicyPartner(os.path.join(run, "actor_100.pt"), space)


def test_selfplay_and_fcp_on_the_batched_vec_env(tmp_path, server):
    """--envs-per-server: both stages run on vecenv.FireboyVecEnv (2 envs on one server)."""
    out = str(tmp_path / "run")
    train.main(["--out", out, "--stages", "0,1", "--levels", "adventure-1", "--num-envs", "2", "--envs-per-server",
                "2", "--stage0-steps", "256", "--stage1-steps", "128", "--eval-every", "0", "--critic-warmup", "1",
                "--selfplay", "--num-steps 32 --time-limit 120 --final-eval-episodes 0", "--ppo", "--num-steps 32"])
    for stage in ("stage0", "stage1"):
        assert os.path.exists(os.path.join(out, stage, "seed1", "done.json")), stage


def test_ppo_resume_continues_after_a_kill(tmp_path):
    base = ["--env", "cartpole", "--out", str(tmp_path), "--eval-episodes", "0", "--ckpt-minutes", "0", "--resume"]
    ppo.train(ppo.parse_args([*base, "--total-steps", "2048"]), 1)
    run = tmp_path / "seed1"
    os.remove(run / "done.json")
    summary, rows, _ = ppo.train(ppo.parse_args([*base, "--total-steps", "4096"]), 1)
    assert [r["update"] for r in rows] == [5, 6, 7, 8] and summary["total_steps"] == 4096
    assert len((run / "progress.csv").read_text().splitlines()) == 1 + 8
    again, rows, _ = ppo.train(ppo.parse_args([*base, "--total-steps", "4096"]), 1)
    assert rows == [] and again == summary
    state = torch.load(run / "resume.pt", weights_only=False)
    assert state["update"] == 8 and "opt" in state and "rng" in state
