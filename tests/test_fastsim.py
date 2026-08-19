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


def test_market_processing_matches_engine_for_concurrent_sells():
    """Both players selling the same product must interleave one unit at a time,
    with the price re-quoted from the shared inventory after each pair."""
    import types

    def build():
        farms = [ref._new_farm(10, 3000) for _ in range(2)]
        privates = [ref._new_private() for _ in range(2)]
        for p in privates:
            p["shed"].update({"MELON": 30, "WHEAT": 40})
        market = ref._new_market()
        return farms, privates, market

    queues = [[["SELL", "MELON", 25], ["BUY_PRODUCT", "WHEAT", 5]],
              [["SELL", "MELON", 20], ["HIRE"]]]

    # reference path
    f_ref, p_ref, m_ref = build()
    state = [types.SimpleNamespace(
        observation=types.SimpleNamespace(private=p_ref[i], player=i),
        action={"market": queues[i]}) for i in range(2)]
    state[0].observation.farms = f_ref
    state[0].observation.market = m_ref
    env = types.SimpleNamespace(configuration={
        "boardSize": 10, "maxMarketOrdersPerTurn": 10,
        "farmHandCostMult": 1, "shedCapacity": 100})
    ref._process_market(state, env)

    # fastsim path
    f_fast, p_fast, m_fast = build()
    fastsim.process_market(f_fast, p_fast, m_fast, queues)

    for i in range(2):
        assert f_fast[i]["money"] == f_ref[i]["money"], f"player {i} money"
        assert p_fast[i]["shed"] == p_ref[i]["shed"], f"player {i} shed"
        assert len(f_fast[i]["hands"]) == len(f_ref[i]["hands"]), f"player {i} hands"
    assert m_fast["inventory"] == m_ref["inventory"]
    assert m_fast["prices"] == m_ref["prices"]


def _run_market_both(build, queues, board_size=10, max_orders=10, hire_mult=1,
                     shed_capacity=100):
    """Run `queues` through both the engine and fastsim from fresh, identical
    state. `build()` must return a fresh (farms, privates, market) triple each
    call (it is invoked twice: once per path)."""
    import types

    f_ref, p_ref, m_ref = build()
    state = [types.SimpleNamespace(
        observation=types.SimpleNamespace(private=p_ref[i], player=i),
        action={"market": queues[i]}) for i in range(len(queues))]
    state[0].observation.farms = f_ref
    state[0].observation.market = m_ref
    env = types.SimpleNamespace(configuration={
        "boardSize": board_size, "maxMarketOrdersPerTurn": max_orders,
        "farmHandCostMult": hire_mult, "shedCapacity": shed_capacity})
    ref._process_market(state, env)

    f_fast, p_fast, m_fast = build()
    fastsim.process_market(f_fast, p_fast, m_fast, queues, max_orders=max_orders,
                           hire_mult=hire_mult, shed_capacity=shed_capacity,
                           board_size=board_size)
    return (f_ref, p_ref, m_ref), (f_fast, p_fast, m_fast)


def test_buy_product_refused_at_shed_capacity():
    """BUY_PRODUCT must stop landing units once the shed hits shedCapacity;
    the refusal aborts the rest of that order rather than skipping one unit.
    Shed starts at 8/10 capacity, order asks for 5 WHEAT -> only 2 can land."""
    def build():
        farms = [ref._new_farm(10, 3000) for _ in range(2)]
        privates = [ref._new_private() for _ in range(2)]
        privates[0]["shed"]["WHEAT"] = 8
        market = ref._new_market()
        return farms, privates, market

    queues = [[["BUY_PRODUCT", "WHEAT", 5]], []]
    (f_ref, p_ref, m_ref), (f_fast, p_fast, m_fast) = _run_market_both(
        build, queues, shed_capacity=10)

    # Prove the refusal path actually fired in the reference run (not vacuous):
    # only 2 of the 5 requested units should have landed.
    assert sum(p_ref[0]["shed"].values()) == 10, "fixture must hit shed capacity"
    assert p_ref[0]["shed"]["WHEAT"] == 10, "fixture must stop short of 5 requested"

    assert f_fast[0]["money"] == f_ref[0]["money"]
    assert p_fast[0]["shed"] == p_ref[0]["shed"]
    assert m_fast["inventory"] == m_ref["inventory"]


def test_sell_at_price_floor_does_not_add_market_inventory():
    """A sale priced at the $1 floor must not increase market inventory
    (only sales above the floor do). TOMATO inventory 10550 prices at exactly
    $1; selling 3 units there must move money but leave inventory untouched."""
    floor_inv = 10550
    assert ref.market_price("TOMATO", floor_inv) == 1, "fixture must sit at floor"

    def build():
        farms = [ref._new_farm(10, 3000) for _ in range(2)]
        privates = [ref._new_private() for _ in range(2)]
        privates[0]["shed"]["TOMATO"] = 5
        market = ref._new_market()
        market["inventory"]["TOMATO"] = floor_inv
        return farms, privates, market

    queues = [[["SELL", "TOMATO", 3]], []]
    (f_ref, p_ref, m_ref), (f_fast, p_fast, m_fast) = _run_market_both(build, queues)

    # Prove the floor path actually fired: money moved (sale happened) but
    # inventory did not (floor-price sales are excluded from supply).
    assert f_ref[0]["money"] == 3000 + 3, "fixture must actually sell at floor"
    assert m_ref["inventory"]["TOMATO"] == floor_inv, "fixture must not grow inventory"

    assert f_fast[0]["money"] == f_ref[0]["money"]
    assert p_fast[0]["shed"] == p_ref[0]["shed"]
    assert m_fast["inventory"] == m_ref["inventory"]


def test_buy_seed_refused_when_out_of_money():
    """BUY_SEED must stop once money runs out. Money=25, WHEAT seed=10,
    order asks for 5 -> only 2 can be bought (20 spent), the 3rd is refused
    with 5 left (< 10 needed)."""
    def build():
        farms = [ref._new_farm(10, 3000) for _ in range(2)]
        farms[0]["money"] = 25.0
        privates = [ref._new_private() for _ in range(2)]
        market = ref._new_market()
        return farms, privates, market

    queues = [[["BUY_SEED", "WHEAT", 5]], []]
    (f_ref, p_ref, m_ref), (f_fast, p_fast, m_fast) = _run_market_both(build, queues)

    # Prove the insufficient-funds path actually fired: only 2 of 5 bought.
    assert f_ref[0]["money"] == 5.0, "fixture must run out of money mid-order"
    assert p_ref[0]["seeds"]["WHEAT"] == 2, "fixture must stop short of 5 requested"

    assert f_fast[0]["money"] == f_ref[0]["money"]
    assert p_fast[0]["seeds"] == p_ref[0]["seeds"]


def test_hire_cost_follows_fibonacci_progression():
    """The n-th hire this turn costs hire_mult * fib(n_already_today), fib
    starting 1,1,2,3,5. Three HIRE orders at mult=100 with money=350: hire 1
    costs 100 (fib(0)=1), hire 2 costs 100 (fib(1)=1) leaving 150, hire 3
    would cost 200 (fib(2)=2) and must be refused."""
    def build():
        farms = [ref._new_farm(10, 3000) for _ in range(2)]
        farms[0]["money"] = 350.0
        privates = [ref._new_private() for _ in range(2)]
        market = ref._new_market()
        return farms, privates, market

    queues = [[["HIRE"], ["HIRE"], ["HIRE"]], []]
    (f_ref, p_ref, m_ref), (f_fast, p_fast, m_fast) = _run_market_both(
        build, queues, hire_mult=100)

    # Prove the fibonacci progression (not a flat or linear cost) actually
    # fired: exactly 2 hires succeed, leaving $150 (100 + 100 spent).
    assert f_ref[0]["hires_today"] == 2, "fixture must exercise partial hiring"
    assert f_ref[0]["money"] == 150.0, "fixture must reflect fib(0)+fib(1) cost"

    assert f_fast[0]["money"] == f_ref[0]["money"]
    assert f_fast[0]["hires_today"] == f_ref[0]["hires_today"]
    assert len(f_fast[0]["hands"]) == len(f_ref[0]["hands"])


def test_town_consume_matches_engine():
    """Shops tick every 4 steps; the town centre ticks every 24 at a flat rate.

    Engine 1.32.5 deleted TOWN_CENTER_DEMAND_SCHEDULE and moved the default
    townCenterSellInterval from 12 to 24, so a duplicated shop instance is now
    the only way town demand escalates. Both intervals are exercised here so a
    future default change fails loudly instead of silently.
    """
    import types
    for step in (0, 4, 12, 24, 240, 480, 700):
        for shops in ([], ["BAKERY"], ["YARN_STORE", "PIZZA_SHOP"],
                      ["BAKERY", "BAKERY"]):
            m_ref = ref._new_market()
            m_fast = ref._new_market()
            town = {"unlocked_shops": list(shops)}
            state = [types.SimpleNamespace(
                observation=types.SimpleNamespace(market=m_ref, town=town))]
            state[0].observation.farms = []
            env = types.SimpleNamespace(configuration={
                "townShopSellInterval": 4, "townCenterSellInterval": 24,
                "turnsPerDay": 24})
            ref._town_consume(env, state, step)
            fastsim.town_consume(m_fast, shops, step, step // 24,
                                 shop_interval=4, center_interval=24)
            assert m_fast["inventory"] == m_ref["inventory"], (
                f"step={step} shops={shops}")


def test_weed_spawn_matches_engine_for_same_seed():
    """End-of-day weed spawning must reproduce the engine's RNG stream."""
    for seed in (0, 1, 532644006):
        for day in (0, 3, 17):
            f_ref = ref._new_farm(10, 3000)
            f_fast = ref._new_farm(10, 3000)
            rng = __import__("random").Random((seed * 1_000_003) ^ day)
            ref._spawn_weeds(f_ref, 10, 0.005, rng)
            fastsim.spawn_weeds(f_fast, 10, 0.005, seed, day)
            assert f_fast["tiles"] == f_ref["tiles"], f"seed={seed} day={day}"


def _build_end_of_day_fixture(seed):
    """Two farms with plants, animals, and a near-full shed (95/100), so the
    daily refresh, weed spawn, and shed-drop-overflow-discard paths all fire."""
    rng = random.Random(seed)
    farms = [ref._new_farm(10, 3000) for _ in range(2)]
    privates = [ref._new_private() for _ in range(2)]
    for farm, private in zip(farms, privates):
        for _ in range(6):
            x, y = rng.randrange(5), rng.randrange(5)
            farm["tiles"][y][x] = ref._new_plant(
                rng.choice(["WHEAT", "MELON", "STRAWBERRY"]), rng.randrange(0, 8), 24)
        for _ in range(3):
            x, y = rng.randrange(5), rng.randrange(5)
            farm["tiles"][y][x] = ref._new_animal(rng.choice(["COW", "SHEEP"]), 0)
        # Shed sits at 95/100: the next drop must partially land, then discard
        # the rest, proving the overflow-discard branch actually fires.
        private["shed"]["WHEAT"] = 95
        private["inventories"][0] = {"WHEAT": 20, "FERTILIZER": 5}
    town = {"unlocked_shops": []}
    return farms, privates, town


def test_end_of_day_matches_engine():
    """Full end-of-day pass: plant/animal refresh, weed spawn from a single
    shared RNG stream across both players (not per-player RNGs -- see the
    note above spawn_weeds), shed-drop overflow discard, and the periodic
    shop-unlock draw (townShopUnlockInterval=3, so next_day in {3, 9} fires
    it and next_day=10 does not)."""
    import types

    for seed in (0, 1, 532644006):
        for day in (2, 8, 9):  # next_day = 3, 9, 10
            farms_ref, privates_ref, town_ref = _build_end_of_day_fixture(seed)
            farms_fast = copy.deepcopy(farms_ref)
            privates_fast = copy.deepcopy(privates_ref)
            town_fast = copy.deepcopy(town_ref)

            state = [types.SimpleNamespace(observation=types.SimpleNamespace(
                private=privates_ref[i])) for i in range(2)]
            state[0].observation.farms = farms_ref
            state[0].observation.town = town_ref
            env = types.SimpleNamespace(
                configuration={"boardSize": 10, "turnsPerDay": 24,
                               "weedSpawnChance": 0.005, "shedCapacity": 100,
                               "townShopUnlockInterval": 3},
                info={"seed": seed})
            ref._end_of_day(state, env, day)

            fastsim.end_of_day(farms_fast, privates_fast, town_fast, day, seed)

            # Prove the overflow-discard path actually fired in the reference
            # run: only 5 of 20 WHEAT could land (100-95), FERTILIZER is
            # dropped entirely, and both are gone from the inventory.
            assert privates_ref[0]["shed"]["WHEAT"] == 100, (
                "fixture must hit shed capacity")
            assert privates_ref[0]["shed"]["FERTILIZER"] == 0, (
                "fixture must discard the fertilizer overflow")
            assert privates_ref[0]["inventories"] == [{}], (
                "fixture must clear the inventory regardless of overflow")

            assert farms_fast == farms_ref, f"seed={seed} day={day}: farms diverged"
            assert privates_fast == privates_ref, (
                f"seed={seed} day={day}: privates diverged")
            assert town_fast == town_ref, f"seed={seed} day={day}: town diverged"


def test_shop_unlock_draws_with_replacement_and_caps_at_eight():
    """Engine 1.32.7 draws shop unlocks WITH replacement, capped at 8 instances.

    Two things the old unique-shop draw could not do: unlock a duplicate (which
    then consumes twice per tick) and stop unlocking while shops remain unseen.
    Both are checked against the reference engine, and the fixture asserts a
    duplicate really appears so the test cannot pass vacuously.
    """
    import types

    saw_duplicate = False
    for seed in (0, 1, 7, 532644006):
        for day in (2, 8, 14, 20, 26):  # next_day = 3, 9, 15, 21, 27
            town_ref = {"unlocked_shops": []}
            # Walk the whole season so duplicates and the cap both accumulate.
            for d in range(day + 1):
                if (d + 1) % 3:
                    continue
                farms = [ref._new_farm(10, 3000) for _ in range(2)]
                privates = [ref._new_private() for _ in range(2)]
                state = [types.SimpleNamespace(observation=types.SimpleNamespace(
                    private=privates[i])) for i in range(2)]
                state[0].observation.farms = farms
                state[0].observation.town = town_ref
                env = types.SimpleNamespace(
                    configuration={"boardSize": 10, "turnsPerDay": 24,
                                   "weedSpawnChance": 0.005, "shedCapacity": 100,
                                   "townShopUnlockInterval": 3},
                    info={"seed": seed})
                town_fast = copy.deepcopy(town_ref)
                ref._end_of_day(state, env, d)
                fastsim.end_of_day([ref._new_farm(10, 3000) for _ in range(2)],
                                   [ref._new_private() for _ in range(2)],
                                   town_fast, d, seed)
                assert town_fast == town_ref, f"seed={seed} day={d}: shops diverged"

            shops = town_ref["unlocked_shops"]
            assert len(shops) <= fastsim.MAX_SHOP_INSTANCES
            if len(set(shops)) < len(shops):
                saw_duplicate = True

    assert saw_duplicate, "fixture never drew a duplicate shop -- test is vacuous"
