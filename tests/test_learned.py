"""LearnedPolicy: numpy-inference strategic head over HeuristicPolicy."""
import ast
from collections import Counter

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
    impossible by construction; this proves it end to end. No claim is made
    here about both banks staying positive in general: a cold-start random
    net can and does legitimately bankrupt a farm to $0 for many seeds
    (verified: 4/8 sampled weight seeds do). The solid claim is no-crash;
    seed 101 with rng seed 0 happens to also leave both banks positive."""
    agent = policy_learned.make_agent(_weights_path("wA_solo", seed=0))
    r = fastsim.run_episode(agent, agent, seed=101)
    assert r[0] > 0 and r[1] > 0   # both farms end with money, no crash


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


def test_two_agents_with_different_weights_are_independent():
    """make_agent must yield genuinely independent agents.

    Guards the Critical bug where make_agent returned the literal
    main.agent for every call, so the second call silently overrode the
    first and BOTH seats ran the last-loaded weights. rollout.duel (Task 6
    self-play, Task 7 ship gate) depends on this.

    Note: seat 0's behaviour legitimately depends on the opponent, because
    features include farm_opp -- so we do NOT assert seat 0 scores the same
    against different opponents (that would be false: verified the action
    streams diverge). We assert the mixed duel is its own outcome, distinct
    from both self-duels, and that the two seats don't score identically
    (which would mean the same policy secretly ran both).

    Weight seeds (0, 10 @ scale 0.3) are hand-picked to be non-degenerate --
    an earlier version of this test used seeds that cold-start-bankrupted
    both sides to (0.0, 0.0), so `mixed == solo_a` passed trivially without
    proving anything. Expected shape at seed=101, verified once and
    hardcoded here so a future reader can see this is non-degenerate by
    construction, not by luck:
        AA (seed-0 vs seed-0)  = (64644.0, 61735.0)
        BB (seed-10 vs seed-10) = (9770.0, 12482.0)
        AB (seed-0 vs seed-10)  = (89174.0, 27097.0)
    """
    path_a = _weights_path("wA_indep", seed=0, scale=0.3)
    path_b = _weights_path("wB_indep", seed=10, scale=0.3)

    a = policy_learned.make_agent(path_a)
    b = policy_learned.make_agent(path_b)
    assert a is not b

    aa = fastsim.run_episode(a, a, seed=101)
    bb = fastsim.run_episode(b, b, seed=101)
    ab = fastsim.run_episode(a, b, seed=101)
    assert 0 not in aa and 0 not in bb and 0 not in ab, \
        "fixture must be non-degenerate (no cold-start bankruptcy) or this proves nothing"
    assert ab != aa and ab != bb, "mixed duel collapsed onto a self-duel"
    assert ab[0] != ab[1], "both seats scored identically -- same policy ran twice"


def test_make_agent_closures_hold_distinct_policies():
    """Structural guard, cheap and cannot go vacuous the way an outcome-based
    test can (no episode to run, no game-outcome noise to get unlucky with):
    two agents built from two make_agent() calls must own distinct
    LearnedPolicy objects with distinct weight arrays."""
    path_a = _weights_path("wA_struct", seed=0, scale=0.3)
    path_b = _weights_path("wB_struct", seed=10, scale=0.3)

    a = policy_learned.make_agent(path_a)
    b = policy_learned.make_agent(path_b)

    assert a.policy is not b.policy
    assert not np.array_equal(a.policy.arrays["W1"], b.policy.arrays["W1"])


def test_shared_instance_keeps_knobs_separate_per_player_same_day():
    """One LearnedPolicy instance may legitimately serve BOTH seats of a
    mirrored self-play episode (one weights array, one Python object passed
    as both agents to fastsim.run_episode). Its knob cache must be keyed on
    (day, player): deciding player 1's knobs must not silently overwrite
    player 0's already-decided knobs for the same day, and player 0's next
    call must see its own knobs re-applied, not whatever player 1 left
    behind on the shared HeuristicPolicy attributes."""
    arrays = policy_learned.random_weights(np.random.default_rng(7), scale=2.0)
    path = "/tmp/test_lp_shared_instance.npz"
    policy_learned.save_weights(path, arrays)
    lp = policy_learned.LearnedPolicy(path)

    ctx0 = _base_ctx(day=5, player=0, money=500.0, n_animals=0)
    ctx1 = _base_ctx(day=5, player=1, money=90000.0, n_animals=13)

    lp.crop_plan(dict(ctx0))
    knobs_p0 = (lp.melon_tiles, lp.wheat_tiles)

    lp.crop_plan(dict(ctx1))  # player 1's turn, same day
    knobs_p1 = (lp.melon_tiles, lp.wheat_tiles)
    assert knobs_p1 != knobs_p0, \
        "fixture ctx0/ctx1 must decode to different knobs to test anything"

    lp.crop_plan(dict(ctx0))  # back to player 0, same day
    assert (lp.melon_tiles, lp.wheat_tiles) == knobs_p0


def _base_ctx(day, player, money, n_animals):
    return {"day": day, "hour": 0, "money": money, "n_animals": n_animals,
            "n_have": {"WHEAT": 2, "MELON": 0}, "available_tiles": 20,
            "shed": {}, "seeds": {}, "farm": {}, "market": {},
            "animal_count": {"COW": 1, "SHEEP": 1},
            "carried_animals": {"COW": 0, "SHEEP": 0},
            "unfed": 0, "carried_wheat": 0, "struct_count": 2,
            "hands": 0, "hires_today": 0, "quadrants": 1, "player": player}


def test_two_forward_calls_per_day_when_seats_are_separate_agents():
    """Two independently-constructed agents (two make_agent() calls) must
    each decide their own knobs once per day from their own features:
    exactly one fresh decision per (day, seat) pair across a 2-farm episode
    -- never a day where only one seat decided (the other silently reusing
    or skipping), and never a day where a seat decides more than once."""
    import features as features_mod
    path_a = _weights_path("wA_forward_count", seed=4)
    path_b = _weights_path("wB_forward_count", seed=5)

    decisions = []  # (day, player) recorded each time a fresh decision fires
    real_featurize = features_mod.featurize

    def counting_featurize(ctx):
        decisions.append((ctx.get("day"), ctx.get("player")))
        return real_featurize(ctx)

    policy_learned.features.featurize = counting_featurize
    try:
        a = policy_learned.make_agent(path_a)
        b = policy_learned.make_agent(path_b)
        fastsim.run_episode(a, b, seed=101)
    finally:
        policy_learned.features.featurize = real_featurize

    assert decisions, "expected at least one knob decision"
    per_day = Counter(day for day, _player in decisions)
    assert all(count == 2 for count in per_day.values()), per_day
    assert {player for _day, player in decisions} == {0, 1}


def test_no_torch_import():
    """policy_learned.py ships inside the Kaggle submission bundle and must
    never import torch, in any form (`import torch`, `import torch as t`,
    `from torch import ...`, `from torch.nn import ...`). A plain substring
    check on "import torch" misses `from torch import nn`; walk the AST's
    Import/ImportFrom nodes instead."""
    with open("policy_learned.py") as f:
        tree = ast.parse(f.read(), filename="policy_learned.py")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] != "torch", \
                    f"found `import {alias.name}`"
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            assert root != "torch", f"found `from {node.module} import ...`"


def test_head_segments_lengths_match_knobs():
    """head_segments must split logits into exactly len(KNOBS) slices, each
    the width of that head's bin list, covering all N_LOGITS with no gap or
    overlap -- the shared bookkeeping both decode_knobs and sample_knobs
    build on."""
    logits = np.arange(policy_learned.N_LOGITS, dtype=np.float32)
    segs = policy_learned.head_segments(logits)
    assert len(segs) == len(policy_learned.KNOBS)
    assert [len(s) for s in segs] == [len(bins) for _, bins in policy_learned.KNOBS]
    assert np.concatenate(segs).tolist() == logits.tolist()


def test_sample_knobs_shape_and_range():
    rng = np.random.default_rng(123)
    logits = np.random.default_rng(0).normal(size=policy_learned.N_LOGITS).astype(np.float32)
    bin_indices, logprob = policy_learned.sample_knobs(logits, rng)
    assert bin_indices.shape == (len(policy_learned.KNOBS),)
    for idx, (_name, bins) in zip(bin_indices, policy_learned.KNOBS):
        assert 0 <= idx < len(bins)
    assert logprob <= 0.0  # sum of log-probabilities, each <= 0


def test_sample_knobs_logprob_matches_hand_computed_softmax():
    """Known 2-head logits (head 0: 2 bins, head 1: 2 bins -- match KNOBS'
    first two heads' widths is not required, we build a tiny standalone
    logits vector sized to N_LOGITS but only hand-check the first head's
    contribution by forcing rng to always pick index 0)."""
    logits = np.zeros(policy_learned.N_LOGITS, dtype=np.float32)
    # Give head 0 (melon_tiles, 4 bins) a distinctive, hand-computable segment.
    head0 = np.array([1.0, 2.0, 0.5, -1.0], dtype=np.float32)
    logits[:4] = head0

    class _AlwaysZeroRng:
        """Stub rng: rng.choice(n, p=probs) always returns index 0, so the
        realized joint logprob is exactly the sum of each head's log-prob at
        index 0 -- fully hand-computable."""
        def choice(self, n, p):
            return 0

    bin_indices, logprob = policy_learned.sample_knobs(logits, _AlwaysZeroRng())
    assert (bin_indices == 0).all()

    expected = 0.0
    i = 0
    for _name, bins in policy_learned.KNOBS:
        n = len(bins)
        seg = logits[i:i + n].astype(np.float64)
        probs = np.exp(seg - seg.max())
        probs /= probs.sum()
        expected += np.log(probs[0])
        i += n
    assert abs(logprob - expected) < 1e-9


def test_sample_knobs_is_stochastic_across_rng_seeds():
    """Same logits, different rng seeds -> different sampled bins at least
    some of the time (proves this samples, doesn't secretly argmax)."""
    logits = np.random.default_rng(1).normal(size=policy_learned.N_LOGITS).astype(np.float32)
    draws = set()
    for seed in range(30):
        rng = np.random.default_rng(seed)
        bin_indices, _lp = policy_learned.sample_knobs(logits, rng)
        draws.add(tuple(bin_indices.tolist()))
    assert len(draws) > 1, "expected varying samples across rng seeds"


def test_decode_knobs_still_argmax_after_sample_knobs_added():
    """decode_knobs must remain byte-identical argmax behaviour -- it now
    shares head_segments with sample_knobs, this guards against that
    refactor changing its output."""
    logits = np.random.default_rng(5).normal(size=policy_learned.N_LOGITS).astype(np.float32)
    knobs = policy_learned.decode_knobs(logits)
    i = 0
    for name, bins in policy_learned.KNOBS:
        n = len(bins)
        seg = logits[i:i + n]
        assert knobs[name] == bins[int(np.argmax(seg))]
        i += n


def test_recording_mode_appends_one_entry_per_day_with_matching_features():
    """start_recording enables sampling (not argmax) and records
    (features_vec, bin_indices, logprob, value) once per fresh per-day
    decision -- repeated same-day calls must not append again, and the
    recorded features_vec must be the one that produced those bins (not a
    stale or swapped one)."""
    arrays = policy_learned.random_weights(np.random.default_rng(3), scale=0.5)
    path = "/tmp/test_lp_recording.npz"
    policy_learned.save_weights(path, arrays)
    lp = policy_learned.LearnedPolicy(path)
    lp.start_recording(np.random.default_rng(42))

    ctx_day3 = _base_ctx(day=3, player=0, money=1000.0, n_animals=1)
    ctx_day4 = _base_ctx(day=4, player=0, money=2000.0, n_animals=2)

    lp.crop_plan(dict(ctx_day3))
    lp.crop_plan(dict(ctx_day3))       # same day, second call -> no new entry
    lp.crop_plan(dict(ctx_day3))       # third call, still day 3 -> no new entry
    assert len(lp.trajectory) == 1

    lp.crop_plan(dict(ctx_day4))       # day changed -> one new entry
    assert len(lp.trajectory) == 2

    import features as features_mod
    x0, bins0, lp0, v0 = lp.trajectory[0]
    expected_x0 = features_mod.featurize(ctx_day3)
    assert np.array_equal(x0, expected_x0), "recorded features must match day 3's ctx"

    logits0, value0 = policy_learned.forward(arrays, expected_x0)
    assert abs(v0 - float(value0)) < 1e-6
    assert isinstance(lp0, float)
    assert bins0.shape == (len(policy_learned.KNOBS),)


def _weights_path(name, seed, scale=0.1):
    """Build and save a deterministic random weight file for tests."""
    rng = np.random.default_rng(seed)
    arrays = policy_learned.random_weights(rng, scale=scale)
    path = f"/tmp/test_lp_{name}.npz"
    policy_learned.save_weights(path, arrays)
    return path
