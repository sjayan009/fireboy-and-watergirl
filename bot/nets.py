"""Actor and critic networks for bot/ppo.py. Separate modules, no shared weights.

Box obs  -> MLP 64x64 tanh, input name "vec".
Dict obs -> {"grid": (C, H, W), "vec": (N,)}: two 3x3 convs (ReLU) over the grid, one dense layer over the
vector, concatenated, two hidden layers, linear head. Inputs "grid" and "vec".

Ops stay inside Conv, Relu, Tanh, Gemm, Flatten, Concat so the exported actor runs on onnxruntime-web WASM.
bot/export.py reimplements both forwards in numpy from the same state_dict keys, so renaming a layer here
means changing numpy_forward too.
"""
import numpy as np
import torch
from torch import nn

# Dict trunk. Both convs stride 2: with stride 1 then 2 the flatten is 32*15*20 = 9600 wide and the first
# dense layer alone is 614k params (2.4 MB), over the 1 MB budget. Kernel 3 > stride 2, so no tile is skipped.
CONV_CHANNELS = (16, 32)
CONV_STRIDES = (2, 2)
CONV_PAD = 1
HIDDEN = 64


def layer_init(layer, std=np.sqrt(2), bias=0.0):
    nn.init.orthogonal_(layer.weight, std)
    nn.init.constant_(layer.bias, bias)
    return layer


def conv_out(n, stride):
    return (n + 2 * CONV_PAD - 3) // stride + 1


class MLP(nn.Module):
    def __init__(self, in_dim, out_dim, out_std):
        super().__init__()
        self.net = nn.Sequential(
            layer_init(nn.Linear(in_dim, HIDDEN)), nn.Tanh(),
            layer_init(nn.Linear(HIDDEN, HIDDEN)), nn.Tanh(),
            layer_init(nn.Linear(HIDDEN, out_dim), std=out_std),
        )

    def forward(self, vec):
        return self.net(vec)


class GridNet(nn.Module):
    def __init__(self, grid_shape, vec_dim, out_dim, out_std):
        super().__init__()
        c, h, w = grid_shape
        c1, c2 = CONV_CHANNELS
        s1, s2 = CONV_STRIDES
        self.conv = nn.Sequential(
            layer_init(nn.Conv2d(c, c1, 3, s1, CONV_PAD)), nn.ReLU(),
            layer_init(nn.Conv2d(c1, c2, 3, s2, CONV_PAD)), nn.ReLU(),
            nn.Flatten(),
        )
        flat = c2 * conv_out(conv_out(h, s1), s2) * conv_out(conv_out(w, s1), s2)
        self.vec = nn.Sequential(layer_init(nn.Linear(vec_dim, HIDDEN)), nn.ReLU())
        self.head = nn.Sequential(
            layer_init(nn.Linear(flat + HIDDEN, HIDDEN)), nn.ReLU(),
            layer_init(nn.Linear(HIDDEN, HIDDEN)), nn.ReLU(),
            layer_init(nn.Linear(HIDDEN, out_dim), std=out_std),
        )

    def forward(self, grid, vec):
        return self.head(torch.cat([self.conv(grid), self.vec(vec)], dim=1))


def _build(obs_space, out_dim, out_std, extra):
    if hasattr(obs_space, "spaces"):  # gymnasium Dict
        grid, vec = obs_space["grid"].shape, obs_space["vec"].shape
        return GridNet(grid, vec[0] + extra, out_dim, out_std)
    return MLP(int(np.prod(obs_space.shape)) + extra, out_dim, out_std)


def make_actor(obs_space, n_actions):
    return _build(obs_space, n_actions, 0.01, 0)


def make_critic(obs_space, critic_extra_dim=0):
    """critic_extra_dim: training-only privileged features, concatenated onto "vec" (or the Box obs)."""
    return _build(obs_space, 1, 1.0, critic_extra_dim)


def input_names(obs_space):
    return ["grid", "vec"] if hasattr(obs_space, "spaces") else ["vec"]


def obs_tensors(obs, extra=None):
    """Batched env obs (array, or dict of arrays) -> tuple of float tensors in the module's arg order.
    extra, if given, is concatenated onto the last tensor (the critic's privileged inputs)."""
    if isinstance(obs, dict):
        ts = [torch.as_tensor(obs["grid"], dtype=torch.float32), torch.as_tensor(obs["vec"], dtype=torch.float32)]
    else:
        ts = [torch.as_tensor(obs, dtype=torch.float32).reshape(len(obs), -1)]
    if extra is not None:
        ts[-1] = torch.cat([ts[-1], torch.as_tensor(extra, dtype=torch.float32)], dim=1)
    return tuple(ts)


def param_count(module):
    return sum(p.numel() for p in module.parameters())
