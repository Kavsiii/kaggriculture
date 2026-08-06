"""Kaggriculture agent v4: strawberry-led farm on three quadrants.

Rebuilt from replay analysis of top-rated agents (2026-08-04 dataset, top
quartile banking ~$156k vs our $89k). What they do that v3 did not:
strawberry as the dominant line (~40 tiles), three quadrants (20/20 of them),
no geese at all, wheat both as feed and a cash crop, and a hiring ramp instead
of a flat count. Their action mix is 39% productive vs our 18%.

Stateless greedy job assignment each turn. Assumes default config (24x30=720)."""

# ---------- tunables ----------
TARGETS = {"COW": 8, "SHEEP": 6}   # no geese: 0 tiles across every top agent sampled
STRAWBERRY_TILES = 40
MELON_TILES = 11
WHEAT_TILES = 30                   # feed for the herd, surplus sold (top agents sold ~1100)
STRAWBERRY_PLANT_UNTIL = 17        # first yield +10d, needs 2 yields to pay the seed
WHEAT_PLANT_UNTIL = 24             # harvest by day 28
MELON_PLANT_UNTIL = 19             # harvest by day 29
HAND_RAMP = ((0, 4), (6, 6), (9, 12))  # (from_day, hands) — matches top agents' curve
HIRES_PER_TURN = 4
FEED_CARRY = 8                     # wheat per PICKUP for feeding walks
WHEAT_BUFFER_MULT = 1.5            # shed wheat kept back from selling, x animal count
LAND_QUADRANTS = 3                 # NW + NE + SW; every top agent stopped at 3 (SE costs $4k)
LAND_DAY = 3                       # they first bought around day 7; earlier = more tile-days
LAST_DAY = 29

# ---------- game constants (mirror engine) ----------
ANIMALS = {
    "COW":   {"cost": 400, "structure": "PASTURE"},
    "SHEEP": {"cost": 500, "structure": "PASTURE"},
}
# "ongoing" crops yield repeatedly on a schedule and are never removed by HARVEST.
CROPS = {
    "WHEAT":      {"seed": 10, "first": 2, "myd": 4},
    "MELON":      {"seed": 80, "first": 10, "myd": 12},
    "STRAWBERRY": {"seed": 100, "first": 10, "myd": 10, "ongoing": True},
}
# Everything except wheat (held back as feed) is sold on sight. A price gate was
# tried and removed: at this production scale the town drains faster than we
# supply, so premium prices sit ABOVE base all season and the gate never fired.
# It could only ever block a sale, and unsold stock scores $0 at season end.
SELLABLE = ("FERTILIZER", "WOOL", "MILK", "MELON", "STRAWBERRY")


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
    day = obs.get("day", 0)
    hour = obs.get("hour", 0)

    tiles = farm["tiles"]
    size = len(tiles)
    half = size // 2
    shed_tiles = [(half - 1, half - 1), (half, half - 1), (half - 1, half), (half, half)]

    unit_pos = [tuple(farm["farmer"])] + [tuple(p) for p in farm.get("hands", [])]
    invs = list(private.get("inventories") or [])
    while len(invs) < len(unit_pos):
        invs.append({})
    shed = dict(private.get("shed") or {})
    seeds = dict(private.get("seeds") or {})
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
        ongoing = cd.get("ongoing")
        age = day - t["planted_day"]
        ws = (cd["myd"] + 1) // 2
        # Ongoing crops want water every day: a scheduled yield doubles when the
        # plant is both watered and fertilized that day.
        in_window = ongoing or ws <= age <= cd["myd"]
        if not t["watered_today"]:
            if in_window:
                jobs.append({"prio": 0, "pos": (x, y), "act": ["WATER"], "need": None})
            elif t["consecutive_unwatered"] >= 1 and day < LAST_DAY:
                jobs.append({"prio": 0, "pos": (x, y), "act": ["WATER"], "need": None})
        harvestable = t.get("yield_units", 0) > 0 and age >= cd["first"]
        if ongoing:
            # Never removed by HARVEST — take the fruit as soon as it exists.
            if harvestable:
                jobs.append({"prio": 1, "pos": (x, y), "act": ["HARVEST"], "need": None})
            # Fertilizer doubles each scheduled yield; only worth it while more
            # yields are still coming, and only if we hold spare fertilizer.
            if (t.get("fertilized_until_day", -1) < day and age >= cd["first"] - 2
                    and day <= LAST_DAY - 3):
                jobs.append({"prio": 2, "pos": (x, y), "act": ["FERTILIZE"], "need": "fert"})
        elif harvestable and (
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

    # build all pasture upfront (herd assembly first; pens fill as animals arrive)
    want_past = TARGETS["SHEEP"] + TARGETS["COW"] - struct_count["PASTURE"]
    empties_sorted = sorted(empties, key=lambda p: _dist(p, (half, half)))
    bi = 0
    for _ in range(max(0, want_past)):
        if bi < len(empties_sorted):
            jobs.append({"prio": 3, "pos": empties_sorted[bi], "act": ["BUILD_PASTURE"], "need": None})
            bi += 1

    # Remaining tiles, nearest-first: wheat (tended daily, keep it close), then
    # strawberry (the money line), then melon out on the far edge.
    n_have = {c: 0 for c in CROPS}
    for _, _, t in plants:
        if t["crop"] in n_have:
            n_have[t["crop"]] += 1
    # Feed wheat first (the herd starves without it), then the cash crops, and
    # only then surplus wheat on whatever is left. Ordering matters: a flat
    # WHEAT_TILES claim ahead of strawberry silently starved it of every tile.
    rest = empties_sorted[bi:]
    plant_counts = {}
    for crop, target, until in (
        ("WHEAT", 2 + n_animals, WHEAT_PLANT_UNTIL),
        ("STRAWBERRY", STRAWBERRY_TILES, STRAWBERRY_PLANT_UNTIL),
        ("MELON", MELON_TILES, MELON_PLANT_UNTIL),
        ("WHEAT", WHEAT_TILES, WHEAT_PLANT_UNTIL),
    ):
        want = max(0, target - n_have[crop] - plant_counts.get(crop, 0)) if day <= until else 0
        take = rest[:want]
        rest = rest[want:]
        for pos in take:
            jobs.append({"prio": 3, "pos": pos, "act": ["PLANT", crop], "need": "seed"})
        plant_counts[crop] = plant_counts.get(crop, 0) + len(take)

    # fertilizer for the strawberry beds has to be carried out from the shed
    if any(j["need"] == "fert" for j in jobs) and shed.get("FERTILIZER", 0) > 0:
        for t in shed_access[:2]:
            jobs.append({"prio": 2, "pos": t, "act": ["PICKUP", "FERTILIZER", 4], "need": "nofert"})

    for x, y in weeds:
        jobs.append({"prio": 4, "pos": (x, y), "act": ["DIG"], "need": None})

    # ---------- assign units ----------
    acts = []
    plant_claims = {c: 0 for c in CROPS}
    for ui, pos in enumerate(unit_pos):
        inv = invs[ui]
        best, best_key = None, None
        for j in jobs:
            need = j["need"]
            if need == "wheat" and inv.get("WHEAT", 0) < 1:
                continue
            if need == "nowheat" and inv.get("WHEAT", 0) >= 2:
                continue
            if need == "fert" and inv.get("FERTILIZER", 0) < 1:
                continue
            if need == "nofert" and inv.get("FERTILIZER", 0) >= 1:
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
        # Final-day haul only: inventory still held at game end is never sold.
        # Mid-season hauling measured net-negative — end-of-day auto-drop already
        # banks everything, so the walk was pure cost.
        nonwheat = sum(n for i, n in inv.items() if i != "WHEAT")
        if day == LAST_DAY and hour >= 8 and nonwheat >= 1 and (best is None or best["prio"] >= 2):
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
    wheat_buffer = 0 if day >= LAST_DAY else int(n_animals * WHEAT_BUFFER_MULT)
    surplus = shed.get("WHEAT", 0) - wheat_buffer
    if surplus > 0:
        orders.append(["SELL", "WHEAT", surplus])
    for item in SELLABLE:
        have = shed.get(item, 0)
        if have > 0:
            orders.append(["SELL", item, have])

    budget = money - 50
    # hire — ramp with the workload rather than paying for idle hands on day 0
    want_hands = next(n for d, n in reversed(HAND_RAMP) if day >= d)
    if hour <= 2 and day <= LAST_DAY:
        cur = len(farm.get("hands", []))
        for _ in range(min(HIRES_PER_TURN, want_hands - cur)):
            orders.append(["HIRE"])
    # land: extra quadrants are worth it once there is a strawberry line to fill
    # them (v3 measured them as a loss when the farm had no work for the tiles)
    n_quad = len(farm.get("unlocked_quadrants", ["NW"]))
    if n_quad < LAND_QUADRANTS and day >= LAND_DAY:
        cost = [1000, 2000, 4000][n_quad - 1]
        if budget >= cost:
            orders.append(["BUY_LAND"])
            budget -= cost
    # feed shortfall
    need_feed = len(unfed) - (shed.get("WHEAT", 0) + carried_wheat)
    if need_feed > 0 and day <= LAST_DAY - 1 and budget > 0:
        n = min(need_feed + 4, max(1, int(budget // 60)))
        orders.append(["BUY_PRODUCT", "WHEAT", n])
        budget -= n * 45
    # seeds
    for crop, njobs in plant_counts.items():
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
        if total < TARGETS[a] and budget >= spec["cost"] + feed_reserve:
            orders.append(["BUY_ANIMAL", a, 1])
            budget -= spec["cost"]

    return {"farmer": acts[0], "hands": acts[1:], "market": orders[:10]}
