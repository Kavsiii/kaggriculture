"""⛔ RETIRED 2026-08-09 — DO NOT GRADE WITH THIS.

The kill criteria in `kill_check.py` returned RETIRE: v18 read 48.6% win rate
on 72 ladder episodes against a 60.5% floor. Four instruments have now been
built and all four failed to predict a ladder outcome — this one worst of all.

Inverted by roughly $52,000 — see field_proxy.py. Most of the ablation
numbers in NOTES dated before 2026-08-08 were graded against this and are
directional at best.

Kept only so the historical numbers in NOTES.md can be reproduced. See the
instrument audit at the top of NOTES.md before using anything here.
"""

"""The 2026-08-07 leaderboard, as two duel opponents.

`field_proxy.py` carries the 2026-08-04 notebook and imports the live `main`,
so it drifts under executor work. This module pins both the constants and the
executor: it loads `versions/frozen_v14.py`, which loads
`versions/policy_v14.py`, so nothing here moves when the working tree does.

Measured over 114 player-episodes of the current top-25 cohort
(`episodes/top25`, fetched 2026-08-07), reading *standing* tiles from the
observations rather than PLANT actions:

    strawberry  peak 42, mid-season 42     (was 40 on the Aug-4 archive)
    melon       peak 12, mid-season 12     (was 11)
    wheat       peak 38 late, mid-season 7 (was 31 / 3)
    cows 8, sheep 6, geese 0, 3 quadrants, land bought day 7 and day 11
    hands ramp to ~14

97.3% of the cohort's player-episodes share one of four near-identical
opening signatures with exactly these constants, so NOTEBOOK is not a
composite -- it is the one program almost the whole leaderboard runs.

SEB is the exception, and it is the rank-1 agent. Over 185 recorded games it
wins **94.6%**, the highest in the top-25, while banking **less** than the
notebook does (mean $118,223 against ~$125,000) and holding the two-player
total down to $220,892 against a typical $238,000. It wins by suppressing the
shared market harder than it suppresses itself: four quadrants bought early
(days 4, 6, 10), a herd of 13 cows, and almost no wheat.

That mechanism is why NOTES kept recording "self-play bank inverts
head-to-head" as a trap (v8 vs v7, v12 vs v11, v13 vs v11). It is not a trap.
It is the thing the leaderboard rewards, and SEB is its strongest expression.

Both are proxies: they carry the cohort's *strategy* but run on OUR executor,
whose productive-action share is 35.0% against the cohort's 40.7%. Treat a win
here as necessary, not sufficient.
"""
import importlib.util
import os

_HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, module_name):
    path = os.path.join(_HERE, name)
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_frozen = _load("frozen_v14.py", "frozen_v14_executor")
policy = _frozen.policy

# The program 97.3% of the current top-25 runs.
NOTEBOOK_KNOBS = {
    "strawberry_tiles": 42,
    "melon_tiles": 12,
    "wheat_tiles": 31,
    "targets": {"COW": 8, "SHEEP": 6},
    "land_quadrants": 3,
    "land_day": 7,
    "hires_per_turn": 4,
    "wheat_buffer_mult": 1.5,
}

# Rank 1. Four quadrants, bought early, and a cow herd instead of wheat.
SEB_KNOBS = {
    "strawberry_tiles": 42,
    "melon_tiles": 25,
    "wheat_tiles": 8,
    "targets": {"COW": 13, "SHEEP": 7},
    "land_quadrants": 4,
    "land_day": 4,
    "hires_per_turn": 4,
    "wheat_buffer_mult": 1.5,
}

NOTEBOOK = policy.HeuristicPolicy(**NOTEBOOK_KNOBS)
SEB = policy.HeuristicPolicy(**SEB_KNOBS)


def agent(obs):
    return _frozen.agent_with_policy(obs, NOTEBOOK)
