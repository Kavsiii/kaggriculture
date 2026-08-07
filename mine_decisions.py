"""Does the cohort's strategy react to state, or is it a fixed schedule?

Every constant they use has been copied and tested and none survived. The
remaining possibility is that their knobs are a *schedule* -- buy land day 7,
hold 42 strawberry tiles -- and a schedule assumes the state trajectory it was
tuned on. Ours differs, so the same number lands in a different situation.

If that is the story, their decisions vary with cash / free tiles / prices at
a given day, and copying the value alone was always going to fail. If it is
not, their decisions are constant once you know the day, the state-keyed
tables collapse to the constants we already rejected, and this line of work
is closed.

That is one measurement, and it gates everything after it:

  overall     spread of a decision across all player-episode-days
  within day  spread once the day is known
  within key  spread once the day AND one state bucket are known

A decision with `within day` already ~0 is a schedule. A decision where
`within key` is materially below `within day` is reacting to that state.

Decisions are aggregated per day (they are day-scale choices), against the
state as observed at that day's first step.

    python mine_decisions.py --cohort episodes/top25 --limit 120
"""
from __future__ import annotations

import argparse
import collections
import json
import statistics

import imitation
import mine_conditional
import replay_imitation

PRODUCTS = ("STRAWBERRY", "MELON", "WOOL", "MILK", "FERTILIZER", "WHEAT")
BASE = {"WHEAT": 25, "STRAWBERRY": 120, "MELON": 250, "MILK": 160,
        "WOOL": 200, "FERTILIZER": 100}

# decision -> the one extra state key it is tested against, beyond day.
KEYS = {
    "hire": "cash",
    "buy_land": "cash",
    "buy_animal": "cash",
    "buy_wheat": "cash",
    "plant_STRAWBERRY": "free_tiles",
    "plant_MELON": "free_tiles",
    "plant_WHEAT": "free_tiles",
    "sell_STRAWBERRY": "price_STRAWBERRY",
    "sell_MELON": "price_MELON",
    "sell_WOOL": "price_WOOL",
    "sell_MILK": "price_MILK",
    "sell_WHEAT": "price_WHEAT",
    "buy_seed": "cash",
}

# Second pass: the state each decision most plausibly reacts to, rather than
# the one it was first tested against. A negative result is only worth
# reporting once the obvious keys have been tried.
ALT_KEYS = {
    "hire": "hands",
    "buy_land": "day",
    "buy_animal": "herd",
    "buy_wheat": "unfed",
    "buy_seed": "free_tiles",
    "plant_STRAWBERRY": "have_STRAWBERRY",
    "plant_MELON": "have_MELON",
    "plant_WHEAT": "have_WHEAT",
    "sell_STRAWBERRY": "shed_STRAWBERRY",
    "sell_MELON": "shed_MELON",
    "sell_WOOL": "shed_WOOL",
    "sell_MILK": "shed_MILK",
    "sell_WHEAT": "shed_WHEAT",
}


def _day_rows(pairs, player):
    """One row per day: the decisions taken, and the state they were taken in."""
    rows = {}
    for obs, action in pairs:
        day = int(obs.get("day", 0))
        farm = (obs.get("farms") or [{}, {}])[player]
        prices = ((obs.get("market") or {}).get("prices") or {})

        if day not in rows:
            crops, animals, _ = mine_conditional._standing(farm)
            unfed = sum(1 for row in farm.get("tiles") or []
                        for tile in row
                        if isinstance(tile, dict) and tile.get("animal")
                        and not tile.get("fed_today"))
            free = sum(1 for row in farm.get("tiles") or []
                       for tile in row if tile is None)
            opp = (obs.get("farms") or [{}, {}])[1 - player]
            rows[day] = {
                "day": day,
                "cash": float(farm.get("money", 0)),
                "free_tiles": free,
                "opp_cash": float((opp or {}).get("money", 0)),
                **{f"price_{p}": float(prices.get(p, 0)) / BASE[p] for p in PRODUCTS},
                **{f"have_{c}": crops.get(c, 0) for c in ("STRAWBERRY", "MELON", "WHEAT")},
                **{f"shed_{p}": int(((obs.get("private") or {}).get("shed") or {}).get(p, 0))
                   for p in PRODUCTS},
                "hands": len(farm.get("hands") or []),
                "herd": sum(animals.values()),
                "unfed": unfed,
                **{k: 0 for k in KEYS},
            }
        row = rows[day]

        for unit_action in ([action.get("farmer") or ["PASS"]]
                            + list(action.get("hands") or [])):
            if (isinstance(unit_action, list) and len(unit_action) > 1
                    and unit_action[0] == "PLANT"):
                key = f"plant_{unit_action[1]}"
                if key in row:
                    row[key] += 1

        ledger = imitation.MarketLedger.from_observation(
            obs, shed=replay_imitation.premarket_shed(obs, action, player))
        for order in (action.get("market") or [])[:10]:
            committed = replay_imitation.canonical_market_action(order, ledger)
            if committed is None:
                continue
            op = committed[0]
            n = int(committed[2]) if len(committed) > 2 else 1
            if op == "HIRE":
                row["hire"] += 1
            elif op == "BUY_LAND":
                row["buy_land"] += 1
            elif op == "BUY_ANIMAL":
                row["buy_animal"] += n
            elif op == "BUY_SEED":
                row["buy_seed"] += n
            elif op == "BUY_PRODUCT" and committed[1] == "WHEAT":
                row["buy_wheat"] += n
            elif op == "SELL" and f"sell_{committed[1]}" in row:
                row[f"sell_{committed[1]}"] += n
            ledger.apply(committed)
    return list(rows.values())


def _bucket(value, edges):
    for i, edge in enumerate(edges):
        if value <= edge:
            return i
    return len(edges)


def decompose(rows, keys=KEYS):
    """Spread of each decision overall, given day, and given day + one key."""
    out = {}
    for decision, key in keys.items():
        values = [r[decision] for r in rows]
        if not any(values):
            continue
        quartiles = statistics.quantiles([r[key] for r in rows], n=4)

        by_day = collections.defaultdict(list)
        by_key = collections.defaultdict(list)
        for row in rows:
            by_day[row["day"]].append(row[decision])
            by_key[(row["day"], _bucket(row[key], quartiles))].append(row[decision])

        def spread(groups):
            sds = [statistics.pstdev(v) for v in groups.values() if len(v) > 1]
            return statistics.fmean(sds) if sds else 0.0

        overall = statistics.pstdev(values)
        within_day = spread(by_day)
        within_key = spread(by_key)
        out[decision] = {
            "key": key,
            "mean": statistics.fmean(values),
            "overall_sd": overall,
            "within_day_sd": within_day,
            "within_key_sd": within_key,
            # How much of the day-conditioned spread the state key removes.
            "explained_by_key": (1 - within_key / within_day) if within_day else 0.0,
            "n": len(values),
        }
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", default="episodes/top25")
    parser.add_argument("--limit", type=int, default=120)
    parser.add_argument("--out", default="runs/decision_variance.json")
    args = parser.parse_args(argv)

    rows, seen = [], 0
    for replay in replay_imitation.iter_replays(args.cohort):
        for player in (0, 1):
            pairs = list(replay_imitation.aligned_decisions(replay, player))
            if pairs:
                rows.extend(_day_rows(pairs, player))
                seen += 1
        if seen >= args.limit:
            break

    result = decompose(rows)
    alt = decompose(rows, ALT_KEYS)
    for decision, r in alt.items():
        best = max(result.get(decision, r), r,
                   key=lambda x: x["explained_by_key"])
        result[decision] = best
    print(f"{seen} player-episodes, {len(rows)} player-days\n")
    print(f"{'decision':<18}{'key':<16}{'mean':>8}{'sd all':>9}"
          f"{'sd|day':>9}{'sd|day,key':>12}{'explained':>11}")
    for decision, r in sorted(result.items(),
                              key=lambda kv: -kv[1]["explained_by_key"]):
        print(f"  {decision:<16}{r['key']:<16}{r['mean']:>8.2f}"
              f"{r['overall_sd']:>9.2f}{r['within_day_sd']:>9.2f}"
              f"{r['within_key_sd']:>12.2f}{100 * r['explained_by_key']:>10.1f}%")

    with open(args.out, "w") as fh:
        json.dump(result, fh, indent=1)
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
