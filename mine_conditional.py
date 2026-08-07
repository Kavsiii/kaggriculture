"""What the top cohort does *at a given state*, against what we do there.

Every earlier comparison in this repo was a total: how many actions, how much
waste, how many tiles. Those are now measured and mostly settled -- we issue
the same number of unit-actions as the field and waste less of them, and still
bank ~20% less. What is left is *which* action, and *when*.

So this module reports state-conditioned statistics rather than episode totals:

  revenue      realised $ per product, and the average price each sale got.
               Units sold is not revenue: wool floors at 60 units and milk at
               77, so the 169 wool we sell earns barely more than the 74 the
               field sells. Volume without price is the trap.
  day_curve    money, standing tiles per crop, live animals and hired hands,
               sampled once per day. Stocks, not flows -- `strategy_mine`
               counts PLANT actions, and crops get replanted.
  op_by_phase  action mix inside day buckets, so "they PICKUP more" can be
               resolved into *when* they pick up.
  crop_age     what happens to a crop at each age, i.e. harvest timing against
               the engine's yield cap.
  routing      moves spent per productive action, and the run-length of
               consecutive moves, which is how a routing difference shows up
               in an action stream we cannot instrument directly.

Both sides go through one function over ``(observation, action)`` pairs:
ours from ``audit.Probe``, theirs from
``replay_imitation.aligned_decisions``.

    python mine_conditional.py --cohort episodes/top25 --agent main.py \\
        --seeds 201-220 --out runs/topN_conditional.json

Caveat on price attribution: the engine commits market orders unit by unit and
refreshes the price between units (`kaggriculture.py:522`, `:605`), so a large
single order realises slightly less than `units x quoted price`. The quoted
price is the observation's, which is exact for the first unit of an order and
an upper bound afterwards. It is the same bound on both sides.
"""
from __future__ import annotations

import argparse
import collections
import json
import statistics

import audit
import imitation
import replay_imitation

MOVES = frozenset(("NORTH", "SOUTH", "EAST", "WEST"))
IDLE = MOVES | {"PASS"}
CROPS = tuple(imitation.CROPS)
ANIMALS = tuple(imitation.ANIMALS)
PRODUCTS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON",
            "EGG", "MILK", "WOOL", "FERTILIZER")
PHASES = ((0, 5), (5, 10), (10, 15), (15, 20), (20, 25), (25, 30))

# Mirrors of the engine's cost tables (`kaggriculture.py:11-22`, `:84-87`), so
# a replay's spending can be priced without re-simulating it.
SEED_COST = {"WHEAT": 10, "CARROT": 20, "TOMATO": 50,
             "STRAWBERRY": 100, "MELON": 80}
ANIMAL_COST = {"GOOSE": 300, "COW": 400, "SHEEP": 500}
LAND_PRICES = (1000, 2000, 4000)
HIRE_MULT = 1


def _fib(n):
    """Engine indexing: _fib(0)=1, _fib(1)=1, _fib(2)=2, _fib(3)=3, ..."""
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _phase(day):
    for low, high in PHASES:
        if low <= day < high:
            return f"d{low:02d}-{high - 1:02d}"
    return f"d{PHASES[-1][0]:02d}+"


def _standing(farm):
    """Simultaneous crop tiles, live animals and pastures on one farm."""
    crops = collections.Counter()
    animals = collections.Counter()
    pastures = 0
    for row in farm.get("tiles") or []:
        for tile in row:
            if not isinstance(tile, dict):
                continue
            if tile.get("kind") == "PLANT" and tile.get("crop"):
                crops[tile["crop"]] += 1
            elif tile.get("kind") == "PASTURE":
                pastures += 1
                animal = tile.get("animal")
                if isinstance(animal, dict) and animal.get("kind"):
                    animals[animal["kind"]] += 1
                elif isinstance(animal, str):
                    animals[animal] += 1
    return crops, animals, pastures


def profile(pairs, player):
    """State-conditioned profile of one player-episode."""
    revenue = collections.Counter()
    units = collections.Counter()
    bought = collections.Counter()
    price_at_sale = collections.defaultdict(list)
    spend = collections.Counter()
    quadrants_bought = 0
    hires_today = 0
    last_day = -1
    op_by_phase = collections.defaultdict(collections.Counter)
    crop_age_op = collections.defaultdict(collections.Counter)
    day_curve = {}
    move_runs = []
    runs_in_progress = {}
    productive = moves = idle = 0

    for obs, action in pairs:
        day = int(obs.get("day", 0))
        farm = (obs.get("farms") or [{}, {}])[player]
        prices = ((obs.get("market") or {}).get("prices") or {})
        phase = _phase(day)
        # The observation is the pre-action state, so its own `hires_today`
        # is the exact fib index for this turn's first HIRE; extra HIRE
        # orders inside one turn are counted on top of it.
        hires_today = int(farm.get("hires_today", 0))

        crops, animals, pastures = _standing(farm)
        day_curve[day] = {
            "money": float(farm.get("money", 0)),
            "hands": len(farm.get("hands") or []),
            "quadrants": len(farm.get("unlocked_quadrants") or ["NW"]),
            "pastures": pastures,
            "tiles": {crop: crops.get(crop, 0) for crop in CROPS},
            "animals": {animal: animals.get(animal, 0) for animal in ANIMALS},
            "prices": {item: float(prices.get(item, 0)) for item in PRODUCTS},
        }

        # Crop age -> what the tile's owner did this step, keyed by the tile a
        # unit is standing on. Only ops that name a tile are attributable.
        # Positions are [x, y] and tiles index tiles[y][x]
        # (`kaggriculture.py:131`, `:306`), so the key is (x, y).
        tile_crop = {}
        for y, row in enumerate(farm.get("tiles") or []):
            for x, tile in enumerate(row):
                if isinstance(tile, dict) and tile.get("kind") == "PLANT" and tile.get("crop"):
                    tile_crop[(x, y)] = (tile["crop"],
                                         day - int(tile.get("planted_day", day)))

        positions = [farm.get("farmer")] + [h for h in (farm.get("hands") or [])]
        for index, unit_action in enumerate(audit._unit_actions(action)):
            if not isinstance(unit_action, list) or not unit_action:
                unit_action = ["PASS"]
            op = unit_action[0]
            op_by_phase[phase][op] += 1
            if op in MOVES:
                moves += 1
                runs_in_progress[index] = runs_in_progress.get(index, 0) + 1
            else:
                run = runs_in_progress.pop(index, 0)
                if op != "PASS":
                    productive += 1
                    if run:
                        move_runs.append(run)
                else:
                    idle += 1
            if op in ("HARVEST", "WATER", "FERTILIZE") and index < len(positions):
                pos = positions[index]
                if isinstance(pos, list) and len(pos) == 2:
                    entry = tile_crop.get((pos[0], pos[1]))
                    if entry:
                        crop, age = entry
                        crop_age_op[crop][(op, max(0, min(age, 20)))] += 1

        ledger = imitation.MarketLedger.from_observation(
            obs, shed=replay_imitation.premarket_shed(obs, action, player))
        for order in (action.get("market") or [])[:10]:
            committed = replay_imitation.canonical_market_action(order, ledger)
            if committed is None:
                continue
            op = committed[0]
            if op == "SELL" and len(committed) > 1:
                item = committed[1]
                count = int(committed[2]) if len(committed) > 2 else 1
                price = float(prices.get(item, 0))
                revenue[item] += count * price
                units[item] += count
                price_at_sale[item].append(price)
            elif op == "BUY_PRODUCT" and len(committed) > 1:
                # Wheat bought for feed is a real cost, and a large one: the
                # top cohort's gross wheat "revenue" is almost exactly
                # cancelled by its wheat purchases. Netting them is what stops
                # churn reading as income.
                item = committed[1]
                count = int(committed[2]) if len(committed) > 2 else 1
                spend[f"BUY_{item}"] += count * float(prices.get(item, 0))
                bought[item] += count
            elif op == "BUY_SEED" and len(committed) > 1:
                count = int(committed[2]) if len(committed) > 2 else 1
                spend["SEEDS"] += count * SEED_COST.get(committed[1], 0)
            elif op == "BUY_ANIMAL" and len(committed) > 1:
                count = int(committed[2]) if len(committed) > 2 else 1
                spend["ANIMALS"] += count * ANIMAL_COST.get(committed[1], 0)
            elif op == "BUY_LAND":
                spend["LAND"] += LAND_PRICES[min(quadrants_bought,
                                                 len(LAND_PRICES) - 1)]
                quadrants_bought += 1
            elif op == "HIRE":
                spend["HIRES"] += HIRE_MULT * _fib(hires_today)
                hires_today += 1
            ledger.apply(committed)

    total = productive + moves + idle
    return {
        "revenue": dict(revenue),
        "units_sold": dict(units),
        "units_bought": dict(bought),
        "spend": dict(spend),
        "net_revenue": {item: revenue[item] - spend.get(f"BUY_{item}", 0.0)
                        for item in PRODUCTS},
        "mean_sale_price": {item: statistics.fmean(v)
                            for item, v in price_at_sale.items()},
        "spend_orders": dict(spend),
        "day_curve": day_curve,
        "op_by_phase": {phase: dict(counter)
                        for phase, counter in op_by_phase.items()},
        "crop_age_op": {crop: {f"{op}@{age}": n for (op, age), n in counter.items()}
                        for crop, counter in crop_age_op.items()},
        "unit_actions": total,
        "productive": productive,
        "moves": moves,
        "idle": idle,
        "moves_per_productive": moves / productive if productive else 0.0,
        "mean_move_run": statistics.fmean(move_runs) if move_runs else 0.0,
    }


def _median_of(records, path, default=0.0):
    values = []
    for record in records:
        node = record
        for key in path:
            node = node.get(key, {}) if isinstance(node, dict) else {}
        if isinstance(node, (int, float)):
            values.append(float(node))
    return statistics.median(values) if values else default


def aggregate(records):
    """Medians across player-episodes, in the units the report prints."""
    if not records:
        return {}
    total_actions = sum(r["unit_actions"] for r in records) or 1
    ops = collections.Counter()
    phases = collections.defaultdict(collections.Counter)
    for record in records:
        for phase, counter in record["op_by_phase"].items():
            phases[phase].update(counter)
            ops.update(counter)

    days = sorted({int(d) for r in records for d in r["day_curve"]})
    curve = {}
    for day in days:
        entries = [r["day_curve"][day] for r in records
                   if day in r["day_curve"]]
        if not entries:
            entries = [r["day_curve"][str(day)] for r in records
                       if str(day) in r["day_curve"]]
        if not entries:
            continue
        curve[day] = {
            "money": statistics.median(e["money"] for e in entries),
            "hands": statistics.median(e["hands"] for e in entries),
            "quadrants": statistics.median(e["quadrants"] for e in entries),
            "tiles": {crop: statistics.median(e["tiles"].get(crop, 0)
                                              for e in entries)
                      for crop in CROPS},
            "animals": {animal: statistics.median(e["animals"].get(animal, 0)
                                                  for e in entries)
                        for animal in ANIMALS},
            "prices": {item: statistics.median(e["prices"].get(item, 0)
                                               for e in entries)
                       for item in PRODUCTS},
        }

    return {
        "player_episodes": len(records),
        "revenue": {item: statistics.median(r["revenue"].get(item, 0)
                                            for r in records)
                    for item in PRODUCTS},
        "net_revenue": {item: statistics.median(r["net_revenue"].get(item, 0)
                                                for r in records)
                        for item in PRODUCTS},
        "units_sold": {item: statistics.median(r["units_sold"].get(item, 0)
                                               for r in records)
                       for item in PRODUCTS},
        "units_bought": {item: statistics.median(r["units_bought"].get(item, 0)
                                                 for r in records)
                         for item in PRODUCTS},
        "spend": {key: statistics.median(r["spend"].get(key, 0)
                                         for r in records)
                  for key in sorted({k for r in records for k in r["spend"]})},
        "mean_sale_price": {item: statistics.median(
            [r["mean_sale_price"][item] for r in records
             if item in r["mean_sale_price"]] or [0])
            for item in PRODUCTS},
        "op_mix_pct": {op: 100.0 * n / total_actions
                       for op, n in ops.most_common()},
        "op_by_phase_pct": {
            phase: {op: 100.0 * n / (sum(counter.values()) or 1)
                    for op, n in counter.most_common()}
            for phase, counter in sorted(phases.items())},
        "day_curve": curve,
        "unit_actions": statistics.median(r["unit_actions"] for r in records),
        "productive_pct": 100.0 * sum(r["productive"] for r in records) / total_actions,
        "idle_pct": 100.0 * sum(r["idle"] for r in records) / total_actions,
        "moves_per_productive": statistics.median(
            r["moves_per_productive"] for r in records),
        "mean_move_run": statistics.median(r["mean_move_run"] for r in records),
    }


def cohort_records(source, limit=None, min_reward=0):
    """Profiles for both players of every replay under `source`."""
    records, banks = [], []
    for replay in replay_imitation.iter_replays(source):
        rewards = replay.get("rewards") or [0, 0]
        for player in (0, 1):
            if float(rewards[player] or 0) < min_reward:
                continue
            pairs = list(replay_imitation.aligned_decisions(replay, player))
            if not pairs:
                continue
            records.append(profile(pairs, player))
            banks.append(float(rewards[player]))
        if limit and len(records) >= limit:
            break
    return records, banks


def our_records(agent_path, seeds):
    import fastsim
    import importlib.util
    spec = importlib.util.spec_from_file_location("ours", agent_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    records, banks = [], []
    for seed in seeds:
        probe = audit.Probe(module.agent)
        result = fastsim.run_episode(probe, module.agent, seed)
        records.append(profile(probe.pairs, 0))
        banks.append(float(result[0]))
    return records, banks


def _print_report(ours, theirs, our_banks, their_banks):
    print(f"{'':<14}{'OURS':>14}{'COHORT':>14}{'delta':>12}")
    print(f"{'bank (median)':<14}{statistics.median(our_banks):>14,.0f}"
          f"{statistics.median(their_banks):>14,.0f}"
          f"{statistics.median(our_banks) - statistics.median(their_banks):>+12,.0f}")

    print("\nNET REVENUE BY PRODUCT (median $, sales minus purchases of the "
          "same good)")
    print(f"  {'product':<12}{'ours $':>10}{'their $':>10}{'delta':>10}"
          f"{'ours u':>8}{'their u':>8}{'o bought':>9}{'t bought':>9}"
          f"{'o $/u':>7}{'t $/u':>7}")
    for item in PRODUCTS:
        ra, rb = ours["net_revenue"][item], theirs["net_revenue"][item]
        if not (ra or rb):
            continue
        print(f"  {item:<12}{ra:>10,.0f}{rb:>10,.0f}{ra - rb:>+10,.0f}"
              f"{ours['units_sold'][item]:>8.0f}{theirs['units_sold'][item]:>8.0f}"
              f"{ours['units_bought'][item]:>9.0f}{theirs['units_bought'][item]:>9.0f}"
              f"{ours['mean_sale_price'][item]:>7.0f}"
              f"{theirs['mean_sale_price'][item]:>7.0f}")
    net_a, net_b = (sum(ours["net_revenue"].values()),
                    sum(theirs["net_revenue"].values()))
    print(f"  {'NET SALES':<12}{net_a:>10,.0f}{net_b:>10,.0f}{net_a - net_b:>+10,.0f}")

    print("\nSPENDING (median $ per player-episode)")
    for key in sorted(set(ours["spend"]) | set(theirs["spend"])):
        if key.startswith("BUY_"):
            continue  # already netted into the product rows above
        a, b = ours["spend"].get(key, 0), theirs["spend"].get(key, 0)
        print(f"  {key:<12}{a:>10,.0f}{b:>10,.0f}{a - b:>+10,.0f}")
    cost_a = sum(v for k, v in ours["spend"].items() if not k.startswith("BUY_"))
    cost_b = sum(v for k, v in theirs["spend"].items() if not k.startswith("BUY_"))
    print(f"  {'TOTAL COST':<12}{cost_a:>10,.0f}{cost_b:>10,.0f}{cost_a - cost_b:>+10,.0f}")
    print(f"  {'NET - COST':<12}{net_a - cost_a:>10,.0f}{net_b - cost_b:>10,.0f}"
          f"{(net_a - cost_a) - (net_b - cost_b):>+10,.0f}")

    print("\nACTION MIX (% of unit-actions, largest gaps first)")
    ops = sorted(set(ours["op_mix_pct"]) | set(theirs["op_mix_pct"]),
                 key=lambda o: -abs(ours["op_mix_pct"].get(o, 0)
                                    - theirs["op_mix_pct"].get(o, 0)))
    for op in ops[:12]:
        a, b = ours["op_mix_pct"].get(op, 0), theirs["op_mix_pct"].get(op, 0)
        print(f"  {op:<20}{a:>8.2f}{b:>8.2f}{a - b:>+8.2f}")

    print("\nROUTING")
    for key in ("unit_actions", "productive_pct", "idle_pct",
                "moves_per_productive", "mean_move_run"):
        print(f"  {key:<24}{ours[key]:>10.2f}{theirs[key]:>10.2f}"
              f"{ours[key] - theirs[key]:>+10.2f}")

    print("\nSTANDING TILES / HERD / CASH BY DAY (median)")
    print(f"  {'day':>3} {'money(o)':>9}{'money(t)':>9} {'straw o/t':>10}"
          f"{'melon o/t':>10}{'wheat o/t':>10}{'cow o/t':>8}{'sheep o/t':>9}"
          f"{'hands o/t':>10}")
    for day in sorted(set(ours["day_curve"]) & set(theirs["day_curve"])):
        a, b = ours["day_curve"][day], theirs["day_curve"][day]
        print(f"  {day:>3} {a['money']:>9,.0f}{b['money']:>9,.0f}"
              f"{a['tiles']['STRAWBERRY']:>5.0f}/{b['tiles']['STRAWBERRY']:<4.0f}"
              f"{a['tiles']['MELON']:>5.0f}/{b['tiles']['MELON']:<4.0f}"
              f"{a['tiles']['WHEAT']:>5.0f}/{b['tiles']['WHEAT']:<4.0f}"
              f"{a['animals']['COW']:>4.0f}/{b['animals']['COW']:<3.0f}"
              f"{a['animals']['SHEEP']:>4.0f}/{b['animals']['SHEEP']:<4.0f}"
              f"{a['hands']:>5.0f}/{b['hands']:<4.0f}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", default="episodes/top25")
    parser.add_argument("--agent", default="main.py")
    parser.add_argument("--seeds", default="201-220")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--min-reward", type=float, default=0.0,
                        help="skip player-episodes below this final bank")
    parser.add_argument("--out", default="runs/topN_conditional.json")
    args = parser.parse_args(argv)

    low, high = (int(x) for x in args.seeds.split("-"))
    our_recs, our_banks = our_records(args.agent, range(low, high + 1))
    their_recs, their_banks = cohort_records(
        args.cohort, args.limit or None, args.min_reward)

    ours, theirs = aggregate(our_recs), aggregate(their_recs)
    _print_report(ours, theirs, our_banks, their_banks)

    with open(args.out, "w") as fh:
        json.dump({"ours": ours, "cohort": theirs,
                   "our_banks": our_banks, "cohort_banks": their_banks},
                  fh, indent=1, sort_keys=True, default=float)
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
