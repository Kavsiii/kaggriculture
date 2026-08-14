"""Read a paired ladder A/B at MATCHED episode counts.

The error behind every ordering claim in NOTES is comparing agents at
different maturities. Score decays monotonically as games accrue -- v18 read
1120 -> 1036.5 -> 1015.9 -> 928.2 -- so "v15 1021.8 beats v18 928.2" compares
39 episodes against 162 and settles nothing. The re-submitted v15 makes the
point directly: identical code, 44 episodes, 913.8.

So a round submits a control and one challenger back-to-back, both start at
600, both mature against the same matchmaking, and this reads them truncated to
the same number of episodes, oldest first.

Pre-registered before round 1, and not to be adjusted afterwards:

  SHIP    challenger beats control by >= SHIP_POINTS rating points at
          >= MIN_MATCHED matched episodes, with the win-rate sign agreeing.
  REJECT  challenger trails by >= SHIP_POINTS on the same reading.
  NULL    anything between -- keep the control and move on.

Below MIN_MATCHED this prints the interim and refuses a verdict. That refusal
is the point: reading early is what produced three bad calls.

    python ladder_ab.py 55503923 55502125
"""
from __future__ import annotations

import argparse
import sys

import kill_check

MIN_MATCHED = 100
SHIP_POINTS = 40


def episodes(submission_id):
    """Completed episodes for one submission, oldest first, as (time, won, opp_rating)."""
    sys.path.insert(0, "tools")
    import fetch_episodes

    ids = kill_check._episode_ids(submission_id)
    rows = []
    for episode in fetch_episodes.enrich(ids).values():
        agents = episode.get("agents") or []
        mine = [a for a in agents if a.get("submissionId") == submission_id]
        other = [a for a in agents if a.get("submissionId") != submission_id]
        if len(agents) != 2 or len(mine) != 1 or len(other) != 1:
            continue
        if mine[0].get("reward") is None or other[0].get("reward") is None:
            continue
        rating = other[0].get("updatedScore") or other[0].get("initialScore")
        rows.append((episode.get("createTime") or "",
                     mine[0]["reward"] > other[0]["reward"],
                     float(rating) if rating else None))
    rows.sort(key=lambda r: r[0])
    return rows


def summarise(rows, n):
    head = rows[:n]
    wins = sum(1 for _, won, _ in head if won)
    ratings = [r for _, _, r in head if r is not None]
    return {
        "games": len(head),
        "win_pct": 100.0 * wins / len(head) if head else None,
        "opp_rating": sum(ratings) / len(ratings) if ratings else None,
    }


def verdict(challenger, control, matched):
    """(tag, sentence). Score decides; win rate only has to agree in sign."""
    if matched < MIN_MATCHED:
        return "UNREADABLE", (
            f"{matched}/{MIN_MATCHED} matched episodes. No verdict -- reading a "
            f"paired A/B early is what produced three bad calls in this file.")
    gap = challenger["score"] - control["score"]
    win_gap = challenger["win_pct"] - control["win_pct"]
    if gap >= SHIP_POINTS and win_gap > 0:
        return "SHIP", (f"challenger +{gap:.1f} points and {win_gap:+.1f}pp on "
                        f"{matched} matched episodes.")
    if gap <= -SHIP_POINTS:
        return "REJECT", (f"challenger {gap:.1f} points on {matched} matched "
                          f"episodes.")
    if gap >= SHIP_POINTS:
        return "NULL", (f"score is +{gap:.1f} but win rate disagrees "
                        f"({win_gap:+.1f}pp). Both channels must agree.")
    return "NULL", (f"{gap:+.1f} points on {matched} matched episodes, inside "
                    f"the +/-{SHIP_POINTS} band. Keep the control.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("challenger", type=int)
    parser.add_argument("control", type=int)
    args = parser.parse_args(argv)

    scores = {}
    arms = {}
    for label, sid in (("challenger", args.challenger), ("control", args.control)):
        arms[label] = episodes(sid)
        scores[label] = kill_check._score(sid)

    matched = min(len(arms["challenger"]), len(arms["control"]))
    print(f"paired ladder A/B -- challenger {args.challenger} vs control "
          f"{args.control}")
    print(f"matched at {matched} episodes "
          f"(challenger has {len(arms['challenger'])}, control "
          f"{len(arms['control'])})\n")

    print(f"{'arm':<12}{'sub':>10}{'score':>9}{'games':>7}{'win%':>7}{'opp rating':>12}")
    rows = {}
    for label, sid in (("challenger", args.challenger), ("control", args.control)):
        s = summarise(arms[label], matched)
        s["score"] = scores[label]
        rows[label] = s
        print(f"{label:<12}{sid:>10}{s['score']:>9.1f}{s['games']:>7}"
              f"{s['win_pct']:>7.1f}"
              f"{(s['opp_rating'] or 0):>12,.0f}")

    tag, sentence = verdict(rows["challenger"], rows["control"], matched)
    print(f"\n{'=' * 62}\n{tag}\n{sentence}\n{'=' * 62}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
