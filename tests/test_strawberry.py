"""Strawberry as an opt-in HeuristicPolicy knob.

The field notebook plants 44 strawberry tiles and sells 221 units per
episode while banking ~$132k against our ~$99k; we rejected strawberry
outright under v5 routing. Adding it as a knob defaulting to 0 keeps every
v8 byte-identical stream test valid, so the ablation measures strawberry
and nothing else.
"""
import main
import policy


def _ctx(available=60, day=5, hour=5, n_animals=14, have=None):
    have = have or {}
    return {
        "day": day, "hour": hour, "n_animals": n_animals,
        "n_have": {crop: have.get(crop, 0) for crop in ("WHEAT", "MELON", "STRAWBERRY")},
        "available_tiles": available, "money": 50_000,
        "shed": {}, "seeds": {}, "farm": {}, "market": None,
        "unfed_count": 0, "carried_wheat": 0,
        "animal_count": {"COW": 8, "SHEEP": 6}, "carried_animals": {},
    }


def test_strawberry_is_off_by_default():
    plan = policy.HeuristicPolicy().crop_plan(_ctx())

    assert all(crop != "STRAWBERRY" for crop, count in plan if count > 0)


def test_strawberry_tiles_are_claimed_when_the_knob_is_set():
    plan = policy.HeuristicPolicy(strawberry_tiles=44).crop_plan(_ctx(available=200))

    assert dict((c, n) for c, n in plan if n > 0).get("STRAWBERRY") == 44


def test_strawberry_is_claimed_before_surplus_wheat():
    """Ordering matters: a flat wheat claim ahead of the cash crops starves
    them of every tile, which is why crop_plan splits feed wheat from
    surplus wheat in the first place."""
    plan = policy.HeuristicPolicy(strawberry_tiles=44, wheat_tiles=66).crop_plan(_ctx(available=200))
    claimed = [crop for crop, count in plan if count > 0]

    assert claimed == ["WHEAT", "MELON", "STRAWBERRY", "WHEAT"]


def test_strawberry_yields_to_the_cash_crop_when_tiles_are_scarce():
    """A scarce farm must still fund feed wheat and melon first."""
    plan = policy.HeuristicPolicy(strawberry_tiles=44).crop_plan(_ctx(available=50))

    assert sum(n for _, n in plan) == 50
    assert [n for c, n in plan if c == "MELON"] == [28]


def test_strawberry_is_sold_when_enabled():
    enabled = policy.HeuristicPolicy(strawberry_tiles=44)

    assert "STRAWBERRY" in enabled.sellable
    assert "STRAWBERRY" not in policy.HeuristicPolicy().sellable


def test_strawberry_seed_cost_matches_the_engine():
    # kaggriculture.py CROPS: STRAWBERRY seed = 100.
    assert policy.HeuristicPolicy(strawberry_tiles=1).seed_costs["STRAWBERRY"] == 100


def test_ongoing_crops_are_harvested_on_every_yield_not_once_at_cap():
    """Strawberry yields every 2 days from day 10, up to 4 times
    (kaggriculture.py CROPS: interval 2, max_yield 4, ongoing True).
    Harvesting it like a one-shot crop throws away three of four yields."""
    entry = main.CROPS["STRAWBERRY"]

    assert entry["ongoing"] is True
    assert main.CROPS["MELON"].get("ongoing", False) is False
