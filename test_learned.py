"""LearnedPolicy: numpy-inference strategic head over HeuristicPolicy."""
import numpy as np
import policy_learned
import fastsim


def test_untrained_learned_policy_is_heuristic():
    """No weights -> byte-identical decisions to HeuristicPolicy."""
    import policy
    lp = policy_learned.LearnedPolicy()
    hp = policy.HeuristicPolicy()
    ctx = {"day": 3, "hour": 0, "money": 5000.0, "n_animals": 2,
           "n_have": {"WHEAT": 2, "MELON": 0}, "available_tiles": 20,
           "shed": {}, "seeds": {}, "farm": {}, "market": {},
           "animal_count": {"COW": 1, "SHEEP": 1}, "carried_animals": {},
           "unfed": [], "carried_wheat": 0, "struct_count": 2,
           "hands": 0, "hires_today": 0, "quadrants": 1}
    assert lp.crop_plan(dict(ctx)) == hp.crop_plan(dict(ctx))


def test_random_weights_run_a_full_fastsim_episode():
    """Any weight setting must produce a legal agent -- invalid orders are
    impossible by construction; this proves it end to end."""
    import main
    original_policy = main.POLICY
    try:
        rng = np.random.default_rng(0)
        arrays = policy_learned.random_weights(rng)
        policy_learned.save_weights("/tmp/test_lp_weights.npz", arrays)
        agent = policy_learned.make_agent("/tmp/test_lp_weights.npz")
        r = fastsim.run_episode(agent, agent, seed=101)
        assert r[0] > 0 and r[1] > 0   # both farms end with money, no crash
    finally:
        # make_agent swaps main.POLICY at module level (documented as
        # per-process-safe, not call-safe within one process); pytest runs
        # the whole suite in a single process, so this test must not leak
        # its policy into tests that run after it (e.g. test_policy.py's
        # assertions about main.POLICY's default targets).
        main.POLICY = original_policy


def test_knob_head_changes_behaviour():
    """Forcing an extreme knob must change decisions -- proves knobs are wired."""
    import policy
    lp = policy_learned.LearnedPolicy()
    lp._force_knobs({"melon_tiles": 0, "wheat_tiles": 45})   # test hook
    hp = policy.HeuristicPolicy()
    ctx = {"day": 3, "hour": 0, "money": 5000.0, "n_animals": 2,
           "n_have": {"WHEAT": 2, "MELON": 0}, "available_tiles": 20,
           "shed": {}, "seeds": {}, "farm": {}, "market": {},
           "animal_count": {"COW": 1, "SHEEP": 1}, "carried_animals": {},
           "unfed": [], "carried_wheat": 0, "struct_count": 2,
           "hands": 0, "hires_today": 0, "quadrants": 1}
    assert lp.crop_plan(dict(ctx)) != hp.crop_plan(dict(ctx))


def test_sell_hold_suppresses_premium_sales_but_not_wheat_or_fertilizer():
    """sell_hold=1 gates MELON/MILK/WOOL SELL orders for the day, but WHEAT
    (feed-linked) and FERTILIZER (no town demand, only loses value) must
    still sell regardless."""
    lp = policy_learned.LearnedPolicy()
    lp._force_knobs({"sell_hold": 1})
    ctx = {"day": 3, "hour": 0, "money": 5000.0, "n_animals": 2,
           "n_have": {"WHEAT": 2, "MELON": 0}, "available_tiles": 20,
           "shed": {"WHEAT": 50, "MELON": 5, "MILK": 3, "WOOL": 2,
                    "FERTILIZER": 4},
           "seeds": {}, "farm": {}, "market": {},
           "animal_count": {"COW": 1, "SHEEP": 1},
           "carried_animals": {"COW": 0, "SHEEP": 0},
           "unfed": [], "carried_wheat": 0, "struct_count": 2,
           "hands": 0, "hires_today": 0, "quadrants": 1,
           "unfed_count": 0, "plant_counts": {}}
    orders = lp.market_orders(dict(ctx))
    sells = {item: n for act, item, n in
             (o for o in orders if o[0] == "SELL")}
    assert "MELON" not in sells and "MILK" not in sells and "WOOL" not in sells
    assert sells.get("WHEAT", 0) > 0
    assert sells.get("FERTILIZER", 0) > 0


def test_no_torch_import():
    """policy_learned.py ships inside the Kaggle submission bundle and must
    never import torch."""
    with open("policy_learned.py") as f:
        src = f.read()
    assert "import torch" not in src
