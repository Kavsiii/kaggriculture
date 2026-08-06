"""Kaggriculture agent v1: animal engine (geese/sheep/cows + CARE), wheat grown
for feed, melon wing, fertilizer dumped, premium sales price-gated to town drain.
Stateless greedy job assignment each turn. Assumes default config (24x30=720)."""

import math

# ---------- tunables ----------
TARGETS = {"GOOSE": 10, "SHEEP": 8, "COW": 8}
ANIMAL_DEADLINE = {"GOOSE": 20, "SHEEP": 16, "COW": 14}  # last day worth buying
WHEAT_TILES = 28
MELON_TILES = 10
WHEAT_PLANT_UNTIL = 24   # harvest by day 28
MELON_PLANT_UNTIL = 19   # harvest by day 29
MAX_HANDS = 13           # marginal hand < $10/action up to here
HIRES_PER_TURN = 4
SELL_GATE = 0.55         # premium goods sell only while price >= gate*base
HAUL_AT = 8              # non-wheat items in unit inventory -> shed run
FEED_CARRY = 8           # wheat per PICKUP for feeding walks
WHEAT_BUFFER_MULT = 1.5  # shed wheat kept back from selling, x animal count
LAND_BANK = [1800, 4500, 9000]  # money thresholds for NE / SW / SE
LAST_DAY = 29

# ---------- game constants (mirror engine) ----------
ANIMALS = {
    "GOOSE": {"cost": 300, "structure": "COOP",    "first": 4, "interval": 1, "held": 4, "product": "EGG"},
    "COW":   {"cost": 400, "structure": "PASTURE", "first": 8, "interval": 2, "held": 6, "product": "MILK"},
    "SHEEP": {"cost": 500, "structure": "PASTURE", "first": 6, "interval": 3, "held": 6, "product": "WOOL"},
}
CROPS = {
    "WHEAT": {"seed": 10, "first": 2, "myd": 4},
    "MELON": {"seed": 80, "first": 10, "myd": 12},
}
MARKET_PARAMS = {
    "WHEAT":      (25, 400, "sqrt", 0.80, "log", 0.20),
    "CARROT":     (35, 450, "log", 0.20, "sqrt", 0.70),
    "TOMATO":     (60, 200, "linear", 0.40, "sqrt", 0.60),
    "STRAWBERRY": (120, 100, "sqrt", 0.70, "linear", 1.60),
    "MELON":      (250, 300, "log", 0.20, "sq", 3.60),
    "EGG":        (50, 332, "linear", 0.40, "log", 0.20),
    "MILK":       (160, 122, "sqrt", 0.60, "linear", 1.60),
    "WOOL":       (200, 105, "log", 0.20, "sq", 3.20),
    "FERTILIZER": (100, 200, "linear", 0.40, "linear", 0.40),
}
I0 = 10000
GATED = ("WOOL", "MILK", "MELON", "STRAWBERRY", "TOMATO", "CARROT")


def _shape(f, x):
    x = max(0.0, x)
    if f == "sq":
        return x * x
    if f == "sqrt":
        return math.sqrt(x)
    if f == "log":
        return math.log(1.0 + x)
    return x  # linear


def _price(item, inv):
    base, T, bf, bt, af, at = MARKET_PARAMS[item]
    if inv < I0:
        p = base + bt * base / _shape(bf, T) * _shape(bf, I0 - inv)
    else:
        p = base - at * base / _shape(af, T) * _shape(af, inv - I0)
    return max(1, int(round(p)))


def _gated_sell_n(item, inv, have, gate):
    """How many units sell before price drops below gate*base (simulating our own sales)."""
    base = MARKET_PARAMS[item][0]
    n = 0
    while n < have:
        p = _price(item, inv)
        if p < gate * base:
            break
        if p > 1:
            inv += 1
        n += 1
    return n


def _step_toward(pos, target):
    dx, dy = target[0] - pos[0], target[1] - pos[1]
    if abs(dx) >= abs(dy) and dx != 0:
        return ["EAST"] if dx > 0 else ["WEST"]
    if dy != 0:
        return ["SOUTH"] if dy > 0 else ["NORTH"]
    return ["PASS"]


def _dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def agent(obs):
    farms = obs.get("farms") or []
    me = obs.get("player", 0)
    if me >= len(farms):
        return {"farmer": ["PASS"], "hands": [], "market": []}
    farm = farms[me]
    private = obs.get("private") or {}
    market = obs.get("market") or {}
    day = obs.get("day", 0)
    hour = obs.get("hour", 0)

    tiles = farm["tiles"]
    size = len(tiles)
    half = size // 2
    shed_tiles = [(half - 1, half - 1), (half, half - 1), (half - 1, half), (half, half)]
    center = (half - 0.5, half - 0.5)

    unit_pos = [tuple(farm["farmer"])] + [tuple(p) for p in farm.get("hands", [])]
    invs = list(private.get("inventories") or [])
    while len(invs) < len(unit_pos):
        invs.append({})
    shed = dict(private.get("shed") or {})
    seeds = dict(private.get("seeds") or {})
    m_inv = market.get("inventory") or {}
    money = farm["money"]
    unlocked = lambda x, y: tiles[y][x] != "LOCKED"
    shed_access = [t for t in shed_tiles if unlocked(*t)]

    # ---------- scan farm ----------
    plants, animals, weeds, empties = [], [], [], []
    empty_structs = {"COOP": [], "PASTURE": []}
    struct_count = {"COOP": 0, "PASTURE": 0}
    animal_count = {a: 0 for a in ANIMALS}
    for y in range(size):
        for x in range(size):
            t = tiles[y][x]
            if t is None:
                if unlocked(x, y):
                    empties.append((x, y))
            elif isinstance(t, dict):
                k = t.get("kind")
                if k == "PLANT":
                    plants.append((x, y, t))
                elif k == "WEED":
                    weeds.append((x, y))
                elif k in ("COOP", "PASTURE"):
                    struct_count[k] += 1
                    if t.get("animal"):
                        animals.append((x, y, t))
                        animal_count[t["animal"]] += 1
                    else:
                        empty_structs[k].append((x, y))

    n_animals = len(animals)
    unfed = [(x, y) for x, y, t in animals if not t.get("fed_today")]
    carried_wheat = sum(inv.get("WHEAT", 0) for inv in invs)

    # ---------- jobs ----------
    jobs = []  # dict: prio, pos, act, need ("wheat"/animal-name/None)

    if day <= LAST_DAY - 1:
        for x, y in unfed:
            jobs.append({"prio": 0, "pos": (x, y), "act": ["FEED"], "need": "wheat"})
        # fetch wheat for feeders
        if len(unfed) > carried_wheat and shed.get("WHEAT", 0) > 0:
            n = min(FEED_CARRY, shed.get("WHEAT", 0))
            for t in shed_access[:2]:
                jobs.append({"prio": 0, "pos": t, "act": ["PICKUP", "WHEAT", n], "need": "nowheat"})

    for x, y, t in plants:
        crop = t["crop"]
        if crop not in CROPS:
            continue
        cd = CROPS[crop]
        age = day - t["planted_day"]
        ws = (cd["myd"] + 1) // 2
        in_window = ws <= age <= cd["myd"]
        if not t["watered_today"]:
            if in_window:
                jobs.append({"prio": 0, "pos": (x, y), "act": ["WATER"], "need": None})
            elif t["consecutive_unwatered"] >= 1 and day < LAST_DAY:
                jobs.append({"prio": 0, "pos": (x, y), "act": ["WATER"], "need": None})
        harvestable = t.get("yield_units", 0) > 0 and age >= cd["first"]
        if harvestable and (
            (age >= cd["myd"] and t["watered_today"]) or age > cd["myd"] or day == LAST_DAY
        ):
            jobs.append({"prio": 1, "pos": (x, y), "act": ["HARVEST"], "need": None})

    for x, y, t in animals:
        yu = t.get("yield_units", 0)
        if yu >= 2 or (day == LAST_DAY and yu >= 1):
            jobs.append({"prio": 1, "pos": (x, y), "act": ["HARVEST"], "need": None})
        if t.get("fertilizer_available"):
            jobs.append({"prio": 2, "pos": (x, y), "act": ["COLLECT_FERTILIZER"], "need": None})
        if not t.get("cared_today") and day <= LAST_DAY - 2 and t.get("fed_today"):
            jobs.append({"prio": 2, "pos": (x, y), "act": ["CARE"], "need": None})

    # place bought animals onto structures
    for a, spec in ANIMALS.items():
        if shed.get(a, 0) > 0 and empty_structs[spec["structure"]]:
            for t in shed_access[:1]:
                jobs.append({"prio": 1, "pos": t, "act": ["PICKUP", a, 1], "need": "no" + a})
        carried = sum(inv.get(a, 0) for inv in invs)
        if carried > 0:
            for pos in empty_structs[spec["structure"]][:carried]:
                jobs.append({"prio": 1, "pos": pos, "act": ["PLACE", a], "need": a})

    # build all structures upfront (herd assembly first; pens fill as animals arrive)
    want_coop = TARGETS["GOOSE"] - struct_count["COOP"]
    want_past = TARGETS["SHEEP"] + TARGETS["COW"] - struct_count["PASTURE"]
    empties_sorted = sorted(empties, key=lambda p: _dist(p, (half, half)))
    bi = 0
    if day <= max(ANIMAL_DEADLINE.values()):
        for _ in range(max(0, want_coop)):
            if bi < len(empties_sorted):
                jobs.append({"prio": 3, "pos": empties_sorted[bi], "act": ["BUILD_COOP"], "need": None})
                bi += 1
        for _ in range(max(0, want_past)):
            if bi < len(empties_sorted):
                jobs.append({"prio": 3, "pos": empties_sorted[bi], "act": ["BUILD_PASTURE"], "need": None})
                bi += 1

    # plant wheat (near) and melon (far) on remaining empties
    n_wheat = sum(1 for _, _, t in plants if t["crop"] == "WHEAT")
    n_melon = sum(1 for _, _, t in plants if t["crop"] == "MELON")
    # disjoint slices of the remaining tiles: melon takes the far end, wheat the near end;
    # wheat acreage scales with the herd it feeds
    rest = empties_sorted[bi:]
    wheat_jobs = melon_jobs = 0
    melon_want = max(0, MELON_TILES - n_melon) if day <= MELON_PLANT_UNTIL else 0
    if melon_want:
        for pos in rest[len(rest) - min(melon_want, len(rest)):]:
            jobs.append({"prio": 3, "pos": pos, "act": ["PLANT", "MELON"], "need": "seed"})
            melon_jobs += 1
        rest = rest[: len(rest) - melon_jobs]
    if day <= WHEAT_PLANT_UNTIL:
        wheat_target = min(WHEAT_TILES, 2 + n_animals)
        for pos in rest[: max(0, wheat_target - n_wheat)]:
            jobs.append({"prio": 3, "pos": pos, "act": ["PLANT", "WHEAT"], "need": "seed"})
            wheat_jobs += 1

    for x, y in weeds:
        jobs.append({"prio": 4, "pos": (x, y), "act": ["DIG"], "need": None})

    # ---------- assign units ----------
    acts = []
    plant_claims = {"WHEAT": 0, "MELON": 0}
    for ui, pos in enumerate(unit_pos):
        inv = invs[ui]
        nonwheat = sum(n for i, n in inv.items() if i != "WHEAT")
        haul_th = 1 if (day == LAST_DAY and hour >= 8) else HAUL_AT
        best, best_key = None, None
        for j in jobs:
            need = j["need"]
            if need == "wheat" and inv.get("WHEAT", 0) < 1:
                continue
            if need == "nowheat" and inv.get("WHEAT", 0) >= 2:
                continue
            if need == "seed":
                crop = j["act"][1]
                if plant_claims[crop] >= seeds.get(crop, 0):
                    continue
            if need in ANIMALS and inv.get(need, 0) < 1:
                continue
            if isinstance(need, str) and need.startswith("no") and need[2:] in ANIMALS \
                    and inv.get(need[2:], 0) >= 1:
                continue
            key = (j["prio"], _dist(pos, j["pos"]))
            if best_key is None or key < best_key:
                best, best_key = j, key
        # personal haul beats low-prio jobs
        if nonwheat >= haul_th and (best is None or best["prio"] >= 2):
            tgt = min(shed_access, key=lambda t: _dist(pos, t))
            if pos == tgt:
                acts.append(["DROP"])
            else:
                acts.append(_step_toward(pos, tgt))
            continue
        if best is None:
            acts.append(["PASS"])
            continue
        jobs.remove(best)
        if best["need"] == "seed":
            plant_claims[best["act"][1]] += 1
        if pos == best["pos"]:
            acts.append(best["act"])
        else:
            acts.append(_step_toward(pos, best["pos"]))

    # ---------- market ----------
    orders = []
    dump = day == LAST_DAY and hour >= 8
    gate = 0.0 if dump else SELL_GATE

    if shed.get("FERTILIZER", 0) > 0:
        orders.append(["SELL", "FERTILIZER", shed["FERTILIZER"]])
    if shed.get("EGG", 0) > 0:
        orders.append(["SELL", "EGG", shed["EGG"]])
    wheat_buffer = 0 if day >= LAST_DAY else int(n_animals * WHEAT_BUFFER_MULT)
    surplus = shed.get("WHEAT", 0) - wheat_buffer
    if surplus > 0:
        orders.append(["SELL", "WHEAT", surplus])
    for item in GATED:
        have = shed.get(item, 0)
        if have > 0:
            n = have if dump else _gated_sell_n(item, m_inv.get(item, I0), have, gate)
            if n > 0:
                orders.append(["SELL", item, n])

    budget = money - 50
    # hire
    if hour <= 2 and day <= LAST_DAY:
        cur = len(farm.get("hands", []))
        for _ in range(min(HIRES_PER_TURN, MAX_HANDS - cur)):
            orders.append(["HIRE"])
    # land
    n_extra = len(farm.get("unlocked_quadrants", ["NW"])) - 1
    if n_extra < 3 and money >= LAND_BANK[n_extra] and day <= 20:
        orders.append(["BUY_LAND"])
        budget -= [1000, 2000, 4000][n_extra]
    # feed shortfall
    need_feed = len(unfed) - (shed.get("WHEAT", 0) + carried_wheat)
    if need_feed > 0 and day <= LAST_DAY - 1 and budget > 0:
        n = min(need_feed + 4, max(1, int(budget // 60)))
        orders.append(["BUY_PRODUCT", "WHEAT", n])
        budget -= n * 45
    # seeds
    for crop, njobs in (("WHEAT", wheat_jobs), ("MELON", melon_jobs)):
        want = njobs - seeds.get(crop, 0)
        cost = CROPS[crop]["seed"]
        if want > 0 and budget >= cost:
            n = min(want, int(budget // cost))
            orders.append(["BUY_SEED", crop, n])
            budget -= n * cost
    # animals: buy while under target, but always leave ~2 days of feed money —
    # a starved herd escapes and voids care bonuses (worse than a smaller herd)
    feed_reserve = 40 * (n_animals + 1)
    for a, spec in ANIMALS.items():
        total = animal_count[a] + shed.get(a, 0) + sum(inv.get(a, 0) for inv in invs)
        if total < TARGETS[a] and day <= ANIMAL_DEADLINE[a] and budget >= spec["cost"] + feed_reserve:
            orders.append(["BUY_ANIMAL", a, 1])
            budget -= spec["cost"]

    return {"farmer": acts[0], "hands": acts[1:], "market": orders[:10]}
