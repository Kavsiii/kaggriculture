"""Differential tests: fastsim must match the reference engine exactly.

The reference engine is the oracle. Every test here compares fastsim against
kaggle_environments rather than against hand-computed expectations, because the
engine is the source of truth for this competition (organizers confirmed this).
"""
import pytest

from kaggle_environments.envs.kaggriculture import kaggriculture as ref

import fastsim


ITEMS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON",
         "EGG", "MILK", "WOOL", "FERTILIZER"]


def _engine_refresh_plant(crop, planted_day, watered, unwatered, fert_until, day):
    """Run ONE plant through the engine's end-of-day refresh, return its tile."""
    farm = ref._new_farm(10, 3000)
    tile = ref._new_plant(crop, planted_day, 24)
    tile["watered_today"] = watered
    tile["consecutive_unwatered"] = unwatered
    tile["fertilized_until_day"] = fert_until
    farm["tiles"][0][0] = tile
    ref._daily_refresh_plants(farm, day, 24)
    return farm["tiles"][0][0]


@pytest.mark.parametrize("crop", ["WHEAT", "MELON", "TOMATO", "STRAWBERRY", "CARROT"])
def test_plant_daily_refresh_matches_engine(crop):
    """End-of-day plant update must match the engine for every reachable state.

    This is the mechanic that has burned us twice: a fresh unwatered seed weeds
    the same night, and melon's yield stops rising before its documented
    max_yield_day. Both must fall out of the port, not be special-cased.
    """
    for age in range(0, 18):
        for watered in (False, True):
            for unwatered in (0, 1):
                for fert in (-1, 99):
                    planted_day, day = 0, age
                    want = _engine_refresh_plant(
                        crop, planted_day, watered, unwatered, fert, day)
                    got = fastsim.refresh_plant(
                        crop, planted_day, watered, unwatered, fert, day,
                        yield_units=(0 if ref.CROPS[crop]["ongoing"] else 1))
                    want_kind = want.get("kind")
                    assert got["kind"] == want_kind, (
                        f"{crop} age={age} watered={watered} cu={unwatered} "
                        f"fert={fert}: kind {got['kind']} != {want_kind}")
                    if want_kind == "PLANT":
                        for f in ("yield_units", "consecutive_unwatered", "watered_today"):
                            assert got[f] == want[f], (
                                f"{crop} age={age} watered={watered} cu={unwatered} "
                                f"fert={fert}: {f} {got[f]} != {want[f]}")


@pytest.mark.parametrize("item", ITEMS)
def test_price_matches_engine_across_inventory_range(item):
    """fastsim.price must equal the engine's market_price at every inventory
    level a real episode can reach — both the scarcity and glut sides, and the
    $1 floor."""
    for inv in (0, 5000, 9000, 9999, 10000, 10001, 11000, 15000, 30000):
        assert fastsim.price(item, inv) == ref.market_price(item, inv), (
            f"{item} @ inv={inv}: fastsim={fastsim.price(item, inv)} "
            f"engine={ref.market_price(item, inv)}"
        )
