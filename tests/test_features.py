import numpy as np
import features


def _ctx(day=5, money=3000.0):
    return {"day": day, "hour": 3, "money": money, "n_animals": 4,
            "animal_count": {"COW": 2, "SHEEP": 2}, "n_have": {"WHEAT": 6, "MELON": 3},
            "empties": 40, "weeds": 1, "unfed": 2, "shed": {"WHEAT": 12, "FERTILIZER": 3},
            "carried_wheat": 4, "quadrants": 2, "hands": 6,
            "market": {"prices": {"WHEAT": 25, "MELON": 250, "MILK": 160, "WOOL": 200,
                                  "FERTILIZER": 100},
                       "inventory": {"MELON": 10000, "MILK": 9990, "WOOL": 10010}},
            "farm_opp": {"money": 4000.0, "melon_tiles": 5, "animals": 3, "quadrants": 1}}


def test_featurize_shape_dtype_and_determinism():
    v = features.featurize(_ctx())
    assert v.shape == (features.FEATURE_DIM,)
    assert v.dtype == np.float32
    assert not np.isnan(v).any() and not np.isinf(v).any()
    assert np.array_equal(v, features.featurize(_ctx()))


def test_featurize_is_sensitive_to_inputs():
    base = features.featurize(_ctx())
    assert not np.array_equal(base, features.featurize(_ctx(day=20)))
    assert not np.array_equal(base, features.featurize(_ctx(money=90000.0)))


def test_featurize_tolerates_missing_optional_fields():
    c = _ctx(); del c["farm_opp"]
    v = features.featurize(c)
    assert not np.isnan(v).any()


def test_pastures_is_distinct_from_animal_count():
    """Pens built but unfilled is a real mid-game state (executor builds all
    pasture upfront, then fills). The two slots must not collapse."""
    c = _ctx()
    c["pastures"] = 14
    c["animal_count"] = {"COW": 4, "SHEEP": 2}
    c["n_animals"] = 6
    v = features.featurize(c)
    i_animals = features.FIELD_INDEX["n_animals"]
    i_pastures = features.FIELD_INDEX["pastures"]
    assert v[i_animals] != v[i_pastures]
