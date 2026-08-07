"""Fetch the current leaderboard cohort's episodes.

The Aug-4 archive that `strategy_mine.py` was written against is a snapshot of
one shared public notebook. To ask what the *current* top of the leaderboard
does, we need that cohort's own games, and we need them across the whole
competition so a team's strategy changes over time are visible.

The chain is entirely the official Kaggle CLI:

    leaderboard        -> team ids, ranked
    team-submissions   -> every active submission for a team (its whole history)
    episodes           -> episode ids for a submission
    replay             -> the replay JSON itself

Episode *metadata* (rewards, opponents, rating deltas) is not in the CLI's
`episodes` output, so it is enriched in batches from the same JSON endpoint
the leaderboard page uses. That call is metadata-only -- replays are always
downloaded through the documented replay URL.

Replays are ~14 MB each and compress ~22x, so they are stored gzipped and
never refetched once cached.

Usage:
    python tools/fetch_episodes.py --top 25              # cohort + index only
    python tools/fetch_episodes.py --top 25 --download 12
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import subprocess
import tempfile
import time
import urllib.request
import zipfile

KAGGLE = os.environ.get("KAGGLE_CLI", "/opt/anaconda3/bin/kaggle")
COMPETITION = "kaggriculture"
LIST_EPISODES = ("https://www.kaggle.com/api/i/"
                 "competitions.EpisodeService/ListEpisodes")
REPLAY_URL = "https://www.kaggle.com/competitions/episodes/{}/replay.json"

CACHE_DIR = os.path.join("episodes", "top25")
COHORT_PATH = os.path.join("runs", "cohort_top25.json")
MANIFEST_PATH = os.path.join(CACHE_DIR, "manifest.csv")

DELAY = 1.0  # seconds between network calls


def _kaggle_json(*args):
    """Run a kaggle CLI command with --format json and parse its output.

    The CLI appends a human-readable hint after the JSON ("Use kaggle
    competitions replay ..."), so the payload is cut at its closing bracket
    rather than handed straight to json.loads.
    """
    proc = subprocess.run([KAGGLE, *args, "--format", "json"],
                          capture_output=True, text=True, check=True)
    text = proc.stdout
    start = text.find("[")
    end = text.rfind("]")
    if start < 0 or end < 0:
        raise ValueError(f"no JSON in output of {args}: {text[:200]!r}")
    return json.loads(text[start:end + 1])


def _post(url, payload, retries=4):
    body = json.dumps(payload).encode()
    for attempt in range(retries):
        try:
            request = urllib.request.Request(
                url, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.load(response)
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)


def cohort(top):
    """Top `top` teams by current public score, with a fetch timestamp.

    The leaderboard moves, so the cohort is frozen to a file and every
    downstream number is attributable to this exact membership.
    """
    # `--show` paginates at 17 rows, so a top-25 cohort comes from the full
    # CSV download instead.
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([KAGGLE, "competitions", "leaderboard", COMPETITION,
                        "-d", "-p", tmp, "-q"], check=True,
                       capture_output=True, text=True)
        archive = next(p for p in os.listdir(tmp) if p.endswith(".zip"))
        with zipfile.ZipFile(os.path.join(tmp, archive)) as zf:
            name = next(n for n in zf.namelist() if n.endswith(".csv"))
            text = zf.read(name).decode("utf-8-sig")
    rows = list(csv.DictReader(text.splitlines()))[:top]
    teams = [{"rank": int(row["Rank"]),
              "teamId": int(row["TeamId"]),
              "teamName": row["TeamName"],
              "score": float(row["Score"])}
             for row in rows]
    return {"fetched": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "competition": COMPETITION,
            "teams": teams}


def submissions_for(team_id):
    time.sleep(DELAY)
    return _kaggle_json("competitions", "team-submissions", str(team_id))


def episodes_for(submission_id):
    time.sleep(DELAY)
    return _kaggle_json("competitions", "episodes", str(submission_id))


def enrich(episode_ids, chunk=100):
    """Rewards, opponents and rating deltas for episode ids, in batches."""
    out = {}
    for i in range(0, len(episode_ids), chunk):
        batch = episode_ids[i:i + chunk]
        time.sleep(DELAY)
        payload = _post(LIST_EPISODES, {"ids": batch})
        for episode in payload.get("episodes", []):
            out[episode["id"]] = episode
    return out


def build_index(spec):
    """One row per (episode, agent-seat) for every cohort submission."""
    by_team = {t["teamId"]: t for t in spec["teams"]}
    rows, seen = [], set()
    for team in spec["teams"]:
        for submission in submissions_for(team["teamId"]):
            eps = episodes_for(submission["id"])
            ids = [e["id"] for e in eps
                   if e["state"].endswith("COMPLETED")]
            meta = enrich(ids)
            for episode in eps:
                info = meta.get(episode["id"])
                if info is None or episode["id"] in seen:
                    continue
                seen.add(episode["id"])
                agents = info.get("agents", [])
                rows.append({
                    "episodeId": info["id"],
                    "createTime": info["createTime"],
                    "type": info["type"],
                    "cohortTeamId": team["teamId"],
                    "cohortTeamName": team["teamName"],
                    "cohortRank": team["rank"],
                    "submissionId": submission["id"],
                    "submissionDate": submission["dateSubmitted"],
                    "teamIds": "|".join(str(a.get("teamId")) for a in agents),
                    "rewards": "|".join(str(a.get("reward")) for a in agents),
                    "updatedScores": "|".join(
                        f"{a.get('updatedScore', float('nan')):.1f}"
                        for a in agents),
                    "bothCohort": int(all(a.get("teamId") in by_team
                                          for a in agents)),
                })
            print(f"  team {team['teamName']!r} sub {submission['id']}: "
                  f"{len(ids)} episodes", flush=True)
    rows.sort(key=lambda r: r["createTime"])
    return rows


def download(rows, per_submission, cache_dir=CACHE_DIR):
    """`per_submission` public episodes per submission, best first.

    Cohort-vs-cohort games are preferred over cohort-vs-field ones: a top
    agent playing a weak opponent has the whole shared market to itself, and
    NOTES already records that solo/weak-opponent scores are not comparable
    to contested ones.
    """
    os.makedirs(cache_dir, exist_ok=True)
    wanted, counts = [], {}
    for row in sorted(rows, key=lambda r: (r["bothCohort"], r["createTime"]),
                      reverse=True):
        if not row["type"].endswith("EPISODE_TYPE_PUBLIC"):
            continue
        key = row["submissionId"]
        if counts.get(key, 0) >= per_submission:
            continue
        counts[key] = counts.get(key, 0) + 1
        wanted.append(row)

    for i, row in enumerate(wanted, 1):
        path = os.path.join(cache_dir, f"{row['episodeId']}.json.gz")
        if os.path.exists(path):
            continue
        time.sleep(DELAY)
        url = REPLAY_URL.format(row["episodeId"])
        with urllib.request.urlopen(url, timeout=300) as response:
            raw = response.read()
        # Written aside and renamed: a reader scanning the cache while a
        # download is in flight must never see a half-written member, which
        # otherwise surfaces as a JSONDecodeError deep inside a worker pool.
        with gzip.open(path + ".part", "wb") as fh:
            fh.write(raw)
        os.replace(path + ".part", path)
        print(f"  [{i}/{len(wanted)}] {row['episodeId']} "
              f"{len(raw) / 1e6:.1f}MB -> {os.path.getsize(path) / 1e6:.1f}MB",
              flush=True)
    return wanted


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", type=int, default=25)
    parser.add_argument("--download", type=int, default=0,
                        help="replays to cache per submission (0 = index only)")
    parser.add_argument("--cohort-out", default=COHORT_PATH)
    parser.add_argument("--manifest", default=MANIFEST_PATH)
    args = parser.parse_args(argv)

    os.makedirs(os.path.dirname(args.cohort_out) or ".", exist_ok=True)
    os.makedirs(CACHE_DIR, exist_ok=True)

    spec = cohort(args.top)
    with open(args.cohort_out, "w") as fh:
        json.dump(spec, fh, indent=1)
    print(f"cohort: {len(spec['teams'])} teams -> {args.cohort_out}")

    rows = build_index(spec)
    with open(args.manifest, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"index: {len(rows)} episodes -> {args.manifest}")

    if args.download:
        wanted = download(rows, args.download)
        print(f"cached {len(wanted)} replays in {CACHE_DIR}")


if __name__ == "__main__":
    main()
