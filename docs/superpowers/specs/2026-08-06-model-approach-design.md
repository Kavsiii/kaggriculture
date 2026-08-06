# Model approach: learned strategic head, heuristic executor ("B-reduced")

*Approved 2026-08-06. Project is not a git repo, so this spec is saved but not committed.*

## Context

**Goal: top 10 of 2,171 teams ($5,000).** Current agent (v8) is a hand-tuned
heuristic at **rank 801, rating 877**, against a leaderboard top of ~3,038.
Final submission 2026-09-30; games continue to ~2026-10-15 until the leaderboard
converges. **Compute: local Apple M5 only** — 10 cores, 24 GB, MPS, no CUDA, no
cloud budget.

### Why RL, and why reduced

Rule-based agents won Halite, Kore, and Lux AI S2. RL won Lux AI S1 and, most
recently, **Orbit Wars (2026, 4,730 teams)**, where the top was RL and a strong
heuristic reached only ~rank 100.

An earlier draft of this spec argued for pure heuristic optimisation on the
grounds that Kaggriculture is structurally different — the only cross-player
interaction in the ~1000-line engine is market-order processing, so it is two
near-independent scheduling problems coupled through prices. That argument is
plausible **but unproven**, and Orbit Wars is hard evidence pointing the other
way. With a top-10 target we should not bet the outcome on an untested theory.

Full-policy RL is nonetheless infeasible on this hardware. The resolution is
scope, and it is justified by measurement rather than taste:

| Per episode | Count | Learnable? |
| --- | --- | --- |
| Mechanically forced actions (water dry plant, feed hungry animal, harvest ripe crop, move) | **7,024 (97.4%)** | No — determined by state |
| `PLANT` — which crop on a free tile | 188 | **Yes** |
| Market orders (land, animals, hire level, sell timing) | 549 | **Yes** |

**97.4% of emitted actions contain no decision.** A network learning to output
`WATER` for a dry plant burns capacity on something the heuristic already does
perfectly. Learning only the strategic head is the correct formulation, not a
compromise.

## Architecture

Two components, narrow interface.

### Executor (unchanged)

v8's job-assignment engine (`main.py`) stays as-is. It handles the forced 97.4%:
priority-ordered job construction, R1 tile-exhaustion, R2 job-centric matching.
Already validated (0 exceptions / 10 seeds, 44.7 ms worst turn).

### Strategic policy (learned)

Replaces only the decisions the executor currently takes from constants:

- **Crop choice** — which of {WHEAT, MELON, STRAWBERRY, CARROT, TOMATO} to plant
  on a free tile (executor asks, policy answers).
- **Market decisions** — buy land / buy animal / hire level / sell quantity per
  product.

Small MLP over engineered features (day, hour, farm composition, market prices
and inventories, money, opponent's public farm). State is small and already
extracted by the executor; no transformer over the raw board is warranted.

### Training

Self-play PPO against a frozen opponent pool that **includes v8**, so the
heuristic is a measurable floor rather than something we hope to clear.
Throughput: 383 steps/sec × 10 cores ≈ 10M steps in ~45 min, 50M in ~3.6 hours.
`fastsim` (below) improves this further.

### `fastsim` — supporting infrastructure

Pure-Python reimplementation of the engine for training throughput, verified
**differentially against `kaggle_environments`** rather than hand-computed
expectations. The engine is the source of truth (organizers confirmed this in
discussion #732450), and hand-computed expectations are exactly how the melon-cap
and hour-23 bugs survived.

Built so far under TDD (14 tests green): `price()` across scarcity/glut/floor,
`refresh_plant()` across 5 crops × 18 ages × watered × unwatered × fertilized.
Remaining: unit actions, animal refresh, market-order processing, town
consumption, weed spawning, full-episode equivalence, then parallelism.

**Scope control:** build only what training actually needs. If profiling shows
the reference engine is fast enough at 10 cores, stop extending `fastsim`.

## Ship gate

The learned agent ships **only if it beats v8 head-to-head on holdout seeds,
both seat orders.** Otherwise v8 remains the submission. This pivot can cost
time, never ground.

## Testing

- **Differential, not expectation-based** — every `fastsim` behaviour compares
  against `kaggle_environments`.
- **Mutation-tested** — the suite must catch injected bugs. Verified: weed
  threshold `2→3` → 5 failures; fertilizer bonus ignoring the watering
  precondition → 2 failures. A suite that cannot see red is worthless.
- **Equivalence gate** — before `fastsim` trains anything, it must reproduce
  full-episode final banks identically to the reference engine across ≥20 seeds.
- **Agent bar (unchanged)** — head-to-head duels both seat orders on holdout
  seeds; 0 exceptions / 10 seeds; no `ERROR` status in any step
  (`run_match.check_no_errors`); worst turn well under the 1 s `actTimeout`;
  archive to `versions/` with a `VERSIONS.md` entry.

## Non-goals

- Full-policy RL over all unit actions — 97.4% of them have no decision content.
- Transformer / raw-board architectures — state is small and already engineered.
- Imitation learning — rejected on measurement: top-agent strategy did not
  transfer to our logistics, and strawberry lost three separate A/Bs.
- Any `fastsim` component training does not need.

## Risks

- **`fastsim` divergence is the central risk.** A subtly wrong simulator would
  optimise toward the wrong game, invisibly, because every A/B would still look
  internally consistent. Mitigated by differential tests, mutation testing, and
  the equivalence gate.
- **RL may not beat the tuned heuristic.** Real possibility. The ship gate makes
  it a time cost, not a ranking cost.
- **Time.** If self-play is not beating v8 by ~2026-09-09 (three weeks before
  final submission), stop and fall back to CMA-ES over v8's constants, which is
  cheap and reuses the same `fastsim` and duel harness.
- **Rating noise.** Leaderboard ratings need many episodes to converge; do not
  read a provisional figure as validation (this misled us once, at 925.5).

## Verification

1. `pytest test_fastsim.py` green; each new behaviour watched failing first.
2. Mutation check on every new `fastsim` component.
3. Full-episode equivalence across ≥20 seeds before `fastsim` trains anything.
4. Learned agent measured head-to-head vs v8 on holdout seeds before any
   submission; archived with a `VERSIONS.md` entry.
