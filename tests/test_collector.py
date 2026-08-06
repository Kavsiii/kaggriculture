import os
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import collector
import features
import policy_learned


def test_collect_shapes_and_reward_placement():
    res = collector.collect(weights_path=None, opponent_path="versions/main_v9.py",
                            seeds=[101, 102], workers=2)
    T = res["obs"].shape[0]
    assert T >= 2 * 25            # ~30 decisions x 2 episodes, allow slack
    assert res["actions"].shape == (T, 7)
    assert res["logprobs"].shape == (T,)
    assert res["rewards"].shape == (T,)
    nz = (res["rewards"] != 0).sum()
    assert nz == res["dones"].sum() == 2   # terminal-only reward, one per episode
    assert len(res["episode_returns"]) == 2


def test_trajectory_length_sanity_per_episode():
    """~30 decisions per episode, not ~700 (per-turn) and not ~15 (only one
    farm's days, halved) -- each of the two episode blocks (split on dones)
    must land in a sane per-episode range."""
    res = collector.collect(weights_path=None, opponent_path="versions/main_v9.py",
                             seeds=[103, 104], workers=2)
    done_idx = np.nonzero(res["dones"])[0].tolist()
    assert len(done_idx) == 2
    lengths = [done_idx[0] + 1, done_idx[1] - done_idx[0]]
    for n in lengths:
        assert 20 <= n <= 35, f"episode length {n} outside sane ~30/episode range"


def test_reward_is_terminal_only_and_matches_bank_delta_formula():
    """Exactly one nonzero reward per episode, on that episode's last step,
    and it equals the documented (my_bank - opp_bank) / 50_000 clipped to
    [-3, 3] -- checked against episode_returns rather than re-deriving bank
    values (collect() doesn't expose raw banks), so this mainly guards
    reward/episode_returns staying in sync and reward placement."""
    res = collector.collect(weights_path=None, opponent_path="versions/main_v9.py",
                             seeds=[105, 106], workers=2)
    done_idx = np.nonzero(res["dones"])[0]
    nonzero_idx = np.nonzero(res["rewards"])[0]
    assert list(done_idx) == list(nonzero_idx)
    for i, ep_ret in zip(done_idx, res["episode_returns"]):
        assert abs(res["rewards"][i] - ep_ret) < 1e-5
        assert -3.0 <= res["rewards"][i] <= 3.0


def test_per_day_per_farm_pairing_is_monotonic_single_farm():
    """The learner always plays seat 0 -- one trajectory entry per day,
    days strictly increasing by 1 from 0, never interleaved with the
    opponent's (seat 1) perspective. Uses collector._collect_one directly
    (single episode, single process) so the day feature (features.py idx 0,
    normalized by /30) can be read back and checked in order."""
    rng = np.random.default_rng(0)
    arrays = policy_learned.random_weights(rng)
    fd, path = tempfile.mkstemp(suffix=".npz")
    os.close(fd)
    policy_learned.save_weights(path, arrays)
    try:
        obs, actions, logprobs, values, rewards, dones, ep_ret = collector._collect_one(
            (path, "versions/main_v9.py", 107))
    finally:
        os.remove(path)

    days = (obs[:, features.FIELD_INDEX["day"]] * 30).round().astype(int)
    assert days[0] == 0
    assert np.all(np.diff(days) == 1), days.tolist()


def test_worker_reuse_uses_latest_weights_not_stale():
    """A ProcessPoolExecutor worker that runs weights A then weights B (same
    process, max_workers=1 forces reuse) must genuinely use B on the second
    job -- guards the Task-3-class staleness bug where a module-level policy
    global silently kept serving the first-loaded weights."""
    def make_weights(seed):
        rng = np.random.default_rng(seed)
        arrays = policy_learned.random_weights(rng, scale=0.3)
        fd, path = tempfile.mkstemp(suffix=".npz")
        os.close(fd)
        policy_learned.save_weights(path, arrays)
        return path

    path_a = make_weights(0)
    path_b = make_weights(10)
    try:
        with ProcessPoolExecutor(max_workers=1) as ex:
            res_a = ex.submit(collector._collect_one,
                               (path_a, "versions/main_v9.py", 108)).result()
            res_b = ex.submit(collector._collect_one,
                               (path_b, "versions/main_v9.py", 108)).result()
        assert not np.array_equal(res_a[1], res_b[1]), \
            "second job's actions identical to first -- worker served stale weights"
        assert res_a[6] != res_b[6], \
            "second job's episode_return identical to first -- worker served stale weights"
    finally:
        os.remove(path_a)
        os.remove(path_b)


def test_collection_seeds_are_above_100():
    """Seed hygiene, hard rule: seeds 1-30 are burned, 31-50 reserved as the
    Task 7 ship-gate holdout. Every seed this test file passes to
    collector.collect / _collect_one must be >= 100."""
    import ast
    with open(__file__) as f:
        tree = ast.parse(f.read(), filename=__file__)
    seeds_seen = []
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg == "seeds":
            if isinstance(node.value, ast.List):
                seeds_seen.extend(elt.value for elt in node.value.elts
                                   if isinstance(elt, ast.Constant))
        if isinstance(node, ast.Tuple) and len(node.elts) == 3:
            last = node.elts[-1]
            if isinstance(last, ast.Constant) and isinstance(last.value, int):
                seeds_seen.append(last.value)
    assert seeds_seen, "expected to find seed literals in this test file"
    assert all(s >= 100 for s in seeds_seen), seeds_seen


def test_collect_accepts_npz_checkpoint_as_opponent():
    """Task 6's opponent pool is {v9, last 3 checkpoints}; checkpoints are
    .npz weight files, not .py agent modules. Passing one as opponent_path
    must work end to end, not crash deep inside importlib
    (spec_from_file_location returns None for a non-.py path, and calling
    .loader on None raises an opaque AttributeError)."""
    rng = np.random.default_rng(0)
    arrays = policy_learned.random_weights(rng, scale=0.3)
    fd, ckpt_path = tempfile.mkstemp(suffix=".npz")
    os.close(fd)
    policy_learned.save_weights(ckpt_path, arrays)
    try:
        res = collector.collect(weights_path=None, opponent_path=ckpt_path,
                                 seeds=[109, 110], workers=2)
        T = res["obs"].shape[0]
        assert T >= 2 * 25
        assert res["actions"].shape == (T, 7)
        assert res["logprobs"].shape == (T,)
        assert res["rewards"].shape == (T,)
        assert res["dones"].sum() == len(res["episode_returns"]) == 2
    finally:
        os.remove(ckpt_path)


def test_load_opponent_rejects_unsupported_extension_with_value_error():
    """An opponent_path that is neither .py nor .npz must raise a clear
    ValueError naming the path and the two supported forms -- not whatever
    opaque exception importlib or np.load would raise on its own."""
    import pytest
    with pytest.raises(ValueError, match=r"\.py.*\.npz|\.npz.*\.py"):
        collector._load_opponent("/tmp/not_a_real_opponent.txt")
