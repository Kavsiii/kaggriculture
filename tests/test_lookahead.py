"""State reconstruction must be exact, and the gate must be able to fail.

`lookahead` rebuilds a fastsim state from a live observation so the agent can
roll the game forward before choosing. If that rebuild is even slightly wrong,
every rollout plans a farm that does not exist and the search silently
optimises fiction -- the same shape as the clamp bug NOTES records, which hid
half the field's sales for days.

So there are two tests here, not one: the rebuild is exact, AND injected faults
are caught. A gate that cannot go red is not a gate.
"""
import copy

import lookahead
import main
import plan_search
import pytest

SEED = 281
PROBES = list(range(5, 719, 97))
OPPONENT = "versions/routes/route_90521196_s0.py"


@pytest.fixture(scope="module")
def opponent():
    return plan_search._load_opponent(OPPONENT)


def test_reconstruction_is_exact(opponent):
    checked, mismatches = lookahead.verify_reconstruction(
        main.agent, opponent, SEED, PROBES)
    assert checked == len(PROBES)
    assert mismatches == [], f"reconstruction diverged: {mismatches[:5]}"


@pytest.mark.parametrize("fault", ["market", "shed", "oppfarm"])
def test_gate_detects_a_broken_reconstruction(opponent, monkeypatch, fault):
    """Inject a plausible rebuild bug; the gate must notice."""
    real = lookahead.state_from_obs

    def broken(obs, opponent_private=None):
        farms, privates, market, town, step = real(
            obs, opponent_private=opponent_private)
        if fault == "market":
            first = next(iter(market["inventory"]))
            market["inventory"][first] += 1
        elif fault == "shed":
            me = int(obs.get("player", 0))
            privates[me]["shed"] = {k: 0 for k in privates[me]["shed"]}
        else:
            me = int(obs.get("player", 0))
            farms[1 - me] = lookahead.fastsim.new_farm(lookahead.BOARD_SIZE, 3000)
        return farms, privates, market, town, step

    monkeypatch.setattr(lookahead, "state_from_obs", broken)
    _checked, mismatches = lookahead.verify_reconstruction(
        main.agent, opponent, SEED, PROBES)
    assert mismatches, f"gate is blind to the {fault} fault"


def test_state_from_obs_leaves_the_observation_untouched(opponent):
    """The agent is handed live state; a rollout must not mutate it."""
    obs = {
        "player": 0, "step": 0, "day": 0, "hour": 0,
        "farms": [lookahead.fastsim.new_farm(10, 3000) for _ in range(2)],
        "market": lookahead.fastsim.new_market(),
        "town": {"unlocked_shops": []},
        "private": lookahead.fastsim.new_private(),
    }
    before = copy.deepcopy(obs)
    farms, privates, market, town, step = lookahead.state_from_obs(obs)
    farms[0]["money"] = -1
    market["inventory"]["WOOL"] = -1
    privates[0]["shed"]["WOOL"] = 999
    town["unlocked_shops"].append("X")
    assert obs == before


def test_opponent_private_defaults_to_empty(opponent):
    """The passive-opponent model is deliberate and must be explicit."""
    obs = {
        "player": 0, "step": 0, "day": 0, "hour": 0,
        "farms": [lookahead.fastsim.new_farm(10, 3000) for _ in range(2)],
        "market": lookahead.fastsim.new_market(),
        "town": {"unlocked_shops": []},
        "private": lookahead.fastsim.new_private(),
    }
    _f, privates, _m, _t, _s = lookahead.state_from_obs(obs)
    assert privates[1] == lookahead.fastsim.new_private()
