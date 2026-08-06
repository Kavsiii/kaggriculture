import numpy as np

import policy_learned
import rollout


def test_duel_accepts_npz_checkpoint_as_either_side():
    """Task 6's periodic in-training duel passes a checkpoints/ckpt_NNN.npz
    path as agent_a -- _load must dispatch on extension, not assume every
    path is a .py agent module."""
    weights_path = "/tmp/test_rollout_npz_checkpoint.npz"
    policy_learned.save_weights(weights_path, policy_learned.random_weights(np.random.default_rng(0)))
    res = rollout.duel(weights_path, "main.py", seeds=[11, 12], workers=2)
    assert res["games"] == 4
    assert res["wins_a"] + res["wins_b"] == res["games"]


def test_duel_rejects_unsupported_extension():
    import pytest
    with pytest.raises(ValueError):
        rollout.duel("not_a_real_agent.txt", "main.py", seeds=[11], workers=1)


def test_duel_runs_both_seat_orders_and_counts_wins():
    """A duel of an agent against itself must be symmetric in seat count."""
    res = rollout.duel("main.py", "main.py", seeds=[11, 12], workers=2)
    assert res["games"] == 4, "2 seeds x 2 seat orders"
    assert res["wins_a"] + res["wins_b"] == res["games"]
    assert abs(res["mean_a"] - res["mean_b"]) < 1e-6, (
        "self-duel means must match when both seats are played")


def test_duel_attributes_wins_to_the_correct_side():
    """A real agent vs a PASS-only agent must win every game from either seat.
    Catches inverted seat-swap attribution, which self-duels cannot."""
    import os, tempfile, textwrap
    passbot = os.path.join(tempfile.gettempdir(), "passbot_rollout_test.py")
    with open(passbot, "w") as f:
        f.write(textwrap.dedent('''
            def agent(obs):
                return {"farmer": ["PASS"], "hands": [], "market": []}
        '''))
    res = rollout.duel("main.py", passbot, seeds=[11, 12], workers=2)
    assert res["games"] == 4
    assert res["wins_a"] == 4 and res["wins_b"] == 0
    assert res["mean_a"] > res["mean_b"]
