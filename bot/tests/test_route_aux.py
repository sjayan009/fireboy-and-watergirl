"""Route imitation beside PPO (selfplay.RouteAux, --bc-aux) on adventure 1's recorded win."""
import shutil
from argparse import Namespace
from pathlib import Path

import numpy as np
import pytest
import torch
from gymnasium import spaces

import bc
import selfplay
from fbwg_env import ACTIONS
from nets import make_actor

DEMO = Path(__file__).parent / "data" / "demo_adventure-1.npz"
pytestmark = pytest.mark.usefixtures("server")


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    r = tmp_path_factory.mktemp("aux")
    (r / "adventure-1").mkdir()
    shutil.copy(DEMO, r / "adventure-1" / "demo.npz")
    out = str(r / "routes.npz")
    bc.record_routes(out, str(r), "adventure-1", 3)
    return out


def test_imitation_steps_learn_the_route_keys(data):
    torch.manual_seed(0)
    space = bc.obs_space(np.load(data))
    actor = make_actor(space, len(ACTIONS))
    aux = selfplay.RouteAux(data, space, actor, torch.device("cpu"), batch=256)
    first = [aux.step(1e-3, 0.5) for _ in range(5)]
    for _ in range(100):
        aux.step(1e-3, 0.5)
    last = [aux.step(1e-3, 0.5) for _ in range(5)]
    assert np.mean([x[0] for x in last]) < 0.85 * np.mean([f[0] for f in first])
    assert np.mean([x[1] for x in last]) > np.mean([f[1] for f in first]) + 0.05
    before = [p.detach().clone() for p in actor.parameters()]
    aux.step(0.0, 0.5)  # weight 0: learning rate 0, nothing moves (momentum included)
    assert all(torch.equal(a, b) for a, b in zip(before, actor.parameters()))


def test_mismatched_observations_are_refused(data):
    space = bc.obs_space(np.load(data))
    wrong = spaces.Dict({"grid": space["grid"], "vec": spaces.Box(-np.inf, np.inf, (space["vec"].shape[0] + 1,),
                                                                  np.float32)})
    with pytest.raises(SystemExit):
        selfplay.RouteAux(data, wrong, make_actor(space, len(ACTIONS)), torch.device("cpu"), batch=8)


def test_weight_fades_to_zero():
    a = Namespace(bc_aux_coef=2.0, bc_aux_frac=0.5)
    assert selfplay.aux_coef(a, 1, 100) == 2.0
    assert selfplay.aux_coef(a, 26, 100) == pytest.approx(1.0)
    assert selfplay.aux_coef(a, 51, 100) == 0.0 and selfplay.aux_coef(a, 100, 100) == 0.0
