"""The price-impact SELL ranking, and the invariants that make it safe.

The layer reorders only the contents of SELL slots we already decided to fill.
Everything that could turn that into a larger, unmeasured change -- moving a
SELL ahead of a BUY/HIRE, resizing an order, dropping one past the engine's
10-order cap -- is asserted against here rather than left to review.

`policy.quote` is a second, independent transcription of the engine's price
curve (the bundle cannot import fastsim), so it is differentially tested
against `fastsim.price`, which is itself gated exactly against the reference
engine.
"""
import fastsim
import policy


ITEMS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON",
         "EGG", "MILK", "WOOL", "FERTILIZER")


def test_quote_matches_fastsim_across_the_curve():
    """Both sides of I0, including the floor and far past it."""
    for item in ITEMS:
        for inventory in (0, 9000, 9900, 9990, 9999, 10000, 10001, 10010,
                          10060, 10100, 10300, 11000, 20000):
            assert policy.quote(item, inventory) == fastsim.price(item, inventory), (
                f"{item} @ {inventory}")


def test_quote_is_unknown_item_safe():
    """An unknown product must not raise -- an exception forfeits the episode."""
    assert policy.quote("UNOBTAINIUM", 10000) == 0
    assert policy.sell_impact("UNOBTAINIUM", 5, 10000) == 0


def test_impact_is_zero_for_empty_and_nonpositive_orders():
    assert policy.sell_impact("WOOL", 0, 10000) == 0
    assert policy.sell_impact("WOOL", -3, 10000) == 0


def test_impact_grows_with_quantity():
    prev = -1
    for qty in (1, 5, 10, 25, 50):
        impact = policy.sell_impact("WOOL", qty, 10000)
        assert impact >= prev
        prev = impact


def test_impact_ranks_a_big_cheap_order_above_a_small_dear_one():
    """The whole point: total damage, not unit price.

    WOOL is the dearer unit but a large STRAWBERRY order can crater its own
    quote harder. If this ever inverts, the layer has become a unit-price sort.
    """
    inventory = {"WOOL": 10000, "STRAWBERRY": 10000}
    small_dear = policy.sell_impact("WOOL", 2, inventory["WOOL"])
    big_cheap = policy.sell_impact("STRAWBERRY", 60, inventory["STRAWBERRY"])
    assert big_cheap > small_dear


def _orders():
    return [
        ["SELL", "WHEAT", 20],
        ["SELL", "WOOL", 3],
        ["HIRE"],
        ["SELL", "STRAWBERRY", 40],
        ["BUY_LAND"],
        ["BUY_ANIMAL", "COW", 1],
    ]


def test_reorder_preserves_the_exact_multiset_of_orders():
    inventory = {"WHEAT": 10400, "WOOL": 10000, "STRAWBERRY": 10000}
    out = policy.rank_sells_by_impact(_orders(), inventory)
    assert sorted(map(repr, out)) == sorted(map(repr, _orders()))


def test_reorder_keeps_every_non_sell_order_at_its_original_index():
    inventory = {"WHEAT": 10400, "WOOL": 10000, "STRAWBERRY": 10000}
    original = _orders()
    out = policy.rank_sells_by_impact(original, inventory)
    for i, order in enumerate(original):
        if order[0] != "SELL":
            assert out[i] == order, f"non-SELL moved at index {i}"


def test_reorder_only_permutes_within_sell_slots():
    inventory = {"WHEAT": 10400, "WOOL": 10000, "STRAWBERRY": 10000}
    original = _orders()
    out = policy.rank_sells_by_impact(original, inventory)
    sell_slots = [i for i, o in enumerate(original) if o[0] == "SELL"]
    assert [i for i, o in enumerate(out) if o[0] == "SELL"] == sell_slots


def test_reorder_actually_reorders_when_impact_differs():
    """Guard against a vacuous pass: the layer must be observed to fire."""
    inventory = {"WHEAT": 10400, "WOOL": 10000, "STRAWBERRY": 10000}
    original = _orders()
    out = policy.rank_sells_by_impact(original, inventory)
    assert out != original
    impacts = [policy.sell_impact(o[1], o[2], inventory.get(o[1], 0))
               for o in out if o[0] == "SELL"]
    assert impacts == sorted(impacts, reverse=True)


def test_reorder_is_a_noop_without_market_inventory():
    """No market in the observation must mean no behaviour change at all."""
    assert policy.rank_sells_by_impact(_orders(), {}) == _orders()
    assert policy.rank_sells_by_impact(_orders(), None) == _orders()


def test_reorder_ignores_slots_past_the_engine_order_cap():
    """Reordering must never change which orders survive truncation to 10."""
    orders = [["HIRE"]] * 9 + [["SELL", "WOOL", 1], ["SELL", "MELON", 99]]
    out = policy.rank_sells_by_impact(orders, {"WOOL": 10000, "MELON": 10000})
    assert out == orders


def test_policy_default_leaves_orders_untouched():
    """sell_impact_rank defaults off, so v15's stream is byte-identical."""
    off = policy.HeuristicPolicy()
    assert off.sell_impact_rank is False


def test_policy_knob_reorders_market_output():
    """End-to-end through market_orders, both knob states, same ctx."""
    ctx = {
        "day": 12, "hour": 5, "money": 200, "n_animals": 0,
        "shed": {"WOOL": 3, "MELON": 40, "MILK": 2},
        "seeds": {}, "farm": {"hands": [], "unlocked_quadrants": ["NW"]},
        "plant_counts": {}, "animal_count": {"COW": 0, "SHEEP": 0},
        "carried_animals": {"COW": 0, "SHEEP": 0}, "unfed_count": 0,
        "carried_wheat": 0,
        "market": {"inventory": {"WOOL": 10000, "MELON": 10000, "MILK": 10000}},
    }
    plain = policy.HeuristicPolicy(land_quadrants=1).market_orders(dict(ctx))
    ranked = policy.HeuristicPolicy(land_quadrants=1,
                                    sell_impact_rank=True).market_orders(dict(ctx))
    assert sorted(map(repr, plain)) == sorted(map(repr, ranked))
    assert plain != ranked
