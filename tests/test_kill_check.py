"""The kill criteria must branch exactly as pre-registered.

These thresholds exist to block a post-hoc rescue on the day -- the move that
let v16 ship past every gate. If the branching logic drifts, the
pre-registration is worthless, so it is pinned here rather than trusted.
"""
import datetime as dt

import kill_check as kc

BEFORE = dt.date(2026, 8, 22)
AFTER_UNREADABLE = dt.date(2026, 9, 10)


def tag(games, win_pct, strong=0, today=BEFORE):
    return kc.verdict(games, win_pct, strong, today)[0]


def test_not_enough_episodes_means_wait():
    assert tag(10, 90.0) == "WAIT"
    assert tag(39, 90.0) == "WAIT"


def test_wait_becomes_unreadable_after_the_deadline():
    assert tag(10, 90.0, today=AFTER_UNREADABLE) == "UNREADABLE"


def test_reopen_needs_both_episodes_and_win_rate():
    assert tag(40, 64.5) == "REOPEN"
    assert tag(40, 70.0) == "REOPEN"
    # A great win rate on too few games must NOT reopen.
    assert tag(39, 70.0) == "WAIT"


def test_retire_at_or_below_the_floor():
    assert tag(40, 60.5) == "RETIRE"
    assert tag(55, 45.0) == "RETIRE"


def test_the_gap_between_thresholds_is_not_a_licence_to_improvise():
    """The council wrote no branch here; the default must be harvest."""
    assert tag(40, 62.0) == "INCONCLUSIVE"


def test_premise_break_outranks_everything():
    """If we start facing the top, the closure argument itself is void."""
    assert tag(10, 20.0, strong=5) == "PREMISE-BROKEN"
    assert tag(40, 90.0, strong=5) == "PREMISE-BROKEN"
    assert tag(40, 90.0, strong=4) == "REOPEN"


def test_thresholds_match_the_verdict_as_written():
    assert (kc.MIN_EPISODES, kc.REOPEN_WINRATE, kc.RETIRE_WINRATE) == (40, 64.5, 60.5)
    assert (kc.PREMISE_RATING, kc.PREMISE_GAMES) == (1250, 5)
    # The verdict as written said "both Final Submissions selected by 09-16".
    # Both halves were wrong: this competition has no Final Submission selection
    # (the latest 2 submissions are used automatically) and the real Final
    # Submission Deadline is 2026-09-30. Corrected 2026-08-14; the entry/merger
    # deadline, 09-23, is the date the old 09-16 was presumably guessed from.
    assert kc.DEADLINES["FINAL SUBMISSION DEADLINE"] == dt.date(2026, 9, 30)
    assert kc.DEADLINES["entry/merger deadline"] == dt.date(2026, 9, 23)
    assert "LOCK FINALS" not in kc.DEADLINES
