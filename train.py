"""train.py -- Phase 2 self-play PPO training loop over the strategic knob
policy (policy_learned.LearnedPolicy / ppo.ActorCritic).

Loop, once per iteration:
  1. Export the model's current (pre-update) weights to a scratch .npz --
     collector.collect needs a path, since workers re-load weights fresh
     per episode (see collector.py's docstring).
  2. Sample an opponent from the pool: {--opponent-pool (default
     versions/main_v9.py), the last 3 checkpoints written by this run}.
     Early iterations (no checkpoints yet) fall back to the base opponent
     alone.
  3. collector.collect(...) plays --episodes-per-iter self-play episodes,
     learner vs the sampled opponent, seeds drawn from [1000, 1_000_000) --
     clear of the burned tuning seeds (1-30), the Task 7 ship-gate holdout
     (31-50), and the periodic duel seeds below (101-110).
  4. ppo.update(...) runs a clipped-PPO update on the collected batch.
  5. The POST-update weights are written to checkpoints/ckpt_NNN.npz --
     this is also what future iterations may sample from the opponent pool,
     and what a resumed run picks up from.
  6. Every 10 iterations, rollout.duel(ckpt, base_opponent, seeds 101-110,
     both seat orders) gives a quick signal on whether the learner is
     beating v9. Seeds 101-110 are NOT the Task 7 ship-gate seeds -- those
     are 31-50 and must never appear in training or in this duel.
  7. One JSON line is appended to train_log.jsonl (schema below) and a
     summary is printed.

Resumability: if --out-dir/checkpoints already contains ckpt_*.npz files,
the run resumes from the highest-numbered one (loads its weights into a
freshly-initialized optimizer -- optimizer moment state is NOT persisted,
only model weights) and continues iteration numbering from there.
Checkpoints already on disk are never overwritten; use a fresh --out-dir
to start an unrelated run.

SEAT BIAS (carried forward from Task 4's review, not fixed here): fastsim's
weed spawns for both players are drawn from ONE shared RNG stream walked in
player order (fastsim.py:650-758), so how many draws seat 0 consumes
depends on seat 0's own empty-tile count -- seat 0's play shifts what seat
1 sees. collector.collect places the learner unconditionally at seat 0, so
THIS TRAINING LOOP ONLY EVER TRAINS THE LEARNER FROM SEAT 0. Each log line
records learner_seat=0 to make this explicit and greppable rather than
tribal knowledge. This is a real, unaddressed risk: a policy tuned purely
from seat 0 could quietly degrade when it plays seat 1. Task 7's ship gate
MUST verify this does not happen -- rollout.duel already runs both seat
orders per seed, so the gate's duel call covers the check, but that
requires deliberately reading the gate's per-seat breakdown, not just its
aggregate win rate.

Log schema (one JSON object per line in train_log.jsonl):
  iteration            -- int, 1-based, monotonic even across resumed runs
  mean_episode_return   -- float, mean of collector.collect's
                           episode_returns for this iteration's batch
  n_episodes            -- int, episodes actually collected this iteration
  losses                -- dict from ppo.update: loss, policy_loss,
                           value_loss, entropy (last PPO epoch)
  wall_clock_sec        -- float, this iteration's total time (collect +
                           update + checkpoint export + duel if one ran)
  opponent              -- str, path of the opponent sampled this iteration
  learner_seat          -- always 0 (see SEAT BIAS above)
  duel_vs_v9            -- null except every 10th iteration, then
                           rollout.duel's result dict (games/wins_a/wins_b/
                           mean_a/mean_b) for ckpt_NNN.npz (a) vs
                           --opponent-pool's base agent (b), seeds 101-110,
                           both seat orders

Kaggle-bundle isolation: this module imports torch and is TRAINING-ONLY,
never imported by main.py / policy.py / policy_learned.py (see ppo.py's
module docstring and test_learned.py's AST no-torch check).
"""
import argparse
import glob
import json
import os
import re
import time

import numpy as np
import torch

import collector
import features
import policy_learned
import ppo
import rollout

DEFAULT_OPPONENT = "versions/main_v9.py"
DUEL_SEEDS = list(range(101, 111))
DUEL_EVERY = 10
POOL_SIZE = 3  # last N checkpoints kept in the opponent pool alongside the base opponent
CKPT_RE = re.compile(r"ckpt_(\d+)\.npz$")


def _find_checkpoints(ckpt_dir):
    """Real ckpt_NNN.npz files in ckpt_dir, sorted by iteration number
    ascending. Does not match the scratch _collect_current.npz written
    each iteration for collector.collect to load."""
    if not os.path.isdir(ckpt_dir):
        return []
    paths = glob.glob(os.path.join(ckpt_dir, "ckpt_*.npz"))
    return sorted(paths, key=lambda p: int(CKPT_RE.search(p).group(1)))


def _draw_training_seeds(rng, n):
    """Episode seeds for training collection: drawn well clear of the
    burned tuning seeds (1-30), the Task 7 ship-gate holdout (31-50), and
    the periodic in-training duel seeds (101-110) -- see seed hygiene in
    the task brief."""
    return rng.integers(1000, 1_000_000, size=n).tolist()


def build_opponent_pool(base_opponent, checkpoints):
    """{base_opponent} union the last POOL_SIZE checkpoints written so far
    (empty early in a run -- falls back to the base opponent alone)."""
    return [base_opponent] + checkpoints[-POOL_SIZE:]


def _load_arrays_into_model(model, arrays):
    """Inverse of ppo.export_npz: numpy arrays (row-vector x @ W + b
    convention) -> torch.nn.Linear state (weight stored [out, in], so each
    W is transposed back on load)."""
    with torch.no_grad():
        model.fc1.weight.copy_(torch.from_numpy(arrays["W1"].T))
        model.fc1.bias.copy_(torch.from_numpy(arrays["b1"]))
        model.fc2.weight.copy_(torch.from_numpy(arrays["W2"].T))
        model.fc2.bias.copy_(torch.from_numpy(arrays["b2"]))
        model.fc3.weight.copy_(torch.from_numpy(arrays["W3"].T))
        model.fc3.bias.copy_(torch.from_numpy(arrays["b3"]))


def main():
    parser = argparse.ArgumentParser(description="Phase 2 self-play PPO training loop.")
    parser.add_argument("--iters", type=int, default=200,
                         help="Number of training iterations to run this invocation (added on top of any resumed iteration count).")
    parser.add_argument("--episodes-per-iter", type=int, default=40)
    parser.add_argument("--out-dir", type=str, required=True)
    parser.add_argument("--opponent-pool", type=str, default=DEFAULT_OPPONENT,
                         help="Base opponent agent module always in the pool "
                              "(default versions/main_v9.py). The last "
                              f"{POOL_SIZE} checkpoints from this run are added "
                              "automatically as they appear. Also the fixed "
                              "opponent for the periodic duel.")
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--seed", type=int, default=0,
                         help="RNG seed for drawing episode seeds and sampling opponents (reproducibility).")
    args = parser.parse_args()

    ckpt_dir = os.path.join(args.out_dir, "checkpoints")
    log_path = os.path.join(args.out_dir, "train_log.jsonl")
    os.makedirs(ckpt_dir, exist_ok=True)

    rng = np.random.default_rng(args.seed)

    model = ppo.ActorCritic(features.FEATURE_DIM, policy_learned.KNOBS)
    optimizer = torch.optim.Adam(model.parameters(), lr=3e-4)

    existing = _find_checkpoints(ckpt_dir)
    start_iter = 0
    if existing:
        latest = existing[-1]
        start_iter = int(CKPT_RE.search(latest).group(1))
        _load_arrays_into_model(model, policy_learned.load_weights(latest))
        print(f"Resuming from {latest} at iteration {start_iter} "
              f"(optimizer state not persisted -- fresh Adam moments).")

    tmp_weights_path = os.path.join(ckpt_dir, "_collect_current.npz")
    try:
        for it in range(start_iter + 1, start_iter + args.iters + 1):
            t0 = time.time()

            # Snapshot pre-update weights so collector workers (separate
            # processes) can load exactly the policy that will act as this
            # batch's behavior policy.
            ppo.export_npz(model, tmp_weights_path)

            pool = build_opponent_pool(args.opponent_pool, _find_checkpoints(ckpt_dir))
            opponent_path = pool[int(rng.integers(len(pool)))]

            seeds = _draw_training_seeds(rng, args.episodes_per_iter)
            batch = collector.collect(tmp_weights_path, opponent_path, seeds, workers=args.workers)

            n_episodes = len(batch["episode_returns"])
            mean_return = float(np.mean(batch["episode_returns"])) if n_episodes else float("nan")

            losses = ppo.update(model, optimizer, batch)

            ckpt_path = os.path.join(ckpt_dir, f"ckpt_{it:03d}.npz")
            ppo.export_npz(model, ckpt_path)

            duel_result = None
            if it % DUEL_EVERY == 0:
                duel_result = rollout.duel(ckpt_path, args.opponent_pool, DUEL_SEEDS, workers=args.workers)

            elapsed = time.time() - t0

            log_entry = {
                "iteration": it,
                "mean_episode_return": mean_return,
                "n_episodes": n_episodes,
                "losses": losses,
                "wall_clock_sec": elapsed,
                "opponent": opponent_path,
                "learner_seat": 0,
                "duel_vs_v9": duel_result,
            }
            with open(log_path, "a") as f:
                f.write(json.dumps(log_entry) + "\n")

            msg = (f"[iter {it}] return={mean_return:.4f} loss={losses['loss']:.4f} "
                   f"opp={os.path.basename(opponent_path)} time={elapsed:.1f}s")
            if duel_result is not None:
                msg += f" duel_vs_v9={duel_result}"
            print(msg, flush=True)
    finally:
        if os.path.exists(tmp_weights_path):
            os.remove(tmp_weights_path)


if __name__ == "__main__":
    main()
