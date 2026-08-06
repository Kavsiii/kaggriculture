"""Tests for train.py's parts (per the task brief: no test for the script
as a whole, but its resumability/RNG behavior is load-bearing enough to
need a real regression test -- see fix round 1)."""
import json
import os

import train


def test_resumed_run_does_not_repeat_episode_seeds(tmp_path):
    """Fix round 1: an earlier version reseeded ONE mutable RNG stream from
    --seed at process start, so a resumed run (a new process) replayed the
    exact draw sequence from iteration 1 -- 12/16 post-resume episode seeds
    collided with pre-resume ones in a measured repro. _iter_rng(seed, it)
    derives each iteration's draws independently of run history, so a
    fresh 6-iteration run followed by a resumed 4-iteration continuation
    (same --seed) must produce disjoint episode-seed sets across the
    resume boundary, and the resumed iterations must exactly reproduce
    what an uninterrupted run would have drawn for those iteration
    numbers.

    Mutation check: reverts to `rng = np.random.default_rng(args.seed)`
    pulled from once per iteration (the old form) fails this test -- the
    post-resume seeds duplicate the pre-resume ones almost entirely.
    """
    out_dir = str(tmp_path / "run")

    # Uninterrupted reference run: 10 iterations straight through.
    ref_dir = str(tmp_path / "ref")
    train.main(["--iters", "10", "--episodes-per-iter", "4", "--seed", "42",
                "--out-dir", ref_dir, "--workers", "2"])
    ref_entries = [json.loads(l) for l in open(os.path.join(ref_dir, "train_log.jsonl"))]
    ref_seeds_by_iter = {e["iteration"]: e["episode_seeds"] for e in ref_entries}

    # Same total work, but split by a resume: 6 iterations, then 4 more.
    train.main(["--iters", "6", "--episodes-per-iter", "4", "--seed", "42",
                "--out-dir", out_dir, "--workers", "2"])
    train.main(["--iters", "4", "--episodes-per-iter", "4", "--seed", "42",
                "--out-dir", out_dir, "--workers", "2"])

    entries = [json.loads(l) for l in open(os.path.join(out_dir, "train_log.jsonl"))]
    assert [e["iteration"] for e in entries] == list(range(1, 11))

    pre_resume_seeds = set()
    post_resume_seeds = set()
    for e in entries:
        target = pre_resume_seeds if e["iteration"] <= 6 else post_resume_seeds
        target.update(e["episode_seeds"])

    assert pre_resume_seeds.isdisjoint(post_resume_seeds), (
        f"resume replayed episode seeds already used pre-resume: "
        f"{pre_resume_seeds & post_resume_seeds}")

    # And the resumed run's draws exactly match what the uninterrupted
    # reference run drew for the same iteration numbers -- proving the
    # per-iteration derivation is a function of (seed, iteration) alone.
    for e in entries:
        assert e["episode_seeds"] == ref_seeds_by_iter[e["iteration"]], (
            f"iteration {e['iteration']}: resumed-run seeds diverged from "
            f"an uninterrupted run with the same --seed")
