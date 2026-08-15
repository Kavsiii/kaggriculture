"""The paired A/B must decide on the fitted difference, not on two scores.

A published ladder score is one draw from a distribution wide enough that the
same agent -- byte-identical, rebuilt from cfe8024 -- read 1021.8 and then
913.8. Differencing two such numbers is not a measurement, and three ordering
claims in NOTES were made that way. These pin the arithmetic that replaced it.
"""
import math

import ladder_ab as la


def arm(fitted, se, score=900.0, win_pct=50.0):
    return {"fitted": fitted, "se": se, "score": score, "win_pct": win_pct}


def tag(challenger, control, matched=la.MIN_MATCHED):
    return la.verdict(challenger, control, matched)[0]


def test_below_the_floor_there_is_no_verdict():
    assert tag(arm(1000, 5), arm(900, 5), matched=la.MIN_MATCHED - 1) == "UNREADABLE"


def test_a_big_but_noisy_gap_is_null():
    """The failure mode the old rule had: 60 points looks decisive and is 1.1 sigma."""
    assert tag(arm(960, 40), arm(900, 40)) == "NULL"


def test_a_significant_but_small_gap_is_null():
    """Real, but not worth one of two submission slots."""
    assert tag(arm(920, 5), arm(900, 5)) == "NULL"


def test_significant_and_large_ships_or_rejects():
    assert tag(arm(1000, 10), arm(900, 10)) == "SHIP"
    assert tag(arm(800, 10), arm(900, 10)) == "REJECT"


def test_ship_needs_both_size_and_significance():
    big_noisy = la.SHIP_POINTS * 2
    assert tag(arm(900 + big_noisy, big_noisy), arm(900, big_noisy)) == "NULL"


def test_elo_recovers_the_rating_that_generated_the_record():
    """Even scores against a fixed opponent must fit that opponent's rating."""
    rows = [("t", 1.0, 1000.0)] * 50 + [("t", 0.0, 1000.0)] * 50
    fitted, se = la.elo_fit(rows)
    assert abs(fitted - 1000.0) < 1.0
    assert se is not None and se > 0


def test_elo_places_a_winning_agent_above_its_opponents():
    rows = [("t", 1.0, 1000.0)] * 75 + [("t", 0.0, 1000.0)] * 25
    fitted, _ = la.elo_fit(rows)
    assert fitted > 1000.0


def test_ties_are_half_a_win_not_a_loss():
    """The rating system pulls tied agents together; scoring ties as losses
    would bias every arm that draws even opponents downward."""
    drawn, _ = la.elo_fit([("t", 0.5, 1000.0)] * 100)
    lost, _ = la.elo_fit([("t", 0.0, 1000.0)] * 100)
    assert abs(drawn - 1000.0) < 1.0
    assert lost < drawn


def test_a_clean_sweep_reports_no_error_bar():
    """Never beaten means the record cannot say how far past the field we are."""
    fitted, se = la.elo_fit([("t", 1.0, 1000.0)] * 40)
    assert se is None


def test_standard_error_shrinks_as_the_root_of_episode_count():
    """The 1/sqrt(N) scaling the 640-episode floor was derived from."""
    few = la.elo_fit([("t", 1.0, 1000.0), ("t", 0.0, 1000.0)] * 25)[1]
    many = la.elo_fit([("t", 1.0, 1000.0), ("t", 0.0, 1000.0)] * 100)[1]
    assert math.isclose(few / many, 2.0, rel_tol=0.05)
