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
    """A duel of an agent against itself must be symmetric in seat count.

    Draws are a legitimate mirror-match outcome and must not be counted as
    wins for either side: two identical agents on a symmetric seed bank
    exactly the same amount. v8 happened to produce none on these seeds,
    v11 produces two -- so this asserts the invariant (wins are a subset of
    games, and the split is exactly symmetric) rather than the incidental
    fact that every game had a winner.
    """
    res = rollout.duel("main.py", "main.py", seeds=[11, 12], workers=2)
    assert res["games"] == 4, "2 seeds x 2 seat orders"
    assert res["wins_a"] + res["wins_b"] <= res["games"]
    assert res["wins_a"] == res["wins_b"], "self-duel must not favour a side"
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


def test_duel_seat_split_sums_to_aggregate():
    """Fix round 1: Task 7's ship gate reads wins_a_as_seat0/seat1 and
    mean_a_as_seat0/seat1 to check whether a checkpoint degrades in seat 1
    -- the seat-split counts must be a genuine partition of the aggregate,
    not a separately-computed (and possibly inconsistent) number."""
    import os, tempfile, textwrap
    passbot = os.path.join(tempfile.gettempdir(), "passbot_rollout_seatsplit_test.py")
    with open(passbot, "w") as f:
        f.write(textwrap.dedent('''
            def agent(obs):
                return {"farmer": ["PASS"], "hands": [], "market": []}
        '''))
    res = rollout.duel("main.py", passbot, seeds=[11, 12, 13], workers=2)
    assert res["wins_a_as_seat0"] + res["wins_a_as_seat1"] == res["wins_a"]
    assert res["wins_b_as_seat0"] + res["wins_b_as_seat1"] == res["wins_b"]
    # A real agent beats PASS-only from either seat.
    assert res["wins_a_as_seat0"] == len([11, 12, 13])
    assert res["wins_a_as_seat1"] == len([11, 12, 13])
    assert res["mean_a_as_seat0"] > res["mean_b_as_seat1"]
    assert res["mean_a_as_seat1"] > res["mean_b_as_seat0"]


def test_duel_many_matches_duel_and_reuses_one_pool():
    """duel() spawns a pool per call; that is why repeated calls ran at
    131 games/min against a 581 games/min single-pool ceiling."""
    seeds = [11, 12]
    want = [rollout.duel("main.py", "versions/main_v8.py", seeds, workers=2),
            rollout.duel("main.py", "versions/frozen_v13.py", seeds, workers=2)]

    got = rollout.duel_many([("main.py", "versions/main_v8.py", seeds),
                             ("main.py", "versions/frozen_v13.py", seeds)], workers=2)

    assert want == got


def test_duel_many_handles_no_matchups():
    assert rollout.duel_many([], workers=2) == []


def test_frozen_field_proxy_does_not_import_live_main():
    """field_proxy imports main, so an executor edit changes the opponent --
    measured giving 100% then 80% for byte-identical code. The frozen one
    must pin its executor or every executor A/B is confounded."""
    src = open("versions/field_proxy_frozen.py").read()

    assert "frozen_v13" in src
    assert "\nimport main" not in src and "\nfrom main" not in src
