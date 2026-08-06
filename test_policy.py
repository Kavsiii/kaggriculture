"""The policy refactor must not change v8's behaviour at all."""
import importlib.util

import pytest
from kaggle_environments import make


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("seed", [11, 12, 13, 14, 15])
def test_refactored_agent_matches_archived_v8_exactly(seed):
    """Same seed, same opponent -> byte-identical action streams and rewards."""
    cur = _load("main.py", "cur")
    v8 = _load("versions/main_v8.py", "v8")

    def stream(mod):
        env = make("kaggriculture",
                   configuration={"episodeSteps": 720, "seed": seed})
        env.run([mod.agent, "starter"])
        return ([s[0].get("action") for s in env.steps],
                env.steps[-1][0].reward)

    got_actions, got_reward = stream(cur)
    want_actions, want_reward = stream(v8)
    assert got_reward == want_reward, f"seed={seed}: reward changed"
    assert got_actions == want_actions, f"seed={seed}: action stream changed"


def test_policy_exposes_the_two_decision_hooks():
    import policy
    p = policy.HeuristicPolicy()
    assert hasattr(p, "crop_for_tile")
    assert hasattr(p, "market_orders")


def test_executor_reads_knobs_from_policy():
    """main.py must not carry its own copies of policy knobs — a tuned policy
    (Phase 2) must change executor behaviour (pasture count, feed cutoff)
    without editing main.py."""
    import main as m
    assert not hasattr(m, "TARGETS"), "main.TARGETS must be gone; use POLICY.targets"
    assert not hasattr(m, "LAST_DAY"), "main.LAST_DAY must be gone; use POLICY.last_day"
    assert m.POLICY.targets == {"COW": 8, "SHEEP": 6}
    assert m.POLICY.last_day == 29
