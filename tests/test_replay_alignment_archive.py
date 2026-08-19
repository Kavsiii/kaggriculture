"""Alignment gate against the real official archive.

These tests need `episodes/kaggriculture-episodes-2026-08-04.zip` (485 MB) and
are skipped when it is absent, so a clean checkout still runs green.  They are
the only place the observation/action alignment is checked against ground
truth -- the fixtures in test_replay_imitation.py pin the *semantics* of
aligned_decisions, but only a real replay can catch a regression that flips
the pairing back.
"""
import json
import zipfile
from pathlib import Path

import pytest

import fastsim
import replay_imitation


ARCHIVE = Path(__file__).resolve().parent.parent / "episodes" / "kaggriculture-episodes-2026-08-04.zip"
EPISODE = "89819683.json"

pytestmark = pytest.mark.skipif(not ARCHIVE.exists(), reason="official replay archive not present")


@pytest.fixture(scope="module")
def replay():
    with zipfile.ZipFile(ARCHIVE) as archive:
        return json.loads(archive.read(EPISODE))


# Banks the tape produces on the CURRENT engine. The recorded pair
# (133412, 140297) was played on 1.32.3/1.32.4 and is no longer reachable:
# 1.32.5/1.32.6 deleted TOWN_CENTER_DEMAND_SCHEDULE and moved
# townCenterSellInterval 12 -> 24, and 1.32.7 made shop unlocks draw with
# replacement (capped at 8 instances). Reverting both in fastsim replays this
# tape at (133156, 140120), i.e. back to the recorded pair within 0.2%, so the
# gap is entirely engine demand and not an alignment regression. The scarcity
# hinge added in 1.32.7 moves this tape by exactly $0 -- neither side sells
# carrot, tomato or egg.
CURRENT_ENGINE_BANKS = (34651.0, 37924.0)


def test_aligned_tape_reproduces_the_recorded_episode(replay):
    validation = replay_imitation.validate_tape_replay(replay)

    assert validation.expected == (133412.0, 140297.0)
    actual = tuple(float(x) for x in validation.actual)
    assert actual == CURRENT_ENGINE_BANKS, (
        f"aligned tape drifted: {actual}. If the engine was upgraded, "
        f"re-derive this pin; otherwise alignment or fastsim regressed.")


def test_same_index_pairing_is_catastrophically_wrong(replay):
    """The bug this alignment fixes must stay visible.

    Pairing action[i] with observation[i] -- i.e. NOT dropping the reset
    entry -- scores ~28k against a recorded ~133k.  If this assertion ever
    starts failing, the two pairings have converged and the gate above has
    stopped proving anything.
    """
    misaligned = [
        tuple(step[player].get("action") for step in replay["steps"])
        for player in (0, 1)
    ]
    actual = fastsim.run_episode(
        replay_imitation.ReplayTapeAgent(misaligned[0]),
        replay_imitation.ReplayTapeAgent(misaligned[1]),
        replay["info"]["seed"],
    )

    assert actual[0] < 0.5 * replay["rewards"][0]
