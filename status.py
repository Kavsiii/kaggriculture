"""Where the endgame stands, in one command.

Six weeks, six dated gates, and one irreversible rule: only the LATEST 2
submissions compete, and there is no manual final-selection step. Any upload
evicts a competing slot. That is easy to forget in week five, so it is printed
every time rather than remembered.

    python status.py
"""
from __future__ import annotations

import datetime as dt
import json
import math
import subprocess
import sys

import ladder_ab

KAGGLE = "/opt/anaconda3/bin/kaggle"
COMPETITION = "kaggriculture"

# Round 1 (v19 vs v15 control 55502125) was TERMINATED on 2026-08-19 at 114
# matched episodes, fitted difference -13 +/- 47 (0.3 sigma), by submitting the
# v15 re-roll below -- which evicted the control arm. land_day7 is permanently
# unresolved. The live question is now path-dependence: three byte-identical
# draws of v15 (1021.8 @ 39 eps, 892.9 @ 115 eps, and 55625475 pending).
#
# 2026-08-23: v20 submitted as 55698050, evicting the v19 arm 55503923 and its
# 162 episodes. v20 = v19 + shop_demand_herd, the first mechanism we ship that
# reads a per-game observable (obs.town["unlocked_shops"]) rather than tuning a
# constant. Holdout 31-50 vs a v19 control: win% +1.15 +/- 1.00 (1.1 sigma, NOT
# significant), bank +$1,843 +/- 305 (6 sigma), 22/24 routes bank-up.
#
# Do NOT expect the ladder to confirm it. NOTES records ~40 submissions to
# resolve 5pp, the smallest detectable effect here is ~119 points, and
# byte-identical re-rolls diverge by 108-1,400. The next upload evicts
# 55625475 and with it the n=3 path-dependence draw, so the buffer is gone.
REROLL = 55625475       # v15 re-roll #3, identical code
CHALLENGER = 55698050   # v20 = v19 + shop_demand_herd(sheep_floor=5)

GATES = [
    (dt.date(2026, 8, 22), "file the 3.14(a) rules question -- STILL UNPOSTED"),
    (dt.date(2026, 9, 1), "run kill_check.py -- PREMISE-BROKEN check"),
    (dt.date(2026, 8, 26), "read the v15 re-roll draw -- path-dependence, n=3"),
    (dt.date(2026, 9, 30), "FINAL SUBMISSION DEADLINE -- latest 2 compete"),
]


def submissions():
    out = subprocess.run(
        [KAGGLE, "competitions", "submissions", COMPETITION, "--format", "json"],
        capture_output=True, text=True).stdout
    return json.loads(out[out.index("["):])


def main(argv=None):
    today = dt.date.today()
    rows = submissions()

    print(f"Kaggriculture status -- {today}\n")
    print("ACTIVE PAIR (these two compete on 09-30):")
    for row in rows[:2]:
        desc = (row.get("description") or "").splitlines()[0][:46]
        print(f"  {row['ref']}  {str(row.get('publicScore')):>7}  {desc}")
    if len(rows) > 2:
        print(f"  (next-newest {rows[2]['ref']} is evicted and does NOT compete)")

    arms = {name: ladder_ab.episodes(sid)
            for name, sid in (("v15 re-roll", REROLL), ("v20", CHALLENGER))}
    matched = min(len(arms["v15 re-roll"]), len(arms["v20"]))
    if matched == 0:
        print("\nCOMPETING PAIR: newest submission has no completed episodes yet.")
        for name in ("v15 re-roll", "v20"):
            print(f"  {name:<12}{len(arms[name]):>5} eps")
    else:
        print(f"\nCOMPETING PAIR at {matched} matched episodes:")
    fits = {}
    for name in (("v15 re-roll", "v20") if matched else ()):
        fitted, se = ladder_ab.elo_fit(arms[name][:matched])
        fits[name] = (fitted, se)
        print(f"  {name:<11}{len(arms[name]):>5} eps   fitted "
              f"{fitted:>6.0f} +/- {se:.0f}" if fitted else f"  {name}: no fit")
    if fits and all(fits[n][0] is not None and fits[n][1] for n in fits):
        diff = fits["v15 re-roll"][0] - fits["v20"][0]
        se_diff = math.sqrt(fits["v15 re-roll"][1] ** 2 + fits["v20"][1] ** 2)
        print(f"  difference {diff:+.0f} +/- {se_diff:.0f} "
              f"({abs(diff) / se_diff:.1f} sigma); smallest detectable effect "
              f"{2 * se_diff:.0f} points")

    print("\nGATES:")
    for when, what in sorted(GATES):
        left = (when - today).days
        mark = "  <-- OVERDUE" if left < 0 else ("  <-- TODAY" if left == 0 else "")
        print(f"  {when}  {left:+4d}d  {what}{mark}")

    print("\n" + "=" * 68)
    print("Only the LATEST 2 submissions compete. There is no final-selection")
    print("step. Submitting anything evicts the OLDER of the two -- a good draw")
    print("survives exactly one further re-roll, so stopping is how you keep it.")
    print("Verified fallback if a slot breaks: versions/fallback_v15.tar.gz")
    print("=" * 68)
    return 0


if __name__ == "__main__":
    sys.exit(main())
