"""The held-out split holds for anything that trains, and the evaluation's intervals are honest at zero wins.
No torch: runs in CI."""
import pytest

import evalselfplay
import sampling


def test_training_levels_refuse_held_out():
    assert sampling.training_levels("train") == sampling.TRAIN_LEVELS
    assert sampling.training_levels("adventure-1,speed-6") == (("adventure", 1), ("speed", 6))
    # wp_pilot1's list: adventure 7 is held out.
    with pytest.raises(ValueError, match="adventure-7"):
        sampling.training_levels("adventure-1,adventure-2,adventure-3,adventure-6,adventure-7,adventure-9")
    with pytest.raises(ValueError):
        sampling.training_levels("heldout")
    # Only the shipped retrain on all 32 trains on them.
    assert len(sampling.training_levels("all")) == 32
    # Evaluation still reaches them.
    assert sampling.levels("heldout") == sampling.HELD_OUT


def test_wilson():
    lo, hi = evalselfplay.wilson(0, 20)
    assert lo == 0.0 and hi == pytest.approx(0.1611, abs=1e-4)
    lo, hi = evalselfplay.wilson(15, 36)
    assert lo < 15 / 36 < hi
    assert evalselfplay.wilson(0, 0) == (0.0, 1.0)
    assert evalselfplay.wilson(20, 20)[1] == 1.0
