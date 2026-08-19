"""Read a paired ladder A/B at MATCHED episode counts.

The error behind every ordering claim in NOTES is comparing agents at
different maturities. Score decays monotonically as games accrue -- v18 read
1120 -> 1036.5 -> 1015.9 -> 928.2 -- so "v15 1021.8 beats v18 928.2" compares
39 episodes against 162 and settles nothing. The re-submitted v15 makes the
point directly: identical code, 44 episodes, 913.8.

So a round submits a control and one challenger back-to-back, both start at
600, both mature against the same matchmaking, and this reads them truncated to
the same number of episodes, oldest first.

Pre-registered before round 1:

  SHIP    fitted difference >= +SHIP_POINTS points AND >= SIGMA sigma
  REJECT  fitted difference <= -SHIP_POINTS points AND >= SIGMA sigma
  NULL    anything else, including a large gap that fails significance

Below MIN_MATCHED this prints the interim and refuses a verdict, because
reading early is what produced three bad calls. The one exception is READ_DATE:
accrual decays and the floor turns out to be unreachable, so on the deadline
the round is read at whatever precision it has and the smallest detectable
effect is printed beside the verdict. Low power is reported, not hidden.

    python ladder_ab.py 55503923 55502125
"""
from __future__ import annotations

import argparse
import datetime as dt
import math
import sys

import kill_check

# RE-REGISTERED 2026-08-15, while round 1 read UNREADABLE at 54 episodes and a
# fitted difference of -20 +/- 69 (0.3 sigma). The original floor of 100 was set
# from the 94-point v15/v18 gap, before we knew that gap could be one agent
# twice: v15 re-run scored 913.8 against its own 1021.8.
#
# Measured instead of guessed. At 54 matched episodes se_diff = 69, and se
# scales as 1/sqrt(N), so resolving SHIP_POINTS at two sigma needs
# se_diff <= 20, i.e. 69^2/20^2 * 54 = ~640 episodes per arm. At the measured
# 48/day that is ~13 days a round, and about three rounds before the 09-24 stop.
#
# The change makes the test HARDER. Under the old floor round 1's persistent
# ~30-point score gap would have called REJECT at 100 episodes on a difference
# that is 0.3 sigma. Raising the floor prevents a false REJECT; it cannot
# rescue a challenger, because the same threshold now has to clear two sigma.
MIN_MATCHED = 640
SHIP_POINTS = 40
SIGMA = 2.0

# CORRECTED 2026-08-19. The 640 floor above was derived from an accrual rate of
# 48/day, which was the NEW-SUBMISSION BURST and not the steady rate -- the
# competition rules say plainly that newer bots play more frequently, and the
# burst figure was used anyway. Measured properly, accrual decays: 22.7/day
# over round 1's life and 13.5-18/day in its last two days. 640 episodes an arm
# lands past 2026-09-17 at best and past the deadline at worst, so the floor is
# unreachable and there is no round 2.
#
# Rather than re-register the threshold a second time -- each change erodes the
# pre-registration that makes the answer worth anything -- the floor stands and
# a deadline read is added. On READ_DATE the round is read at whatever
# precision it has, the minimum detectable effect is printed next to the
# verdict, and a difference that cannot clear both bars is NULL. That reports
# low power honestly instead of hiding it behind a threshold we cannot afford.
READ_DATE = dt.date(2026, 9, 24)


def episodes(submission_id):
    """Completed episodes for one submission, oldest first.

    Each row is (time, outcome, opponent rating) with outcome in {1, 0.5, 0} --
    ties are real here and the rating system pulls tied agents together, so
    scoring them as losses would bias every arm that draws even opponents.
    """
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
        ours, theirs = mine[0]["reward"], other[0]["reward"]
        outcome = 1.0 if ours > theirs else (0.0 if ours < theirs else 0.5)
        rows.append((episode.get("createTime") or "", outcome,
                     float(rating) if rating else None))
    rows.sort(key=lambda r: r[0])
    return rows


def elo_fit(rows):
    """Maximum-likelihood skill rating with a standard error, from the episodes.

    Kaggle's published score is a point estimate with no error bar, and it moves
    with episode count -- v18 read 1120 -> 1036.5 -> 1015.9 -> 928.2 on the same
    agent, and v15 re-run scored 108 points below its first run. Comparing two
    of those numbers is comparing two draws from an unknown distribution.

    Here the episode record is used directly. Under the Elo model
    P(win) = 1 / (1 + 10 ** ((R_opp - R) / 400)), R is fitted by Newton's
    method on the log-likelihood and its standard error comes from the Fisher
    information, sum(p*(1-p)) * (ln10/400)^2. That is comparable across arms
    regardless of how many games each has played or who it drew, which is
    exactly what a paired A/B needs and what the raw score cannot give.
    """
    graded = [(o, r) for _, o, r in rows if r is not None]
    if not graded:
        return None, None
    scale = math.log(10.0) / 400.0
    rating = sum(r for _, r in graded) / len(graded)
    for _ in range(200):
        grad = 0.0
        info = 0.0
        for outcome, opp in graded:
            p = 1.0 / (1.0 + math.exp(-scale * (rating - opp)))
            grad += scale * (outcome - p)
            info += scale * scale * p * (1.0 - p)
        if info <= 0:
            return None, None
        step = grad / info
        rating += step
        if abs(step) < 1e-9:
            break
    # A clean sweep carries no information about how far past the field we are.
    outcomes = {o for o, _ in graded}
    if outcomes <= {1.0} or outcomes <= {0.0}:
        return rating, None
    return rating, math.sqrt(1.0 / info)


def summarise(rows, n):
    head = rows[:n]
    wins = sum(1 for _, won, _ in head if won)
    ratings = [r for _, _, r in head if r is not None]
    return {
        "games": len(head),
        "win_pct": 100.0 * wins / len(head) if head else None,
        "opp_rating": sum(ratings) / len(ratings) if ratings else None,
    }


def verdict(challenger, control, matched, today=None):
    """(tag, sentence).

    Decided on the FITTED difference and its error bar, not on the two
    published scores. A published score is one draw from a distribution wide
    enough that the same agent read 1021.8 and 913.8, so a difference of two of
    them is not a measurement. A delta must clear SHIP_POINTS *and* SIGMA.
    """
    today = today or dt.date.today()
    if matched < MIN_MATCHED and today < READ_DATE:
        return "UNREADABLE", (
            f"{matched}/{MIN_MATCHED} matched episodes and "
            f"{(READ_DATE - today).days} days to the {READ_DATE} read. No "
            f"verdict -- reading a paired A/B early is what produced three bad "
            f"calls in this file.")
    if challenger["fitted"] is None or control["fitted"] is None \
            or not challenger["se"] or not control["se"]:
        return "UNREADABLE", "no fitted rating -- an arm has no graded episodes."

    diff = challenger["fitted"] - control["fitted"]
    se_diff = math.sqrt(challenger["se"] ** 2 + control["se"] ** 2)
    sigmas = abs(diff) / se_diff
    detail = (f"fitted {diff:+.0f} +/- {se_diff:.0f} ({sigmas:.1f} sigma) on "
              f"{matched} matched episodes")

    mde = SIGMA * se_diff
    if matched < MIN_MATCHED:
        detail += (f"; read at the deadline with {matched} episodes, so the "
                   f"smallest detectable effect is {mde:.0f} points")
    if sigmas < SIGMA:
        return "NULL", (f"{detail}. Inside {SIGMA:.0f} sigma -- indistinguishable "
                        f"from the control. Keep the control.")
    if diff >= SHIP_POINTS:
        return "SHIP", f"challenger ahead, {detail}."
    if diff <= -SHIP_POINTS:
        return "REJECT", f"challenger behind, {detail}."
    return "NULL", (f"{detail}. Significant but smaller than {SHIP_POINTS} "
                    f"points -- not worth a slot.")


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

    print(f"{'arm':<12}{'sub':>10}{'score':>9}{'games':>7}{'win%':>7}"
          f"{'opp':>7}{'fitted':>9}{'+/-1se':>8}")
    rows = {}
    for label, sid in (("challenger", args.challenger), ("control", args.control)):
        s = summarise(arms[label], matched)
        s["score"] = scores[label]
        fitted, se = elo_fit(arms[label][:matched])
        s["fitted"], s["se"] = fitted, se
        rows[label] = s
        print(f"{label:<12}{sid:>10}{s['score']:>9.1f}{s['games']:>7}"
              f"{s['win_pct']:>7.1f}{(s['opp_rating'] or 0):>7,.0f}"
              f"{(fitted if fitted is not None else float('nan')):>9.0f}"
              f"{(se if se is not None else float('nan')):>8.0f}")

    a, b = rows["challenger"], rows["control"]
    if a["fitted"] is not None and b["fitted"] is not None and a["se"] and b["se"]:
        diff = a["fitted"] - b["fitted"]
        se_diff = math.sqrt(a["se"] ** 2 + b["se"] ** 2)
        print(f"\nfitted difference {diff:+.0f} +/- {se_diff:.0f} "
              f"({abs(diff) / se_diff:.1f} sigma). "
              f"Resolving {SHIP_POINTS} points at 2 sigma needs "
              f"se_diff <= {SHIP_POINTS / 2:.0f}.")

    tag, sentence = verdict(rows["challenger"], rows["control"], matched)
    print(f"\n{'=' * 62}\n{tag}\n{sentence}\n{'=' * 62}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
