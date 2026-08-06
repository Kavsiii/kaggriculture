import numpy as np

import imitation


def _obs():
    farm = {
        "money": 3000,
        "tiles": [[None for _ in range(10)] for _ in range(10)],
        "farmer": [4, 4],
        "hands": [],
        "unlocked_quadrants": ["NW"],
        "hires_today": 0,
    }
    return {
        "player": 0, "step": 0, "day": 0, "hour": 0,
        "farms": [farm, {**farm, "farmer": [5, 4]}],
        "private": {
            "shed": {"WHEAT": 3}, "seeds": {"WHEAT": 1},
            "inventories": [{}],
        },
        "market": {
            "prices": {item: 10 for item in imitation.MARKET_ITEMS},
            "inventory": {item: 10000 for item in imitation.MARKET_ITEMS},
        },
        "town": {"unlocked_shops": ["BAKERY"]},
    }


def test_state_vector_is_fixed_size_and_sensitive_to_shop_state():
    obs = _obs()
    base = imitation.state_vector(obs)
    assert base.shape == (imitation.STATE_DIM,)
    assert base.dtype == np.float32
    changed = _obs()
    changed["town"]["unlocked_shops"] = ["YARN_STORE"]
    assert not np.array_equal(base, imitation.state_vector(changed))


def test_unit_candidates_are_well_formed_and_include_safe_actions():
    candidates = imitation.unit_candidates(_obs(), 0)
    actions = [c.action for c in candidates]
    assert ["PASS"] in actions
    assert ["PICKUP", "WHEAT", 1] in actions
    assert ["PLANT", "WHEAT"] in actions
    assert all(c.features.shape == (imitation.CANDIDATE_DIM,) for c in candidates)


def test_market_projection_prevents_unaffordable_follow_up_orders():
    obs = _obs()
    ledger = imitation.MarketLedger.from_observation(obs)
    land = [c for c in imitation.market_candidates(obs, ledger) if c.action == ["BUY_LAND"]]
    assert land
    ledger.apply(["BUY_LAND"])
    assert [c for c in imitation.market_candidates(obs, ledger) if c.action == ["BUY_LAND"]]
    ledger.apply(["BUY_LAND"])
    assert [c for c in imitation.market_candidates(obs, ledger) if c.action == ["BUY_LAND"]] == []


def test_agent_outputs_legal_structured_shape_with_random_weights(tmp_path):
    arrays = imitation.random_weights(np.random.default_rng(1))
    path = tmp_path / "weights.npz"
    imitation.save_weights(path, arrays)
    agent = imitation.make_agent(path)
    action = agent(_obs())
    assert set(action) == {"farmer", "hands", "market"}
    assert isinstance(action["farmer"], list)
    assert action["hands"] == []
    assert len(action["market"]) <= 10


def _obs_with_animal(**tile_overrides):
    obs = _obs()
    tile = {"kind": "PASTURE", "animal": "SHEEP", "fed_today": False,
            "cared_today": False, "consecutive_unfed": 0, "yield_units": 0}
    tile.update(tile_overrides)
    obs["farms"][0]["tiles"][4][4] = tile
    return obs


def test_care_is_legal_on_an_animal_not_fed_today():
    # kaggriculture.py:501-506 gates CARE on the tile holding an animal and
    # cared_today being false -- nothing else. fed_today only decides whether
    # the bonus banks (refresh_animal). 37 of 39 residual teacher-action
    # misses were CARE on an animal fed on an earlier day.
    ops = [c.action[0] for c in imitation.unit_candidates(_obs_with_animal(), 0)]

    assert "CARE" in ops


def test_care_is_not_offered_twice_in_one_day():
    ops = [c.action[0] for c in imitation.unit_candidates(_obs_with_animal(cared_today=True), 0)]

    assert "CARE" not in ops


def test_numpy_scores_choose_highest_candidate():
    arrays = imitation.random_weights(np.random.default_rng(2))
    state = imitation.state_vector(_obs())
    candidates = imitation.unit_candidates(_obs(), 0)
    scores = imitation.score_candidates(arrays, state, np.stack([c.features for c in candidates]))
    assert int(np.argmax(scores)) < len(candidates)
