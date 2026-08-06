"""Parallel head-to-head duels over fastsim."""
import importlib.util
from concurrent.futures import ProcessPoolExecutor

import fastsim
import policy_learned

_CACHE = {}


def _load(path):
    """Per-process cache of an agent(obs) callable, keyed by path. Two
    supported forms, dispatched on file extension (mirrors
    collector._load_opponent, added for Task 6's checkpoint-vs-checkpoint
    and checkpoint-vs-v9 duels): .py -- an agent module exposing a
    module-level agent(obs); .npz -- a policy_learned weight checkpoint
    (e.g. checkpoints/ckpt_NNN.npz), loaded via policy_learned.make_agent."""
    if path not in _CACHE:
        if path.endswith(".py"):
            spec = importlib.util.spec_from_file_location(f"ag_{abs(hash(path))}", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _CACHE[path] = mod.agent
        elif path.endswith(".npz"):
            _CACHE[path] = policy_learned.make_agent(path)
        else:
            raise ValueError(
                f"agent path {path!r}: unsupported extension -- expected "
                f"an agent module (.py) or a policy_learned weight "
                f"checkpoint (.npz)")
    return _CACHE[path]


def _one(args):
    path_a, path_b, seed, swap = args
    a, b = _load(path_a), _load(path_b)
    r = fastsim.run_episode(b, a, seed) if swap else fastsim.run_episode(a, b, seed)
    return (r[1], r[0]) if swap else (r[0], r[1])


def duel(agent_a_path, agent_b_path, seeds, workers=10):
    jobs = [(agent_a_path, agent_b_path, s, sw) for s in seeds for sw in (False, True)]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(_one, jobs))
    wins_a = sum(1 for a, b in results if a > b)
    wins_b = sum(1 for a, b in results if b > a)
    return {"games": len(results), "wins_a": wins_a, "wins_b": wins_b,
            "mean_a": sum(a for a, _ in results) / len(results),
            "mean_b": sum(b for _, b in results) / len(results)}
