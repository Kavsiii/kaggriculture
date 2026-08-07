"""Grade an agent against the real leaderboard, not against a proxy of it.

Every synthetic opponent this repo owns is now saturated: v14 beats
`field_proxy`, `field_proxy_v2` (the current notebook's constants) and
`seb_proxy` (the rank-1 agent's constants) on 95-100% of games. That is not
evidence of strength -- it is evidence that a proxy running *our* executor is
a weak opponent, exactly as `field_proxy.py` warns. Our productive-action
share is 35.0% against the cohort's 40.7%.

What is left is the cohort's own recorded play. A tape agent re-emits one
player's recorded action sequence at the recorded seed, so it brings the real
program's routing with it, not just its constants.

Two caveats, both already established in NOTES and neither fatal:

  * Tapes are open-loop. They cannot react to us, so they are, if anything,
    weaker than the live agent -- yet they still bank $124k-$163k against
    novel opponents.
  * Archives run a different engine build than we do, so exact reproduction
    is impossible (median drift 0.32% over 40 aligned tapes).

Read the *median bank*, not the win count. At a ~20% deficit the win count is
saturated at zero and has no resolution; v13 -> v14 showed up as the median
moving $107,456 -> $112,251 while the win count stayed 0/28.

    python tape_gate.py --agent main.py --tapes episodes/top25 --limit 40
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import statistics
from concurrent.futures import ProcessPoolExecutor

import fastsim
import replay_imitation

_CACHE = {}


def _agent(path):
    if path not in _CACHE:
        spec = importlib.util.spec_from_file_location(f"tg_{abs(hash(path))}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _CACHE[path] = module.agent
    return _CACHE[path]


def _one(job):
    """One game: the tape keeps the seat it was recorded in, we take the other.

    Replaying a tape in the *opposite* seat would be less faithful -- the
    engine walks one shared weed-spawn RNG in player order, so the seats are
    genuinely asymmetric (fastsim.py:650-758). Playing every tape of both
    players still gives us both seats across the corpus.
    """
    agent_path, replay_path, player = job
    try:
        replay = next(replay_imitation.iter_replays(replay_path))
    except (OSError, ValueError, EOFError):
        # A cache member still being written, or a truncated download.
        return None
    seed = (replay.get("info") or {}).get("seed")
    tape = replay_imitation.ReplayTapeAgent(
        replay_imitation.tape_actions(replay, player))
    ours = _agent(agent_path)
    if player == 0:
        their_bank, our_bank = fastsim.run_episode(tape, ours, seed)
    else:
        our_bank, their_bank = fastsim.run_episode(ours, tape, seed)
    return {"replay": str(replay_path), "tape_player": player,
            "our_seat": 1 - player, "seed": seed,
            "ours": float(our_bank), "theirs": float(their_bank),
            "recorded": float((replay.get("rewards") or [0, 0])[player] or 0)}


def run(agent_path, tapes, limit=None, workers=10):
    """Play `agent_path` against every recorded player of every tape."""
    jobs = []
    for path in _tape_paths(tapes):
        for player in (0, 1):
            jobs.append((agent_path, path, player))
        if limit and len(jobs) >= limit * 2:
            break
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return [row for row in pool.map(_one, jobs, chunksize=1) if row]


def _tape_paths(tapes):
    """A directory, a single replay, or a .txt listing one replay per line.

    Prefer the .txt form for anything comparative. Taking "the first N of a
    directory" silently changes which tapes those are whenever the cache
    grows, and two agents graded against different tapes cannot be compared
    -- that produced an $11k phantom improvement here before it was caught.
    """
    from pathlib import Path
    path = Path(tapes)
    if path.suffix == ".txt":
        return [Path(line) for line in path.read_text().split()]
    if path.is_dir():
        return sorted(p for p in path.iterdir()
                      if p.name.endswith((".json", ".json.gz")))
    return [path]


def summarise(rows):
    ours = [r["ours"] for r in rows]
    theirs = [r["theirs"] for r in rows]
    recorded = [r["recorded"] for r in rows]
    wins = sum(1 for r in rows if r["ours"] > r["theirs"])
    return {
        "games": len(rows),
        "wins": wins,
        "win_pct": 100.0 * wins / len(rows) if rows else 0.0,
        "our_median": statistics.median(ours) if ours else 0.0,
        "our_mean": statistics.fmean(ours) if ours else 0.0,
        "their_median": statistics.median(theirs) if theirs else 0.0,
        "recorded_median": statistics.median(recorded) if recorded else 0.0,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", default="main.py")
    parser.add_argument("--tapes", default="episodes/top25")
    parser.add_argument("--limit", type=int, default=20,
                        help="tapes to use (each contributes 2 games)")
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--out", default="runs/tape_gate.json")
    args = parser.parse_args(argv)

    rows = run(args.agent, args.tapes, args.limit, args.workers)
    result = summarise(rows)
    with open(args.out, "w") as fh:
        json.dump({"agent": args.agent, "summary": result, "rows": rows},
                  fh, indent=1)
    print(f"{args.agent} vs {result['games']} tape-games")
    print(f"  win {result['wins']}/{result['games']} ({result['win_pct']:.1f}%)")
    print(f"  our median   {result['our_median']:>10,.0f}")
    print(f"  their median {result['their_median']:>10,.0f}   "
          f"(recorded {result['recorded_median']:,.0f})")


if __name__ == "__main__":
    main()
