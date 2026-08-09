"""⛔ RETIRED 2026-08-09 -- DO NOT GRADE WITH THIS.

The kill criteria in `kill_check.py` returned RETIRE: v18 read 48.6% win
rate on 72 ladder episodes against a 60.5% floor.

This gate's own ground truth -- the ordering v15 > v14 > v16 -- was never
statistically significant (p=0.256 / 0.354 / 0.809), and with more episodes
v16 resolved clearly worse. Every opponent 'failing' this gate may have been
failing to reproduce a coin flip. Kept only to reproduce historical numbers;
see the instrument audit at the top of NOTES.md.

Is a simulated opponent worth training or grading against?

v16 beat v15 on every gate we owned and lost on the leaderboard. The cause was
not a bad metric, it was a bad opponent: we duel our executor against itself,
and the real field's production profile is nothing like ours, so prices move
differently and a change that helps against a copy of us hurts against them.

That failure hands us a validation criterion we never had. Real results:

    v15  1017.8 LB   62.5% over 32 games
    v14   947.0 LB   51.4% over 37 games
    v16   937.2 LB   48.5% over 33 games

so the true ordering is **v15 > v14 > v16**. An opponent that ranks our three
shipped versions in that order is telling us something about reality; one that
does not is measuring itself.

This is the gate on any future opponent, and on any RL training partner --
self-play against our own executor reproduces exactly the bias that shipped
v16, only faster.

    python opponent_check.py versions/field_proxy_v2.py versions/seb_proxy.py
"""
from __future__ import annotations

import argparse
import itertools
import sys

import rollout

# Ordering to reproduce, and the real win rates behind it.
TRUTH = ["v15", "v14", "v16"]
REAL = {"v14": 51.4, "v15": 62.5, "v16": 48.5}
AGENTS = {
    "v14": "versions/frozen_v14.py",
    "v15": "versions/frozen_v15.py",
    "v16": "versions/frozen_v16.py",
}


def rank_against(opponent, seeds, workers=10):
    """Win rate of each shipped version against one opponent."""
    names = list(AGENTS)
    results = rollout.duel_many(
        [(AGENTS[n], opponent, seeds) for n in names], workers=workers)
    return {n: 100.0 * r["wins_a"] / r["games"] for n, r in zip(names, results)}


def rank_head_to_head(seeds, workers=10):
    """Win rates from duelling the versions against each other instead."""
    pairs = list(itertools.combinations(AGENTS, 2))
    results = rollout.duel_many(
        [(AGENTS[a], AGENTS[b], seeds) for a, b in pairs], workers=workers)
    wins = {n: 0.0 for n in AGENTS}
    played = {n: 0 for n in AGENTS}
    for (a, b), r in zip(pairs, results):
        wins[a] += r["wins_a"]
        wins[b] += r["wins_b"]
        played[a] += r["games"]
        played[b] += r["games"]
    return {n: 100.0 * wins[n] / played[n] for n in AGENTS}


def verdict(scores):
    order = sorted(scores, key=lambda n: -scores[n])
    return order, order == TRUTH


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("opponents", nargs="*",
                        default=["versions/field_proxy_v2.py",
                                 "versions/seb_proxy.py"])
    parser.add_argument("--seeds", default="31-50")
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args(argv)

    low, high = (int(x) for x in args.seeds.split("-"))
    seeds = range(low, high + 1)

    print(f"{'opponent':<34}" + "".join(f"{n:>9}" for n in AGENTS)
          + f"{'ranking':>22}{'ok':>5}")
    print(f"{'REALITY (leaderboard)':<34}"
          + "".join(f"{REAL[n]:>9.1f}" for n in AGENTS)
          + f"{' > '.join(TRUTH):>22}{'--':>5}")

    rows = [("head-to-head (our lineage)", rank_head_to_head(seeds, args.workers))]
    rows += [(o, rank_against(o, seeds, args.workers)) for o in args.opponents]

    ok_any = False
    for label, scores in rows:
        order, ok = verdict(scores)
        ok_any |= ok
        print(f"{label:<34}" + "".join(f"{scores[n]:>9.1f}" for n in AGENTS)
              + f"{' > '.join(order):>22}{'YES' if ok else 'no':>5}")

    if not ok_any:
        print("\nNo opponent reproduces the real ordering. Anything trained or "
              "graded against these is optimising the wrong objective.")
    return 0 if ok_any else 1


if __name__ == "__main__":
    sys.exit(main())
