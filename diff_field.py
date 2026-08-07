"""Compare our behaviour against the field's, counter by counter.

The field's side is read straight from the archive's recorded observations
and actions -- never from re-simulating a tape, which desynchronises against
a novel opponent and would report our replay artefact as their waste.

Usage:
    python diff_field.py --archive episodes/<archive>.zip --episodes 40
"""
from __future__ import annotations

import argparse
import importlib.util
import json

import audit
import fastsim
import replay_imitation


def field_records(archive, limit):
    """Per-player-episode counters, straight from the archive."""
    records = []
    for replay in replay_imitation.iter_replays(archive):
        for player in (0, 1):
            pairs = list(replay_imitation.aligned_decisions(replay, player))
            if not pairs:
                continue
            records.append(audit.audit_stream(pairs, player))
        if len(records) >= limit:
            break
    return records[:limit]


def our_records(agent_path, seeds):
    spec = importlib.util.spec_from_file_location("ours", agent_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    records = []
    for seed in seeds:
        probe = audit.Probe(module.agent)
        fastsim.run_episode(probe, module.agent, seed)
        records.append(probe.audit(player=0))
    return records


def compare(ours, theirs):
    a, b = audit.summarise(ours), audit.summarise(theirs)
    keys = sorted((set(a) | set(b)) - {"op_mix", "episodes"})
    rows = []
    for key in keys:
        ra = a.get(key, {}).get("per_1k_actions", 0.0)
        rb = b.get(key, {}).get("per_1k_actions", 0.0)
        rows.append({"counter": key, "ours_per_1k": ra, "field_per_1k": rb,
                     "delta": ra - rb})
    rows.sort(key=lambda r: -abs(r["delta"]))
    ops = sorted(set(a["op_mix"]) | set(b["op_mix"]),
                 key=lambda o: -abs(a["op_mix"].get(o, 0) - b["op_mix"].get(o, 0)))
    mix = [{"op": o, "ours_pct": a["op_mix"].get(o, 0.0),
            "field_pct": b["op_mix"].get(o, 0.0),
            "delta": a["op_mix"].get(o, 0.0) - b["op_mix"].get(o, 0.0)} for o in ops]
    return {"counters": rows, "op_mix": mix,
            "episodes": {"ours": a["episodes"], "field": b["episodes"]}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", default="episodes/kaggriculture-episodes-2026-08-04.zip")
    parser.add_argument("--agent", default="main.py")
    parser.add_argument("--episodes", type=int, default=40)
    parser.add_argument("--seeds", default="201-240")
    parser.add_argument("--out", default="runs/diff_field.json")
    args = parser.parse_args(argv)

    low, high = (int(x) for x in args.seeds.split("-"))
    result = compare(our_records(args.agent, range(low, high + 1)),
                     field_records(args.archive, args.episodes))
    with open(args.out, "w") as fh:
        json.dump(result, fh, indent=2, sort_keys=True)

    print(f"{'ACTION MIX':<22} {'ours%':>8} {'field%':>8} {'delta':>8}")
    for row in result["op_mix"][:10]:
        print(f"  {row['op']:<20} {row['ours_pct']:>8.2f} {row['field_pct']:>8.2f} {row['delta']:>+8.2f}")
    print(f"\n{'COUNTER (per 1k actions)':<30} {'ours':>10} {'field':>10} {'delta':>10}")
    for row in result["counters"][:14]:
        print(f"  {row['counter']:<28} {row['ours_per_1k']:>10.2f} "
              f"{row['field_per_1k']:>10.2f} {row['delta']:>+10.2f}")


if __name__ == "__main__":
    main()
