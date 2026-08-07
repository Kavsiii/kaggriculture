"""Test one borrowed behaviour at a time, never a bundle.

Copying the field's constants as a set has lost before: of the five deltas
mined off the Aug-4 archive, only strawberry won, and `wheat_tiles=66` and
buying land on day 7 were both actively bad for us. So each hypothesis is
applied *alone* on top of the incumbent and graded on two axes that disagree
with each other:

  head-to-head   vs `versions/frozen_v14.py`, both seats. Necessary, and
                 nowhere near sufficient -- v11 beat v10 on 100% of holdout
                 games while losing to the field 5-95.
  tape gate      median bank against the cohort's own recorded play. The win
                 count there is saturated at 0 and has no resolution; the
                 median is what moved when v13 became v14.

Variants are generated as real agent modules so they run through exactly the
same loader as a submission would.

    python ablate.py --seeds 201-240 --tapes 20
"""
from __future__ import annotations

import argparse
import json
import os

import rollout
import tape_gate

VARIANT_DIR = os.path.join("runs", "variants")

V14 = {
    "strawberry_tiles": 39, "melon_tiles": 16, "wheat_tiles": 23,
    "targets": {"COW": 7, "SHEEP": 9}, "land_quadrants": 3,
    "hires_per_turn": 7, "wheat_buffer_mult": 1.3, "haul_threshold": 8,
}

# Every delta is one measured difference between v14 and the current top-25
# cohort (`runs/strategy_mine_top25.json`, 114 notebook player-episodes).
DELTAS = {
    "straw42": {"strawberry_tiles": 42},
    "melon12": {"melon_tiles": 12},
    "sheep6": {"targets": {"COW": 7, "SHEEP": 6}},
    "cow8": {"targets": {"COW": 8, "SHEEP": 9}},
    "herd_notebook": {"targets": {"COW": 8, "SHEEP": 6}},
    "wheat31": {"wheat_tiles": 31},
    "land4": {"land_quadrants": 4},
    "land_day7": {"land_day": 7},
    "hands14": {"hand_ramp": ((0, 4), (6, 6), (9, 12), (14, 14))},
    # Rank 1's whole build, as a reference point rather than a ship candidate:
    # it wins 94.6% of 185 recorded games while banking less than the
    # notebook, by holding the shared market down.
    "seb_bundle": {"strawberry_tiles": 42, "melon_tiles": 25, "wheat_tiles": 8,
                   "targets": {"COW": 13, "SHEEP": 7},
                   "land_quadrants": 4, "land_day": 4},
}

TEMPLATE = '''"""Ablation variant {name}: v14 with {delta}."""
import main
import policy

POLICY = policy.HeuristicPolicy(**{knobs!r})


def agent(obs):
    return main.agent_with_policy(obs, POLICY)
'''


def write_variant(name, delta, directory=VARIANT_DIR):
    knobs = dict(V14)
    knobs.update(delta)
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, f"{name}.py")
    with open(path, "w") as fh:
        fh.write(TEMPLATE.format(name=name, delta=delta, knobs=knobs))
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default="201-240")
    parser.add_argument("--tapes", type=int, default=20)
    parser.add_argument("--only", default="", help="comma-separated delta names")
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--out", default="runs/ablation_v15.json")
    args = parser.parse_args(argv)

    low, high = (int(x) for x in args.seeds.split("-"))
    seeds = range(low, high + 1)
    names = [n for n in DELTAS if not args.only or n in args.only.split(",")]
    paths = {name: write_variant(name, DELTAS[name]) for name in names}

    duels = rollout.duel_many(
        [(paths[name], "versions/frozen_v14.py", seeds) for name in names],
        workers=args.workers)

    rows = []
    for name, duel in zip(names, duels):
        gate = tape_gate.summarise(
            tape_gate.run(paths[name], "episodes/top25", args.tapes,
                          args.workers))
        rows.append({
            "delta": name, "knobs": DELTAS[name],
            "games": duel["games"],
            "win_pct": 100.0 * duel["wins_a"] / duel["games"],
            "mean": duel["mean_a"], "mean_v14": duel["mean_b"],
            "seat_split": abs(duel["mean_a_as_seat0"] - duel["mean_a_as_seat1"]),
            "tape_median": gate["our_median"],
            "tape_games": gate["games"],
        })
        row = rows[-1]
        print(f"{name:16s} vs v14 {row['win_pct']:5.1f}%  "
              f"${row['mean']:>9,.0f} vs ${row['mean_v14']:>9,.0f}  "
              f"tape median ${row['tape_median']:>9,.0f}", flush=True)

    with open(args.out, "w") as fh:
        json.dump(rows, fh, indent=1)
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
