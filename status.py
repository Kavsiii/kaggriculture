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

CHALLENGER = 55503923   # v19 = v15 + land_day=7
CONTROL = 55502125      # v15 control

GATES = [
    (dt.date(2026, 8, 22), "file the 3.14(a) rules question (council next step)"),
    (dt.date(2026, 9, 1), "run kill_check.py -- PREMISE-BROKEN check"),
    (dt.date(2026, 9, 24), "A/B read at the pre-registered threshold"),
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
            for name, sid in (("challenger", CHALLENGER), ("control", CONTROL))}
    matched = min(len(arms["challenger"]), len(arms["control"]))
    print(f"\nROUND 1 at {matched} matched episodes:")
    fits = {}
    for name in ("challenger", "control"):
        fitted, se = ladder_ab.elo_fit(arms[name][:matched])
        fits[name] = (fitted, se)
        print(f"  {name:<11}{len(arms[name]):>5} eps   fitted "
              f"{fitted:>6.0f} +/- {se:.0f}" if fitted else f"  {name}: no fit")
    if all(fits[n][0] is not None and fits[n][1] for n in fits):
        diff = fits["challenger"][0] - fits["control"][0]
        se_diff = math.sqrt(fits["challenger"][1] ** 2 + fits["control"][1] ** 2)
        print(f"  difference {diff:+.0f} +/- {se_diff:.0f} "
              f"({abs(diff) / se_diff:.1f} sigma); smallest detectable effect "
              f"{2 * se_diff:.0f} points")

    print("\nGATES:")
    for when, what in GATES:
        left = (when - today).days
        mark = "  <-- OVERDUE" if left < 0 else ("  <-- TODAY" if left == 0 else "")
        print(f"  {when}  {left:+4d}d  {what}{mark}")

    print("\n" + "=" * 68)
    print("Only the LATEST 2 submissions compete. There is no final-selection")
    print("step. Submitting anything evicts a slot and forfeits the A/B read.")
    print("Verified fallback if a slot breaks: versions/fallback_v15.tar.gz")
    print("=" * 68)
    return 0


if __name__ == "__main__":
    sys.exit(main())
