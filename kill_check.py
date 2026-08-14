"""Evaluate the council's pre-registered kill criteria. Mechanically.

The decision-triad council (2026-08-08) voted harvest-and-stop and wrote the
conditions that would reopen building. Those conditions exist to stop a
post-hoc rescue -- the exact move that let v16 ship past every gate -- so they
are evaluated by this script rather than by judgement on the day.

Run it, read the branch it prints, take that branch. There is no third branch.

    python kill_check.py

Criteria, verbatim from the verdict:

  REOPEN    v18 >= 40 episodes AND win rate >= 64.5% (score >= 1050) by 08-22
            -> rebuild the band gate on ALL 28 opponent seats (not the
               strongest three -- that sampling error is what broke it),
               re-validate against v15/v16/v17/v18 as a four-point calibration
               set, and resume bounded building with a >10pp ship threshold.

  RETIRE    v18 >= 40 episodes AND win rate <= 60.5% (score <= 1022) by 08-22
            -> the win-rate channel is dead too. Retire field_proxy_v2,
               route_mine and the band gate. Stop measurement work. Lock v15.

  UNREADABLE  v18 < 40 episodes by 09-09
            -> treat as null, lock v15 as primary, do not wait further.

  PREMISE-BROKEN  >=5 games against opponents rated > 1250 by 09-01
            -> "we never face the top" is falsified and the whole closure
               argument must be re-derived.

  FINALS    both Final Submissions selected and confirmed by 09-16. This date
            does not move; an unlocked Final at the deadline forfeits
            everything already earned.

CORRECTION, 2026-08-14: the FINALS criterion above describes a mechanism this
competition does not have. There is no Final Submission selection -- no CLI
verb and no UI control. Per the official Evaluation section, "the latest 2
submissions are also used for final leaderboard evaluation", automatically.
The 09-16 date was invented; the real Final Submission Deadline is 2026-09-30,
after which games run for ~2 weeks and a Bradley-Terry tournament produces the
final leaderboard.

The criterion is therefore satisfied by controlling which two submissions are
latest, which was done on 2026-08-14: v15 was re-submitted as 55502125, making
the finals pair v15 (55502125) + v18 (55346716). Submitting again would evict
v18 and break that pair.
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys

KAGGLE = "/opt/anaconda3/bin/kaggle"
COMPETITION = "kaggriculture"

V18 = 55346716
BASELINE = {"v15": 55316402, "v17": 55332497}

MIN_EPISODES = 40
REOPEN_WINRATE = 64.5
RETIRE_WINRATE = 60.5
PREMISE_RATING = 1250
PREMISE_GAMES = 5

DEADLINES = {
    "read v18": dt.date(2026, 8, 22),
    "premise check": dt.date(2026, 9, 1),
    "v18 unreadable": dt.date(2026, 9, 9),
    "FINAL SUBMISSION DEADLINE": dt.date(2026, 9, 30),
    "entry/merger deadline": dt.date(2026, 9, 23),
}


def _episode_ids(submission_id):
    out = subprocess.run(
        [KAGGLE, "competitions", "episodes", str(submission_id), "--format", "json"],
        capture_output=True, text=True).stdout
    start, end = out.find("["), out.rfind("]")
    if start < 0 or end < 0:
        return []
    return [e["id"] for e in json.loads(out[start:end + 1])]


def _score(submission_id):
    """Public score for one submission.

    Reads JSON, not CSV. The CSV parse this replaced split each row on commas
    and scanned backwards for the last parseable float, which breaks the moment
    a submission description contains a comma or a newline -- ours do. On
    submission 55503923 it fell all the way through to the ref and returned
    55503923.0 as the score, which would have silently corrupted a round-1
    verdict rather than failing.
    """
    out = subprocess.run(
        [KAGGLE, "competitions", "submissions", COMPETITION, "--format", "json"],
        capture_output=True, text=True).stdout
    try:
        rows = json.loads(out[out.index("["):])
    except (ValueError, json.JSONDecodeError):
        return None
    for row in rows:
        if str(row.get("ref")) == str(submission_id):
            score = row.get("publicScore")
            return float(score) if score not in (None, "") else None
    return None


def results(submission_id):
    """(games, win%, mean opponent rating, games vs opponents above PREMISE_RATING)."""
    sys.path.insert(0, "tools")
    import fetch_episodes

    ids = _episode_ids(submission_id)
    if not ids:
        return 0, None, None, 0
    wins = played = strong = 0
    ratings = []
    for episode in fetch_episodes.enrich(ids).values():
        agents = episode.get("agents") or []
        if len(agents) != 2:
            continue
        mine = [a for a in agents if a.get("submissionId") == submission_id]
        other = [a for a in agents if a.get("submissionId") != submission_id]
        if len(mine) != 1 or len(other) != 1:
            continue
        if mine[0].get("reward") is None or other[0].get("reward") is None:
            continue
        played += 1
        wins += mine[0]["reward"] > other[0]["reward"]
        rating = other[0].get("updatedScore") or other[0].get("initialScore")
        if rating:
            ratings.append(float(rating))
            strong += float(rating) > PREMISE_RATING
    win_pct = 100.0 * wins / played if played else None
    mean_rating = sum(ratings) / len(ratings) if ratings else None
    return played, win_pct, mean_rating, strong


def verdict(games, win_pct, strong, today):
    """The branch. Returns (tag, sentence)."""
    if strong >= PREMISE_GAMES and today <= DEADLINES["premise check"]:
        return ("PREMISE-BROKEN",
                f"{strong} games against opponents rated >{PREMISE_RATING}. "
                f"'We never face the top' is falsified -- re-derive the closure "
                f"argument before anything else.")
    if games < MIN_EPISODES:
        if today >= DEADLINES["v18 unreadable"]:
            return ("UNREADABLE",
                    f"only {games} episodes by {DEADLINES['v18 unreadable']}. "
                    f"Treat v18 as null and lock v15 as primary.")
        return ("WAIT",
                f"{games}/{MIN_EPISODES} episodes. Not readable yet -- submit "
                f"nothing; every slot spent now degrades this experiment.")
    if win_pct >= REOPEN_WINRATE:
        return ("REOPEN",
                f"{win_pct:.1f}% >= {REOPEN_WINRATE}% on {games} episodes. "
                f"Rebuild the band gate on ALL 28 opponent seats, re-validate "
                f"against v15/v16/v17/v18, resume building at a >10pp bar.")
    if win_pct <= RETIRE_WINRATE:
        return ("RETIRE",
                f"{win_pct:.1f}% <= {RETIRE_WINRATE}% on {games} episodes. The "
                f"win-rate channel is dead. Retire the instruments, stop "
                f"measurement work, lock v15.")
    return ("INCONCLUSIVE",
            f"{win_pct:.1f}% sits between {RETIRE_WINRATE}% and "
            f"{REOPEN_WINRATE}% on {games} episodes. The council wrote no "
            f"branch for this -- do NOT invent one. Default to harvest and "
            f"lock v15.")


def main(argv=None):
    today = dt.date.today()
    print(f"kill-criteria check, {today}\n")

    games, win_pct, mean_rating, strong = results(V18)
    score = _score(V18)
    print(f"v18 ({V18})")
    print(f"  score          {score if score is not None else '(pending)'}")
    print(f"  episodes       {games}")
    print(f"  win rate       {f'{win_pct:.1f}%' if win_pct is not None else '-'}")
    print(f"  opp rating     {f'{mean_rating:,.0f}' if mean_rating else '-'} "
          f"(mean); {strong} above {PREMISE_RATING}")
    print("\nbaselines to beat:")
    for name, sid in BASELINE.items():
        print(f"  {name:<4} {_score(sid)}")

    tag, why = verdict(games, win_pct, strong, today)
    print(f"\n{'=' * 62}\nBRANCH: {tag}\n{why}\n{'=' * 62}")

    print("\ndeadlines:")
    for label, when in DEADLINES.items():
        left = (when - today).days
        flag = "  <-- OVERDUE" if left < 0 else ""
        print(f"  {label:<26}{when}  ({left:+d} days){flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
