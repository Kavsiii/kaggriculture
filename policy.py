"""Strategic decisions — the ~9.5% of emissions that are real choices.

The executor in main.py handles the mechanically-forced 97.4% (water a dry
plant, feed a hungry animal, harvest a ripe crop). Only the decisions below are
learnable, so only these are behind an interface that Phase 2 can swap.
"""
import math


# Engine price curve, transcribed from kaggriculture.py's MARKET_PARAMS so the
# bundle stays stdlib-only (fastsim is a dev tool and is never shipped).
# Fields: base, I0, T, below_func, below_target, above_func, above_target.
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
_PRICE_FLOOR = 1
_MAX_MARKET_ORDERS = 10   # engine default maxMarketOrdersPerTurn
# Engine 1.32.7 scarcity hinge for CARROT/TOMATO/EGG: linear in x/T below the
# knee, quadratic above it. f(T) == 1, so `target` keeps its usual meaning.
_HINGE_GAIN = 8.0


def _shape(func, x, t=None):
    x = max(0.0, x)
    if func == "hinge":
        if not t or t <= 0:
            return x
        u = x / t
        return u + _HINGE_GAIN * max(0.0, u - 1.0) ** 2
    if func == "sq":
        return x * x
    if func == "sqrt":
        return math.sqrt(x)
    if func == "log":
        return math.log(1.0 + x)
    if func == "log10":
        return math.log10(1.0 + x)
    return x


def quote(item, inventory):
    """The engine's unit price for `item` at shared market `inventory`.

    Differentially tested against fastsim.price, which is itself gated exactly
    against the reference engine.
    """
    params = _MARKET.get(item)
    if params is None:
        return 0
    base, i0, t, bf, bt, af, at = params
    if inventory < i0:
        amp = bt * base / _shape(bf, t, t)
        p = base + amp * _shape(bf, i0 - inventory, t)
    else:
        amp = at * base / _shape(af, t, t)
        p = base - amp * _shape(af, inventory - i0, t)
    return max(_PRICE_FLOOR, int(round(p)))


def sell_impact(item, quantity, inventory):
    """How much quote damage our OWN order does: q * max(0, p(s) - p(s+q)).

    The market is one shared inventory (`kaggriculture.py:522,589,636`): a SELL
    adds a unit to it and lowers the next quote for BOTH players. Orders are
    processed in the order we submit them, so among the SELLs we have already
    decided to make, the one that will crater its own price hardest is the one
    worth committing first -- afterwards the price is lower for everyone,
    including the opponent.

    This ranks by TOTAL self-inflicted damage rather than by unit price: a
    large cheap order can outrank a small expensive one when its nonlinear
    impact is bigger. It makes no claim about the opponent's current order.
    """
    if quantity <= 0:
        return 0.0
    return quantity * max(0, quote(item, inventory) - quote(item, inventory + quantity))


def rank_sells_by_impact(orders, inventory):
    """Reorder ONLY the contents of existing SELL slots, by descending impact.

    Deliberately the smallest possible intervention. Invariants, all asserted
    by tests/test_sell_impact.py:

      - identical multiset of orders in, identical multiset out;
      - every non-SELL order keeps its exact index -- moving a SELL ahead of a
        BUY or HIRE changes cash availability and forks the whole production
        trajectory, which is a much larger and unmeasured change;
      - same SELL products and same quantities; nothing is created, resized,
        split or dropped;
      - only slots below the engine's 10-order cap participate, so the set of
        orders that actually reaches the engine is unchanged.
    """
    if not inventory:
        return orders
    slots = [i for i, o in enumerate(orders[:_MAX_MARKET_ORDERS])
             if isinstance(o, list) and len(o) >= 3 and o[0] == "SELL"]
    if len(slots) < 2:
        return orders
    ranked = sorted((orders[i] for i in slots),
                    key=lambda o: -sell_impact(o[1], o[2], inventory.get(o[1], 0)))
    out = list(orders)
    for slot, order in zip(slots, ranked):
        out[slot] = order
    return out


class HeuristicPolicy:
    """Reproduces v8 exactly. The floor that any learned policy must beat."""

    def __init__(self, melon_tiles=28, wheat_tiles=30, wheat_plant_until=24,
                 melon_plant_until=19, targets=None,
                 hand_ramp=((0, 4), (6, 6), (9, 12)), hires_per_turn=4,
                 land_quadrants=3, land_day=3, wheat_buffer_mult=1.5,
                 last_day=29, sellable=None, seed_costs=None, animal_costs=None,
                 strawberry_tiles=0, strawberry_plant_until=17,
                 haul_threshold=0, urgent_feed_prio=0,
                 pasture_cap_before_land=99, sell_impact_rank=False,
                 shop_demand_herd=False, sheep_floor=3, sheep_per_yarn=6):
        self.targets = targets or {"COW": 8, "SHEEP": 6}  # no geese: 0 tiles across every top agent sampled
        self.melon_tiles = melon_tiles          # peak measured on the 3-quadrant farm
        self.wheat_tiles = wheat_tiles          # surplus beyond feed is sold; capped by free tiles
        self.wheat_plant_until = wheat_plant_until  # harvest by day 28
        self.melon_plant_until = melon_plant_until  # harvest by day 29
        self.hand_ramp = hand_ramp              # (from_day, hands) — matches top agents' curve
        self.hires_per_turn = hires_per_turn
        self.wheat_buffer_mult = wheat_buffer_mult  # shed wheat kept back from selling, x animal count
        self.last_day = last_day
        self.land_quadrants = land_quadrants    # NW+NE+SW. The 4th quadrant measured worse,
        self.land_day = land_day                # exactly where every top agent stopped too.
        # Everything except wheat (held back as feed) is sold on sight. A price
        # gate was tried and removed: at this production scale the town drains
        # faster than we supply, so premium prices sit ABOVE base all season and
        # the gate never fired. It could only ever block a sale, and unsold
        # stock scores $0 at season end.
        # Strawberry: off by default so every v8 byte-identical stream test
        # stays valid and the ablation measures strawberry alone. The field
        # notebook runs 44 tiles and sells 221 units/episode while banking
        # ~$132k against our ~$99k, so our 0-20 rejection -- measured under
        # v5 routing -- is worth re-testing, exactly as land reversed
        # between v4 and v5. Last plant day 17: strawberry first yields at
        # age 10 and yields every 2 days up to 4 times, so a tile planted
        # later than 17 cannot return its $100 seed by day 29.
        self.strawberry_tiles = strawberry_tiles
        self.strawberry_plant_until = strawberry_plant_until
        # Mid-season hauling: 0 keeps v13's final-day-only rule. The field
        # DROPs 1.1% of actions against our 0.2%; that verdict predates the
        # current routing, so it is a knob rather than a constant.
        self.haul_threshold = haul_threshold
        # Priority for a FEED whose animal escapes tonight. An animal is lost
        # at consecutive_unfed >= 2, evaluated in the end-of-day refresh
        # (`kaggriculture.py:795`), so one already at 1 is on its last day.
        # v14 filed that FEED at prio 0, level with a routine bonus-window
        # watering, and lost 1.5 animals an episode where the top cohort
        # loses 0.07. At -1 the loss rate is zero.
        #
        # This only re-orders work that already exists. Every attempt to close
        # a gap by *creating* work (fertiliser, seed buffers, extra carriers,
        # a 4th quadrant, more hands) lost money; that finding does not apply
        # to a scheduling change.
        #
        # The same urgency on *watering* was tried and lost 2.5% (0.0% again
        # on top of v16): rescuing a dying tile drags a unit across the farm
        # and displaces a bonus-window watering worth more than the tile.
        # Raising CARE's priority is noise (50.0% / 53.8%). Both deleted.
        #
        # 0 keeps v14's ordering exactly, so test_policy.py's byte-identical
        # v8 streams are unaffected.
        self.urgent_feed_prio = urgent_feed_prio
        # How many pens may exist before the farm has opened up. v15 builds
        # all 16 by day 2, when only NW is unlocked, so they can only spread
        # *away* from the shed inside one quadrant -- and a pen never moves
        # again. Measured at day 18, our pens sat a mean 2.81 tiles from shed
        # access against the cohort's 1.29.
        #
        # No tile-ordering knob can reach this, and one was tried: giving
        # BUILD_PASTURE priority over PLANT scored 52.5% and left the distance
        # at 2.81 to the decimal, because the pens were already placed before
        # any other quadrant existed. Capping the early build lets the rest
        # ring the shed once land is bought: 2.81 -> 1.88, same 16 pens.
        #
        # The cost is delayed production (a cow first yields 8 days after
        # placement), so this is a trade. 99 keeps v15's build-everything-
        # upfront exactly, and it is threshold-sensitive: 10 and 15 both score
        # 0.0%, 11/12/13 win 83.8/85.0/71.2 on unseen seeds.
        self.pasture_cap_before_land = pasture_cap_before_land
        # Rank the SELLs we have already decided on by self-inflicted price
        # impact, biggest first. A mechanism, not a knob: it changes no target,
        # creates no order and resizes nothing (see rank_sells_by_impact).
        # False keeps v15's ordering exactly, so test_policy.py's
        # byte-identical v8 streams are unaffected.
        self.sell_impact_rank = sell_impact_rank
        # Condition the herd on the town's demand side instead of a fixed
        # 7 cows / 9 sheep. YARN_STORE is the only shop that consumes WOOL,
        # shop unlocks have been drawn WITH replacement since 1.32.5, and it
        # is absent in 34.4% of games -- worth $19,830 a game to us
        # ($58,056 without it against $77,886 with).
        #
        # This DEFERS sheep rather than cutting them. Buying an animal is
        # irreversible; waiting is nearly free. Because market_orders buys at
        # most one animal per turn while under target, recomputing the target
        # each turn from shops confirmed *right now* is enough: with no wool
        # buyer on the board the budget goes to cows, and if a YARN_STORE
        # lands on day 12 or 15 the target rises and the sheep are bought
        # then, five days of $1 wool later.
        #
        # A one-shot gate at the day-10/11 purchase was rejected: only 3 of
        # the 8 draws have resolved by then, and having seen none a YARN_STORE
        # still appears later 48.7% of the time, so it would have been wrong
        # roughly half the times it fired.
        #
        # The herd sum is pinned at 16 -- exactly the 16 pens v15 builds -- so
        # this moves composition only and no pen, tile, land or
        # pasture_cap_before_land behaviour changes. Cows are the sink because
        # milk has three buyer shops to wool's one, and milk ROSE to $323
        # under 1.32.7 while wool fell to $1.
        #
        # False keeps v19's targets exactly, so test_policy.py's
        # byte-identical v8 streams are unaffected.
        self.shop_demand_herd = shop_demand_herd
        self.sheep_floor = sheep_floor
        self.sheep_per_yarn = sheep_per_yarn
        self.sellable = sellable or (("FERTILIZER", "WOOL", "MILK", "MELON")
                                     + (("STRAWBERRY",) if strawberry_tiles else ()))
        # Seed costs are engine facts, not knobs -- carry every crop main.py
        # can plant. Only the tile claim above is knob-gated, so with
        # strawberry_tiles=0 nothing plants it and the extra entry is inert.
        self.seed_costs = seed_costs or {"WHEAT": 10, "MELON": 80, "STRAWBERRY": 100}
        self.animal_costs = animal_costs or {"COW": 400, "SHEEP": 500}

    def crop_plan(self, ctx):
        """Return [(crop, count), ...] claims in nearest-first tile order.

        Feed wheat first (the herd starves without it), then melon, then
        surplus wheat on whatever is left. Ordering matters: a flat
        wheat_tiles claim ahead of the cash crops silently starves them of
        every tile. Never plant at hour 23: a seed starts at
        consecutive_unwatered=1 and the end-of-day refresh runs on that same
        step, so it is weeded before it can ever be watered. Hour 22 is still
        fine — it can be watered at 23.

        ctx schema (21 fields, all present when crop_plan is called; built in
        main.py's agent()). NOTE: "plant_counts" is NOT one of these 21 — it
        does not exist yet at this point. main.py only adds it to ctx
        *after* crop_plan() returns (ctx["plant_counts"] = plant_counts),
        immediately before calling market_orders(ctx). A Phase 2 policy that
        reads ctx["plant_counts"] inside crop_plan will KeyError.

        The first 14 fields below are read by HeuristicPolicy itself. The
        remaining 7 (empties, weeds, unfed, quadrants, hands, farm_opp,
        pastures) exist only for features.py's Phase 2 feature extraction —
        HeuristicPolicy ignores them, but main.py builds them unconditionally
        so ctx has one shape regardless of which policy is plugged in.

            day (int)                    -- current game day, 0..last_day.
            hour (int)                   -- current in-day hour, 0-23.
            money (int)                  -- player's current cash on hand.
            n_animals (int)              -- count of animals currently living
                on pastures (does not include shed/carried animals).
            n_have (dict[str, int])      -- crop -> count of tiles currently
                planted with that crop. Keys match CROPS ("WHEAT", "MELON").
            shed (dict[str, int])        -- shed inventory, item name ->
                count (e.g. WHEAT, MELON, FERTILIZER, WOOL, MILK, COW, SHEEP).
            seeds (dict[str, int])       -- seed inventory, crop name -> count.
            farm (dict)                  -- raw per-player farm object from
                obs["farms"][me] (tiles, farmer, hands, money,
                unlocked_quadrants, ...).
            market (dict | None)         -- obs.get("market"), plumbed
                through untouched. Not read by HeuristicPolicy today — kept
                on ctx for a Phase 2 policy that wants price signals.
            available_tiles (int)        -- empty tiles left after the
                pasture-build jobs claimed theirs; the budget crop_plan is
                dividing among crops.
            unfed_count (int)            -- count of animals not yet fed
                today.
            carried_wheat (int)          -- WHEAT summed across every unit's
                (farmer + hands) inventory.
            animal_count (dict[str, int]) -- species -> count of live
                animals on pastures. Keys match ANIMALS ("COW", "SHEEP").
            carried_animals (dict[str, int]) -- species -> count carried in
                unit inventories, bought but not yet PLACEd on a pasture.
            empties (int)                -- count of unlocked tiles with no
                plant/structure on them (len of the scanned empties list;
                NOT reduced by pasture-build or PLANT jobs claimed this
                turn — a snapshot count, unlike available_tiles above).
            weeds (int)                  -- count of WEED tiles on the farm.
            unfed (int)                  -- count of animals not yet fed
                today. Same value as unfed_count above, kept as a separate
                key so features.py's ctx-field names don't collide with
                HeuristicPolicy's.
            quadrants (int)               -- len(farm["unlocked_quadrants"]),
                defaulting to 1 (["NW"]) if the key is absent.
            hands (int)                   -- len(farm.get("hands", [])),
                i.e. hired units not counting the farmer.
            farm_opp (dict)               -- public summary of the
                opponent's farm, from obs["farms"][1 - me] (a 10x10 tile
                scan done once per turn); falls back to all-zero if the
                opponent index is out of range (1-player / malformed obs).
                Keys: money (int), melon_tiles (int, count of MELON PLANT
                tiles), animals (int, count of occupied PASTUREs),
                quadrants (int, len of unlocked_quadrants).
            pastures (int)                -- struct_count["PASTURE"]: total
                PASTURE structures built, including empty pens not yet
                holding an animal. Distinct from n_animals (placed animals
                only) — main.py builds all pasture upfront then fills pens
                as animals are bought, so "pens built, unfilled" is a real
                mid-game state these two fields must be able to tell apart.
        """
        day, hour = ctx["day"], ctx["hour"]
        n_animals = ctx["n_animals"]
        n_have = ctx["n_have"]
        avail = ctx["available_tiles"]
        plan = []
        counts = {}
        for crop, target, until in (
            ("WHEAT", 2 + n_animals, self.wheat_plant_until),
            ("MELON", self.melon_tiles, self.melon_plant_until),
            ("STRAWBERRY", self.strawberry_tiles, self.strawberry_plant_until),
            ("WHEAT", self.wheat_tiles, self.wheat_plant_until),
        ):
            # n_have.get, not n_have[]: a KeyError here forfeits the episode,
            # and ctx is built from main.py's CROPS table, which a policy
            # knob must not assume it can outrun.
            want = (max(0, target - n_have.get(crop, 0) - counts.get(crop, 0))
                    if target and day <= until and hour < 23 else 0)
            take = min(want, avail)
            avail -= take
            plan.append((crop, take))
            counts[crop] = counts.get(crop, 0) + take
        return plan

    def herd_targets(self, ctx):
        """Herd targets for this turn, keyed on the town's confirmed demand.

        Returns self.targets unchanged unless shop_demand_herd is on, in which
        case the sheep target tracks how many YARN_STORE instances the town has
        *already* unlocked -- not how many it is expected to end with. Betting
        on a draw that has not landed is what this mechanism exists to avoid.

        The sum is held at the v19 herd size so pens, tiles and land are
        untouched; only the cow/sheep split moves.
        """
        if not self.shop_demand_herd:
            return self.targets
        # unlocked_shops may name the same shop more than once -- shops are
        # drawn with replacement -- so this counts instances, not variety.
        yarn = sum(1 for s in ctx.get("unlocked_shops", ()) if s == "YARN_STORE")
        sheep = min(self.targets["SHEEP"],
                    self.sheep_floor + self.sheep_per_yarn * yarn)
        # COW is deliberately NOT raised to absorb the freed pens. Spending the
        # sheep budget on cows was measured and it breaks the pen budget: the
        # cows are bought irreversibly while the gate is closed, and if a
        # YARN_STORE then lands on day 12 the sheep target snaps back to 9 and
        # buys on top of them -- 22 animals for 16 pens. It also lost $12.7k on
        # seed 32, the no-yarn-all-season case the mechanism exists to serve.
        #
        # Both targets are therefore capped at v19's, never above, so the herd
        # can only shrink. Money not spent on a sheep is banked, and bank is
        # score; a sheep deferred into a game that never unlocks YARN_STORE
        # would have returned $1-a-unit wool against its $500.
        return {"COW": self.targets["COW"], "SHEEP": sheep}

    def crop_for_tile(self, ctx):
        plan = self.crop_plan(ctx)
        return next((c for c, n in plan if n > 0), None)

    def market_orders(self, ctx):
        """Return the ordered market list. Move main.py's market block here.

        ctx schema: the same 21 fields documented on crop_plan(), PLUS one
        more that only exists by the time market_orders() runs:

            plant_counts (dict[str, int]) -- crop -> number of PLANT jobs
                actually queued this turn. main.py computes this from
                crop_plan()'s return value (each claim clipped to the tiles
                actually available) and writes it onto ctx AFTER crop_plan()
                returns and BEFORE calling market_orders(ctx) — a two-phase
                mutation of the same ctx dict, not a fresh object. So by the
                time this method runs, ctx has 22 fields total.

        market (dict | None) is present here too and still unread by
        HeuristicPolicy — it is plumbed through for a future policy, not
        consumed by this one.
        """
        day, hour = ctx["day"], ctx["hour"]
        money = ctx["money"]
        n_animals = ctx["n_animals"]
        shed = ctx["shed"]
        seeds = ctx["seeds"]
        farm = ctx["farm"]
        plant_counts = ctx["plant_counts"]
        animal_count = ctx["animal_count"]
        carried_animals = ctx["carried_animals"]
        unfed_count = ctx["unfed_count"]
        carried_wheat = ctx["carried_wheat"]

        orders = []
        wheat_buffer = 0 if day >= self.last_day else int(n_animals * self.wheat_buffer_mult)
        surplus = shed.get("WHEAT", 0) - wheat_buffer
        if surplus > 0:
            orders.append(["SELL", "WHEAT", surplus])
        for item in self.sellable:
            have = shed.get(item, 0)
            if have > 0:
                orders.append(["SELL", item, have])

        budget = money - 50
        # hire — ramp with the workload rather than paying for idle hands on day 0
        want_hands = next((n for d, n in reversed(self.hand_ramp) if day >= d), 0)
        if hour <= 2 and day <= self.last_day:
            cur = len(farm.get("hands", []))
            for _ in range(min(self.hires_per_turn, want_hands - cur)):
                orders.append(["HIRE"])
        n_quad = len(farm.get("unlocked_quadrants", ["NW"]))
        if n_quad < self.land_quadrants and day >= self.land_day:
            cost = [1000, 2000, 4000][n_quad - 1]
            if budget >= cost:
                orders.append(["BUY_LAND"])
                budget -= cost
        # feed shortfall
        need_feed = unfed_count - (shed.get("WHEAT", 0) + carried_wheat)
        if need_feed > 0 and day <= self.last_day - 1 and budget > 0:
            n = min(need_feed + 4, max(1, int(budget // 60)))
            orders.append(["BUY_PRODUCT", "WHEAT", n])
            budget -= n * 45
        # seeds
        for crop, njobs in plant_counts.items():
            want = njobs - seeds.get(crop, 0)
            # .get, not []: plant_counts is keyed by main.py's CROPS table.
            # A crop present there but missing from seed_costs would raise,
            # and an exception here forfeits the whole episode.
            cost = self.seed_costs.get(crop)
            if cost is None:
                continue
            if want > 0 and budget >= cost:
                n = min(want, int(budget // cost))
                orders.append(["BUY_SEED", crop, n])
                budget -= n * cost
        # animals: buy while under target, but always leave ~2 days of feed money —
        # a starved herd escapes and voids care bonuses (worse than a smaller herd)
        feed_reserve = 40 * (n_animals + 1)
        targets = self.herd_targets(ctx)
        for a, cost in self.animal_costs.items():
            total = animal_count[a] + shed.get(a, 0) + carried_animals[a]
            if total < targets[a] and budget >= cost + feed_reserve:
                orders.append(["BUY_ANIMAL", a, 1])
                budget -= cost

        if self.sell_impact_rank:
            market = ctx.get("market") or {}
            orders = rank_sells_by_impact(orders, market.get("inventory") or {})
        return orders
