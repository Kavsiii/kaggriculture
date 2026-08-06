"""Parallel head-to-head duels over fastsim."""
import importlib.util
from concurrent.futures import ProcessPoolExecutor

import fastsim

_CACHE = {}


def _load(path):
    if path not in _CACHE:
        spec = importlib.util.spec_from_file_location(f"ag_{abs(hash(path))}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _CACHE[path] = mod
    return _CACHE[path]


def _one(args):
    path_a, path_b, seed, swap = args
    a, b = _load(path_a).agent, _load(path_b).agent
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
