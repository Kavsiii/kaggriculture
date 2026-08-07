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

# Kaggle submission note: bundle this file together with policy.py (tar.gz, main.py at root).
import policy

# ---------- tunables ----------
FEED_CARRY = 8                     # wheat per PICKUP for feeding walks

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
    # "ongoing" marks a crop that re-yields on an interval instead of once:
    # strawberry yields every 2 days from age 10, up to 4 times, then decays
    # to weed (engine CROPS: interval 2, max_yield 4, ongoing True).
    # Harvesting it like a one-shot crop throws away three of its four
    # yields, so the harvest rule below branches on this flag.
    "WHEAT": {"seed": 10, "first": 2, "myd": 4, "cap": 4, "ongoing": False},
    "MELON": {"seed": 80, "first": 10, "myd": 12, "cap": 10, "ongoing": False},
    "STRAWBERRY": {"seed": 100, "first": 10, "myd": 10, "cap": 10, "ongoing": True},
}

# Strategic decisions (crop-planting targets, market orders) live behind this
# policy interface; Phase 2 swaps in a learned policy without touching this file.
def _build_policy():
    """Use learned weights when they ship beside this file, else the heuristic.

    The submission bundle is main.py + policy.py + policy_learned.py +
    weights.npz. In the repo there is no weights.npz, so the heuristic runs and
    test_policy.py's byte-identical stream tests still guard v8 behaviour.
    Any failure here falls back rather than raising: an exception at import
    forfeits the episode, and the heuristic is a known-good agent.
    """
    import os
    # Kaggle's agent loader execs this source WITHOUT defining __file__, so
    # referencing it raises NameError at import time and forfeits the episode.
    # Probe both the module's own directory (when __file__ exists) and cwd.
    here = os.path.dirname(os.path.abspath(globals().get("__file__", "."))) \
        if globals().get("__file__") else os.getcwd()
    for w in (os.path.join(here, "weights.npz"), "weights.npz"):
        if os.path.exists(w):
            try:
                import policy_learned
                return policy_learned.LearnedPolicy(w)
            except Exception:
                break
    # v13, found by CMA-ES (runs/cmaes_v3) optimising against field_proxy.py
    # rather than against our own incumbent. Selected on dev seeds 201-240
    # and 261-300; holdout 31-50 was confirmatory only.
    #
    # On the untouched holdout, both seats:
    #   vs field_proxy  100% (40/40)  $118,203 vs $108,109  seat split 0.5%
    #   vs v12           60.0%        $108,040 vs $106,943
    #   vs v10          100%          $101,105 vs  $78,389
    #
    # Beating our own lineage means little on its own -- v11 beat v10 on
    # 100% of holdout games and still lost to the field 5-95. The number
    # that moved here is the field one: v12 scored 85%, v13 scores 100%.
    #
    # Two sibling candidates beat the field 97.5% and 88.8% but LOST to v12
    # (9.0%, 13.8%) -- opponent-specific overfitting. This config was picked
    # because it is the only one strong against both.
    #
    # Do not judge any of these by self-play: v12's mirror median is LOWER
    # than v11's despite beating it 100% head-to-head, because an aggressive
    # strategy crashes prices against a copy of itself. NOTES records the
    # same trap for v8 vs v7.
    #
    # HeuristicPolicy's own constructor defaults stay at v8 so
    # test_policy.py keeps proving the refactor reproduces v8 byte-for-byte.
    # v14 = v13 + mid-season hauling once a unit carries 8+ units of produce.
    #
    # "Mid-season hauling is net-negative" was measured under the OLD routing
    # and is now false at the right threshold -- the same reversal shape as
    # strawberry (0-20 -> our biggest lever) and land (10/10 losses -> 10/10
    # wins). It is threshold-sensitive, not monotone: >=2 and >=4 and >=6 all
    # still lose; >=8 wins; >=10 and >=12 are neutral.
    #
    #   vs frozen v13, dev 201-240   88.8%   $112,812 vs $109,243
    #   vs frozen v13, dev 261-300   82.5%   $109,004 vs $105,875
    #   vs frozen v13, HOLDOUT 31-50 85.0%   $106,569 vs $103,630, split 0.9%
    #   vs field_proxy, HOLDOUT      100%    $118,446 vs $107,317
    #   vs REAL field tapes          still 0/28, but our median rises
    #                                $107,456 -> $112,251
    #
    # Waste is equal or better on every Class A counter: crop deaths
    # 32.2 -> 31.2, animals lost 2.7 -> 1.8, PASS 18.0% -> 16.0%.
    return policy.HeuristicPolicy(
        strawberry_tiles=39, melon_tiles=16, wheat_tiles=23,
        targets={"COW": 7, "SHEEP": 9}, land_quadrants=3,
        hires_per_turn=7, wheat_buffer_mult=1.3, haul_threshold=8,
    )


POLICY = _build_policy()


def _step_toward(pos, target):
    dx, dy = target[0] - pos[0], target[1] - pos[1]
    if abs(dx) >= abs(dy) and dx != 0:
        return ["EAST"] if dx > 0 else ["WEST"]
    if dy != 0:
        return ["SOUTH"] if dy > 0 else ["NORTH"]
    return ["PASS"]


def _dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _opp_summary(opp_farm):
    """One cheap 10x10 scan of the opponent's public farm -> ctx["farm_opp"].

    Only the scalars features.py's layout needs (money, melon_tiles,
    animals, quadrants) — a Phase 2 policy consumes these, main.py's own
    executor never reads them.
    """
    tiles = opp_farm.get("tiles") or []
    melon_tiles = 0
    animals = 0
    for row in tiles:
        for t in row:
            if isinstance(t, dict):
                k = t.get("kind")
                if k == "PLANT" and t.get("crop") == "MELON":
                    melon_tiles += 1
                elif k == "PASTURE" and t.get("animal"):
                    animals += 1
    return {
        "money": opp_farm.get("money", 0),
        "melon_tiles": melon_tiles,
        "animals": animals,
        "quadrants": len(opp_farm.get("unlocked_quadrants", ["NW"])),
    }


def agent_with_policy(obs, pol):
    """Same executor as agent(), but takes its strategic policy as an
    argument instead of reading the module-global POLICY. This lets
    policy_learned.make_agent build a self-contained closure per weight set
    — two closures over two different `pol` objects are genuinely
    independent agents, unlike a closure that reads a shared module global
    (which two callers would silently clobber for each other)."""
    farms = obs.get("farms") or []
    me = obs.get("player", 0)
    if me >= len(farms):
        return {"farmer": ["PASS"], "hands": [], "market": []}
    farm = farms[me]
    opp_idx = 1 - me
    farm_opp = (_opp_summary(farms[opp_idx]) if 0 <= opp_idx < len(farms)
                else {"money": 0, "melon_tiles": 0, "animals": 0, "quadrants": 0})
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

    if day <= pol.last_day - 1:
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
            elif t["consecutive_unwatered"] >= 1 and day < pol.last_day:
                jobs.append({"prio": 0, "pos": (x, y), "act": ["WATER"], "need": None})
        cap = cd["cap"]
        harvestable = t.get("yield_units", 0) > 0 and age >= cd["first"]
        if harvestable and (
            cd.get("ongoing")  # re-yielding crop: take every yield as it lands
            or (age >= cap and t["watered_today"]) or age > cap or day == pol.last_day
        ):
            jobs.append({"prio": 1, "pos": (x, y), "act": ["HARVEST"], "need": None})

    for x, y, t in animals:
        yu = t.get("yield_units", 0)
        if yu >= 2 or (day == pol.last_day and yu >= 1):
            jobs.append({"prio": 1, "pos": (x, y), "act": ["HARVEST"], "need": None})
        if t.get("fertilizer_available"):
            jobs.append({"prio": 2, "pos": (x, y), "act": ["COLLECT_FERTILIZER"], "need": None})
        if not t.get("cared_today") and day <= pol.last_day - 2 and t.get("fed_today"):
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
    want_past = pol.targets["SHEEP"] + pol.targets["COW"] - struct_count["PASTURE"]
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
    # Strategic crop targets live in policy.py; this loop just turns the
    # policy's claim counts into PLANT jobs on the nearest free tiles.
    rest = empties_sorted[bi:]
    ctx = {
        "day": day, "hour": hour, "money": money, "n_animals": n_animals,
        "n_have": n_have, "shed": shed, "seeds": seeds, "farm": farm,
        "market": obs.get("market"), "available_tiles": len(rest),
        "unfed_count": len(unfed), "carried_wheat": carried_wheat,
        "animal_count": animal_count,
        "carried_animals": {a: sum(inv.get(a, 0) for inv in invs) for a in ANIMALS},
        # Feature-extraction fields (features.py, Phase 2) — HeuristicPolicy
        # ignores all of these; only a learned policy reads them.
        "empties": len(empties), "weeds": len(weeds), "unfed": len(unfed),
        "quadrants": len(farm.get("unlocked_quadrants", ["NW"])),
        "hands": len(farm.get("hands", [])),
        "farm_opp": farm_opp, "pastures": struct_count["PASTURE"],
        # Seat identity (obs["player"], 0 or 1). HeuristicPolicy ignores it;
        # policy_learned.LearnedPolicy uses it to key its once-per-day knob
        # cache per farm, so one LearnedPolicy instance can safely serve
        # both seats of a mirrored self-play episode without one farm's
        # decision overwriting the other's mid-day.
        "player": me,
    }
    plant_counts = {}
    for crop, take_n in pol.crop_plan(ctx):
        take = rest[:take_n]
        rest = rest[take_n:]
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
    # haul_threshold: also haul mid-season once a unit carries this much
    # produce. 0 keeps the final-day-only rule byte-identical to v13. The
    # field DROPs 1.1% of its actions against our 0.2%, so the "mid-season
    # hauling is net-negative" verdict -- measured under the old routing --
    # is worth re-testing rather than inherited.
    haul_threshold = getattr(pol, "haul_threshold", 0)
    hauling = {
        ui for ui in free
        if sum(n for i, n in invs[ui].items() if i != "WHEAT")
        >= (1 if (day == pol.last_day and hour >= 8)
            else (haul_threshold if haul_threshold else 10 ** 9))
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
    ctx["plant_counts"] = plant_counts
    orders = pol.market_orders(ctx)

    return {"farmer": acts[0], "hands": acts[1:], "market": orders[:10]}


def agent(obs):
    """Kaggle entry point. Thin wrapper around agent_with_policy(obs, POLICY)
    so the module-global POLICY stays the single source of truth for the
    default (non-learned) agent — test_policy.py's byte-identical stream
    tests are the guard that this wrapper changes nothing about behaviour."""
    return agent_with_policy(obs, POLICY)
