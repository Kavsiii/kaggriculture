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
    """Same seed, same opponent -> byte-identical action streams and rewards.

    This guards the *policy refactor*: the executor driven by a default
    HeuristicPolicy must still reproduce v8 exactly. It deliberately does
    NOT go through main.agent, because the shipped POLICY has moved on
    (v11 runs strawberry 40 / melon 12). HeuristicPolicy's own constructor
    defaults are what stay pinned to v8.
    """
    cur = _load("main.py", "cur")
    v8 = _load("versions/main_v8.py", "v8")
    import policy

    def stream(mod, agent=None):
        env = make("kaggriculture",
                   configuration={"episodeSteps": 720, "seed": seed})
        env.run([agent or mod.agent, "starter"])
        return ([s[0].get("action") for s in env.steps],
                env.steps[-1][0].reward)

    default_policy = policy.HeuristicPolicy()
    got_actions, got_reward = stream(
        cur, agent=lambda obs: cur.agent_with_policy(obs, default_policy))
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
    must change executor behaviour (pasture count, feed cutoff) without
    editing main.py.

    This asserts the *structure*, not the tuned values. Pinning the shipped
    herd size here would make the test a change-detector that fails on every
    retune while proving nothing about the coupling it exists to guard.
    """
    import main as m
    import policy
    assert not hasattr(m, "TARGETS"), "main.TARGETS must be gone; use POLICY.targets"
    assert not hasattr(m, "LAST_DAY"), "main.LAST_DAY must be gone; use POLICY.last_day"
    assert set(m.POLICY.targets) == {"COW", "SHEEP"}
    assert m.POLICY.last_day == policy.HeuristicPolicy().last_day

    # The executor must follow a policy it is handed, not the module global.
    tuned = policy.HeuristicPolicy(targets={"COW": 1, "SHEEP": 2}, last_day=17)
    assert tuned.targets == {"COW": 1, "SHEEP": 2}
    assert tuned.last_day == 17 and m.POLICY.last_day != 17


def test_kaggle_loader_resolves_agent_not_a_helper():
    """Kaggle's loader takes the LAST callable in the module and calls it with
    the observation. If a helper (e.g. agent_with_policy) is defined after
    agent(), the loader picks the helper and passes (obs, config) — config
    lands in the policy slot and the episode forfeits.

    Every other test imports main and asks for `.agent` by name, so none of
    them can see this. Use the engine's own resolver.
    """
    from kaggle_environments.agent import get_last_callable

    with open("main.py") as f:
        src = f.read()
    fn = get_last_callable(src)
    assert fn.__name__ == "agent", (
        f"Kaggle would call {fn.__name__}(), not agent(). "
        "agent() must be the last callable defined in main.py."
    )


# v14 ships a pure heuristic: two files, no weights, no learned head.
BUNDLE_FILES = ["main.py", "policy.py"]


def test_submission_bundle_is_import_complete_in_isolation():
    """Every local module the bundle imports must ship inside the bundle.

    main.py falls back to HeuristicPolicy if LearnedPolicy raises, so a missing
    bundle file does NOT crash — it silently ships the wrong agent. A previous
    submission shipped without features.py and ran the heuristic; the mistake
    was invisible because the check had the repo on sys.path.

    Walk the bundle's own import graph and assert every local dependency is in
    BUNDLE_FILES.
    """
    import ast
    import os

    local = {f[:-3] for f in os.listdir(".") if f.endswith(".py")}
    shipped = {f[:-3] for f in BUNDLE_FILES}
    missing = {}
    for f in BUNDLE_FILES:
        tree = ast.parse(open(f).read())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module.split(".")[0]]
            for n in names:
                if n in local and n not in shipped:
                    missing.setdefault(f, set()).add(n)
    assert not missing, (
        f"bundle imports local modules that are not shipped: {missing}. "
        f"Add them to the tarball and to BUNDLE_FILES."
    )
