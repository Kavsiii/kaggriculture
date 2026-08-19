"""Fast Kaggriculture simulator — must match the reference engine exactly.

Every behaviour here is verified against kaggle_environments in test_fastsim.py.
The engine is the source of truth (organizers confirmed this in discussion
#732450), so tests compare against it rather than hand-computed values.
"""
import copy
import math
import random

# base, I0, T, below_func, below_target, above_func, above_target
_MARKET = {
    "WHEAT":      (25, 10000, 400, "sqrt", 0.80, "log", 0.20),
    "CARROT":     (35, 10000, 450, "hinge", 1.00, "sqrt", 0.70),
    "TOMATO":     (60, 10000, 200, "hinge", 0.40, "sqrt", 0.60),
    "STRAWBERRY": (120, 10000, 100, "sqrt", 0.70, "linear", 1.60),
    "MELON":      (250, 10000, 300, "log", 0.20, "sq", 3.60),
    "EGG":        (50, 10000, 332, "hinge", 0.40, "log", 0.20),
    "MILK":       (160, 10000, 122, "sqrt", 0.60, "linear", 1.60),
    "WOOL":       (200, 10000, 105, "log", 0.20, "sq", 3.20),
    "FERTILIZER": (100, 10000, 200, "linear", 0.40, "linear", 0.40),
}
PRICE_FLOOR = 1


# main.py carries its own strategy-view CROPS (with a 'cap' field); do not unify — main.py must stay submission-standalone.
CROPS = {
    "WHEAT":      {"seed": 10, "first": 2, "myd": 4, "interval": 0, "max": 6, "ongoing": False},
    "CARROT":     {"seed": 20, "first": 2, "myd": 3, "interval": 0, "max": 4, "ongoing": False},
    "TOMATO":     {"seed": 50, "first": 8, "myd": 8, "interval": 1, "max": 4, "ongoing": True},
    "STRAWBERRY": {"seed": 100, "first": 10, "myd": 10, "interval": 2, "max": 4, "ongoing": True},
    "MELON":      {"seed": 80, "first": 10, "myd": 12, "interval": 0, "max": 6, "ongoing": False},
}


def refresh_plant(crop, planted_day, watered_today, consecutive_unwatered,
                  fertilized_until_day, day, yield_units, turns_per_day=24):
    """One plant's end-of-day update. Mirrors the engine's _daily_refresh_plants.

    Returns either {"kind": "WEED"} or the updated plant fields.
    """
    cd = CROPS[crop]
    next_day = day + 1
    was_watered = watered_today
    cu = 0 if was_watered else consecutive_unwatered + 1
    if cu >= 2:
        return {"kind": "WEED"}

    out = {"kind": "PLANT", "consecutive_unwatered": cu, "watered_today": False,
           "yield_units": yield_units, "max_lifespan_step": None}
    if not cd["ongoing"]:
        return out

    days_since_first = next_day - planted_day - cd["first"]
    if days_since_first < 0 or days_since_first % cd["interval"] != 0:
        return out
    production_count = days_since_first // cd["interval"] + 1
    if production_count > cd["max"]:
        return out
    # Fertilizer bonus only lands on a day the plant was also watered.
    fertilized = was_watered and fertilized_until_day >= day
    out["yield_units"] = min(cd["max"], yield_units + (2 if fertilized else 1))
    if production_count == cd["max"]:
        out["max_lifespan_step"] = (next_day + 1) * turns_per_day
    return out


# engine 1.32.7: scarcity hinge for CARROT/TOMATO/EGG. Below the knee it is
# linear in x/T; past it a quadratic term takes over. f(T) == 1 by construction.
HINGE_GAIN = 8.0


def _shape(func, x, T=None):
    x = max(0.0, x)
    if func == "linear":
        return x
    if func == "sq":
        return x * x
    if func == "sqrt":
        return math.sqrt(x)
    if func == "log":
        return math.log(1.0 + x)
    if func == "log10":
        return math.log10(1.0 + x)
    if func == "hinge":
        if not T or T <= 0:
            return x
        u = x / T
        return u + HINGE_GAIN * max(0.0, u - 1.0) ** 2
    return x


ANIMALS = {
    "GOOSE": {"cost": 300, "structure": "COOP",    "first": 4, "interval": 1, "held": 4, "product": "EGG"},
    "COW":   {"cost": 400, "structure": "PASTURE", "first": 8, "interval": 2, "held": 6, "product": "MILK"},
    "SHEEP": {"cost": 500, "structure": "PASTURE", "first": 6, "interval": 3, "held": 6, "product": "WOOL"},
}


def refresh_animal(animal, placed_day, fed_today, cared_today,
                   consecutive_unfed, pending_care_bonus, yield_units, day):
    """One animal's end-of-day update. Mirrors _daily_refresh_animals."""
    a = ANIMALS[animal]
    next_day = day + 1
    unfed = 0 if fed_today else consecutive_unfed + 1
    if unfed >= 2:
        return {"kind": a["structure"]}          # animal escaped, structure remains

    y = yield_units
    bonus_bank = pending_care_bonus
    days_since_first = next_day - placed_day - a["first"]
    if days_since_first >= 0 and days_since_first % a["interval"] == 0:
        bonus = bonus_bank if fed_today else 0
        y = min(a["held"], y + 1 + bonus)
        bonus_bank = 0
    if cared_today and fed_today:
        bonus_bank += 1
    return {"kind": "ANIMAL", "yield_units": y, "consecutive_unfed": unfed,
            "pending_care_bonus": bonus_bank, "fertilizer_available": True}


FARMER_MOVES = {
    "NORTH": (0, -1),
    "SOUTH": (0, 1),
    "EAST":  (1, 0),
    "WEST":  (-1, 0),
}


def _shed_access_tiles(board_size):
    """Four inner-corner tiles around the shed, in NWSE order."""
    half = board_size // 2
    return [(half - 1, half - 1), (half, half - 1), (half - 1, half), (half, half)]


def _is_shed_adjacent(pos, board_size):
    return tuple(pos) in set(_shed_access_tiles(board_size))


def _inv_add(inv, item, n=1):
    inv[item] = inv.get(item, 0) + n


def _inv_take(inv, item, n=1):
    if inv.get(item, 0) < n:
        return False
    inv[item] -= n
    if inv[item] == 0:
        del inv[item]
    return True


def _new_plant(crop, day, turns_per_day):
    cd = CROPS[crop]
    return {
        "kind": "PLANT",
        "crop": crop,
        "planted_day": day,
        "watered_today": False,
        "consecutive_unwatered": 1,  # planting day counts as unwatered
        "yield_units": 0 if cd["ongoing"] else 1,
        "max_lifespan_step": (-1 if cd["ongoing"] else (day + cd["myd"] + 1) * turns_per_day),
        "fertilized_until_day": -1,
    }


def _new_animal(animal, day):
    a = ANIMALS[animal]
    return {
        "kind": a["structure"],
        "animal": animal,
        "placed_day": day,
        "yield_units": 0,
        "consecutive_unfed": 0,
        "fed_today": False,
        "cared_today": False,
        "fertilizer_available": False,
        "pending_care_bonus": 0,
    }


def apply_unit_action(farm, private, idx, action, board_size, day,
                      turns_per_day, shed_capacity=100):
    """Process one farmer/hand's action. Mirrors the engine's _apply_unit_action.

    Invalid / illegal actions are silent no-ops, matching the reference engine.
    """
    if not isinstance(action, list) or not action:
        return
    op = action[0]
    pos = farm["farmer"] if idx == 0 else (
        farm["hands"][idx - 1] if idx - 1 < len(farm["hands"]) else None)
    if pos is None:
        return
    fx, fy = pos[0], pos[1]
    while len(private["inventories"]) <= idx:
        private["inventories"].append({})
    inv = private["inventories"][idx]

    if op in FARMER_MOVES:
        dx, dy = FARMER_MOVES[op]
        nx, ny = fx + dx, fy + dy
        if not (0 <= nx < board_size and 0 <= ny < board_size):
            return
        # Movement onto LOCKED tiles is allowed: a hand can spawn on a locked
        # shed-access tile, and blocking movement would strand it there forever.
        # Tile operations (PLANT, WATER, etc.) still no-op on LOCKED tiles.
        if idx == 0:
            farm["farmer"] = [nx, ny]
        else:
            farm["hands"][idx - 1] = [nx, ny]
        return

    if op == "PASS":
        return

    tile = farm["tiles"][fy][fx]

    # Shed operations resolve before the LOCKED guard (engine 1.32.7). They use
    # the tile only as a standing position -- the shed itself is always owned --
    # and three of the four shed-access tiles start LOCKED.
    if op == "DROP":
        if not _is_shed_adjacent((fx, fy), board_size):
            return
        shed = private["shed"]
        for item, n in list(inv.items()):
            if n <= 0:
                del inv[item]
                continue
            room = max(0, shed_capacity - sum(shed.values()))
            take = min(n, room)
            if take > 0:
                shed[item] = shed.get(item, 0) + take
            del inv[item]
        return

    if op == "PLACE":
        if len(action) < 2:
            return
        item = action[1]
        # Animal placement: standing on a matching unoccupied structure.
        if (
            item in ANIMALS
            and isinstance(tile, dict)
            and tile.get("kind") == ANIMALS[item]["structure"]
            and "animal" not in tile
        ):
            if _inv_take(inv, item, 1):
                farm["tiles"][fy][fx] = _new_animal(item, day)
            return
        # Shed drop: orthogonally adjacent to the shed; obeys shedCapacity.
        if _is_shed_adjacent((fx, fy), board_size):
            n = int(action[2]) if len(action) >= 3 else 1
            if n <= 0:
                return
            n = min(n, inv.get(item, 0))
            if n <= 0:
                return
            current = sum(private["shed"].values())
            room = max(0, shed_capacity - current)
            n = min(n, room)
            if n <= 0:
                return
            inv[item] -= n
            if inv[item] == 0:
                del inv[item]
            private["shed"][item] = private["shed"].get(item, 0) + n
        return

    # Everything below mutates the tile the unit stands on, so it requires that
    # tile to be owned.
    if tile == "LOCKED":
        return

    if op == "PICKUP":
        if not _is_shed_adjacent((fx, fy), board_size):
            return
        if len(action) < 2:
            return
        item = action[1]
        n = int(action[2]) if len(action) >= 3 else 1
        if n <= 0:
            return
        # Seeds live in private["seeds"] and are consumed directly by PLANT;
        # they never pass through farmer inventory or the shed.
        available = private["shed"].get(item, 0)
        n = min(n, available)
        if n <= 0:
            return
        private["shed"][item] -= n
        _inv_add(inv, item, n)
        return

    if op == "PLANT":
        if len(action) < 2:
            return
        crop = action[1]
        if crop not in CROPS:
            return
        if tile is not None:
            return
        if private["seeds"].get(crop, 0) <= 0:
            return
        private["seeds"][crop] -= 1
        farm["tiles"][fy][fx] = _new_plant(crop, day, turns_per_day)
        return

    if op == "WATER":
        if not (isinstance(tile, dict) and tile.get("kind") == "PLANT"):
            return
        if tile["watered_today"]:
            return
        tile["watered_today"] = True
        crop_data = CROPS[tile["crop"]]
        if not crop_data["ongoing"]:
            age_days = day - tile["planted_day"]
            window_start = (crop_data["myd"] + 1) // 2
            if window_start <= age_days <= crop_data["myd"]:
                bonus = 2 if tile["fertilized_until_day"] >= day else 1
                tile["yield_units"] = min(crop_data["max"], tile["yield_units"] + bonus)
        return

    if op == "HARVEST":
        if not isinstance(tile, dict):
            return
        if tile.get("yield_units", 0) <= 0:
            return
        if tile.get("kind") == "PLANT":
            crop_data = CROPS[tile["crop"]]
            if day - tile["planted_day"] < crop_data["first"]:
                # Ongoing crops only accumulate yield_units after first_yield_day,
                # so reaching here with yield_units > 0 indicates a bug.
                if crop_data["ongoing"]:
                    print(
                        f"WARNING: HARVEST on immature ongoing {tile['crop']} "
                        f"(planted day {tile['planted_day']}, current day {day}, "
                        f"first_yield_day {crop_data['first']}, "
                        f"yield_units {tile['yield_units']}); should never happen"
                    )
                return
            units = tile["yield_units"]
            tile["yield_units"] = 0
            _inv_add(inv, tile["crop"], units)
            if not crop_data["ongoing"]:
                farm["tiles"][fy][fx] = None
        elif "animal" in tile:
            units = tile["yield_units"]
            tile["yield_units"] = 0
            _inv_add(inv, ANIMALS[tile["animal"]]["product"], units)
        return

    if op == "FERTILIZE":
        if not (isinstance(tile, dict) and tile.get("kind") == "PLANT"):
            return
        if not _inv_take(inv, "FERTILIZER", 1):
            return
        # Active for `day`, `day+1`, `day+2` (3 days inclusive).
        tile["fertilized_until_day"] = max(tile.get("fertilized_until_day", -1), day + 2)
        return

    if op == "DIG":
        if tile is None:
            return
        # Removes plants, weeds, empty coop/pasture. Does NOT remove a placed animal.
        if isinstance(tile, dict) and "animal" in tile:
            return
        farm["tiles"][fy][fx] = None
        return

    if op == "BUILD_COOP":
        if tile is not None:
            return
        farm["tiles"][fy][fx] = {"kind": "COOP"}
        return

    if op == "BUILD_PASTURE":
        if tile is not None:
            return
        farm["tiles"][fy][fx] = {"kind": "PASTURE"}
        return

    if op == "FEED":
        if not (isinstance(tile, dict) and "animal" in tile):
            return
        if tile["fed_today"]:
            return
        if not _inv_take(inv, "WHEAT", 1):
            return
        tile["fed_today"] = True
        return

    if op == "COLLECT_FERTILIZER":
        if not (isinstance(tile, dict) and "animal" in tile):
            return
        if not tile["fertilizer_available"]:
            return
        tile["fertilizer_available"] = False
        _inv_add(inv, "FERTILIZER", 1)
        return

    if op == "CARE":
        if not (isinstance(tile, dict) and "animal" in tile):
            return
        if tile["cared_today"]:
            return
        tile["cared_today"] = True
        return


def price(item, inv):
    base, I0, T, bf, bt, af, at = _MARKET[item]
    if inv < I0:
        amp = bt * base / _shape(bf, T, T)
        p = base + amp * _shape(bf, I0 - inv, T)
    else:
        amp = at * base / _shape(af, T, T)
        p = base - amp * _shape(af, inv - I0, T)
    return max(PRICE_FLOOR, int(round(p)))


PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON",
            "EGG", "MILK", "WOOL", "FERTILIZER"]

# NW is always unlocked; players unlock the rest in this order.
LAND_ORDER = ["NE", "SW", "SE"]
LAND_PRICES = [1000, 2000, 4000]


def _quadrant_of(x, y, board_size):
    half = board_size // 2
    return ("N" if y < half else "S") + ("W" if x < half else "E")


def _fib(n):
    """Indexed so _fib(0)=1, _fib(1)=1, _fib(2)=2, _fib(3)=3, _fib(4)=5..."""
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _hire_cost(n_already_today, mult=1):
    return mult * _fib(n_already_today)


def _spawn_hand(farm, board_size):
    """First free shed-access tile (NWSE order); ties broken by min occupancy."""
    tiles = _shed_access_tiles(board_size)
    occupants = {tile: 0 for tile in tiles}
    all_pos = [tuple(farm["farmer"])] + [tuple(p) for p in farm["hands"]]
    for pos in all_pos:
        if pos in occupants:
            occupants[pos] += 1
    best = sorted(occupants.items(), key=lambda kv: (kv[1], tiles.index(kv[0])))
    return list(best[0][0])


def _do_hire(farm, private, board_size, mult=1):
    cost = _hire_cost(farm["hires_today"], mult)
    if farm["money"] < cost:
        return
    farm["money"] -= cost
    farm["hires_today"] += 1
    farm["hands"].append(_spawn_hand(farm, board_size))
    private["inventories"].append({})


def _do_buy_land(farm, board_size):
    n_unlocked_extra = len(farm["unlocked_quadrants"]) - 1  # NW is always there
    if n_unlocked_extra >= len(LAND_ORDER):
        return
    cost = LAND_PRICES[n_unlocked_extra]
    if farm["money"] < cost:
        return
    farm["money"] -= cost
    quadrant = LAND_ORDER[n_unlocked_extra]
    farm["unlocked_quadrants"].append(quadrant)
    for y in range(board_size):
        for x in range(board_size):
            if _quadrant_of(x, y, board_size) == quadrant and farm["tiles"][y][x] == "LOCKED":
                farm["tiles"][y][x] = None


def _parse_order(order):
    if not isinstance(order, list) or not order:
        return None
    op = order[0]
    if op == "HIRE":
        return {"type": "HIRE"}
    if op == "BUY_LAND":
        return {"type": "BUY_LAND"}
    if op in ("BUY_SEED", "BUY_PRODUCT", "BUY_ANIMAL", "SELL"):
        if len(order) < 3:
            return None
        try:
            n = int(order[2])
        except (TypeError, ValueError):
            return None
        if n <= 0:
            return None
        return {"type": op, "item": order[1], "remaining": n}
    return None


def _commit_unit(op, item, unit_price, farm, private, market, shed_capacity=100):
    if op == "SELL":
        if private["shed"].get(item, 0) <= 0:
            return False
        private["shed"][item] -= 1
        farm["money"] += unit_price
        # Sales at $1 do not increase market supply.
        if unit_price > 1:
            market["inventory"][item] += 1
        return True
    if op == "BUY_PRODUCT":
        if farm["money"] < unit_price:
            return False
        # Bought goods land in the shed, which obeys shedCapacity like every
        # other deposit path (pickup, shed-drop, end-of-day drop).
        if sum(private["shed"].values()) >= shed_capacity:
            return False
        farm["money"] -= unit_price
        private["shed"][item] = private["shed"].get(item, 0) + 1
        market["inventory"][item] -= 1
        return True
    if op == "BUY_SEED":
        if farm["money"] < unit_price:
            return False
        farm["money"] -= unit_price
        private["seeds"][item] = private["seeds"].get(item, 0) + 1
        return True
    if op == "BUY_ANIMAL":
        if farm["money"] < unit_price:
            return False
        if sum(private["shed"].values()) >= shed_capacity:
            return False
        farm["money"] -= unit_price
        private["shed"][item] = private["shed"].get(item, 0) + 1
        return True
    return False


def _refresh_prices(market):
    for item in PRODUCTS:
        market["prices"][item] = price(item, market["inventory"][item])


def process_market(farms, privates, market, queues, max_orders=10, hire_mult=1,
                   shed_capacity=100, board_size=10):
    """Port of the engine's _process_market. Mutates farms, privates, market in place.

    queues[player_id] is that player's list of market sub-orders for the turn,
    e.g. [["SELL", "MELON", 25], ["BUY_PRODUCT", "WHEAT", 5]].
    """
    max_orders = max(1, max_orders)
    n_players = len(farms)
    queues = [list(q)[:max_orders] for q in queues]

    max_len = max((len(q) for q in queues), default=0)
    for i in range(max_len):
        order_states = []
        for player_id, q in enumerate(queues):
            ostate = None
            if i < len(q):
                ostate = _parse_order(q[i])
            order_states.append(ostate)

        # Atomic orders (HIRE, BUY_LAND): handle once, in player order.
        for player_id, ostate in enumerate(order_states):
            if ostate is None:
                continue
            op = ostate["type"]
            if op == "HIRE":
                _do_hire(farms[player_id], privates[player_id], board_size, hire_mult)
                order_states[player_id] = None
            elif op == "BUY_LAND":
                _do_buy_land(farms[player_id], board_size)
                order_states[player_id] = None

        # Per-unit lockstep loop for SELL / BUY_*.
        idx_esc = 0
        while True:
            idx_esc += 1
            if idx_esc >= 100_000:
                print("WARNING: fastsim market loop exceeded 100k iterations; aborting")
                break
            quoted = [None] * n_players
            for player_id, ostate in enumerate(order_states):
                if ostate is None or ostate["remaining"] <= 0:
                    continue
                op = ostate["type"]
                item = ostate["item"]
                if op == "SELL" and item in PRODUCTS:
                    quoted[player_id] = ("SELL", item,
                                          price(item, market["inventory"][item]), ostate)
                elif op == "BUY_PRODUCT" and item in ("WHEAT", "FERTILIZER"):
                    # Quote at post-buy inventory so a buy/sell round-trip
                    # against an unchanged market nets zero.
                    quoted[player_id] = ("BUY_PRODUCT", item,
                                          price(item, market["inventory"][item] - 1), ostate)
                elif op == "BUY_SEED" and item in CROPS:
                    quoted[player_id] = ("BUY_SEED", item, CROPS[item]["seed"], ostate)
                elif op == "BUY_ANIMAL" and item in ANIMALS:
                    quoted[player_id] = ("BUY_ANIMAL", item, ANIMALS[item]["cost"], ostate)
                else:
                    order_states[player_id] = None  # malformed sub-op; abort

            if all(q is None for q in quoted):
                break

            # Both players see the same pre-commit inventory for this unit.
            committed_any = False
            for player_id, q in enumerate(quoted):
                if q is None:
                    continue
                op, item, unit_price, ostate = q
                ok = _commit_unit(op, item, unit_price, farms[player_id],
                                   privates[player_id], market, shed_capacity)
                if ok:
                    ostate["remaining"] -= 1
                    committed_any = True
                else:
                    order_states[player_id] = None  # can't continue this order

            if not committed_any:
                break

        _refresh_prices(market)


SHOPS = {
    "BAKERY":         ["EGG", "WHEAT"],
    "PIZZA_SHOP":     ["MILK", "TOMATO", "WHEAT"],
    "BRUNCH_SPOT":    ["EGG", "WHEAT", "STRAWBERRY"],
    "YARN_STORE":     ["WOOL"],
    "ICE_CREAM_SHOP": ["STRAWBERRY", "MILK", "WHEAT"],
    "PET_CAFE":       ["CARROT"],
    "SMOOTHIE_SHOP":  ["STRAWBERRY", "MILK"],
    "FARMERS_MARKET": ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY"],
}
TOWN_CENTER_PRODUCTS = [p for p in PRODUCTS if p != "FERTILIZER"]
# Maximum shop instances the town will ever unlock (engine 1.32.7). Shops are
# drawn WITH replacement, so this caps the count, not the variety.
MAX_SHOP_INSTANCES = 8


def town_consume(market, unlocked_shops, step, day,
                 shop_interval=4, center_interval=24):
    """Mirrors the engine's _town_consume: unlocked shop instances draw down
    their products every `shop_interval` steps (single-product shops draw 2x,
    and a duplicated shop draws once per copy), and the town centre draws one
    of every non-fertilizer product every `center_interval` steps.

    The day-escalating TOWN_CENTER_DEMAND_SCHEDULE [(20,4),(10,2),(0,1)] was
    deleted in the engine and `center_interval` moved 12 -> 24, so late-season
    town-centre demand is 8x lower than it was on 1.32.4."""
    if step % shop_interval == 0:
        for shop in unlocked_shops:
            products = SHOPS[shop]
            mult = 2 if len(products) == 1 else 1
            for item in products:
                market["inventory"][item] -= mult
    if step % center_interval == 0:
        for item in TOWN_CENTER_PRODUCTS:
            market["inventory"][item] -= 1
    _refresh_prices(market)


def _spawn_weeds_with_rng(farm, board_size, weed_chance, rng):
    """Weed spawn against a caller-supplied rng, so multiple farms can share
    one RNG stream (see the note above spawn_weeds)."""
    for y in range(board_size):
        for x in range(board_size):
            if farm["tiles"][y][x] is None and rng.random() < weed_chance:
                farm["tiles"][y][x] = {"kind": "WEED"}


# The engine creates one RNG per day and walks players in order, so p0 and p1
# draw from the same stream. end_of_day() must therefore spawn weeds for both
# players from a single shared RNG, in player order — not per-player RNGs.
def spawn_weeds(farm, board_size, weed_chance, seed, day):
    rng = random.Random((seed * 1_000_003) ^ day)
    _spawn_weeds_with_rng(farm, board_size, weed_chance, rng)


def _daily_refresh_plants(farm, day, turns_per_day=24):
    """Mirrors the engine's _daily_refresh_plants, tile by tile, via refresh_plant."""
    board_size = len(farm["tiles"])
    for y in range(board_size):
        for x in range(board_size):
            tile = farm["tiles"][y][x]
            if not isinstance(tile, dict) or tile.get("kind") != "PLANT":
                continue
            out = refresh_plant(
                tile["crop"], tile["planted_day"], tile["watered_today"],
                tile["consecutive_unwatered"], tile["fertilized_until_day"],
                day, tile["yield_units"], turns_per_day)
            if out["kind"] == "WEED":
                farm["tiles"][y][x] = {"kind": "WEED"}
                continue
            tile["consecutive_unwatered"] = out["consecutive_unwatered"]
            tile["watered_today"] = out["watered_today"]
            tile["yield_units"] = out["yield_units"]
            if out["max_lifespan_step"] is not None:
                tile["max_lifespan_step"] = out["max_lifespan_step"]


def _daily_refresh_animals(farm, day):
    """Mirrors the engine's _daily_refresh_animals, tile by tile, via refresh_animal."""
    board_size = len(farm["tiles"])
    for y in range(board_size):
        for x in range(board_size):
            tile = farm["tiles"][y][x]
            if not (isinstance(tile, dict) and "animal" in tile):
                continue
            out = refresh_animal(
                tile["animal"], tile["placed_day"], tile["fed_today"],
                tile["cared_today"], tile["consecutive_unfed"],
                tile["pending_care_bonus"], tile["yield_units"], day)
            if out["kind"] != "ANIMAL":
                farm["tiles"][y][x] = {"kind": out["kind"]}  # animal escaped
                continue
            tile["yield_units"] = out["yield_units"]
            tile["consecutive_unfed"] = out["consecutive_unfed"]
            tile["pending_care_bonus"] = out["pending_care_bonus"]
            tile["fertilizer_available"] = out["fertilizer_available"]
            tile["fed_today"] = False
            tile["cared_today"] = False


def _drop_inventories_to_shed(private, capacity):
    """Drop every per-farmer inventory into the shed up to `capacity`; overflow
    is discarded. Mirrors the engine's _drop_inventories_to_shed. Seeds are
    tracked separately in private["seeds"] and don't pass through the shed."""
    shed = private["shed"]
    for inv in private["inventories"]:
        for item, n in list(inv.items()):
            if n <= 0:
                del inv[item]
                continue
            current = sum(shed.values())
            room = max(0, capacity - current)
            take = min(n, room)
            if take > 0:
                shed[item] = shed.get(item, 0) + take
            del inv[item]


def _default_spawn(board_size):
    """First free shed-access tile in the NW quadrant. Mirrors _default_spawn."""
    for tile in _shed_access_tiles(board_size):
        if _quadrant_of(tile[0], tile[1], board_size) == "NW":
            return tile
    return (0, 0)


def end_of_day(farms, privates, town, day, seed, board_size=10,
               weed_chance=0.005, shed_capacity=100):
    """Mirrors the engine's _end_of_day. For each player, in order: daily
    plant/animal refresh, weed spawn, shed drop, then reset the farmer
    position/hands/hires-today and clear inventories. Afterward, on the
    schedule's day boundary, draw one newly-unlocked shop.

    All players draw weeds (and the shop draw) from ONE shared RNG stream,
    walked in player order -- see the note above spawn_weeds. Passing that
    same rng to _spawn_weeds_with_rng for every player is what keeps this
    aligned with the engine; do not build a fresh Random per player here.
    """
    turns_per_day = 24
    shop_unlock_interval = 3
    rng = random.Random((seed * 1_000_003) ^ day)

    for player_id, farm in enumerate(farms):
        private = privates[player_id]
        _daily_refresh_plants(farm, day, turns_per_day)
        _daily_refresh_animals(farm, day)
        _spawn_weeds_with_rng(farm, board_size, weed_chance, rng)
        _drop_inventories_to_shed(private, shed_capacity)
        farm["farmer"] = list(_default_spawn(board_size))
        farm["hands"] = []
        farm["hires_today"] = 0
        private["inventories"] = [{}]

    next_day = day + 1
    if next_day > 0 and next_day % shop_unlock_interval == 0:
        # Drawn with replacement: the same shop can unlock repeatedly and each
        # copy consumes independently. Only the instance count is capped.
        if len(town["unlocked_shops"]) < MAX_SHOP_INSTANCES:
            town["unlocked_shops"].append(rng.choice(sorted(SHOPS)))


def new_farm(board_size, starting_money):
    """Mirrors the engine's _new_farm: NW quadrant unlocked (rest LOCKED),
    farmer spawned on the first NW shed-access tile."""
    return {
        "money": float(starting_money),
        "tiles": [
            [None if _quadrant_of(x, y, board_size) == "NW" else "LOCKED"
             for x in range(board_size)]
            for y in range(board_size)
        ],
        "farmer": list(_default_spawn(board_size)),
        "hands": [],
        "unlocked_quadrants": ["NW"],
        "hires_today": 0,
    }


def new_private():
    """Mirrors the engine's _new_private."""
    return {
        "shed": {item: 0 for item in PRODUCTS + list(ANIMALS)},
        "seeds": {crop: 0 for crop in CROPS},
        "inventories": [{}],
    }


def new_market():
    """Mirrors the engine's _new_market: inventory starts at I0, prices at base."""
    return {
        "inventory": {item: _MARKET[item][1] for item in PRODUCTS},
        "prices": {item: _MARKET[item][0] for item in PRODUCTS},
    }


def decay_plants(farm, step):
    """Mirrors the engine's _decay_plants. Ongoing crops carry
    max_lifespan_step == -1 and never decay here; once a capped crop's
    lifespan step is reached, yield_units erodes by 1 every other step
    until the tile weeds out."""
    board_size = len(farm["tiles"])
    for y in range(board_size):
        for x in range(board_size):
            tile = farm["tiles"][y][x]
            if not isinstance(tile, dict) or tile.get("kind") != "PLANT":
                continue
            mls = tile["max_lifespan_step"]
            if mls < 0 or step < mls:
                continue
            if (step - mls) % 2 != 0:
                continue
            tile["yield_units"] -= 1
            if tile["yield_units"] <= 0:
                farm["tiles"][y][x] = {"kind": "WEED"}


def build_obs(player, farms, privates, market, town, step, day, hour):
    """Assembles one player's observation dict per the documented schema.

    Deep-copies every shared structure. The real engine hands each agent a
    deep copy of its own state; only fields the schema marks "shared" (farms,
    market, town) alias back to the master object within a single act() round.
    Deep-copying per call is stricter than that -- it also prevents one
    player's obs mutation from leaking into the other's within the same
    step -- and is what the brief calls out as the safe default.
    """
    return {
        "player": player,
        "step": step,
        "day": day,
        "hour": hour,
        "farms": copy.deepcopy(farms),
        "market": copy.deepcopy(market),
        "town": copy.deepcopy(town),
        "private": copy.deepcopy(privates[player]),
    }


def run_episode(agent0, agent1, seed, episode_steps=720, turns_per_day=24,
                board_size=10, starting_money=3000):
    """Runs one full episode, mirroring the engine's interpreter order exactly
    (kaggriculture.py interpreter, lines 871-942). Returns (reward0, reward1).

    Agents act on steps 0..episode_steps-2 inclusive (range(episode_steps - 1)
    iterations) -- the engine marks DONE at step >= episodeSteps - 2, so the
    final recorded step is state only and never receives an action.
    """
    # end_of_day and several helpers hardcode engine defaults (turns_per_day=24,
    # shop interval 3, shed capacity 100); non-default config would silently
    # diverge from the engine, so refuse it loudly.
    assert turns_per_day == 24, "fastsim only supports the engine default config"
    farms = [new_farm(board_size, starting_money) for _ in range(2)]
    privates = [new_private() for _ in range(2)]
    market = new_market()
    town = {"unlocked_shops": []}
    agents = [agent0, agent1]

    for step in range(episode_steps - 1):
        day, hour = step // turns_per_day, step % turns_per_day
        actions = [agents[i](build_obs(i, farms, privates, market, town,
                                       step, day, hour)) for i in range(2)]

        for i in range(2):
            action = actions[i] if isinstance(actions[i], dict) else {}
            farmer_action = action.get("farmer", ["PASS"])
            hands_actions = action.get("hands", [])
            if not isinstance(hands_actions, list):
                hands_actions = []

            # Atomic PLANT rule: if total PLANT requests for a crop this turn
            # exceed available seeds, drop ALL PLANT requests for that crop.
            unit_actions = [farmer_action, *hands_actions]
            plant_demand = {}
            for a in unit_actions:
                if isinstance(a, list) and len(a) >= 2 and a[0] == "PLANT":
                    plant_demand[a[1]] = plant_demand.get(a[1], 0) + 1
            seeds = privates[i].get("seeds", {})
            blocked = {crop for crop, n in plant_demand.items()
                      if n > seeds.get(crop, 0)}

            def _allowed(a, blocked=blocked):
                if isinstance(a, list) and len(a) >= 2 and a[0] == "PLANT" and a[1] in blocked:
                    return ["PASS"]
                return a

            apply_unit_action(farms[i], privates[i], 0, _allowed(farmer_action),
                              board_size, day, turns_per_day)
            for h_idx, hand_action in enumerate(hands_actions):
                apply_unit_action(farms[i], privates[i], h_idx + 1,
                                  _allowed(hand_action), board_size, day, turns_per_day)

        queues = []
        for i in range(2):
            action = actions[i] if isinstance(actions[i], dict) else {}
            m = action.get("market", [])
            queues.append(list(m) if isinstance(m, list) else [])
        process_market(farms, privates, market, queues, board_size=board_size)

        town_consume(market, town["unlocked_shops"], step, day)

        for farm in farms:
            decay_plants(farm, step)

        if (step + 1) % turns_per_day == 0:
            end_of_day(farms, privates, town, day, seed, board_size=board_size)

    return (farms[0]["money"], farms[1]["money"])
