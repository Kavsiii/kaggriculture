"""Kaggriculture agent v6: three-quadrant melon farm with cows + sheep.

Routing was the bottleneck, and fixing it changed what strategy is affordable.
Two rules do the work: a unit finishes every job on the tile it already stands
on (one walk buys ~4 animal actions instead of 1), and jobs are matched to
their nearest free unit globally rather than units picking in index order.

That unlocked land. Extra quadrants lost 10/10 under v4's routing and win
10/10 under v5's — same purchase, opposite verdict — because the farm can now
service tiles it could only previously reach. Melon then scales to 28 tiles.
Strawberry was retested on the fixed routing and still loses (0-20).

Stateless greedy job assignment each turn. Assumes default config (24x30=720)."""

# ---------- tunables ----------
TARGETS = {"COW": 8, "SHEEP": 6}   # no geese: 0 tiles across every top agent sampled
MELON_TILES = 28                   # peak measured on the 3-quadrant farm
WHEAT_TILES = 30                   # surplus beyond feed is sold; capped by free tiles
WHEAT_PLANT_UNTIL = 24             # harvest by day 28
MELON_PLANT_UNTIL = 19             # harvest by day 29
HAND_RAMP = ((0, 4), (6, 6), (9, 12))  # (from_day, hands) — matches top agents' curve
HIRES_PER_TURN = 4
FEED_CARRY = 8                     # wheat per PICKUP for feeding walks
WHEAT_BUFFER_MULT = 1.5            # shed wheat kept back from selling, x animal count
LAST_DAY = 29
LAND_QUADRANTS = 3                 # NW+NE+SW. The 4th quadrant measured worse,
LAND_DAY = 3                       # exactly where every top agent stopped too.

# ---------- game constants (mirror engine) ----------
ANIMALS = {
    "COW":   {"cost": 400, "structure": "PASTURE"},
    "SHEEP": {"cost": 500, "structure": "PASTURE"},
}
CROPS = {
    # "myd" drives the watering-bonus window and must match the engine's
    # max_yield_day. "cap" is the age at which yield actually stops rising, which
    # is when the tile should be harvested and recycled. They differ for melon:
    # the engine's window is ages 6-12, but base 1 + one unit per watered day
    # reaches max_yield 6 at age 10, so ages 11-12 are dead tile-days.
    "WHEAT": {"seed": 10, "first": 2, "myd": 4, "cap": 4},
    "MELON": {"seed": 80, "first": 10, "myd": 12, "cap": 10},
}
# Everything except wheat (held back as feed) is sold on sight. A price gate was
# tried and removed: at this production scale the town drains faster than we
# supply, so premium prices sit ABOVE base all season and the gate never fired.
# It could only ever block a sale, and unsold stock scores $0 at season end.
SELLABLE = ("FERTILIZER", "WOOL", "MILK", "MELON")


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
    # NW is never locked so this is never empty in practice, but min() on an
    # empty sequence raises, and any exception forfeits the episode.
    shed_access = [t for t in shed_tiles if unlocked(*t)] or shed_tiles

    # ---------- scan farm ----------
    plants, animals, weeds, empties = [], [], [], []
    empty_structs = {"PASTURE": []}
    struct_count = {"PASTURE": 0}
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
                elif k == "PASTURE":
                    struct_count[k] += 1
                    if t.get("animal"):
                        animals.append((x, y, t))
                        # .get guard: a COOP/GOOSE can only appear if a future
                        # version reintroduces them, but a KeyError forfeits the
                        # whole episode, so it is not worth the risk.
                        if t["animal"] in animal_count:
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
        cap = cd["cap"]
        harvestable = t.get("yield_units", 0) > 0 and age >= cd["first"]
        if harvestable and (
            (age >= cap and t["watered_today"]) or age > cap or day == LAST_DAY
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

    # Place bought animals onto structures. Cows and sheep share the pasture
    # pool, so hand out distinct tiles — slicing both from index 0 puts two
    # PLACE jobs on one tile and one of them no-ops.
    claimed = {s: 0 for s in empty_structs}
    for a, spec in ANIMALS.items():
        struct = spec["structure"]
        if shed.get(a, 0) > 0 and empty_structs[struct]:
            for t in shed_access[:1]:
                jobs.append({"prio": 1, "pos": t, "act": ["PICKUP", a, 1], "need": "no" + a})
        carried = sum(inv.get(a, 0) for inv in invs)
        if carried > 0:
            free_pens = empty_structs[struct][claimed[struct]:claimed[struct] + carried]
            for pos in free_pens:
                jobs.append({"prio": 1, "pos": pos, "act": ["PLACE", a], "need": a})
            claimed[struct] += len(free_pens)

    # build all pasture upfront (herd assembly first; pens fill as animals arrive)
    want_past = TARGETS["SHEEP"] + TARGETS["COW"] - struct_count["PASTURE"]
    empties_sorted = sorted(empties, key=lambda p: _dist(p, (half, half)))
    bi = 0
    for _ in range(max(0, want_past)):
        if bi < len(empties_sorted):
            jobs.append({"prio": 3, "pos": empties_sorted[bi], "act": ["BUILD_PASTURE"], "need": None})
            bi += 1

    n_have = {c: 0 for c in CROPS}
    for _, _, t in plants:
        if t["crop"] in n_have:
            n_have[t["crop"]] += 1
    # Feed wheat first (the herd starves without it), then melon, then surplus
    # wheat on whatever is left. Ordering matters: a flat WHEAT_TILES claim
    # ahead of the cash crops silently starves them of every tile.
    # Never plant at hour 23: a seed starts at consecutive_unwatered=1 and the
    # end-of-day refresh runs on that same step, so it is weeded before it can
    # ever be watered. Hour 22 is still fine — it can be watered at 23.
    rest = empties_sorted[bi:]
    plant_counts = {}
    for crop, target, until in (
        ("WHEAT", 2 + n_animals, WHEAT_PLANT_UNTIL),
        ("MELON", MELON_TILES, MELON_PLANT_UNTIL),
        ("WHEAT", WHEAT_TILES, WHEAT_PLANT_UNTIL),
    ):
        want = (max(0, target - n_have[crop] - plant_counts.get(crop, 0))
                if day <= until and hour < 23 else 0)
        take = rest[:want]
        rest = rest[want:]
        for pos in take:
            jobs.append({"prio": 3, "pos": pos, "act": ["PLANT", crop], "need": "seed"})
        plant_counts[crop] = plant_counts.get(crop, 0) + len(take)

    for x, y in weeds:
        jobs.append({"prio": 4, "pos": (x, y), "act": ["DIG"], "need": None})

    # ---------- assign units ----------
    acts = [None] * len(unit_pos)
    plant_claims = {c: 0 for c in CROPS}
    free = set(range(len(unit_pos)))
    # Final-day haul: inventory still held at game end is never sold. Mid-season
    # hauling measured net-negative (end-of-day auto-drop banks everything).
    # A haul-eligible unit may still take urgent (prio<=1) jobs, as before.
    hauling = {
        ui for ui in free
        if day == LAST_DAY and hour >= 8
        and sum(n for i, n in invs[ui].items() if i != "WHEAT") >= 1
    }

    def eligible(ui, j):
        inv = invs[ui]
        need = j["need"]
        if ui in hauling and j["prio"] >= 2:
            return False
        if need == "wheat" and inv.get("WHEAT", 0) < 1:
            return False
        if need == "nowheat" and inv.get("WHEAT", 0) >= 2:
            return False
        if need == "seed" and plant_claims[j["act"][1]] >= seeds.get(j["act"][1], 0):
            return False
        if need in ANIMALS and inv.get(need, 0) < 1:
            return False
        if isinstance(need, str) and need.startswith("no") and need[2:] in ANIMALS \
                and invs[ui].get(need[2:], 0) >= 1:
            return False
        return True

    def take(ui, j):
        jobs.remove(j)
        if j["need"] == "seed":
            plant_claims[j["act"][1]] += 1
        free.discard(ui)
        pos = unit_pos[ui]
        acts[ui] = j["act"] if pos == tuple(j["pos"]) else _step_toward(pos, j["pos"])

    # R1: finish the tile you stand on before anything else — one walk buys
    # every action the tile needs, not just the first. Worth ~4 walks/animal/day.
    for ui in sorted(free):
        here = [j for j in jobs if tuple(j["pos"]) == unit_pos[ui] and eligible(ui, j)]
        if here:
            take(ui, min(here, key=lambda j: j["prio"]))

    # R2: globally best (priority, distance) pairing each round, rather than
    # letting units pick in index order. Stability falls out of determinism —
    # a unit mid-walk stays its target's nearest unit, so no stored state.
    while free and jobs:
        best = None
        for j in jobs:
            for ui in free:
                if not eligible(ui, j):
                    continue
                k = (j["prio"], _dist(unit_pos[ui], j["pos"]), ui)
                if best is None or k < best[0]:
                    best = (k, j, ui)
        if best is None:
            break
        take(best[2], best[1])

    # Leftovers: haul on the final day, else idle. (Pre-positioning idle units
    # toward pending work was measured as a dead knob — R1+R2 already claim
    # every unit that has anything to do.)
    for ui in sorted(free):
        pos = unit_pos[ui]
        if ui in hauling:
            tgt = min(shed_access, key=lambda t: _dist(pos, t))
            acts[ui] = ["DROP"] if pos == tgt else _step_toward(pos, tgt)
        else:
            acts[ui] = ["PASS"]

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
    want_hands = next((n for d, n in reversed(HAND_RAMP) if day >= d), 0)
    if hour <= 2 and day <= LAST_DAY:
        cur = len(farm.get("hands", []))
        for _ in range(min(HIRES_PER_TURN, want_hands - cur)):
            orders.append(["HIRE"])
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
