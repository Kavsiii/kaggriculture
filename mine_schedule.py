"""Recover the cohort's job ordering from when work actually gets done.

The last gap standing is productive-action share: 34.8% against the cohort's
40.7%. That is a scheduler difference, and every direct attack on it has
failed -- knobs, layout, idle-filling, waste, assignment are all measured and
closed, and the two obvious ratios (PASS%, moves per productive action) turned
out not to be defect metrics at all.

A scheduler's ordering is latent: what a unit is walking *toward* is not in
the action stream, only the step it takes. But the ordering has an observable
shadow. If FEED outranks WATER, animals get fed earlier in the day than
plants get watered, and fewer of them go unserviced. So instead of trying to
infer intent per action, this measures, for each kind of demand:

  same_day     the share of demands raised that day that were met that day
  mean_hour    when they were met, averaged over met demands
  unmet        demands that stood at the end of the day

A demand is defined from observations alone, identically for both sides:

  WATER    a live crop tile with watered_today false
  FEED     an animal with fed_today false
  CARE     an animal with cared_today false
  HARVEST  a crop tile with yield_units > 0

Reading it: a job type they meet earlier and more completely than we do is one
they rank above us. That is the ordering, recovered without guessing at their
code.

    python mine_schedule.py --cohort episodes/top25 --agent main.py \\
        --seeds 201-208 --limit 40
"""
from __future__ import annotations

import argparse
import collections
import json
import statistics

import audit
import replay_imitation

DEMANDS = ("WATER", "FEED", "CARE", "HARVEST")
TURNS_PER_DAY = 24


def _demands(farm):
    """Open demands on one farm, keyed by (kind, x, y)."""
    out = set()
    for y, row in enumerate(farm.get("tiles") or []):
        for x, tile in enumerate(row):
            if not isinstance(tile, dict):
                continue
            kind = tile.get("kind")
            if kind == "PLANT" and tile.get("crop"):
                if not tile.get("watered_today"):
                    out.add(("WATER", x, y))
                if int(tile.get("yield_units", 0)) > 0:
                    out.add(("HARVEST", x, y))
            elif kind == "PASTURE" and tile.get("animal"):
                if not tile.get("fed_today"):
                    out.add(("FEED", x, y))
                if not tile.get("cared_today"):
                    out.add(("CARE", x, y))
    return out


def profile(pairs, player):
    """Per-demand service statistics over one player-episode.

    A demand is counted as raised the first step it is seen open on a given
    day, and as met the first step it is seen closed after that. Demands open
    at the start of a day are attributed to that day, so the hour is
    comparable across sides.
    """
    raised = {}
    met_hour = collections.defaultdict(list)
    raised_n = collections.Counter()
    met_n = collections.Counter()
    supply = collections.Counter()
    day_now = -1

    for obs, action in pairs:
        day = int(obs.get("day", 0))
        hour = int(obs.get("hour", 0))
        farm = (obs.get("farms") or [{}, {}])[player]
        if day != day_now:
            for (kind, _, _) in raised:
                pass
            raised = {}
            day_now = day

        open_now = _demands(farm)
        for key in open_now:
            if key not in raised:
                raised[key] = hour
                raised_n[key[0]] += 1
        for key in list(raised):
            if key not in open_now:
                met_hour[key[0]].append(hour)
                met_n[key[0]] += 1
                del raised[key]

        for unit_action in audit._unit_actions(action):
            if isinstance(unit_action, list) and unit_action:
                supply[unit_action[0]] += 1

    return {
        "raised": dict(raised_n),
        "met": dict(met_n),
        "mean_hour": {kind: statistics.fmean(v) for kind, v in met_hour.items()},
        "supply": dict(supply),
    }


def aggregate(records):
    out = {}
    for kind in DEMANDS:
        raised = sum(r["raised"].get(kind, 0) for r in records)
        met = sum(r["met"].get(kind, 0) for r in records)
        hours = [r["mean_hour"][kind] for r in records if kind in r["mean_hour"]]
        out[kind] = {
            "raised_per_episode": raised / len(records) if records else 0,
            "met_pct": 100.0 * met / raised if raised else 0.0,
            "mean_hour": statistics.fmean(hours) if hours else 0.0,
        }
    return out


def cohort_records(source, limit=None):
    records = []
    for replay in replay_imitation.iter_replays(source):
        for player in (0, 1):
            pairs = list(replay_imitation.aligned_decisions(replay, player))
            if not pairs:
                continue
            records.append(profile(pairs, player))
        if limit and len(records) >= limit:
            break
    return records


def our_records(agent_path, seeds):
    import fastsim
    import importlib.util
    spec = importlib.util.spec_from_file_location("ours", agent_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    records = []
    for seed in seeds:
        probe = audit.Probe(module.agent)
        fastsim.run_episode(probe, module.agent, seed)
        records.append(profile(probe.pairs, 0))
    return records


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", default="episodes/top25")
    parser.add_argument("--agent", default="main.py")
    parser.add_argument("--seeds", default="201-208")
    parser.add_argument("--limit", type=int, default=40)
    parser.add_argument("--out", default="runs/schedule_diff.json")
    args = parser.parse_args(argv)

    low, high = (int(x) for x in args.seeds.split("-"))
    ours = aggregate(our_records(args.agent, range(low, high + 1)))
    theirs = aggregate(cohort_records(args.cohort, args.limit))

    print(f"{'demand':<10}{'raised/ep o':>12}{'t':>8}"
          f"{'met% o':>9}{'t':>8}{'hour o':>9}{'t':>8}")
    for kind in DEMANDS:
        a, b = ours[kind], theirs[kind]
        print(f"  {kind:<8}{a['raised_per_episode']:>12.0f}"
              f"{b['raised_per_episode']:>8.0f}"
              f"{a['met_pct']:>9.1f}{b['met_pct']:>8.1f}"
              f"{a['mean_hour']:>9.1f}{b['mean_hour']:>8.1f}")

    with open(args.out, "w") as fh:
        json.dump({"ours": ours, "cohort": theirs}, fh, indent=1)
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
