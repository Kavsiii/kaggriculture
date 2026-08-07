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
    """Head-to-head duel over `seeds`, each seed played with BOTH seat
    orders (agent_a as seat 0, then agent_a as seat 1) so the aggregate
    mean_a/mean_b/wins_a/wins_b are symmetric in seat assignment.

    Also returns a seat-split breakdown -- wins_a_as_seat0/wins_a_as_seat1
    and mean_a_as_seat0/mean_a_as_seat1 (plus the _b equivalents) -- so a
    caller can check whether agent_a's performance depends on which seat
    it plays, which the aggregate alone cannot show (it deliberately
    blends both seats together). This matters for Task 6's trained
    policy: it trains exclusively from seat 0 (see train.py's SEAT BIAS
    docstring note; fastsim's shared weed-spawn RNG stream makes the two
    seats genuinely asymmetric, fastsim.py:650-758), so Task 7's ship gate
    must compare mean_a_as_seat0 against mean_a_as_seat1 for the
    checkpoint under test (passed as agent_a) to catch a seat-1
    regression -- reading only mean_a/wins_a cannot reveal one.
    """
    return duel_many([(agent_a_path, agent_b_path, seeds)], workers=workers)[0]


def duel_many(matchups, workers=10):
    """Run many matchups through ONE pool. Results match duel() exactly.

    duel() creates a ProcessPoolExecutor per call, and every start pays
    process spawn plus a re-import of fastsim/policy/main in each worker.
    That dominates when matchups are small: measured 131 games/min across
    repeated duel() calls against 581 games/min through a single pool, which
    is why the CMA-ES runs were ~4x slower than the hardware allows.

    `matchups` is a sequence of (agent_a_path, agent_b_path, seeds).
    """
    flat, spans = [], []
    for agent_a_path, agent_b_path, seeds in matchups:
        start = len(flat)
        flat.extend((agent_a_path, agent_b_path, s, sw)
                    for s in seeds for sw in (False, True))
        spans.append((start, len(flat)))
    if not flat:
        return []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(_one, flat, chunksize=4))
    return [_aggregate(flat[i:j], results[i:j]) for i, j in spans]


def _aggregate(jobs, results):
    # swap=False means agent_a played seat 0 (and agent_b seat 1) for that
    # game; swap=True means the reverse. jobs and results are both in the
    # same order (ProcessPoolExecutor.map preserves submission order).
    seat0 = [r for (_, _, _, sw), r in zip(jobs, results) if not sw]  # a played seat 0
    seat1 = [r for (_, _, _, sw), r in zip(jobs, results) if sw]      # a played seat 1

    def _mean(pairs, idx):
        return sum(p[idx] for p in pairs) / len(pairs) if pairs else float("nan")

    wins_a = sum(1 for a, b in results if a > b)
    wins_b = sum(1 for a, b in results if b > a)
    return {
        "games": len(results),
        "wins_a": wins_a,
        "wins_b": wins_b,
        "mean_a": _mean(results, 0),
        "mean_b": _mean(results, 1),
        # Seat-split breakdown (see docstring): wins_a_as_seat0 +
        # wins_a_as_seat1 == wins_a, and likewise for wins_b.
        "wins_a_as_seat0": sum(1 for a, b in seat0 if a > b),
        "wins_a_as_seat1": sum(1 for a, b in seat1 if a > b),
        "wins_b_as_seat0": sum(1 for a, b in seat1 if b > a),  # b played seat 0 when a played seat 1
        "wins_b_as_seat1": sum(1 for a, b in seat0 if b > a),  # b played seat 1 when a played seat 0
        "mean_a_as_seat0": _mean(seat0, 0),
        "mean_a_as_seat1": _mean(seat1, 0),
        "mean_b_as_seat0": _mean(seat1, 1),
        "mean_b_as_seat1": _mean(seat0, 1),
    }
