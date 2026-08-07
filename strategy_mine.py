"""Mine the public field's shared strategy out of its own replay tapes.

Measured on the 2026-08-04 archive: 23 of 24 sampled player-episodes across
12 distinct team names emit a byte-identical farmer-action sequence for the
first 120 steps, and per-episode mirror rates (both seats submitting the
same action) run 0.85-1.00. The field is one shared public notebook, so
"top 5% by final bank" selects the luckiest seeds of a single policy rather
than the best strategies.

That policy is a deterministic program and we hold both its complete action
tapes and its complete observations, so its constants can be read off
directly. This is cheaper than behaviour-cloning a network onto it and,
unlike a network, produces knobs that can be ablated one at a time.

Every statistic is reported as a median with an interquartile range across
episodes, so a value that varies with the seed (adaptive) is visibly
distinguishable from one that does not (a hard-coded constant).
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

import numpy as np

import imitation
import replay_imitation


CROPS = imitation.CROPS
ANIMALS = imitation.ANIMALS


def _summary(values):
    if not values:
        return {"median": None, "p25": None, "p75": None, "episodes": 0}
    array = np.asarray(values, dtype=float)
    return {
        "median": float(np.median(array)),
        "p25": float(np.percentile(array, 25)),
        "p75": float(np.percentile(array, 75)),
        "min": float(array.min()),
        "max": float(array.max()),
        "episodes": len(values),
    }


def _episode_stats(replay, player):
    """Tally one player-episode's strategy signals from its aligned tape."""
    return stats_from_pairs(replay_imitation.aligned_decisions(replay, player),
                            player)


def stats_from_pairs(pairs, player):
    """Same tally over any ``(observation, action)`` stream.

    Splitting this out is what lets our own agent be profiled in exactly the
    units used for the archive: `audit.Probe` records the same pair stream
    that `replay_imitation.aligned_decisions` reconstructs from a replay, so
    a difference in the output is a difference in behaviour rather than in
    measurement.
    """
    crops = collections.Counter()
    animals = collections.Counter()
    plant_hours = collections.Counter()
    first_sale_day = {}
    sold = collections.Counter()
    land_days = []
    hires = 0
    orders = wasted = 0
    hands_by_day = {}
    farmer_ops = []
    quadrants = 1

    for observation, action in pairs:
        day = int(observation.get("day", 0))
        hour = int(observation.get("hour", 0))
        farms = observation.get("farms") or []
        farm = farms[player] if player < len(farms) else {}
        hands_by_day[day] = max(hands_by_day.get(day, 0), len(farm.get("hands") or []))
        quadrants = max(quadrants, len(farm.get("unlocked_quadrants") or ["NW"]))

        unit_actions = [action.get("farmer") or ["PASS"]] + list(action.get("hands") or [])
        if len(farmer_ops) < 120:
            farmer_ops.append((action.get("farmer") or ["PASS"])[0])
        for unit_action in unit_actions:
            if not isinstance(unit_action, list) or not unit_action:
                continue
            op = unit_action[0]
            if op == "PLANT" and len(unit_action) > 1 and unit_action[1] in CROPS:
                crops[unit_action[1]] += 1
                plant_hours[hour] += 1
            elif op == "PLACE" and len(unit_action) > 1 and unit_action[1] in ANIMALS:
                animals[unit_action[1]] += 1

        ledger = imitation.MarketLedger.from_observation(
            observation,
            shed=replay_imitation.premarket_shed(observation, action, player))
        for order in (action.get("market") or [])[:10]:
            orders += 1
            committed = replay_imitation.canonical_market_action(order, ledger)
            if committed is None:
                wasted += 1
                continue
            op = committed[0]
            if op == "HIRE":
                hires += 1
            elif op == "BUY_LAND":
                land_days.append(day)
            elif op == "SELL" and len(committed) > 1:
                item = committed[1]
                sold[item] += int(committed[2]) if len(committed) > 2 else 1
                first_sale_day.setdefault(item, day)
            ledger.apply(committed)

    return {
        "crops": crops, "animals": animals, "plant_hours": plant_hours,
        "first_sale_day": first_sale_day, "sold": sold, "land_days": land_days,
        "hires": hires, "orders": orders, "wasted": wasted,
        "hands_by_day": hands_by_day, "farmer_ops": farmer_ops,
        "quadrants": quadrants,
    }


def mine(replays, players=(0, 1)):
    """Aggregate strategy statistics across replays into medians and IQRs."""
    per_crop = collections.defaultdict(list)
    per_animal = collections.defaultdict(list)
    per_first_sale = collections.defaultdict(list)
    per_sold = collections.defaultdict(list)
    hands_by_day = collections.defaultdict(list)
    plant_hours = collections.Counter()
    land_day_lists, hire_counts, quadrant_counts = [], [], []
    signatures = collections.Counter()
    orders = wasted = 0

    for replay in replays:
        for player in players:
            stats = _episode_stats(replay, player)
            if not stats["orders"] and not stats["crops"] and not stats["animals"]:
                continue
            for crop in CROPS:
                per_crop[crop].append(stats["crops"].get(crop, 0))
            for animal in ANIMALS:
                per_animal[animal].append(stats["animals"].get(animal, 0))
            for item, day in stats["first_sale_day"].items():
                per_first_sale[item].append(day)
            for item, count in stats["sold"].items():
                per_sold[item].append(count)
            for day, count in stats["hands_by_day"].items():
                hands_by_day[day].append(count)
            plant_hours.update(stats["plant_hours"])
            land_day_lists.append(stats["land_days"])
            hire_counts.append(stats["hires"])
            quadrant_counts.append(stats["quadrants"])
            signatures[json.dumps(stats["farmer_ops"])] += 1
            orders += stats["orders"]
            wasted += stats["wasted"]

    max_land = max((len(days) for days in land_day_lists), default=0)
    land_days = {
        f"purchase_{index + 1}": _summary([days[index] for days in land_day_lists if len(days) > index])
        for index in range(max_land)
    }
    player_episodes = sum(signatures.values())
    return {
        "player_episodes": player_episodes,
        "crop_tile_counts": {crop: _summary(per_crop[crop]) for crop in CROPS},
        "animal_targets": {animal: _summary(per_animal[animal]) for animal in ANIMALS},
        "first_sale_day": {item: _summary(days) for item, days in sorted(per_first_sale.items())},
        "units_sold": {item: _summary(counts) for item, counts in sorted(per_sold.items())},
        "hand_ramp": {str(day): _summary(counts) for day, counts in sorted(hands_by_day.items())},
        "land_purchases": land_days,
        "quadrants": _summary(quadrant_counts),
        "hires": _summary(hire_counts),
        "plant_hours": dict(sorted(plant_hours.items())),
        "market_orders": {"total": orders, "wasted": wasted,
                          "wasted_fraction": (wasted / orders) if orders else 0.0},
        # One signature shared by many player-episodes is the homogeneity
        # finding: the field is running a single notebook.
        "distinct_opening_signatures": len(signatures),
        "largest_signature_share": (max(signatures.values()) / player_episodes) if player_episodes else 0.0,
    }


def cluster_by_signature(replays):
    """Group player-episodes by their opening farmer-action sequence.

    "Top N by final bank" cannot answer whether the leaderboard holds N
    strategies or one lucky notebook -- different seeds give one program
    different tapes and different banks.  The opening signature can: it is
    the first 120 farmer ops, which are seed-insensitive for a deterministic
    opener.  Reported per signature: which teams emit it, how many
    player-episodes, and the median final bank, so a rare-but-better strategy
    is visible next to the crowd.
    """
    clusters = collections.defaultdict(
        lambda: {"teams": collections.Counter(), "banks": [], "knobs": None})
    for replay in replays:
        names = ((replay.get("info") or {}).get("TeamNames")) or ["?", "?"]
        rewards = replay.get("rewards") or [0, 0]
        for player in (0, 1):
            stats = _episode_stats(replay, player)
            if not stats["orders"]:
                continue
            key = json.dumps(stats["farmer_ops"])
            entry = clusters[key]
            entry["teams"][names[player]] += 1
            entry["banks"].append(float(rewards[player] or 0))
            if entry["knobs"] is None:
                entry["knobs"] = {
                    "quadrants": stats["quadrants"],
                    "land_days": stats["land_days"],
                    "cows": stats["animals"].get("COW", 0),
                    "sheep": stats["animals"].get("SHEEP", 0),
                    "strawberry_plantings": stats["crops"].get("STRAWBERRY", 0),
                    "melon_plantings": stats["crops"].get("MELON", 0),
                    "wheat_plantings": stats["crops"].get("WHEAT", 0),
                }
    out = []
    for index, entry in enumerate(sorted(clusters.values(),
                                         key=lambda e: -len(e["banks"]))):
        out.append({
            "signature": index,
            "player_episodes": len(entry["banks"]),
            "teams": dict(entry["teams"].most_common()),
            "median_bank": float(np.median(entry["banks"])),
            "knobs": entry["knobs"],
        })
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description="Mine field strategy from official replays.")
    parser.add_argument("--source", required=True, help="replay .json or archive .zip")
    parser.add_argument("--limit", type=int, default=60, help="max episodes to read")
    parser.add_argument("--clusters", action="store_true",
                        help="also group player-episodes by opening signature")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    replays = []
    for replay in replay_imitation.iter_replays(args.source):
        replays.append(replay)
        if len(replays) >= args.limit:
            break
    mined = mine(replays)
    mined["episodes_read"] = len(replays)
    if args.clusters:
        mined["clusters"] = cluster_by_signature(replays)
        print(f"{'sig':>3} {'eps':>4} {'median bank':>12}  {'q':>1} "
              f"{'cow':>3} {'shp':>3} {'straw':>5} {'mel':>4} {'wht':>4}  teams")
        for entry in mined["clusters"]:
            knobs = entry["knobs"] or {}
            teams = ", ".join(list(entry["teams"])[:4])
            more = len(entry["teams"]) - 4
            print(f"{entry['signature']:>3} {entry['player_episodes']:>4} "
                  f"{entry['median_bank']:>12,.0f}  {knobs.get('quadrants', 0):>1} "
                  f"{knobs.get('cows', 0):>3} {knobs.get('sheep', 0):>3} "
                  f"{knobs.get('strawberry_plantings', 0):>5} "
                  f"{knobs.get('melon_plantings', 0):>4} "
                  f"{knobs.get('wheat_plantings', 0):>4}  {teams}"
                  + (f" +{more}" if more > 0 else ""))
        print()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(mined, indent=2, sort_keys=True))
    print(json.dumps({key: mined[key] for key in (
        "episodes_read", "player_episodes", "distinct_opening_signatures",
        "largest_signature_share", "market_orders")}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
