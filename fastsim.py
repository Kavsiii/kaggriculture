"""Fast Kaggriculture simulator — must match the reference engine exactly.

Every behaviour here is verified against kaggle_environments in test_fastsim.py.
The engine is the source of truth (organizers confirmed this in discussion
#732450), so tests compare against it rather than hand-computed values.
"""
import math

# base, I0, T, below_func, below_target, above_func, above_target
_MARKET = {
    "WHEAT":      (25, 10000, 400, "sqrt", 0.80, "log", 0.20),
    "CARROT":     (35, 10000, 450, "log", 0.20, "sqrt", 0.70),
    "TOMATO":     (60, 10000, 200, "linear", 0.40, "sqrt", 0.60),
    "STRAWBERRY": (120, 10000, 100, "sqrt", 0.70, "linear", 1.60),
    "MELON":      (250, 10000, 300, "log", 0.20, "sq", 3.60),
    "EGG":        (50, 10000, 332, "linear", 0.40, "log", 0.20),
    "MILK":       (160, 10000, 122, "sqrt", 0.60, "linear", 1.60),
    "WOOL":       (200, 10000, 105, "log", 0.20, "sq", 3.20),
    "FERTILIZER": (100, 10000, 200, "linear", 0.40, "linear", 0.40),
}
PRICE_FLOOR = 1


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


def _shape(func, x):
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
    if tile == "LOCKED":
        return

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
        amp = bt * base / _shape(bf, T)
        p = base + amp * _shape(bf, I0 - inv)
    else:
        amp = at * base / _shape(af, T)
        p = base - amp * _shape(af, inv - I0)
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
