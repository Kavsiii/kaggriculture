import numpy as np

import policy
import tune_cmaes


def test_decode_clamps_and_rounds_into_the_declared_knob_space():
    high = tune_cmaes.decode(np.full(len(tune_cmaes.KNOB_SPACE), 1e9))
    low = tune_cmaes.decode(np.full(len(tune_cmaes.KNOB_SPACE), -1e9))

    for name, lo, hi in tune_cmaes.KNOB_SPACE:
        assert high[name] == hi
        assert low[name] == lo


def test_decoded_knobs_construct_a_working_policy():
    knobs = tune_cmaes.decode(np.zeros(len(tune_cmaes.KNOB_SPACE)))

    built = policy.HeuristicPolicy(**tune_cmaes.to_policy_kwargs(knobs))

    assert built.melon_tiles >= 0
    assert set(built.targets) == {"COW", "SHEEP"}


def test_incumbent_knobs_round_trip_through_decode():
    """The incumbent must be representable, or the search cannot start from it."""
    knobs = tune_cmaes.V11_KNOBS

    assert tune_cmaes.decode(tune_cmaes.encode(knobs)) == knobs


def test_written_agent_module_exposes_a_callable_agent(tmp_path):
    import rollout

    path = tmp_path / "cand.py"
    tune_cmaes.write_agent_module(tune_cmaes.V11_KNOBS, path)
    action = rollout._load(str(path))({
        "player": 0, "step": 0, "day": 0, "hour": 0,
        "farms": [{"money": 3000, "tiles": [[None] * 10 for _ in range(10)],
                   "farmer": [4, 4], "hands": [], "unlocked_quadrants": ["NW"],
                   "hires_today": 0}] * 2,
        "private": {"shed": {}, "seeds": {}, "inventories": [{}]},
        "market": {"prices": {}, "inventory": {}},
        "town": {"unlocked_shops": []},
    })

    assert set(action) == {"farmer", "hands", "market"}


def test_search_optimises_a_known_objective():
    """Guard the optimiser itself, not the game.

    A search that cannot find the optimum of a trivial separable objective
    will not find anything in a noisy duel either, and the duel is far too
    slow to notice.
    """
    target = np.array([20.0, 10.0, 8.0, 6.0, 3.0, 4.0, 15.0, 30.0])

    def objective(knobs):
        return -float(np.sum((tune_cmaes.encode(knobs) - target) ** 2))

    result = tune_cmaes.search(objective, generations=60, popsize=12, seed=0)

    assert objective(result["best_knobs"]) > -5.0
