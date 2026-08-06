"""fastsim must reproduce the reference engine's episode outcomes exactly."""
import importlib.util

import pytest
from kaggle_environments import make

import fastsim


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


AGENT = _load("main.py", "agent_main")


@pytest.mark.parametrize("seed", list(range(11, 31)))
def test_fastsim_reproduces_engine_episode(seed):
    """Same agent, same seed -> identical final banks in both simulators."""
    env = make("kaggriculture",
               configuration={"episodeSteps": 720, "seed": seed})
    env.run([AGENT.agent, AGENT.agent])
    want = [s.reward for s in env.steps[-1]]
    got = fastsim.run_episode(AGENT.agent, AGENT.agent, seed)
    assert list(got) == list(want), (
        f"seed={seed}: fastsim={got} engine={want}")
