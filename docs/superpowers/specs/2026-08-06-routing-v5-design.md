# v5 Routing Redesign ("A then escalate")

*Approved 2026-08-06. Project is not a git repo, so this spec is saved but not committed.*

## Problem

v4 spends ~52% of unit actions on movement and up to 30% on PASS — only ~18%
productive. Top-rated agents (replay dataset 2026-08-04) run ~39% productive.
This routing gap is the measured reason the strawberry/3-quadrant strategy
(top-quartile standard, median bank $156k vs our $80k) lost 0–20 when ported:
on a spread-out farm our movement share hit 75% and crops died unwatered.

Live evidence agrees: v3's leaderboard rating fell 679.8 → 650.9 over ~12
episodes. v4 (20–0 over v3 on holdout) submitted 2026-08-06 as insurance.

## Root causes (from code inspection of `main.py` assignment loop)

1. **One action per walk** — a unit on an animal tile feeds it, then is
   re-assigned elsewhere while the tile still needs CARE / COLLECT_FERTILIZER /
   HARVEST. 3–4 walks per animal per day.
2. **Re-targeting churn** — claims recomputed from scratch each turn; units
   zigzag mid-walk.
3. **Myopic pairing** — units pick jobs in unit-index order; the farmer claims
   jobs another hand is standing next to.

## Design: three rules, all inside the existing assignment section

- **R1 Tile-exhaustion**: before consulting the global list, a unit performs
  any pending job on its own tile that it is eligible for.
- **R2 Job-centric assignment**: sort jobs by (priority, dist-to-nearest-free-
  unit); assign each to its nearest free eligible unit. Stability falls out of
  determinism — no stored state, still stateless per turn. All eligibility
  filters (wheat carrier, seed claims, animal carry) and the atomic PLANT-claim
  count are preserved.
- **R3 No idle PASS**: unassigned units step toward the nearest pending job
  (pre-position), else toward the shed.

No new files, no module state, no config changes.

## Measurement & ablation

- Instrument productive-action share per run.
- Ablate R1 / R2 / R3 individually vs v4, then combined. Duels both seat
  orders, seeds 1–5; final validation holdout seeds 11–20.
- Identical scores across configs = dead knob → investigate before believing.

## Escalation gate

If combined productive share < 30% **or** v5 does not beat v4 head-to-head:
stop; design zones (option B) using the measurement data. No silent scope
creep into a day-plan scheduler (option C).

## Payoff retest (after v5 validates)

Strawberry 0/12/25/40 tiles × quadrants 1/3 on the new routing. This is where
the $80k → $156k gap lives; it previously failed only on routing.

## Deployment

- v4 submitted 2026-08-06 (insurance over bleeding v3).
- Submit v5/v6 when validated. Slots: 5/day.

## Testing bar

0 exceptions / 10 seeds, no `ERROR` status in **any** step of any episode
(the interpreter force-sets `DONE` on the final step, so checking only
`env.steps[-1]` cannot detect a crash — use `run_match.check_no_errors`),
worst turn ≪ 1 s `actTimeout`, archive to `versions/` + changelog entry.

**Do not require self-play symmetry.** It is unachievable by construction:
`_end_of_day` builds one RNG per day *before* the per-player loop and
`_spawn_weeds` consumes it sequentially, so the two players get different weed
patterns from identical farms. Asymmetric self-play scores are the engine, not
an agent bug — chasing them wastes time.
