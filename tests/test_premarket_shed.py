"""The market sees the shed *after* this turn's unit actions, not before.

`interpreter` applies every farmer/hand action and only then runs the market
queue (`kaggriculture.py:912-918`), so a unit that DROPs its load on a
shed-access tile has already deposited it when that same turn's SELL is
quoted.

Pricing a replay against the *observed* shed instead reports those legal
sales as orders that committed nothing.  That is not a rounding error on
agents that haul: measured on episode 90615567, it halved both top agents'
recorded sales (THUNDER's melon 54 -> 144, wool 74 -> 146, strawberry
221 -> 289) and left their reconstructed income $56k short of their actual
bank.  It also produced the "the field wastes 16.9% of its market orders"
finding, which was mostly this bug.
"""
import pytest

import imitation
import replay_imitation


SHED_ACCESS = (4, 4)   # inner-corner tile beside the shed on a 10x10 board
FAR_FROM_SHED = (0, 0)


def _observation(shed, inventories, positions):
    """Minimal observation with one farmer and len(positions)-1 hands."""
    return {
        "player": 0,
        "day": 12,
        "hour": 10,
        "market": {"prices": {"MELON": 200, "WHEAT": 40},
                   "inventory": {"MELON": 10000, "WHEAT": 10000}},
        "farms": [{"money": 5000.0,
                   "farmer": list(positions[0]),
                   "hands": [list(p) for p in positions[1:]],
                   "hires_today": 0,
                   "unlocked_quadrants": ["NW"],
                   "tiles": [[None] * 10 for _ in range(10)]}],
        "private": {"shed": dict(shed),
                    "seeds": {},
                    "inventories": [dict(i) for i in inventories]},
    }


def _action(unit_actions, market):
    return {"farmer": unit_actions[0], "hands": list(unit_actions[1:]),
            "market": market}


def test_same_turn_drop_funds_that_turns_sell():
    obs = _observation(shed={"MELON": 0},
                       inventories=[{}, {"MELON": 8}],
                       positions=[FAR_FROM_SHED, SHED_ACCESS])
    action = _action([["PASS"], ["DROP"]], [["SELL", "MELON", 8]])

    shed = replay_imitation.premarket_shed(obs, action, player=0)
    assert shed["MELON"] == 8

    ledger = imitation.MarketLedger.from_observation(obs, shed=shed)
    assert replay_imitation.canonical_market_action(
        ["SELL", "MELON", 8], ledger) == ["SELL", "MELON", 8]


def test_observed_shed_would_erase_that_sale():
    """The regression this guards must stay visible."""
    obs = _observation(shed={"MELON": 0},
                       inventories=[{}, {"MELON": 8}],
                       positions=[FAR_FROM_SHED, SHED_ACCESS])

    stale = imitation.MarketLedger.from_observation(obs)  # observation's shed
    assert replay_imitation.canonical_market_action(
        ["SELL", "MELON", 8], stale) is None


def test_drop_away_from_the_shed_is_a_no_op():
    obs = _observation(shed={"MELON": 0},
                       inventories=[{"MELON": 8}],
                       positions=[FAR_FROM_SHED])
    action = _action([["DROP"]], [])

    assert replay_imitation.premarket_shed(obs, action, player=0)["MELON"] == 0


def test_drop_is_capped_by_the_shed_capacity():
    """Overflow is silently discarded, so it must not appear as sellable."""
    obs = _observation(shed={"WHEAT": 96},
                       inventories=[{"MELON": 8}],
                       positions=[SHED_ACCESS])
    action = _action([["DROP"]], [])

    shed = replay_imitation.premarket_shed(obs, action, player=0)
    assert shed["MELON"] == 4
    assert sum(shed.values()) == replay_imitation.SHED_CAPACITY


def test_same_turn_pickup_removes_stock_before_the_market_runs():
    obs = _observation(shed={"WHEAT": 16},
                       inventories=[{}],
                       positions=[SHED_ACCESS])
    action = _action([["PICKUP", "WHEAT", 8]], [])

    assert replay_imitation.premarket_shed(obs, action, player=0)["WHEAT"] == 8


@pytest.mark.parametrize("carried", [{"MELON": 3, "WHEAT": 2}, {}])
def test_drop_deposits_every_carried_item(carried):
    obs = _observation(shed={}, inventories=[carried], positions=[SHED_ACCESS])
    action = _action([["DROP"]], [])

    shed = replay_imitation.premarket_shed(obs, action, player=0)
    for item, count in carried.items():
        assert shed[item] == count
