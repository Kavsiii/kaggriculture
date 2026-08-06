import rollout


def test_duel_runs_both_seat_orders_and_counts_wins():
    """A duel of an agent against itself must be symmetric in seat count."""
    res = rollout.duel("main.py", "main.py", seeds=[11, 12], workers=2)
    assert res["games"] == 4, "2 seeds x 2 seat orders"
    assert res["wins_a"] + res["wins_b"] == res["games"]
    assert abs(res["mean_a"] - res["mean_b"]) < 1e-6, (
        "self-duel means must match when both seats are played")
