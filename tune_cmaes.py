"""CMA-ES over HeuristicPolicy's integer knobs, scored by head-to-head duels.

NOTES.md records that v10's entire learned policy collapsed to seven
integers, and that PPO training was not convergent: only 3 of 16 duels
passed the gate, the final checkpoint scored 8% on holdout, and ranking by
training seeds did not survive holdout. Searching those seven integers
directly covers the same space at a fraction of the cost, which is why
NOTES.md nominated it as the next step.

Fitness is a both-seat duel on development seeds only. Seeds 31-50 are the
ship-gate holdout and are never touched here.

**Fitness is scored against ``field_proxy.py``, not against our own
incumbent.** Optimising against the previous version measures the wrong
thing: v11 beat v10 on 100% of holdout games and still loses to the field
5-95, and the search that produced v12 used v11 as its opponent for exactly
that reason. Beating the last version is necessary and nowhere near
sufficient.

When duelling an *archived* version, use ``versions/weights_v10.npz`` and
never ``versions/main_v10.py``: that module probes for a file literally
named ``weights.npz`` beside itself (main.py:53) while the archived weights
are ``weights_v10.npz``, so it silently falls back to the v8 heuristic.
Measured: main_v10.py vs main_v8.py is 4-4 with identical means (80657.5
each), where weights_v10.npz beats main_v8.py 12-0 (81051.7 vs 73931.3).

Covariance is diagonal (sep-CMA-ES). With eight largely independent knobs
there is little rotation to learn, and a diagonal update is small enough to
verify by reading -- test_search_optimises_a_known_objective is the guard
that it actually optimises.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import tempfile

import numpy as np

import rollout


# (name, low, high). Values are integers; wheat_buffer_mult is in tenths so
# the whole space stays integral.
KNOB_SPACE = (
    ("melon_tiles", 0, 40),
    ("wheat_tiles", 0, 40),
    ("cow_target", 0, 20),
    ("sheep_target", 0, 20),
    ("land_quadrants", 1, 4),
    ("hires_per_turn", 1, 8),
    ("wheat_buffer_mult", 5, 30),
    # Strawberry is the dominant lever (v11: 25.8% -> 100% on holdout), and
    # it saturates around 40 tiles, so the upper bound is deliberately just
    # past the point where extra tiles stop changing the farm.
    ("strawberry_tiles", 0, 46),
)

# v10's shipped values (NOTES.md: wheat_tiles 10, sheep_target 9,
# land_quads 2; the rest match the hand-tuned v8 defaults).
V10_KNOBS = {
    "melon_tiles": 28,
    "wheat_tiles": 10,
    "cow_target": 8,
    "sheep_target": 9,
    "land_quadrants": 2,
    "hires_per_turn": 4,
    "wheat_buffer_mult": 15,
    "strawberry_tiles": 0,
}

# v11: strawberry ported in by hand. Beat v10 100% and still loses to the
# field 5-95 -- kept only as a reference point.
V11_KNOBS = dict(V10_KNOBS, melon_tiles=12, wheat_tiles=30, sheep_target=6,
                 land_quadrants=3, strawberry_tiles=40)

# v12: the shipped incumbent and the natural place to start a search.
V12_KNOBS = dict(V11_KNOBS, strawberry_tiles=46, wheat_tiles=25,
                 sheep_target=8, hires_per_turn=6)

_AGENT_TEMPLATE = '''"""Generated CMA-ES candidate -- do not edit."""
import json

import main
import policy
import tune_cmaes

KNOBS = json.loads({knobs!r})
POLICY = policy.HeuristicPolicy(**tune_cmaes.to_policy_kwargs(KNOBS))


def agent(obs):
    return main.agent_with_policy(obs, POLICY)
'''


def decode(vector):
    """Real-valued search vector -> clamped integer knobs."""
    return {name: int(round(min(high, max(low, float(value)))))
            for value, (name, low, high) in zip(vector, KNOB_SPACE)}


def encode(knobs):
    """Integer knobs -> search vector."""
    return np.array([float(knobs[name]) for name, _, _ in KNOB_SPACE], dtype=float)


def to_policy_kwargs(knobs):
    """Knob dict -> HeuristicPolicy constructor kwargs."""
    return {
        "melon_tiles": knobs["melon_tiles"],
        "wheat_tiles": knobs["wheat_tiles"],
        "targets": {"COW": knobs["cow_target"], "SHEEP": knobs["sheep_target"]},
        "land_quadrants": knobs["land_quadrants"],
        "hires_per_turn": knobs["hires_per_turn"],
        "wheat_buffer_mult": knobs["wheat_buffer_mult"] / 10.0,
        "strawberry_tiles": knobs["strawberry_tiles"],
        # Not searched: both were measured after this space was defined and
        # both shipped. Omitting them made every candidate a v13-era agent,
        # so the search was exploring around a weaker base than the incumbent.
        "haul_threshold": 8,
        "urgent_feed_prio": -1,
    }


def write_agent_module(knobs, path):
    """Materialise a candidate as an agent module rollout._load can import."""
    path = Path(path)
    path.write_text(_AGENT_TEMPLATE.format(knobs=json.dumps(knobs)))
    return path


def duel_fitness(knobs, seeds, baseline_path, workdir, workers=10):
    """Win rate against the incumbent over `seeds`, both seat orders."""
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    tag = "_".join(str(knobs[name]) for name, _, _ in KNOB_SPACE)
    candidate = write_agent_module(knobs, workdir / f"cand_{tag}.py")
    result = rollout.duel(str(candidate), str(baseline_path), list(seeds), workers=workers)
    decided = result["wins_a"] + result["wins_b"]
    return (result["wins_a"] / decided) if decided else 0.5, result


def pool_fitness(knobs, seeds, opponents, workdir, workers=10):
    """Mean score across a mixed opponent pool.

    A pool member is either an agent module, scored by win rate over `seeds`
    in both seats, or a `.txt` list of replay tapes, scored by our share of
    the two-player bank. Tapes are in the pool because they are the only
    member that is not saturated: we win 0/200 against them, so they still
    have a gradient where `field_proxy_v2` and `seb_proxy` sit flat at 100%
    and contribute nothing but a constant.

    Mean, not minimum. The minimum is the right aggregate when every member
    discriminates -- NOTES records two v13 siblings that beat field_proxy
    97.5% and 88.8% while LOSING to v12 -- but here it would be pinned by
    whichever single axis is lowest and the rest would stop mattering.

    **No pool member reproduces the real leaderboard ordering**
    (`opponent_check.py`), so a win here is a hypothesis. The leaderboard is
    the gate.
    """
    import statistics

    import tape_gate
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    tag = "_".join(str(knobs[name]) for name, _, _ in KNOB_SPACE)
    candidate = write_agent_module(knobs, workdir / f"cand_{tag}.py")
    agents = [o for o in opponents if not o.endswith(".txt")]
    tapes = [o for o in opponents if o.endswith(".txt")]

    scores = {}
    if agents:
        results = rollout.duel_many(
            [(str(candidate), o, list(seeds)) for o in agents], workers=workers)
        for o, r in zip(agents, results):
            decided = r["wins_a"] + r["wins_b"]
            scores[o] = (r["wins_a"] / decided) if decided else 0.5
    for o in tapes:
        rows = tape_gate.run(str(candidate), o, None, workers)
        ours = statistics.fmean(r["ours"] for r in rows)
        theirs = statistics.fmean(r["theirs"] for r in rows)
        scores[o] = ours / (ours + theirs) if (ours + theirs) else 0.0
    return statistics.fmean(scores.values()), scores


def search(objective, generations=20, popsize=12, seed=0, initial=None, sigma=3.0,
           on_generation=None):
    """sep-CMA-ES maximising `objective(knobs) -> float`.

    Returns the best knobs seen and the per-generation history. `objective`
    is called once per candidate per generation.
    """
    dimension = len(KNOB_SPACE)
    rng = np.random.default_rng(seed)
    mean = encode(initial or V12_KNOBS)
    coordinate_sigma = np.ones(dimension)
    path_sigma = np.zeros(dimension)

    parents = popsize // 2
    weights = np.log(parents + 0.5) - np.log(np.arange(1, parents + 1))
    weights /= weights.sum()
    mu_eff = 1.0 / np.sum(weights ** 2)
    c_sigma = (mu_eff + 2) / (dimension + mu_eff + 5)
    damping = 1 + 2 * max(0.0, math.sqrt((mu_eff - 1) / (dimension + 1)) - 1) + c_sigma
    c_cov = 2.0 / ((dimension + 1.3) ** 2 + mu_eff)
    chi_n = math.sqrt(dimension) * (1 - 1 / (4 * dimension) + 1 / (21 * dimension ** 2))

    best_knobs, best_score, history = decode(mean), -math.inf, []
    for generation in range(generations):
        draws = rng.standard_normal((popsize, dimension))
        samples = mean + sigma * coordinate_sigma * draws
        scored = []
        for row in samples:
            knobs = decode(row)
            scored.append((objective(knobs), knobs))
        order = np.argsort([-score for score, _ in scored])

        if scored[order[0]][0] > best_score:
            best_score, best_knobs = scored[order[0]]

        # Recombine from where the candidates were actually EVALUATED, not
        # from the raw draws. decode() clamps to the box, so a draw outside
        # it is scored at the boundary; feeding the unclamped draw back into
        # the update lets the mean drift out of the box chasing points that
        # were never tried, and narrow knobs (land_quadrants 1-4,
        # hires_per_turn 1-8) then collapse to a bound.
        evaluated = np.array([encode(knobs) for _, knobs in scored])
        realised = (evaluated - mean) / (sigma * coordinate_sigma)
        step = weights @ realised[order[:parents]]
        mean = np.clip(mean + sigma * coordinate_sigma * step,
                       [low for _, low, _ in KNOB_SPACE],
                       [high for _, _, high in KNOB_SPACE])

        path_sigma = ((1 - c_sigma) * path_sigma
                      + math.sqrt(c_sigma * (2 - c_sigma) * mu_eff) * step)
        sigma *= math.exp((c_sigma / damping) * (np.linalg.norm(path_sigma) / chi_n - 1))
        coordinate_sigma *= np.exp(0.5 * c_cov * (path_sigma ** 2 - 1))
        coordinate_sigma = np.clip(coordinate_sigma, 1e-3, 1e3)

        entry = {"generation": generation, "sigma": float(sigma),
                 "mean_knobs": decode(mean), "best_score": float(best_score),
                 "scores": [float(score) for score, _ in scored]}
        history.append(entry)
        if on_generation:
            on_generation(entry, scored)

    return {"best_knobs": best_knobs, "best_score": best_score,
            "mean_knobs": decode(mean), "history": history}


def _parse_seeds(text):
    if "-" in text:
        low, high = text.split("-", 1)
        return list(range(int(low), int(high) + 1))
    return [int(part) for part in text.split(",")]


RESERVED_HOLDOUT = frozenset(range(31, 51))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generations", type=int, default=20)
    parser.add_argument("--popsize", type=int, default=12)
    parser.add_argument("--seeds", default="201-260")
    # See the module docstring: main_v10.py is v8 in disguise.
    parser.add_argument("--baseline", default="versions/frozen_v15.py",
                        help="comma-separated opponent pool; fitness is the "
                             "worst win rate across it")
    parser.add_argument("--out", default="runs/cmaes_v1")
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)

    seeds = _parse_seeds(args.seeds)
    reserved = sorted(RESERVED_HOLDOUT.intersection(seeds))
    if reserved:
        raise SystemExit(f"refusing to tune on ship-gate holdout seeds {reserved}")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    workdir = Path(tempfile.mkdtemp(prefix="cmaes_", dir=out))

    opponents = [o for o in args.baseline.split(",") if o]

    def objective(knobs):
        score, _ = pool_fitness(knobs, seeds, opponents, workdir, args.workers)
        return score

    def record(entry, scored):
        (out / f"gen_{entry['generation']:03d}.json").write_text(json.dumps({
            **entry, "candidates": [{"score": float(s), "knobs": k} for s, k in scored],
        }, indent=2, sort_keys=True))
        print(json.dumps({"generation": entry["generation"],
                          "best_score": entry["best_score"],
                          "sigma": round(entry["sigma"], 3),
                          "mean_knobs": entry["mean_knobs"]}, sort_keys=True), flush=True)

    result = search(objective, generations=args.generations, popsize=args.popsize,
                    seed=args.seed, on_generation=record)
    (out / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True))
    print(json.dumps({"best_knobs": result["best_knobs"],
                      "best_score": result["best_score"]}, sort_keys=True))


if __name__ == "__main__":
    main()
