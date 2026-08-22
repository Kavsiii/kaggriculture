"""Test one delta at a time against a REAL opponent, never a bundle.

Every ablation in NOTES was graded against `versions/frozen_v1x.py` (our own
executor) or `versions/field_proxy_v2.py` (the cohort's constants inside our
executor). Both are now known to be wrong in the same direction: v15 beats
`field_proxy_v2` 100% at +$12.1k, and loses 0/40 to a real transcribed route at
**-$40.6k**. The proxy is inverted by roughly $52k.

Three verdicts in NOTES have already reversed when *capability* changed
(strawberry, land, mid-season hauling). This sweep changes the *instrument*, by
more than any of those capability changes -- so every delta rejected against the
inverted proxy is worth exactly one re-test.

Grading notes:

  win% is useless here. Against a real route every variant we own scores 0.0%,
  so the readout is our own mean bank and the margin (ours - theirs). Against a
  fixed open-loop opponent our mean bank is the cleaner of the two: the route's
  own bank moves only through market interaction.

  Two independent routes are run. On v15 they agreed on the margin to within
  $2, so a delta that moves one and not the other is noise.

Route agents are GRADING OPPONENTS ONLY -- see the rules boundary in
route_mine.py. Nothing here may be bundled into a submission.

    python ablate.py --seeds 201-240
    python ablate.py --seeds 261-300 --only cow8,land4   # confirm movers
"""
from __future__ import annotations

import argparse
import glob
import json
import os

import rollout

VARIANT_DIR = os.path.join("runs", "route_variants")

# v15's knobs, kept because every delta name below was first measured on top
# of them. NOT the baseline any more -- see BASE.
V15 = {
    "strawberry_tiles": 39, "melon_tiles": 16, "wheat_tiles": 23,
    "targets": {"COW": 7, "SHEEP": 9}, "land_quadrants": 3,
    "hires_per_turn": 7, "wheat_buffer_mult": 1.3, "haul_threshold": 8,
    "urgent_feed_prio": -1,
}

# The shipped incumbent, v18 = v15 + sell_impact_rank + pasture_cap_before_land.
# Deltas are applied one at a time on top of this.
BASE = dict(V15, sell_impact_rank=True, pasture_cap_before_land=11)

ROUTES = [
    "versions/routes/route_90521196_s0.py",   # Kaito Fukami, rank 14, $163,446
    "versions/routes/route_90617680_s1.py",   # Anton Shaniuk, rank 12, $158,564
]


def band_routes():
    """The opponent seats of our own games, built by `route_mine.py band`.

    These are the population matchmaking actually gives us. Against the top-30
    routes above every variant we own scores 0.0% at about -$35k, so win% there
    carries no information and only margin can be read; here both channels
    work, and win% is the one the ladder pays.
    """
    return sorted(glob.glob(os.path.join("versions", "routes", "band_*.py")))


ROUTE_SETS = {"top30": lambda: ROUTES, "band": band_routes}

DELTAS = {
    # "baseline" is v15 itself, generated through the same template so the
    # template cannot silently change the agent. Its margin anchors the sweep.
    "baseline": {},
    # The near-miss: 66.2%/62.5% head-to-head against v15, neutral on tapes,
    # never shipped under the "don't trust our own lineage" rule.
    "cow8": {"targets": {"COW": 8, "SHEEP": 9}},
    "sheep6": {"targets": {"COW": 7, "SHEEP": 6}},
    "herd_notebook": {"targets": {"COW": 8, "SHEEP": 6}},
    "straw42": {"strawberry_tiles": 42},
    "melon12": {"melon_tiles": 12},
    "wheat31": {"wheat_tiles": 31},
    # Rejected in FIVE separate regimes, every one against an inverted opponent.
    "land4": {"land_quadrants": 4},
    "land_day7": {"land_day": 7},
    "hands14": {"hand_ramp": ((0, 4), (6, 6), (9, 12), (14, 14))},
    # v16. Shipped, called a regression -- but the label is not significant
    # (v15 vs v16 p=0.256) and v16 has since climbed 52.1 points to v15's 8.1.
    "pasture11": {"pasture_cap_before_land": 11},
    "pasture13": {"pasture_cap_before_land": 13},
    "haul6": {"haul_threshold": 6},
    "haul12": {"haul_threshold": 12},
    # Price-impact SELL ranking: reorder only the contents of SELL slots we
    # already decided to fill, biggest self-inflicted quote damage first. A
    # mechanism rather than a knob -- the category the knob sweep showed is the
    # only one with room left. Independently reimplemented (see policy.quote).
    "sellrank": {"sell_impact_rank": True},
    # The two mechanisms that gained margin in all four cells, measured
    # together rather than assumed additive -- a bundle has lost here before
    # with unanimous evidence for each of its parts.
    "sellrank_land7": {"sell_impact_rank": True, "land_day": 7},
    "sellrank_pasture11": {"sell_impact_rank": True, "pasture_cap_before_land": 11},
    # --- engine 1.32.7 demand regime (added 2026-08-19) ---
    # Wool has exactly one consumer, YARN_STORE, and shop unlocks now draw with
    # replacement, so it is absent from 34.4% of games. Milk has three shops.
    # Every sheep/cow verdict in NOTES predates that and is worth a re-test.
    "sheep4": {"targets": {"COW": 7, "SHEEP": 4}},
    "cow10_sheep4": {"targets": {"COW": 10, "SHEEP": 4}},
    "cow12_sheep2": {"targets": {"COW": 12, "SHEEP": 2}},
    # Melon appears in NO shop menu: its only buyer is the town centre, whose
    # drain fell from 140 to 30 units a season. Melon's glut side is sq at 3.60.
    "melon8": {"melon_tiles": 8},
    "melon0": {"melon_tiles": 0},
    # Strawberry has four shops and wheat five -- the two deepest demand pools
    # left. Strawberry lost 0-20 in v5 and was retested once since; both
    # predate the demand cut.
    "straw48": {"strawberry_tiles": 48},
    "wheat31_straw48": {"wheat_tiles": 31, "strawberry_tiles": 48},
    # straw42 and straw48 both moved the screen by exactly $0 on 24 routes.
    # straw0 is the probe: if it is also $0, we plant no strawberry at all and
    # the deepest shop demand pool after wheat is entirely unexploited.
    "straw0": {"strawberry_tiles": 0},
    "melon14": {"melon_tiles": 14},
    "melon12_wheat31": {"melon_tiles": 12, "wheat_tiles": 31},
    # --- shop-draw-aware herd (added 2026-08-22) ---
    # BASE above is v18, so both arms carry the v19 mix explicitly and the
    # difference between them is the mechanism alone. "v19" is the control and
    # is byte-identical to the shipped main.py; do not read v19_shopherd
    # against any other baseline in this table.
    "v19": {"melon_tiles": 12, "wheat_tiles": 31},
    "v19_shopherd": {"melon_tiles": 12, "wheat_tiles": 31,
                     "shop_demand_herd": True},
    # sheep_floor sweep. 0 defers the whole flock until wool has a confirmed
    # buyer; 5 barely moves. Screen seeds only -- the holdout reads one value.
    "v19_shopherd0": {"melon_tiles": 12, "wheat_tiles": 31,
                      "shop_demand_herd": True, "sheep_floor": 0},
    "v19_shopherd5": {"melon_tiles": 12, "wheat_tiles": 31,
                      "shop_demand_herd": True, "sheep_floor": 5},
    "v19_shopherd6": {"melon_tiles": 12, "wheat_tiles": 31,
                      "shop_demand_herd": True, "sheep_floor": 6},
    "v19_shopherd7": {"melon_tiles": 12, "wheat_tiles": 31,
                      "shop_demand_herd": True, "sheep_floor": 7},
    # Rank 1's whole build. A reference point, not a ship candidate.
    "seb_bundle": {"strawberry_tiles": 42, "melon_tiles": 25, "wheat_tiles": 8,
                   "targets": {"COW": 13, "SHEEP": 7},
                   "land_quadrants": 4, "land_day": 4},
}

TEMPLATE = '''"""Route-gated ablation variant {name}: v18 with {delta}."""
import main
import policy

POLICY = policy.HeuristicPolicy(**{knobs!r})


def agent(obs):
    return main.agent_with_policy(obs, POLICY)
'''


def write_variant(name, delta, directory=VARIANT_DIR):
    knobs = dict(BASE)
    knobs.update(delta)
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, f"{name}.py")
    with open(path, "w") as fh:
        fh.write(TEMPLATE.format(name=name, delta=delta, knobs=knobs))
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default="201-240")
    parser.add_argument("--only", default="", help="comma-separated delta names")
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--routes", default="band", choices=sorted(ROUTE_SETS),
                        help="band = our own games' opponent seats (default); "
                             "top30 = the off-band pool NOTES graded against")
    parser.add_argument("--out", default="runs/ablate.json")
    args = parser.parse_args(argv)

    routes = ROUTE_SETS[args.routes]()
    if not routes:
        parser.error(f"no routes in set {args.routes!r} -- "
                     f"run `python route_mine.py band` first")

    low, high = (int(x) for x in args.seeds.split("-"))
    seeds = range(low, high + 1)
    wanted = args.only.split(",") if args.only else None
    names = [n for n in DELTAS if wanted is None or n in wanted or n == "baseline"]
    paths = {name: write_variant(name, DELTAS[name]) for name in names}

    matchups = [(paths[n], r, seeds) for r in routes for n in names]
    results = rollout.duel_many(matchups, workers=args.workers)

    by_route = {}
    for (path, route, _), duel in zip(matchups, results):
        name = os.path.basename(path)[:-3]
        by_route.setdefault(route, {})[name] = duel

    rows = []
    verbose = len(routes) <= 4
    for route, per_name in by_route.items():
        base = per_name["baseline"]
        base_margin = base["mean_a"] - base["mean_b"]
        label = os.path.basename(route)[:-3]
        if verbose:
            print(f"\n=== vs {label} "
                  f"(baseline ${base['mean_a']:,.0f}, margin ${base_margin:,.0f}) ===")
            print(f"{'delta':<16}{'games':>6}{'win%':>7}{'ours':>11}{'route':>11}"
                  f"{'margin':>11}{'vs base':>11}")
        ordered = sorted(per_name, key=lambda n: -(per_name[n]["mean_a"]))
        for name in ordered:
            d = per_name[name]
            margin = d["mean_a"] - d["mean_b"]
            delta_base = d["mean_a"] - base["mean_a"]
            flag = "" if name == "baseline" else ("  <<" if delta_base > 2000 else "")
            if verbose:
                print(f"{name:<16}{d['games']:>6}"
                      f"{100.0 * d['wins_a'] / d['games']:>7.1f}"
                      f"{d['mean_a']:>11,.0f}{d['mean_b']:>11,.0f}"
                      f"{margin:>11,.0f}{delta_base:>+11,.0f}{flag}")
            rows.append({
                "route": label, "delta": name, "knobs": DELTAS[name],
                "games": d["games"],
                "win_pct": 100.0 * d["wins_a"] / d["games"],
                "mean_ours": d["mean_a"], "mean_route": d["mean_b"],
                "margin": margin, "vs_baseline": delta_base,
                "seat_split": abs(d["mean_a_as_seat0"] - d["mean_a_as_seat1"]),
            })

    # Pooled across the route set. Against the band this is the readout that
    # matters: win% is the channel the ladder pays, and a single route is one
    # opponent's idiosyncrasy rather than a population effect.
    names_seen = {r["delta"] for r in rows}
    base_rows = [r for r in rows if r["delta"] == "baseline"]
    base_win = sum(r["win_pct"] for r in base_rows) / len(base_rows)
    base_margin = sum(r["margin"] for r in base_rows) / len(base_rows)
    print(f"\n=== pooled over {len(routes)} {args.routes} routes "
          f"(baseline {base_win:.1f}% win, margin ${base_margin:,.0f}) ===")
    print(f"{'delta':<20}{'games':>7}{'win%':>7}{'Δwin':>8}{'margin':>11}"
          f"{'Δmargin':>10}{'routes+':>9}")
    pooled = []
    for name in names_seen:
        rs = [r for r in rows if r["delta"] == name]
        games = sum(r["games"] for r in rs)
        win = sum(r["win_pct"] * r["games"] for r in rs) / games
        margin = sum(r["margin"] * r["games"] for r in rs) / games
        better = sum(1 for r in rs if r["vs_baseline"] > 0)
        pooled.append((name, games, win, win - base_win, margin,
                       margin - base_margin, better, len(rs)))
    for name, games, win, dwin, margin, dmargin, better, n in sorted(
            pooled, key=lambda p: -p[3]):
        share = "" if name == "baseline" else f"{better}/{n}"
        print(f"{name:<20}{games:>7}{win:>7.1f}{dwin:>+8.1f}{margin:>11,.0f}"
              f"{dmargin:>+10,.0f}{share:>9}")

    print("\nRead Δwin, not Δmargin -- the ladder pays win/loss and every "
          "instrument that failed here optimised bank. A delta is only real if "
          "it also gains on a majority of routes individually.")

    with open(args.out, "w") as fh:
        json.dump(rows, fh, indent=1)
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
