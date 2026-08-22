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
    """The shipped strategy. Bundle is main.py + policy.py, nothing else.

    A learned-weights branch used to live here, probing for a weights.npz
    beside this file. v10 was the only agent that ever used it, it lost 0/28
    to real field replays, and every version since has been a pure
    heuristic -- so the branch was dead code guarding a path nothing takes.
    """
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
    #
    # v15 = v14 + urgent_feed_prio, mined from the 2026-08-07 top-25 cohort.
    # An animal already at consecutive_unfed == 1 escapes in tonight's refresh
    # (kaggriculture.py:795); v14 filed that FEED at prio 0, level with a
    # routine watering, and lost 1.5 animals an episode where the cohort loses
    # 0.07. Making the last-day feed (and the wheat fetch that enables it)
    # outrank everything takes animal losses to ZERO.
    #
    #   vs frozen v14, dev 201-240      85.0%   $111,949 vs $109,556
    #   vs frozen v14, dev 261-300      83.8%   $111,052 vs $108,513
    #   vs frozen v14, HOLDOUT 31-50    80.0%   $108,238 vs $106,115, split $598
    #   vs NOTEBOOK proxy, HOLDOUT       100%   $116,473 vs $104,351
    #   vs SEB proxy, HOLDOUT            100%   $111,523 vs  $90,772
    #   vs 100 real cohort tapes        still 0/200, mean $99,699 -> $102,133
    #
    # The same urgency applied to *watering* loses 2.5% and was rejected:
    # rescuing a dying tile drags a unit across the farm and displaces a
    # bonus-window watering worth more than the tile. Only the feed half wins.
    #
    # cows 7 -> 8 beats this config 66.2%/62.5% head-to-head but is NEUTRAL on
    # the tapes (mean $99,864, median down $1,843), so it was not shipped --
    # beating our own lineage is exactly the signal that misled v11.
    # v16 = v15 + pasture_cap_before_land=11, mined from the same cohort.
    # At day 18 their pens sit a mean 1.29 tiles from shed access; ours sat
    # 2.81. Not a tile-ordering bug -- v15 builds all 16 pens by day 2, when
    # only NW is unlocked, so they can only spread away from the shed, and a
    # pen never moves. Capping the pre-land build at 11 lets the last five
    # ring the shed from the other quadrants: 2.81 -> 1.88, same pen count.
    # Animals are the highest-frequency job on the farm (FEED and CARE daily,
    # and FEED needs a wheat PICKUP at the shed first), so every tile saved
    # is paid back twice a day all season.
    #
    #   vs frozen v15, dev 201-240      95.0%   $115,582 vs $112,786
    #   vs frozen v15, dev 261-300      83.8%   $112,826 vs $110,222
    #   vs frozen v15, HOLDOUT 31-50    85.0%   $113,696 vs $111,278, split $954
    #   vs frozen v14, HOLDOUT 31-50    97.5%   $114,964 vs $108,733
    #   vs NOTEBOOK / SEB proxy         100% / 100% on holdout
    #   vs 100 real cohort tapes        mean $102,133 -> $106,649
    #
    # Threshold-sensitive, not monotone -- 10 scores 0.0% and 15 scores 0.0%,
    # while 11/12/13 win 83.8/85.0/71.2 on unseen seeds. It is a plateau with
    # cliffs on both sides, the same shape as haul_threshold.
    # REVERTED to v15. v16 shipped `pasture_cap_before_land=11` and it is a
    # regression on the real leaderboard, which every simulated gate missed.
    #
    #                     LB score   real games   win%   our bank   opp bank
    #   v15 (55316402)     1017.8        32      62.5%   $120,976   $111,946
    #   v16 (55319646)      937.2        33      48.5%   $120,856   $116,545
    #
    # Auditing our own 14 real games per version shows the mechanism firing
    # and backfiring: pens did move to a mean 1.88 tiles from shed access
    # (from 2.81), and they took the shed-adjacent ground the crops needed --
    # crop deaths 31.6 -> 35.1, PASS 153 -> 173 per 1k actions.
    #
    # Not resubmitted: the leaderboard already scores our best ACTIVE
    # submission, v15 holds 1017.8, and re-uploading the same code would only
    # start a third agent at 600.
    # v17 = v15 + sell_impact_rank. The first change graded against a REAL
    # opponent: a transcribed top-30 route (`route_mine.py`), which reproduces
    # the cohort's $141k bank and beats every version we own 0/40. Against it
    # `field_proxy_v2` is inverted by ~$52k, so every earlier ablation in
    # NOTES was graded with the sign flipped.
    #
    # Among the SELLs we have ALREADY decided to make, commit the one that
    # craters its own quote hardest first: I = q * max(0, p(s) - p(s+q)). The
    # market is one shared inventory, so after our order lands the price is
    # lower for both players. Nothing is created, resized or dropped and no
    # non-SELL order moves -- see policy.rank_sells_by_impact.
    #
    #   margin vs 2 real routes, dev 201-240 / unseen 261-300 / holdout 31-50
    #     +$1,417  +$3,693  |  +$2,988  +$3,843  |  +$3,517  +$1,474
    #   positive in 6 of 6 cells; mechanism verified firing (35 of 36
    #   eligible turns reordered, 796 units promoted, over a full episode)
    #
    # Win rate against those routes stays 0/80 -- they bank $141k to our
    # $103k. The route gate is a CEILING test; our real ladder opponents sit
    # near 950 rating, where v15 already wins 62.5%.
    #
    # v18 = v17 + pasture_cap_before_land=11.
    #
    # v17 RESULT: null. 1017.4 after 55 episodes against v15's frozen 1021.8,
    # win rate 59.3% against 60.5%. Exactly as predicted before shipping -- a
    # $1.4-3.8k margin gain against a -$38k deficit was never resolvable on
    # the ladder. Do not ship changes that small again.
    #
    # pasture_cap_before_land=11 is v16's change, which the ladder now rates
    # WORSE with 66 episodes (970.3, 52.3% lifetime, 42.1% in the window it
    # shared with v17). Included anyway, deliberately, because:
    #
    #   - `sellrank_pasture11` is the strongest configuration any instrument
    #     we own has measured: +$6,749 margin over v15 on confirm seeds
    #     281-300 vs two real routes, and the only delta to gain our own bank
    #     in all four route x seed cells;
    #   - the two were never tested TOGETHER on the ladder -- v16 was
    #     pasture11 alone and v17 was sellrank alone;
    #   - the next submission evicts v16 (oldest active, 970.3, contributing
    #     nothing), so the slot costs us nothing.
    #
    # It is informative either way. Near 1020+ and the route gate has real
    # predictive value; near 970 and pasture11 is genuinely bad and the route
    # gate is a better opponent but still not a ship oracle.
    # v19 = v18 with melon_tiles 16 -> 12 and wheat_tiles 23 -> 31, the only
    # mix change that survived the 1.32.7 demand cut on three separate seed
    # bands (route-gated against 24 real band routes, both seats):
    #
    #                       screen 201-220   confirm 261-300   HOLDOUT 31-50
    #   melon12+wheat31           --            +2.4pp/15-24     +1.5pp/16-24
    #   melon12                 +3.5pp          +1.8pp/13-24     +0.8pp/15-24
    #   wheat31                 +0.2pp          +0.2pp/24-24     +0.0pp/23-24
    #
    # Melon is the one product the town now barely buys -- it is in NO shop
    # menu and the town centre's drain fell from 140 units a season to 30 --
    # and we were selling 132 units into it, which is why it ends the season
    # at $10. But cutting it further is a cliff, not a slope: melon8 is
    # -19.7pp and melon0 is -40.9pp. Melon still earns $128/unit on the way
    # down and nothing else can use those tiles as well; strawberry, our
    # biggest earner at $190/unit, is tile-bound at 35 of its 39-tile target,
    # so freeing 4 melon tiles is exactly what it can absorb.
    #
    # Read the size honestly: +1.5-2.4pp is below this repo's own standing bar
    # of >10pp for a submission slot, and NOTES already records that the
    # ladder needs ~40 submissions to resolve 5pp. This is a free correction
    # in the right direction, not a reason to spend a slot.
    #
    # v20 = v19 + shop_demand_herd at sheep_floor=5. The first thing this
    # agent has ever read off the town's demand side: WOOL has exactly one
    # buyer, YARN_STORE, shop unlocks have been drawn WITH replacement since
    # 1.32.5, and it is absent from 34.4% of games. Rather than commit 9 sheep
    # blind on day 10, the sheep target tracks the YARN_STORE instances the
    # town has ALREADY unlocked, so the flock is deferred while wool has no
    # confirmed buyer and restored the moment one appears.
    #
    # Route-gated against 24 real band routes, both seats, paired per route
    # against a v19 control:
    #
    #                    screen 201-220   confirm 261-300   HOLDOUT 31-50
    #   win% (ladder)     +2.29 +/-1.12    +2.92 +/-1.01    +1.15 +/-1.00
    #   bank             +$1,685 +/-240   +$1,757 +/-137   +$1,843 +/-305
    #   routes bank-up        21/24            24/24            22/24
    #
    # The win% channel is 1.1 sigma on holdout -- NOT significant, and it
    # softened from the two tuning bands, which is what a partly seed-fitted
    # effect looks like. The bank channel is 6 sigma and agrees to within
    # $160 across three independent bands. Both are positive everywhere.
    #
    # What makes this shippable is the mechanism check rather than either
    # number. On the 20 holdout seeds the gate fires 65% of the time (matches
    # the (7/8)^3 prediction), games with an early YARN_STORE come out
    # byte-identical 7/7, and the herd actually ends smaller in only 6 -- the
    # other gated games get their flock back when a yarn store lands late.
    # All 6 no-yarn-all-season games gain, mean +$7,513; the single loss
    # (seed 39, -$3,451) is a game that ended with THREE yarn stores, where
    # deferring is supposed to cost. Right games, right direction, inert
    # everywhere else.
    #
    # sheep_floor is a hedge, not a cut, and the sweep says so loudly:
    # floor 0 (defer the whole flock) is -21.0pp on 2/24 routes. Sheep bought
    # after a late confirmation make almost no wool, and wool is $24.6k of
    # revenue, so abstaining forfeits far more than the glut costs. The curve
    # is single-peaked: 0 -> -21.0, 3 -> +1.0, 5 -> +2.3, 6 -> +1.9,
    # 7 -> +0.5, 9 -> 0.0 (v19 by construction).
    return policy.HeuristicPolicy(
        strawberry_tiles=39, melon_tiles=12, wheat_tiles=31,
        targets={"COW": 7, "SHEEP": 9}, land_quadrants=3,
        hires_per_turn=7, wheat_buffer_mult=1.3, haul_threshold=8,
        urgent_feed_prio=-1, sell_impact_rank=True,
        pasture_cap_before_land=11,
        shop_demand_herd=True, sheep_floor=5,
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

    # An animal already at consecutive_unfed == 1 escapes in tonight's refresh
    # unless it is fed today, so it outranks an animal that is merely hungry.
    starving = [(x, y) for x, y, t in animals
                if not t.get("fed_today") and t.get("consecutive_unfed", 0) >= 1]

    if day <= pol.last_day - 1:
        for x, y in unfed:
            prio = pol.urgent_feed_prio if (x, y) in set(starving) else 0
            jobs.append({"prio": prio, "pos": (x, y), "act": ["FEED"], "need": "wheat"})
        # fetch wheat for feeders
        if len(unfed) > carried_wheat and shed.get("WHEAT", 0) > 0:
            n = min(FEED_CARRY, shed.get("WHEAT", 0))
            # The fetch has to outrank the feed it enables, or the carrier
            # loses the race to a unit that is already holding wheat.
            fetch_prio = pol.urgent_feed_prio if starving else 0
            for t in shed_access[:2]:
                jobs.append({"prio": fetch_prio, "pos": t,
                             "act": ["PICKUP", "WHEAT", n], "need": "nowheat"})

    for x, y, t in plants:
        crop = t["crop"]
        if crop not in CROPS:
            continue
        cd = CROPS[crop]
        age = day - t["planted_day"]
        ws = (cd["myd"] + 1) // 2
        in_window = ws <= age <= cd["myd"]
        if not t["watered_today"]:
            # consecutive_unwatered == 1 means tonight's refresh weeds this
            # tile unless it is watered today; an in-window watering only
            # buys a yield bonus. Losing the tile costs the seed and every
            # remaining yield, so the dying tile goes first.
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
        # The fed_today gate is deliberate but NOT an engine requirement --
        # the refresh tests `cared_today and fed_today` at nightfall
        # (`kaggriculture.py:806`), so either order banks the bonus. Dropping
        # the gate does raise CARE completion (82.5% -> 88.8%, mean hour
        # 12.2 -> 9.7, against the cohort's 92.8% / 8.1) and LOSES $2,464 of
        # tape-gate mean: animal yield caps at max_held 6, so the extra care
        # displaces watering and harvest for a bonus that is often discarded.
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
    # A pen built while only NW exists can never sit on the shed's other
    # three sides. Cap how many are built before the farm opens up so the
    # remainder can ring the shed once land is bought.
    n_quadrants = len(farm.get("unlocked_quadrants") or ["NW"])
    if n_quadrants < pol.land_quadrants:
        want_past = min(want_past,
                        max(0, pol.pasture_cap_before_land - struct_count["PASTURE"]))
    empties_sorted = sorted(empties, key=lambda p: _dist(p, (half, half)))
    bi = 0
    for _ in range(max(0, want_past)):
        if bi < len(empties_sorted):
            jobs.append({"prio": 3, "pos": empties_sorted[bi],
                         "act": ["BUILD_PASTURE"], "need": None})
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
        # Shop instances the town has unlocked so far. Shared across both
        # seats (the engine assigns the same town dict to every player's
        # observation), drawn WITH replacement since 1.32.5, so this list may
        # name the same shop more than once and its length is the number of
        # draws resolved, not the variety. Read only when
        # shop_demand_herd is on; HeuristicPolicy .get()s it so a caller
        # building the older 21-field ctx still works.
        "unlocked_shops": list((obs.get("town") or {}).get("unlocked_shops") or []),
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
        # `rest` is nearest-first. Handing wheat the FAR end instead
        # reproduces the cohort's crop layout almost exactly (wheat 2.11 ->
        # 5.33, strawberry 5.50 -> 4.40 against their 4.84 / 4.47) and loses
        # 2.5%: they buy ~760 wheat an episode, we grow ours, so near-shed
        # wheat is short-hauled for us and free for them.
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

    # Leftovers: haul on the final day, else idle. Pre-positioning idle units
    # was tried twice and neither form works. Toward *pending* work it is a
    # no-op -- R1+R2 already claim every unit with a job available. Toward
    # work that does not exist yet (the shed, the nearest animal, tomorrow's
    # watering) it wins 63-70% head-to-head and is EXACTLY neutral against
    # real cohort tapes (mean $106,650 against v16's $106,649), because it
    # only relabels PASS as MOVE: moves per productive action went 1.37 ->
    # 1.54 with the productive share unchanged at 34.8%. Moves-per-productive
    # is not a defect metric, for the same reason PASS% is not.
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
