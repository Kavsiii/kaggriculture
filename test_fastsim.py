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


# --- Supplementary coverage -------------------------------------------------
#
# _fresh_state (above) places the farmer at random.randrange(5) in both axes,
# so it can only ever land on the shed-adjacent tile (4,4) among the four —
# and no seed in 0-5 does. That leaves PICKUP, DROP, and PLACE's shed-drop
# path exercising nothing but their early no-op returns. It also never seeds
# a bare (unoccupied) COOP/PASTURE, never sets fertilizer_available=True on
# an animal tile, and its two WHEAT seeds both have planted_day > day (i.e.
# negative age), so the WATER yield bonus window is never entered either.
# These tests target exactly those gaps, still diffing fastsim against the
# reference engine rather than asserting hand-computed numbers.


@pytest.mark.parametrize("action,shed,inv,shed_capacity", [
    (["PICKUP", "WHEAT", 3], {"WHEAT": 20, "FERTILIZER": 5}, {"WHEAT": 4, "FERTILIZER": 2}, 100),
    (["PICKUP", "WHEAT", 50], {"WHEAT": 20, "FERTILIZER": 5}, {"WHEAT": 4, "FERTILIZER": 2}, 100),
    (["DROP"], {"WHEAT": 20, "FERTILIZER": 5}, {"WHEAT": 4, "FERTILIZER": 2}, 100),
    (["PLACE", "WHEAT", 3], {"WHEAT": 20, "FERTILIZER": 5}, {"WHEAT": 4, "FERTILIZER": 2}, 100),
    (["DROP"], {"WHEAT": 96, "FERTILIZER": 2}, {"WHEAT": 4, "FERTILIZER": 2}, 100),
    (["PLACE", "WHEAT", 4], {"WHEAT": 97, "FERTILIZER": 2}, {"WHEAT": 4}, 100),
    (["DROP"], {"WHEAT": 20, "FERTILIZER": 5}, {"WHEAT": 4, "FERTILIZER": 2}, 5),
    (["PLACE", "WHEAT", 3], {"WHEAT": 20, "FERTILIZER": 5}, {"WHEAT": 4, "FERTILIZER": 2}, 5),
], ids=["pickup", "pickup_clamped", "drop", "place_shed",
        "drop_near_cap", "place_near_cap", "drop_over_cap", "place_over_cap"])
def test_shed_ops_at_shed_tile_matches_engine(action, shed, inv, shed_capacity):
    """PICKUP/DROP/PLACE-into-shed require standing on a shed-adjacent tile;
    (4,4) is the only one _fresh_state can ever land on, and it never does.
    Exercises item transfer and the shed_capacity overflow boundary."""
    f_ref = ref._new_farm(10, 3000)
    p_ref = ref._new_private()
    f_ref["farmer"] = [4, 4]
    p_ref["shed"].update(shed)
    p_ref["inventories"][0] = dict(inv)
    f_fast, p_fast = copy.deepcopy(f_ref), copy.deepcopy(p_ref)
    ref._apply_unit_action(f_ref, p_ref, 0, action, 10, 5, 24, shed_capacity)
    fastsim.apply_unit_action(f_fast, p_fast, 0, action, 10, 5, 24, shed_capacity)
    assert f_fast == f_ref, f"{action} shed={shed} cap={shed_capacity}: farm diverged"
    assert p_fast == p_ref, f"{action} shed={shed} cap={shed_capacity}: private diverged"


@pytest.mark.parametrize("structure,animal,count", [
    ("PASTURE", "COW", 1),
    ("PASTURE", "COW", 0),
    ("COOP", "GOOSE", 1),
    ("PASTURE", "SHEEP", 1),
], ids=["cow_on_pasture", "cow_on_pasture_no_inventory", "goose_on_coop", "sheep_on_pasture"])
def test_place_animal_on_bare_structure_matches_engine(structure, animal, count):
    """PLACE's animal-placement branch (as opposed to its shed-drop branch)
    only fires on a bare, unoccupied COOP/PASTURE; _fresh_state only ever
    seeds already-occupied animal tiles, so this branch is otherwise dead."""
    f_ref = ref._new_farm(10, 3000)
    p_ref = ref._new_private()
    f_ref["farmer"] = [2, 2]
    f_ref["tiles"][2][2] = {"kind": structure}
    if count:
        p_ref["inventories"][0] = {animal: count}
    f_fast, p_fast = copy.deepcopy(f_ref), copy.deepcopy(p_ref)
    action = ["PLACE", animal]
    ref._apply_unit_action(f_ref, p_ref, 0, action, 10, 5, 24, 100)
    fastsim.apply_unit_action(f_fast, p_fast, 0, action, 10, 5, 24, 100)
    assert f_fast == f_ref, f"PLACE {animal} on {structure} count={count}: farm diverged"
    assert p_fast == p_ref, f"PLACE {animal} on {structure} count={count}: private diverged"


@pytest.mark.parametrize("available", [True, False])
def test_collect_fertilizer_matches_engine(available):
    """COLLECT_FERTILIZER only does something when fertilizer_available=True.
    _new_animal always starts it False, and _fresh_state never runs a daily
    refresh to flip it, so the fixture's COLLECT_FERTILIZER case is a no-op
    in all 6 seeds regardless of farmer position."""
    f_ref = ref._new_farm(10, 3000)
    p_ref = ref._new_private()
    f_ref["farmer"] = [2, 2]
    tile = ref._new_animal("COW", 0)
    tile["fertilizer_available"] = available
    f_ref["tiles"][2][2] = tile
    f_fast, p_fast = copy.deepcopy(f_ref), copy.deepcopy(p_ref)
    action = ["COLLECT_FERTILIZER"]
    ref._apply_unit_action(f_ref, p_ref, 0, action, 10, 5, 24, 100)
    fastsim.apply_unit_action(f_fast, p_fast, 0, action, 10, 5, 24, 100)
    assert f_fast == f_ref, f"COLLECT_FERTILIZER available={available}: farm diverged"
    assert p_fast == p_ref, f"COLLECT_FERTILIZER available={available}: private diverged"


@pytest.mark.parametrize("planted_day,fert_until,start_yield", [
    (10 - 2, -1, 1),   # age=2 == window_start for WHEAT(myd=4): in window, unfertilized -> +1
    (10 - 4, -1, 1),   # age=4 == myd: still in window (inclusive) -> +1
    (10 - 2, 10, 1),   # in window, fertilized_until_day >= day -> +2
    (10 - 2, 10, 5),   # in window, fertilized, near max=6 -> bonus clipped by cap
    (10 - 1, -1, 1),   # age=1 < window_start=2: below window -> no bonus
    (10 - 5, -1, 1),   # age=5 > myd=4: above window -> no bonus
], ids=["in_window_start_unfert", "in_window_end_unfert", "in_window_fert",
        "in_window_fert_capped", "below_window", "above_window"])
def test_water_bonus_window_matches_engine(planted_day, fert_until, start_yield):
    """WATER's yield bonus only applies for
    (myd+1)//2 <= age <= myd, and is +2 (vs +1) when fertilized_until_day >=
    day, capped at CROPS[crop]['max']. _fresh_state's two WHEAT seeds both
    have planted_day > day (negative age), so this is otherwise never hit."""
    day = 10
    f_ref = ref._new_farm(10, 3000)
    p_ref = ref._new_private()
    f_ref["farmer"] = [2, 2]
    tile = ref._new_plant("WHEAT", planted_day, 24)
    tile["yield_units"] = start_yield
    tile["fertilized_until_day"] = fert_until
    f_ref["tiles"][2][2] = tile
    f_fast, p_fast = copy.deepcopy(f_ref), copy.deepcopy(p_ref)
    action = ["WATER"]
    ref._apply_unit_action(f_ref, p_ref, 0, action, 10, day, 24, 100)
    fastsim.apply_unit_action(f_fast, p_fast, 0, action, 10, day, 24, 100)
    assert f_fast == f_ref, (
        f"WATER planted_day={planted_day} fert_until={fert_until} "
        f"start_yield={start_yield}: farm diverged")
    assert p_fast == p_ref, (
        f"WATER planted_day={planted_day} fert_until={fert_until} "
        f"start_yield={start_yield}: private diverged")
