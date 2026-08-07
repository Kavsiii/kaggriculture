"""Where an episode leaks value, measured the same way for us and the field.

The core is a pure function over a stream of ``(observation, action)`` pairs,
so our own agent and the field's recorded episodes go through identical code.
Ours comes from ``Probe``; the field's comes straight from
``replay_imitation.aligned_decisions`` over the archive -- never from
re-simulating a tape, because a tape replayed against a novel opponent
desynchronises and its silently-dropped illegal actions would masquerade as
the field's waste.

Only counters derivable from observations and emitted actions live here.
Anything needing the executor's internal job list (was a unit idle while
eligible for a pending job?) is not observable for the field and would be a
false comparison, so it is deliberately absent.
"""
from __future__ import annotations

import collections

import replay_imitation


MOVES = frozenset(("NORTH", "SOUTH", "EAST", "WEST"))
IDLE = MOVES | {"PASS"}
SHED_CAP = 100
PRODUCTS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON",
            "EGG", "MILK", "WOOL", "FERTILIZER")


def _farm(obs, player):
    farms = obs.get("farms") or []
    return farms[player] if player < len(farms) else {}


def _tiles(obs, player):
    return _farm(obs, player).get("tiles") or []


def _unit_actions(action):
    return [action.get("farmer") or ["PASS"]] + list(action.get("hands") or [])


def audit_stream(pairs, player=0):
    """Counters over an ordered stream of ``(observation, action)`` pairs.

    ``pairs`` must be in engine step order and belong to one player. Returns
    a flat dict; rates are left to :func:`summarise` so raw counts stay
    auditable.
    """
    ops = collections.Counter()
    counters = collections.Counter()
    previous = None
    last_obs = None

    for obs, action in pairs:
        hour = int(obs.get("hour", 0))

        for unit_action in _unit_actions(action):
            if not isinstance(unit_action, list) or not unit_action:
                unit_action = ["PASS"]
            op = unit_action[0]
            ops[op] += 1
            counters["unit_actions"] += 1
            if op not in IDLE:
                counters["productive"] += 1
            if op in MOVES:
                counters["moving"] += 1
            if op == "PASS":
                counters["pass"] += 1
            # A seed starts at consecutive_unwatered=1 and the end-of-day
            # refresh runs on that same step, so an hour-23 plant is weeded
            # before it can ever be watered.
            if op == "PLANT" and hour == 23:
                counters["hour23_plantings"] += 1

        # Against the shed the market will actually see, not the observed one:
        # unit actions run first, so a same-turn DROP funds that turn's SELL
        # (`kaggriculture.py:912-918`). Clamping against the observed shed
        # reported the cohort's legal hauling sales as wasted orders and
        # understated their sales volume by roughly half.
        ledger = replay_imitation.imitation.MarketLedger.from_observation(
            obs, shed=replay_imitation.premarket_shed(obs, action, player))
        for order in (action.get("market") or [])[:10]:
            counters["market_orders"] += 1
            committed = replay_imitation.canonical_market_action(order, ledger)
            if committed is None:
                counters["market_orders_wasted"] += 1
                continue
            if len(order) > 2 and len(committed) > 2 and committed[2] < order[2]:
                counters["market_orders_partial"] += 1
            ledger.apply(committed)

        private = obs.get("private") or {}
        shed = private.get("shed") or {}
        if sum(shed.values()) >= SHED_CAP:
            counters["shed_at_cap_steps"] += 1

        # A crop that turned into a weed was left to die.
        if previous is not None:
            before, now = _tiles(previous, player), _tiles(obs, player)
            for y in range(min(len(before), len(now))):
                row_b, row_n = before[y], now[y]
                for x in range(min(len(row_b), len(row_n))):
                    a, b = row_b[x], row_n[x]
                    if isinstance(a, dict) and isinstance(b, dict):
                        if a.get("kind") == "PLANT" and b.get("kind") == "WEED":
                            counters["crop_died_unwatered"] += 1
                        if a.get("animal") and not b.get("animal") and b.get("kind") in ("PASTURE", "COOP"):
                            counters["animal_lost"] += 1
            # The care bonus only banks on a day the animal was also fed.
            if hour == 0:
                for row in _tiles(previous, player):
                    for tile in row:
                        if isinstance(tile, dict) and tile.get("animal"):
                            if tile.get("cared_today") and not tile.get("fed_today"):
                                counters["care_voided"] += 1

        previous = obs
        last_obs = obs

    counters.update(_final_state(last_obs, player))
    counters["ops"] = dict(ops)
    return dict(counters)


def _final_state(obs, player):
    """End-of-season leaks: anything not converted to cash scores $0."""
    if obs is None:
        return {}
    out = collections.Counter()
    prices = ((obs.get("market") or {}).get("prices") or {})
    for row in _tiles(obs, player):
        for tile in row:
            if not isinstance(tile, dict):
                continue
            if tile.get("yield_units", 0) > 0:
                out["unharvested_yield_final"] += int(tile["yield_units"])
            if tile.get("kind") in ("PASTURE", "COOP") and not tile.get("animal"):
                out["pastures_empty_final"] += 1
    private = obs.get("private") or {}
    shed = private.get("shed") or {}
    carried = collections.Counter()
    for inventory in private.get("inventories") or []:
        carried.update({k: v for k, v in (inventory or {}).items()})
    value = 0.0
    for item in PRODUCTS:
        units = int(shed.get(item, 0)) + int(carried.get(item, 0))
        value += units * float(prices.get(item, 0))
    out["unsold_value_final"] = int(value)
    out["seeds_unplanted_final"] = int(sum((private.get("seeds") or {}).values()))
    return out


class Probe:
    """Wraps an agent, capturing the ``(observation, action)`` pairs it saw."""

    def __init__(self, agent):
        self.agent = agent
        self.pairs = []

    def __call__(self, obs):
        action = self.agent(obs)
        self.pairs.append((obs, action))
        return action

    def audit(self, player=0):
        return audit_stream(self.pairs, player)


def summarise(records):
    """Aggregate per-episode counter dicts into rates and prevalence."""
    if not records:
        return {}
    total_actions = sum(r.get("unit_actions", 0) for r in records) or 1
    keys = {k for r in records for k in r if k != "ops"}
    out = {}
    for key in sorted(keys):
        values = [r.get(key, 0) for r in records]
        out[key] = {
            "total": sum(values),
            "mean": sum(values) / len(records),
            "per_1k_actions": 1000.0 * sum(values) / total_actions,
            "episodes_affected": sum(1 for v in values if v),
        }
    ops = collections.Counter()
    for record in records:
        ops.update(record.get("ops") or {})
    out["op_mix"] = {op: 100.0 * n / total_actions for op, n in ops.most_common()}
    out["episodes"] = len(records)
    return out
