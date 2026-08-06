"""Run main.py vs opponents. Usage: python run_match.py [opponent ...]

Run from the project root (AGENT is a relative path).
"""
import os
import sys

from kaggle_environments import make

AGENT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")


def check_no_errors(env, idx=0):
    """The interpreter force-sets DONE on the final step, overwriting ERROR, so a
    crashed agent is indistinguishable from a bad strategy if you only look at
    env.steps[-1]. Scan every step instead."""
    bad = [i for i, s in enumerate(env.steps) if s[idx].status not in ("ACTIVE", "DONE")]
    if bad:
        raise AssertionError(
            f"agent errored at step(s) {bad[:5]} (status={env.steps[bad[0]][idx].status})"
        )


def run(opp, seed):
    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=True)
    env.run([AGENT, opp])
    check_no_errors(env)
    return [s.reward for s in env.steps[-1]], env


if __name__ == "__main__":
    opps = sys.argv[1:] or ["starter", "random", AGENT]
    for opp in opps:
        for seed in (1, 2, 3):
            (r0, r1), _ = run(opp, seed)
            tag = "WIN" if r0 > r1 else ("LOSS" if r0 < r1 else "TIE")
            print(f"vs {os.path.basename(opp):8s} seed {seed}: "
                  f"main={r0:10,.0f}  opp={r1:10,.0f}  {tag}", flush=True)
