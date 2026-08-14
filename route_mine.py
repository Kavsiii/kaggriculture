"""Transcribe recorded episodes into replayable route agents, and screen them.

The top of this leaderboard does not run a policy. `kaitofukami`'s published
rank-14 agent is a *transcribed action sequence* -- 719 actions lifted from
another team's recorded episode and replayed open-loop, plus a small layer that
re-orders already-planned SELLs by price impact. Their own ablation puts route
freshness first by a wide margin: an old route wins 1/46, a refreshed one 36/46,
and the market layer adds the last 8.

That reframes two things this repo already believed:

1. `mine_decisions.py` concluded "their strategy is a day schedule, not a
   policy". That was right, and the conclusion drawn from it (no state-keyed
   value to learn, avenue closed) was wrong. It is an open-loop replay.
2. NOTES distrusts `tape_gate.py` for being open-loop against a market their
   sell schedule never saw. But their real agents are open-loop too -- they do
   not react to us either -- so a tape agent built from a *current* top-30 route
   is a near-exact model of the real opponent rather than a proxy.

Transcription fidelity is not assumed. `replay_imitation.validate_tape_replay`
replays both recorded seats through `fastsim` and compares final banks against
the recorded ones; on two current top-vs-top episodes it reproduces them to the
dollar. Any route that fails that check is a transcription bug, not a weak
route, and is dropped before screening.

Usage:
    python route_mine.py list                    # rank cached episodes as donors
    python route_mine.py write <episode> <seat>  # emit a route agent module
    python route_mine.py validate <episode>      # exact-replay check, both seats
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import sys

import replay_imitation

CACHE_DIR = os.path.join("episodes", "top25")
MANIFEST = os.path.join(CACHE_DIR, "manifest.csv")
ROUTE_DIR = os.path.join("versions", "routes")

# Our own recorded games. The OPPONENT seat of each is a real agent at the
# 900-1200 band matchmaking actually gives us -- 27 distinct teams across 28
# games. The top-25 cache above is a different population entirely: we have met
# exactly one opponent above 1250 in 162 rated games, so grading there measures
# a matchup we never play. See the instrument audit in NOTES.
OURS_DIR = os.path.join("episodes", "ours")
OUR_TEAM = "Kavsik YVS"

# A route agent is written as a module so rollout._load can import it by path.
# The tape lives in a sibling .json.gz rather than inline: these are grading
# opponents, not submissions, so none of the bundle constraints apply. A shipped
# route has to inline its own data -- Kaggle's loader execs with no __file__.
_TEMPLATE = '''"""Route agent: episode {episode}, seat {seat}.

Transcribed from a recorded episode by route_mine.py. Provenance:
    team       {team}
    rank       {rank}
    submission {submission}
    episode    {episode}
    seat       {seat}
    recorded   {recorded}
    banks      {banks}

Grading opponent only -- the tape is loaded from disk at import.
"""
import gzip
import json
import os

import replay_imitation

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPLAY = os.path.join(_HERE, "..", "..", "{replay_dir}", "{stem}.json.gz")

with gzip.open(_REPLAY, "rt") as _fh:
    _ROUTE = replay_imitation.tape_actions(json.load(_fh), {seat})

_AGENT = replay_imitation.ReplayTapeAgent(_ROUTE)


def agent(obs):
    return _AGENT(obs)
'''


def _cached_ids():
    return {f.split(".")[0] for f in os.listdir(CACHE_DIR) if f.endswith(".json.gz")}


def load_manifest():
    """Cached public episodes, newest first, with the winning seat marked."""
    have = _cached_ids()
    rows = []
    with open(MANIFEST) as fh:
        for row in csv.DictReader(fh):
            if row["episodeId"] not in have:
                continue
            if row["type"] != "EPISODE_TYPE_PUBLIC":
                continue
            try:
                rewards = [float(x) for x in row["rewards"].split("|")]
            except (ValueError, AttributeError):
                continue
            if len(rewards) != 2:
                continue
            row["_rewards"] = rewards
            row["_win_seat"] = rewards.index(max(rewards))
            rows.append(row)
    rows.sort(key=lambda r: r["createTime"], reverse=True)
    return rows


def _replay(episode, cache_dir=CACHE_DIR, stem=None):
    path = os.path.join(cache_dir, f"{stem or episode}.json.gz")
    with gzip.open(path, "rt") as fh:
        return json.load(fh)


def validate(episode, cache_dir=CACHE_DIR, stem=None):
    """Exact-replay check. A route is only worth screening if this passes."""
    return replay_imitation.validate_tape_replay(_replay(episode, cache_dir, stem))


def band_donors(ours_dir=OURS_DIR, our_team=OUR_TEAM):
    """Our own recorded games, with the opponent's seat identified.

    Seat identity comes from `info.TeamNames`, not from the filename or the
    reward ordering -- we sit in either seat and we lose more of these than we
    win (12/28), so picking by bank would silently select for weak opponents.
    """
    out = []
    for fname in sorted(os.listdir(ours_dir)):
        if not fname.endswith(".json.gz"):
            continue
        stem = fname[: -len(".json.gz")]
        replay = _replay(None, ours_dir, stem)
        teams = replay["info"]["TeamNames"]
        if our_team not in teams:
            continue
        our_seat = teams.index(our_team)
        opp_seat = 1 - our_seat
        out.append({
            "stem": stem,
            "episode": replay["info"]["EpisodeId"],
            "opp_seat": opp_seat,
            "opponent": teams[opp_seat],
            "banks": replay["rewards"],
            "we_won": replay["rewards"][our_seat] > replay["rewards"][opp_seat],
        })
    return out


def write_route_agent(episode, seat, out_dir=ROUTE_DIR, replay_dir=CACHE_DIR,
                      stem=None, name=None, provenance=None):
    """Emit an importable route agent for one recorded player-seat.

    `replay_dir`/`stem` allow sourcing from anywhere -- in particular from
    `episodes/ours`, whose OPPONENT seats are agents at the 900-1200 rating
    band matchmaking actually gives us. Grading against a top-30 route measures
    a matchup we have never once played (0 games above 1,198 across 93 real
    games); grading against this band measures the one we win or lose on.
    """
    if provenance is None:
        rows = {r["episodeId"]: r for r in load_manifest()}
        row = rows.get(str(episode), {})
    else:
        row = provenance
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{name or ('route_' + str(episode))}_s{seat}.py")
    with open(path, "w") as fh:
        fh.write(_TEMPLATE.format(
            episode=episode,
            stem=stem if stem is not None else episode,
            replay_dir=replay_dir,
            seat=seat,
            team=row.get("cohortTeamName", "?"),
            rank=row.get("cohortRank", "?"),
            submission=row.get("submissionId", "?"),
            recorded=row.get("createTime", "?"),
            banks=row.get("rewards", "?"),
        ))
    return path


def _cmd_list(args):
    rows = load_manifest()
    print(f"{'created':<21}{'rank':>5}  {'team':<22}{'episode':>10}{'seat':>5}"
          f"{'win$':>10}{'lose$':>10}")
    for row in rows[:args.limit]:
        win, lose = max(row["_rewards"]), min(row["_rewards"])
        print(f"{row['createTime'][:19]:<21}{row['cohortRank']:>5}  "
              f"{row['cohortTeamName'][:21]:<22}{row['episodeId']:>10}"
              f"{row['_win_seat']:>5}{win:>10.0f}{lose:>10.0f}")
    return 0


def _cmd_validate(args):
    result = validate(args.episode)
    recorded = tuple(round(x) for x in result.expected)
    replayed = tuple(round(x) for x in result.actual)
    print(f"episode {args.episode} seed={result.seed}")
    print(f"  recorded {recorded}\n  fastsim  {replayed}\n  exact    {result.matches}")
    return 0 if result.matches else 1


def _cmd_write(args):
    print(write_route_agent(args.episode, args.seat))
    return 0


def _cmd_band(args):
    """Build the band pool: every opponent seat in `episodes/ours` that replays
    exactly. A donor that fails the check is a transcription bug and is dropped
    -- never silently kept, and never counted toward the pool size."""
    donors = band_donors()
    kept, dropped = [], []
    for d in donors:
        result = validate(d["episode"], OURS_DIR, d["stem"])
        if not result.matches:
            dropped.append((d, result))
            continue
        path = write_route_agent(
            d["episode"], d["opp_seat"], replay_dir=OURS_DIR, stem=d["stem"],
            name=f"band_{d['episode']}",
            provenance={"cohortTeamName": d["opponent"], "cohortRank": "band",
                        "submissionId": "?", "createTime": d["stem"],
                        "rewards": "|".join(str(int(b)) for b in d["banks"])},
        )
        kept.append((d, path))

    for d, path in kept:
        flag = "we won " if d["we_won"] else "we lost"
        print(f"  {flag}  {d['opponent'][:24]:<25}{d['episode']}  seat {d['opp_seat']}"
              f"  {os.path.basename(path)}")
    for d, result in dropped:
        print(f"  DROPPED {d['opponent'][:24]:<25}{d['episode']}  "
              f"recorded {tuple(round(x) for x in result.expected)} != "
              f"fastsim {tuple(round(x) for x in result.actual)}")
    teams = {d["opponent"] for d, _ in kept}
    print(f"\n{len(kept)}/{len(donors)} donors replay exactly, {len(teams)} distinct teams.")
    if dropped:
        print(f"{len(dropped)} dropped as transcription failures -- these are bugs, "
              f"not weak opponents.")
    return 0 if kept else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="rank cached episodes as route donors")
    p_list.add_argument("--limit", type=int, default=20)
    p_list.set_defaults(func=_cmd_list)

    p_val = sub.add_parser("validate", help="exact-replay check, both seats")
    p_val.add_argument("episode")
    p_val.set_defaults(func=_cmd_validate)

    p_write = sub.add_parser("write", help="emit a route agent module")
    p_write.add_argument("episode")
    p_write.add_argument("seat", type=int, choices=(0, 1))
    p_write.set_defaults(func=_cmd_write)

    p_band = sub.add_parser(
        "band", help="build the band pool from our own games' opponent seats")
    p_band.set_defaults(func=_cmd_band)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())


# ---------------------------------------------------------------------------
# RULES BOUNDARY (checked 2026-08-08, competition rules)
#
# Routes transcribed here are GRADING OPPONENTS ONLY. They must never be
# bundled into a submission.
#
#   §3.14(a)  a Submission must be "your own original work" and you must be its
#             "sole and exclusive owner and rights holder"
#   §2.5(a)   a winner licenses the Submission AND its source code CC-BY 4.0
#   §3.8      a winner must "represent that you have the unrestricted right to
#             grant that license"
#
# A submission carrying another team's action sequence makes all three false,
# and the conflict only bites at the point the strategy succeeds: top 10 is a
# $5,000 prize, which is what triggers the winner obligations.
#
# What the rules do permit, and what this module is for:
#
#   §2.11     replays "including the actions taken by your Submission" are
#             publicly available and downloadable -- so grading against them is
#             explicitly fine
#   §3.6(b)   publicly shared Competition Code is deemed OSI-licensed to all
#             Participants, so a *mechanism* learned from a public notebook may
#             be reimplemented independently
# ---------------------------------------------------------------------------
