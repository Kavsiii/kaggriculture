"""Feature extraction for the learned policy (Phase 2).

Turns the ctx dict main.py's agent() builds (documented on
policy.HeuristicPolicy.crop_plan / market_orders, plus the seven fields this
module needs that main.py adds alongside them: empties, weeds, unfed,
quadrants, hands, farm_opp, pastures) into a fixed-size float32 vector for an
MLP.

The layout below is LOCKED: `policy_learned.py` (Phase 2) hardcodes
FEATURE_DIM=32 and the network's input shape against it. Do not reorder,
insert, or resize without updating every consumer.

Every entry is `raw_value / normalizer`, clipped to [0, 2]. The normalizer is
a soft scale (roughly 1x-2x an observed ceiling), not a hard limit — clipping
only guards against a rare spike blowing up the network's input scale.

idx  name             ctx source                                   normalizer
 0   day              ctx["day"]                                   30
 1   hour             ctx["hour"]                                  24
 2   money            ctx["money"]                                 1e5
 3   n_animals        ctx["n_animals"]                              14
 4   cows             ctx["animal_count"]["COW"]                     8
 5   sheep            ctx["animal_count"]["SHEEP"]                   6
 6   pastures         ctx["pastures"]                                14
 7   wheat_tiles      ctx["n_have"]["WHEAT"]                        30
 8   melon_tiles      ctx["n_have"]["MELON"]                        28
 9   empties          ctx["empties"]                                75
10   weeds            ctx["weeds"]                                  10
11   unfed            ctx["unfed"]                                  14
12   shed_wheat       ctx["shed"]["WHEAT"]                         100
13   shed_fert        ctx["shed"]["FERTILIZER"]                    100
14   shed_melon       ctx["shed"]["MELON"]                         100
15   shed_wool        ctx["shed"]["WOOL"]                           20
16   shed_milk        ctx["shed"]["MILK"]                           20
17   carried_wheat    ctx["carried_wheat"]                          20
18   quadrants        ctx["quadrants"]                               4
19   hands            ctx["hands"]                                  12
20   price_WHEAT      ctx["market"]["prices"]["WHEAT"]               50
21   price_MELON      ctx["market"]["prices"]["MELON"]              500
22   price_MILK       ctx["market"]["prices"]["MILK"]                320
23   price_WOOL       ctx["market"]["prices"]["WOOL"]                400
24   price_FERT       ctx["market"]["prices"]["FERTILIZER"]         200
25   inv_delta_MELON  I0 - ctx["market"]["inventory"]["MELON"]     1000
26   inv_delta_MILK   I0 - ctx["market"]["inventory"]["MILK"]       500
27   inv_delta_WOOL   I0 - ctx["market"]["inventory"]["WOOL"]       500
28   opp_money        ctx["farm_opp"]["money"]                     1e5
29   opp_melon_tiles  ctx["farm_opp"]["melon_tiles"]                 28
30   opp_animals      ctx["farm_opp"]["animals"]                    14
31   opp_quadrants    ctx["farm_opp"]["quadrants"]                    4

`pastures` is main.py's `struct_count["PASTURE"]`: total PASTURE structures
built, including empty pens with no animal placed yet. It is deliberately
NOT re-derived from `animal_count` (which only counts placed animals, same
total as `n_animals`) — main.py builds all pasture upfront then fills pens as
animals are bought, so "pens built, unfilled" is a real mid-game state, and
`pastures` collapsing onto `n_animals` would erase that signal from a locked
feature slot (caught by test_pastures_is_distinct_from_animal_count).

`I0 = 10000` is the engine's per-product starting town inventory (see
fastsim.py's `_MARKET` table: every product starts at I0). inv_delta is how
far a product's live inventory has been drawn down from that baseline —
positive under the game's normal drain (per NOTES.md, "town drains faster
than we supply" — inventory sits below I0 most of the game), so the [0, 2]
clip keeps this feature informative instead of folding it to zero.

Any field or nested key missing from ctx defaults to 0 and never raises —
featurize() must degrade gracefully on a partial/older ctx dict (e.g. no
opponent data, a stub market) rather than forfeit an episode.
"""
import numpy as np

FEATURE_DIM = 32
I0 = 10000  # engine's starting town inventory per product (fastsim.py _MARKET)

# Name -> index for the locked layout above. Lets callers (tests, debugging,
# a future policy) address a slot by name instead of a magic number.
FIELD_NAMES = [
    "day", "hour", "money", "n_animals", "cows", "sheep", "pastures",
    "wheat_tiles", "melon_tiles", "empties", "weeds", "unfed",
    "shed_wheat", "shed_fert", "shed_melon", "shed_wool", "shed_milk",
    "carried_wheat", "quadrants", "hands",
    "price_WHEAT", "price_MELON", "price_MILK", "price_WOOL", "price_FERT",
    "inv_delta_MELON", "inv_delta_MILK", "inv_delta_WOOL",
    "opp_money", "opp_melon_tiles", "opp_animals", "opp_quadrants",
]
FIELD_INDEX = {name: i for i, name in enumerate(FIELD_NAMES)}
assert len(FIELD_NAMES) == FEATURE_DIM


def _get(d, key, default=0):
    """d.get(key, default), tolerant of d not being a dict at all."""
    return d.get(key, default) if isinstance(d, dict) else default


def featurize(ctx):
    """ctx dict -> float32[FEATURE_DIM], clipped to [0, 2]. See module docstring."""
    animal_count = ctx.get("animal_count") or {}
    n_have = ctx.get("n_have") or {}
    shed = ctx.get("shed") or {}
    market = ctx.get("market") or {}
    prices = _get(market, "prices") or {}
    inventory = _get(market, "inventory") or {}
    farm_opp = ctx.get("farm_opp") or {}

    cows = _get(animal_count, "COW")
    sheep = _get(animal_count, "SHEEP")

    raw = [
        ctx.get("day", 0) / 30,
        ctx.get("hour", 0) / 24,
        ctx.get("money", 0) / 1e5,
        ctx.get("n_animals", 0) / 14,
        cows / 8,
        sheep / 6,
        ctx.get("pastures", 0) / 14,
        _get(n_have, "WHEAT") / 30,
        _get(n_have, "MELON") / 28,
        ctx.get("empties", 0) / 75,
        ctx.get("weeds", 0) / 10,
        ctx.get("unfed", 0) / 14,
        _get(shed, "WHEAT") / 100,
        _get(shed, "FERTILIZER") / 100,
        _get(shed, "MELON") / 100,
        _get(shed, "WOOL") / 20,
        _get(shed, "MILK") / 20,
        ctx.get("carried_wheat", 0) / 20,
        ctx.get("quadrants", 0) / 4,
        ctx.get("hands", 0) / 12,
        _get(prices, "WHEAT") / 50,
        _get(prices, "MELON") / 500,
        _get(prices, "MILK") / 320,
        _get(prices, "WOOL") / 400,
        _get(prices, "FERTILIZER") / 200,
        (I0 - _get(inventory, "MELON", I0)) / 1000,
        (I0 - _get(inventory, "MILK", I0)) / 500,
        (I0 - _get(inventory, "WOOL", I0)) / 500,
        _get(farm_opp, "money") / 1e5,
        _get(farm_opp, "melon_tiles") / 28,
        _get(farm_opp, "animals") / 14,
        _get(farm_opp, "quadrants") / 4,
    ]
    v = np.array(raw, dtype=np.float32)
    return np.clip(v, 0.0, 2.0)
