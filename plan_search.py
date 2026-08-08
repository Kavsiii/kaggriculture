"""Search for our OWN open-loop action plan.

The top of this leaderboard wins with a 719-action plan replayed open-loop
(NOTES). We may not ship a transcribed one -- the rules require a Submission to
be "your own original work" and the winner licence requires the unrestricted
right to grant it. But nothing stops us *generating* our own plan, and that is
what this module does: our agent, our simulator, our search.

Why a plan at all, when we already own a reactive executor? Because an
open-loop plan optimises the whole 720-step trajectory jointly, while a greedy
reflex policy optimises each turn in isolation. Our greedy assignment is already
0.14% from Hungarian-optimal *within a turn* and still loses 0/40 to a real
route, which is the signature of a horizon problem rather than an assignment
problem.

The obvious objection is seed robustness: a plan is recorded under one weed RNG
stream and replayed under another. The evidence says plans transfer anyway --
a top-30 route recorded on seed 1076833889 beats every version we own on
holdout seeds 31-50. `transfer_cost()` measures that for OUR trajectories
before any search is funded.

    python plan_search.py feasibility          # the kill switch -- run first
"""
from __future__ import annotations

import argparse
import gzip
import importlib.util
import json
import os
import statistics as st
import sys
from concurrent.futures import ProcessPoolExecutor

import fastsim
import replay_imitation


PASS_TURN = {"farmer": ["PASS"], "hands": [], "market": []}


class Recorder:
    """Wraps an agent and keeps every action it emits, indexed by step."""

    def __init__(self, agent):
        self.agent = agent
        self.plan = []

    def __call__(self, obs):
        action = self.agent(obs)
        self.plan.append(action)
        return action


def record_plan(agent, opponent, seed, our_seat=0):
    """Play one episode and return (plan, our_reward, opp_reward).

    The plan is recorded against a specific opponent because the opponent
    shapes the market our agent reacts to -- a plan recorded against a weak
    opponent encodes a market that will not exist against a strong one.
    """
    rec = Recorder(agent)
    if our_seat == 0:
        r = fastsim.run_episode(rec, opponent, seed)
        return rec.plan, r[0], r[1]
    r = fastsim.run_episode(opponent, rec, seed)
    return rec.plan, r[1], r[0]


def replay_plan(plan, opponent, seed, our_seat=0):
    """Run a recorded plan open-loop. Returns (our_reward, opp_reward)."""
    agent = replay_imitation.ReplayTapeAgent(plan)
    if our_seat == 0:
        r = fastsim.run_episode(agent, opponent, seed)
        return r[0], r[1]
    r = fastsim.run_episode(opponent, agent, seed)
    return r[1], r[0]


def transfer_cost(agent, opponent, record_seeds, eval_seeds, our_seat=0):
    """THE KILL SWITCH.

    Record our agent's plan on `record_seeds`, replay each open-loop across
    `eval_seeds`, and compare against the reactive agent playing those same
    seeds. Returns a dict of summary statistics.

    If an open-loop replay of our own trajectory collapses on unseen seeds,
    plan search is dead before it starts and no amount of optimisation saves
    it -- the artifact would not survive the competition's random seeds.
    """
    reactive = {}
    for seed in eval_seeds:
        r = fastsim.run_episode(agent, opponent, seed) if our_seat == 0 \
            else fastsim.run_episode(opponent, agent, seed)
        reactive[seed] = r[0] if our_seat == 0 else r[1]

    rows = []
    for rseed in record_seeds:
        plan, own, _ = record_plan(agent, opponent, rseed, our_seat)
        same, cross = [], []
        for seed in eval_seeds:
            ours, _opp = replay_plan(plan, opponent, seed, our_seat)
            (same if seed == rseed else cross).append(ours - reactive[seed])
        rows.append({
            "record_seed": rseed,
            "plan_len": len(plan),
            "recorded_bank": own,
            "self_delta": same[0] if same else None,
            "cross_mean": st.mean(cross) if cross else float("nan"),
            "cross_median": st.median(cross) if cross else float("nan"),
            "cross_worst": min(cross) if cross else float("nan"),
            "cross_best": max(cross) if cross else float("nan"),
        })
    return {"reactive_mean": st.mean(reactive.values()), "rows": rows}


# --------------------------------------------------------------------------
# Plan pool: generate candidates, then SELECT on held-out seeds.
#
# The feasibility run already showed the trap: the plan with the best recorded
# bank ($105,661) transferred worst (-$4,173 mean) while a plan recorded from a
# $98,806 episode transferred best (+$1,613). Own-seed bank is not fitness. A
# plan is only as good as its mean across seeds it has never seen, which is the
# same lesson the 20-seed CMA-ES run learned the expensive way.
# --------------------------------------------------------------------------

PLAN_DIR = os.path.join("runs", "plans")
_PLAN_CACHE = {}
_OPP_CACHE = {}


def save_plan(plan, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with gzip.open(path, "wt") as fh:
        json.dump(plan, fh, separators=(",", ":"))
    return path


def load_plan(path):
    if path not in _PLAN_CACHE:
        with gzip.open(path, "rt") as fh:
            _PLAN_CACHE[path] = json.load(fh)
    return _PLAN_CACHE[path]


def _load_opponent(path):
    if path not in _OPP_CACHE:
        spec = importlib.util.spec_from_file_location(f"opp_{abs(hash(path))}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _OPP_CACHE[path] = mod.agent
    return _OPP_CACHE[path]


def _eval_one(job):
    """One (plan, opponent, seed, seat) episode. Module-level so it pickles."""
    plan_path, opp_path, seed, seat = job
    agent = replay_imitation.ReplayTapeAgent(load_plan(plan_path))
    opponent = _load_opponent(opp_path)
    if seat == 0:
        r = fastsim.run_episode(agent, opponent, seed)
        return r[0], r[1]
    r = fastsim.run_episode(opponent, agent, seed)
    return r[1], r[0]


def evaluate_plans(plan_paths, opponents, seeds, workers=10):
    """Mean bank / margin / win-rate per plan, over seeds x opponents x seats."""
    jobs, spans = [], []
    for path in plan_paths:
        start = len(jobs)
        jobs.extend((path, opp, s, seat)
                    for opp in opponents for s in seeds for seat in (0, 1))
        spans.append((path, start, len(jobs)))
    with ProcessPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(_eval_one, jobs, chunksize=4))
    out = {}
    for path, i, j in spans:
        chunk = results[i:j]
        out[path] = {
            "games": len(chunk),
            "mean": st.mean(c[0] for c in chunk),
            "opp_mean": st.mean(c[1] for c in chunk),
            "margin": st.mean(c[0] - c[1] for c in chunk),
            "wins": sum(1 for c in chunk if c[0] > c[1]),
        }
    return out


# Knob configurations used only to GENERATE diverse candidate plans. The plan
# is the artifact; the config that produced it is discarded. Several of these
# configs lose as live policies (land4, hands14) and are included precisely
# because a losing policy can still emit a useful trajectory segment.
POOL_CONFIGS = {
    "v15": {},
    "sellrank": {"sell_impact_rank": True},
    "pasture11": {"pasture_cap_before_land": 11},
    "sellrank_pasture11": {"sell_impact_rank": True, "pasture_cap_before_land": 11},
    "cow8": {"targets": {"COW": 8, "SHEEP": 9}},
    "melon12": {"melon_tiles": 12},
    "land_day7": {"land_day": 7},
    "straw44": {"strawberry_tiles": 44},
}


def _policy_agent(**overrides):
    import main
    import policy
    knobs = dict(strawberry_tiles=39, melon_tiles=16, wheat_tiles=23,
                 targets={"COW": 7, "SHEEP": 9}, land_quadrants=3,
                 hires_per_turn=7, wheat_buffer_mult=1.3, haul_threshold=8,
                 urgent_feed_prio=-1)
    knobs.update(overrides)
    pol = policy.HeuristicPolicy(**knobs)
    return lambda obs: main.agent_with_policy(obs, pol)


def _v15():
    import main
    import policy
    pol = policy.HeuristicPolicy(
        strawberry_tiles=39, melon_tiles=16, wheat_tiles=23,
        targets={"COW": 7, "SHEEP": 9}, land_quadrants=3, hires_per_turn=7,
        wheat_buffer_mult=1.3, haul_threshold=8, urgent_feed_prio=-1)
    return lambda obs: main.agent_with_policy(obs, pol)


def _route(path="versions/routes/route_90521196_s0.py"):
    import importlib.util
    spec = importlib.util.spec_from_file_location("route_opp", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.agent


def cmd_feasibility(args):
    agent, opponent = _v15(), _route()
    record_seeds = [int(s) for s in args.record.split(",")]
    lo, hi = (int(x) for x in args.eval.split("-"))
    # Include the record seeds so each plan also reports its self-delta: on its
    # OWN seed an open-loop replay should reproduce the reactive run exactly,
    # which is the check that recording is faithful before transfer is judged.
    eval_seeds = sorted(set(range(lo, hi + 1)) | set(record_seeds))

    print(f"recording v15 plans on seeds {record_seeds}")
    print(f"evaluating open-loop across seeds {lo}-{hi} vs a real route\n")
    out = transfer_cost(agent, opponent, record_seeds, eval_seeds)
    print(f"reactive v15 mean bank over eval seeds: ${out['reactive_mean']:,.0f}\n")
    print(f"{'rec seed':>9}{'len':>6}{'recorded':>11}{'self':>11}"
          f"{'cross mean':>12}{'median':>11}{'worst':>11}{'best':>11}")
    for row in out["rows"]:
        self_delta = ("n/a" if row["self_delta"] is None
                      else f"{row['self_delta']:,.0f}")
        print(f"{row['record_seed']:>9}{row['plan_len']:>6}"
              f"{row['recorded_bank']:>11,.0f}{self_delta:>11}"
              f"{row['cross_mean']:>12,.0f}{row['cross_median']:>11,.0f}"
              f"{row['cross_worst']:>11,.0f}{row['cross_best']:>11,.0f}")

    worst = min(r["cross_mean"] for r in out["rows"])
    best = max(r["cross_mean"] for r in out["rows"])
    print(f"\nopen-loop transfer cost (mean bank vs reactive, cross-seed):"
          f" {worst:+,.0f} .. {best:+,.0f}")
    pct = 100.0 * best / out["reactive_mean"]
    print(f"best plan retains {100 + pct:.1f}% of reactive's bank on unseen seeds")
    if best < -0.25 * out["reactive_mean"]:
        print("\nKILL SWITCH FIRED: open-loop loses >25% on unseen seeds.\n"
              "A fixed plan cannot survive the competition's random seeds; do\n"
              "not fund the search.")
        return 1
    print("\nPASS: plans transfer well enough to be worth optimising.")
    return 0


def cmd_pool(args):
    """Generate a plan pool, screen it, re-rank survivors, confirm on holdout.

    Three disjoint seed sets, because a plan is a 719-dimensional object
    selected on a noisy objective and this is exactly where the ES run went
    wrong at 20 seeds:

      record  -- seeds the plans are recorded on (they see these by definition)
      screen  -- cheap first cut, one opponent
      rank    -- wider re-rank of survivors, all opponents
      confirm -- never used for any selection decision
    """
    routes = args.routes.split(",")
    record_seeds = [int(s) for s in args.record.split(",")]

    def rng(spec):
        lo, hi = (int(x) for x in spec.split("-"))
        return list(range(lo, hi + 1))

    screen_seeds, rank_seeds, confirm_seeds = (rng(args.screen), rng(args.rank),
                                               rng(args.confirm))

    print(f"generating {len(POOL_CONFIGS)} configs x {len(record_seeds)} seeds "
          f"= {len(POOL_CONFIGS) * len(record_seeds)} candidate plans")
    paths, provenance = [], {}
    for cfg_name, overrides in POOL_CONFIGS.items():
        agent = _policy_agent(**overrides)
        for seed in record_seeds:
            opponent = _load_opponent(routes[seed % len(routes)])
            plan, bank, _ = record_plan(agent, opponent, seed)
            path = save_plan(plan, os.path.join(PLAN_DIR, f"{cfg_name}_s{seed}.json.gz"))
            paths.append(path)
            provenance[path] = (cfg_name, seed, bank)
    print(f"  recorded {len(paths)} plans\n")

    print(f"screening on {len(screen_seeds)} seeds vs 1 route ...")
    screened = evaluate_plans(paths, routes[:1], screen_seeds, args.workers)
    keep = sorted(paths, key=lambda p: -screened[p]["margin"])[:args.survivors]

    print(f"re-ranking {len(keep)} survivors on {len(rank_seeds)} seeds "
          f"vs {len(routes)} routes ...")
    ranked = evaluate_plans(keep, routes, rank_seeds, args.workers)
    order = sorted(keep, key=lambda p: -ranked[p]["margin"])

    print(f"confirming top {min(args.confirm_n, len(order))} on {len(confirm_seeds)} "
          f"UNSEEN seeds ...\n")
    top = order[:args.confirm_n]
    confirmed = evaluate_plans(top, routes, confirm_seeds, args.workers)

    # Reactive v15 on the same confirm seeds, as the bar to beat.
    base = _v15()
    base_rows = [(fastsim.run_episode(base, _load_opponent(r), s)
                  if seat == 0 else
                  tuple(reversed(fastsim.run_episode(_load_opponent(r), base, s))))
                 for r in routes for s in confirm_seeds for seat in (0, 1)]
    base_margin = st.mean(a - b for a, b in base_rows)
    base_mean = st.mean(a for a, b in base_rows)
    print(f"reactive v15 on confirm seeds: ${base_mean:,.0f}, "
          f"margin ${base_margin:,.0f}\n")

    print(f"{'plan':<26}{'from':<20}{'rank margin':>13}{'confirm margin':>16}"
          f"{'confirm bank':>14}{'vs v15':>10}")
    for path in top:
        cfg, seed, bank = provenance[path]
        c = confirmed[path]
        print(f"{os.path.basename(path)[:-8]:<26}{cfg + ' s' + str(seed):<20}"
              f"{ranked[path]['margin']:>13,.0f}{c['margin']:>16,.0f}"
              f"{c['mean']:>14,.0f}{c['margin'] - base_margin:>+10,.0f}")

    best = max(top, key=lambda p: confirmed[p]["margin"])
    gain = confirmed[best]["margin"] - base_margin
    print(f"\nbest plan on unseen seeds: {os.path.basename(best)} "
          f"({gain:+,.0f} margin vs reactive v15)")
    if gain <= 0:
        print("No plan beats the reactive agent on seeds it was not selected on.\n"
              "Plan SELECTION is exhausted; only plan EDITING could go further.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("feasibility", help="the kill switch; run this first")
    p.add_argument("--record", default="201,202,203")
    p.add_argument("--eval", default="261-280")
    p.set_defaults(func=cmd_feasibility)

    q = sub.add_parser("pool", help="generate, screen, rank and confirm plans")
    q.add_argument("--record", default="201,202,203,204,205,206")
    q.add_argument("--screen", default="211-225")
    q.add_argument("--rank", default="226-255")
    q.add_argument("--confirm", default="281-300")
    q.add_argument("--routes",
                   default="versions/routes/route_90521196_s0.py,"
                           "versions/routes/route_90617680_s1.py")
    q.add_argument("--survivors", type=int, default=10)
    q.add_argument("--confirm-n", type=int, default=6)
    q.add_argument("--workers", type=int, default=10)
    q.set_defaults(func=cmd_pool)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
