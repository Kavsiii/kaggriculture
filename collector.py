"""Parallel self-play episode collection for PPO training.

Runs the learner (a LearnedPolicy in "recording" mode, seat 0) against a
fixed opponent (an arbitrary agent module, e.g. versions/main_v9.py, seat 1)
over fastsim.run_episode, and stacks the learner's per-day trajectory into
flat numpy arrays ready for a PPO update.

Follows rollout.py's ProcessPoolExecutor pattern: a module-level worker
function and a per-process module cache (_load_opponent), since macOS spawn
requires picklable top-level functions and re-imports each worker process
fresh. Unlike rollout.py, the LEARNER's weights are never cached by path —
policy_learned.make_agent(weights_path) is called fresh inside every job, so
a worker that ran weights A on one job and weights B on the next genuinely
uses B the second time (see test_collector.py's worker-reuse test; this is
exactly the class of staleness bug Task 3 hit with a module-level POLICY
global -- make_agent's closure-per-call design sidesteps it here too).

Reward is terminal-only: (my_final_bank - opp_final_bank) / 50_000, clipped
to [-3, 3], placed on the LAST trajectory step of that episode. Every other
step gets reward 0. `dones` marks episode-final steps. Cold-start
bankruptcies (both banks -> 0) are an expected, not a bug, outcome for early
random weights -- see policy_learned's test_random_weights_run_a_full_fastsim_episode.
"""
import importlib.util
import os
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import fastsim
import policy_learned

_OPP_CACHE = {}


def _load_opponent(path):
    """Per-process cache of the fixed opponent's `agent(obs)` callable, keyed
    by path. Safe to cache: whichever form the opponent is, it is fixed for
    the lifetime of one collect() call -- unlike the learner's weights (see
    _collect_one's docstring), nothing here ever needs to be re-read fresh.

    Two supported forms, dispatched on file extension:
      .py  -- an agent module (e.g. versions/main_v9.py, or main.py itself),
              loaded via importlib and exposing a module-level `agent(obs)`.
      .npz -- a saved policy_learned weight checkpoint (e.g. Task 6's
              checkpoints/ckpt_NNN.npz), loaded via
              policy_learned.make_agent(path) into a callable agent(obs).
    Anything else raises ValueError naming the path and the two supported
    forms -- a loud, actionable error beats an AttributeError from deep
    inside importlib.util (spec_from_file_location silently returns None
    for a path importlib doesn't recognize as loadable, and the immediate
    next line's .loader attribute access on that None is what actually
    crashes -- opaque unless you already know this function's internals)."""
    if path not in _OPP_CACHE:
        if path.endswith(".py"):
            spec = importlib.util.spec_from_file_location(f"collector_opp_{abs(hash(path))}", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _OPP_CACHE[path] = mod.agent
        elif path.endswith(".npz"):
            _OPP_CACHE[path] = policy_learned.make_agent(path)
        else:
            raise ValueError(
                f"opponent_path {path!r}: unsupported extension -- expected "
                f"an agent module (.py, e.g. versions/main_v9.py) or a "
                f"policy_learned weight checkpoint (.npz)")
    return _OPP_CACHE[path]


def _collect_one(args):
    """One episode: learner (weights_path, seat 0, recording) vs opponent
    (opponent_path, seat 1, fixed). Returns the learner's trajectory as flat
    arrays plus the episode's scalar return. Deliberately does NOT cache
    anything keyed on weights_path -- a fresh LearnedPolicy + fresh
    load_weights() every call, so this worker cannot serve stale weights
    from a previous job even though ProcessPoolExecutor reuses the process."""
    weights_path, opponent_path, seed = args

    agent = policy_learned.make_agent(weights_path)
    agent.policy.start_recording(np.random.default_rng(seed))
    opp = _load_opponent(opponent_path)

    bank_mine, bank_opp = fastsim.run_episode(agent, opp, seed)

    traj = agent.policy.trajectory
    n = len(traj)
    obs = (np.stack([t[0] for t in traj]).astype(np.float32) if n
           else np.zeros((0, policy_learned.features.FEATURE_DIM), dtype=np.float32))
    actions = (np.stack([t[1] for t in traj]).astype(np.int64) if n
               else np.zeros((0, len(policy_learned.KNOBS)), dtype=np.int64))
    logprobs = np.array([t[2] for t in traj], dtype=np.float32)
    values = np.array([t[3] for t in traj], dtype=np.float32)
    rewards = np.zeros(n, dtype=np.float32)
    dones = np.zeros(n, dtype=np.float32)

    ep_return = float(np.clip((bank_mine - bank_opp) / 50_000, -3.0, 3.0))
    if n > 0:
        rewards[-1] = ep_return
        dones[-1] = 1.0

    return obs, actions, logprobs, values, rewards, dones, ep_return


def collect(weights_path, opponent_path, seeds, workers=10):
    """Collect PPO trajectories for `seeds` episodes of learner vs a fixed
    opponent, run over `workers` processes.

    weights_path=None means: sample a fresh random policy_learned.random_weights
    net ONCE for this call (not once per episode -- every seed in this batch
    plays the SAME starting weights, matching "exploration from the start"
    for an untrained net) and save it to a temp .npz so worker processes
    (separate memory under spawn) can load it by path like any other weights
    file.

    Returns a dict of stacked arrays: obs [T,32], actions [T,7] (bin
    indices), logprobs [T], values [T], rewards [T] (0 except each episode's
    final step), dones [T] (1.0 on each episode's final step),
    episode_returns [n_episodes].
    """
    tmp_path = None
    if weights_path is None:
        rng = np.random.default_rng()
        arrays = policy_learned.random_weights(rng)
        fd, tmp_path = tempfile.mkstemp(suffix=".npz")
        os.close(fd)
        policy_learned.save_weights(tmp_path, arrays)
        weights_path = tmp_path

    try:
        jobs = [(weights_path, opponent_path, seed) for seed in seeds]
        with ProcessPoolExecutor(max_workers=workers) as ex:
            results = list(ex.map(_collect_one, jobs))
    finally:
        if tmp_path is not None:
            os.remove(tmp_path)

    return {
        "obs": np.concatenate([r[0] for r in results]),
        "actions": np.concatenate([r[1] for r in results]),
        "logprobs": np.concatenate([r[2] for r in results]),
        "values": np.concatenate([r[3] for r in results]),
        "rewards": np.concatenate([r[4] for r in results]),
        "dones": np.concatenate([r[5] for r in results]),
        "episode_returns": np.array([r[6] for r in results], dtype=np.float32),
    }
