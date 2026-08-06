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


def _engine_refresh_animal(animal, placed_day, fed, cared, unfed, bonus, yield_units, day):
    farm = ref._new_farm(10, 3000)
    tile = ref._new_animal(animal, placed_day)
    tile["fed_today"] = fed
    tile["cared_today"] = cared
    tile["consecutive_unfed"] = unfed
    tile["pending_care_bonus"] = bonus
    tile["yield_units"] = yield_units
    farm["tiles"][0][0] = tile
    ref._daily_refresh_animals(farm, day)
    return farm["tiles"][0][0]


@pytest.mark.parametrize("animal", ["GOOSE", "COW", "SHEEP"])
def test_animal_daily_refresh_matches_engine(animal):
    """End-of-day animal update must match the engine: production schedule,
    care-bonus payout (+1/day, engine value), escape after 2 unfed days."""
    for age in range(0, 14):
        for fed in (False, True):
            for cared in (False, True):
                for unfed in (0, 1):
                    for bonus in (0, 2):
                        want = _engine_refresh_animal(
                            animal, 0, fed, cared, unfed, bonus, 0, age)
                        got = fastsim.refresh_animal(
                            animal, 0, fed, cared, unfed, bonus, 0, age)
                        escaped = "animal" not in want
                        assert (got["kind"] != "ANIMAL") == escaped, (
                            f"{animal} age={age} fed={fed} unfed={unfed}: "
                            f"escape mismatch")
                        if not escaped:
                            for f in ("yield_units", "consecutive_unfed",
                                      "pending_care_bonus", "fertilizer_available"):
                                assert got[f] == want[f], (
                                    f"{animal} age={age} fed={fed} cared={cared} "
                                    f"unfed={unfed} bonus={bonus}: {f} "
                                    f"{got[f]} != {want[f]}")


import copy
import random


def _fresh_state(seed):
    """A mid-game farm/private pair with plants, animals, weeds and stock."""
    rng = random.Random(seed)
    farm = ref._new_farm(10, 3000)
    private = ref._new_private()
    for _ in range(12):
        x, y = rng.randrange(5), rng.randrange(5)
        farm["tiles"][y][x] = ref._new_plant(
            rng.choice(["WHEAT", "MELON", "STRAWBERRY"]), rng.randrange(0, 8), 24)
    for _ in range(4):
        x, y = rng.randrange(5), rng.randrange(5)
        farm["tiles"][y][x] = ref._new_animal(rng.choice(["COW", "SHEEP"]), 0)
    private["shed"].update({"WHEAT": 20, "FERTILIZER": 5, "COW": 1})
    private["seeds"].update({"WHEAT": 5, "MELON": 3})
    private["inventories"][0] = {"WHEAT": 4, "FERTILIZER": 2, "COW": 1}
    farm["farmer"] = [rng.randrange(5), rng.randrange(5)]
    return farm, private


ACTIONS = [["NORTH"], ["SOUTH"], ["EAST"], ["WEST"], ["PASS"], ["WATER"],
           ["HARVEST"], ["FERTILIZE"], ["DIG"], ["FEED"], ["CARE"],
           ["COLLECT_FERTILIZER"], ["BUILD_PASTURE"], ["BUILD_COOP"],
           ["PLANT", "WHEAT"], ["PLANT", "MELON"], ["PICKUP", "WHEAT", 3],
           ["PLACE", "COW"], ["DROP"]]


@pytest.mark.parametrize("action", ACTIONS, ids=lambda a: "_".join(map(str, a)))
def test_unit_action_matches_engine(action):
    """Every unit op must leave farm+private identical to the engine's result."""
    for seed in range(6):
        f_ref, p_ref = _fresh_state(seed)
        f_fast, p_fast = copy.deepcopy(f_ref), copy.deepcopy(p_ref)
        ref._apply_unit_action(f_ref, p_ref, 0, action, 10, 5, 24, 100)
        fastsim.apply_unit_action(f_fast, p_fast, 0, action, 10, 5, 24, 100)
        assert f_fast == f_ref, f"{action} seed={seed}: farm diverged"
        assert p_fast == p_ref, f"{action} seed={seed}: private diverged"
