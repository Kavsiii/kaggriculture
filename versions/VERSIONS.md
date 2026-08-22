# Agent version history

`main.py` at the repo root is always the live/submission copy (Kaggle requires
`main.py` with an `agent` function). Before editing, copy it here as `main_vN.py`.

Benchmark note: **solo scores vs `starter` are misleading** — `starter` barely
trades, so it leaves the whole shared market free. Always confirm a change with
head-to-head duels in both seat orders before believing it.

As of v15 the synthetic opponents are saturated too: v14 already beats
`field_proxy`, `field_proxy_v2` and `seb_proxy` on 95–100% of games, because a
proxy carrying the field's *constants* still runs our worse executor. Grade
with `tape_gate.py` against real recorded cohort play, and read the mean bank
rather than the win count.

---

## v20 — 2026-08-23 — shop-draw-aware herd

v19 + `shop_demand_herd=True`, `sheep_floor=5`. Bundle `main.py + policy.py`,
21.0 KB, sha256 `da10e6e5…b7ba`. Frozen predecessor: `versions/main_v19.py`,
`versions/policy_v19.py` (archived from `4daa842`).

**The first thing this agent has ever read off the town's demand side.**
`main.py` had never touched `obs.town["unlocked_shops"]`. WOOL has exactly one
buyer, `YARN_STORE`; shop unlocks have been drawn WITH replacement since
1.32.5, so it is absent from 34.4% of games, and without it wool ends the
season at $1. We were committing 9 sheep blind on days 10–11, by which point
three of the eight draws are already on the board.

The sheep target now tracks the `YARN_STORE` instances the town has **already**
unlocked, so the flock is deferred while wool has no confirmed buyer and
restored the moment one appears. Because `market_orders` buys at most one
animal per turn while under target, recomputing the target each turn is the
whole implementation — no explicit decision day.

Route-gated against the 24 real band routes, both seats, **paired per route**
against a v19 control:

| | screen 201–220 | confirm 261–300 | HOLDOUT 31–50 |
|---|---|---|---|
| win% (the channel the ladder pays) | +2.29 ± 1.12 | +2.92 ± 1.01 | **+1.15 ± 1.00** |
| bank | +$1,685 ± 240 | +$1,757 ± 137 | **+$1,843 ± 305** |
| routes bank-up | 21/24 | 24/24 | 22/24 |

**Read the two channels honestly — they disagree.** Win% on holdout is 1.1σ,
*not significant*, and it softened from the two tuning bands, which is what a
partly seed-fitted effect looks like. Bank is 6σ and agrees to within $160
across three independent bands. Both are positive in every cell.

**What justifies shipping is the mechanism check, not either number.** On the
20 holdout seeds:

- gate fires 65% of the time, matching the (7/8)³ = 67% prediction
- games with an early `YARN_STORE` are **byte-identical 7/7** — zero leakage
- the herd actually ends smaller in only **6** games; the other gated games get
  their flock back when a yarn store lands late, which is deferral working
- all **6** no-yarn-all-season games gain, mean **+$7,513**
- the single loss (seed 39, −$3,451) ended with **three** yarn stores — exactly
  where deferring is supposed to cost

Right games, right direction, provably inert everywhere else.

### `sheep_floor` is a hedge, not a cut

The sweep says so loudly. Screen 201–220 vs the v19 control at 63.1%:

| floor | win% | Δ vs v19 | routes+ |
|---|---|---|---|
| 0 | 42.1 | **−21.0pp** | 2/24 |
| 3 | 64.1 | +1.0pp | 21/24 |
| **5** | **65.4** | **+2.3pp** | 22/24 |
| 6 | 65.0 | +1.9pp | 22/24 |
| 7 | 63.6 | +0.5pp | 19/24 |
| 9 | 63.1 | 0.0pp | 13/24 |

Single-peaked and smooth. **Floor 0 — defer the whole flock until wool
confirms — is a 21-point collapse.** Sheep bought after a late confirmation
make almost no wool, and wool is $24.6k of revenue, so abstaining forfeits far
more than the glut costs. This also retroactively explains why `sheep4` and
`cow12_sheep2` lost in the 08-19 sweep: **the herd was never oversized, even
with wool at $1.** The problem was timing, not volume.

5 and 6 are 0.4pp apart — noise — so both were carried into confirm rather than
crowning the screen peak. 5 won both bands.

### Two things verification killed

**Cows are not the sink.** The approved design spent the freed pens on cows
(`cow_target = 16 − sheep_target`), milk having three buyer shops to wool's
one. It was removed before measurement for two independent reasons: it
overruns the pen budget (gate closes → 13 cows bought irreversibly → late
`YARN_STORE` restores the sheep target → **22 animals for 16 pens**, seed 31),
and it **lost $12.7k on seed 32**, the no-yarn-all-season case it existed to
serve. Milk demand is finite too. Both targets are now capped at v19's, so the
herd can only shrink and no draw order can overrun the pens;
`test_shop_demand_herd_never_exceeds_v19_herd` asserts this across an 8-draw
sequence.

**Our own actions move the shop draw.** Shop unlocks and weed spawns come from
one shared RNG stream, so changing our action stream changes which shops
unlock — seed 31 ended with one `YARN_STORE` under one variant and zero under
another. **Same-seed A/B does not hold the draw fixed**, which undercuts
self-play as an instrument for anything demand-related and is a further reason
the route gate is the instrument of record.

---

## v19 — 2026-08-19 — NOT submitted

v18 + `melon_tiles` 16 → 12 + `wheat_tiles` 23 → 31. The mix retune forced by
engine 1.32.7 (see NOTES, "Engine 1.32.7"). `versions/main_v18.py` and
`versions/policy_v18.py` are the frozen incumbent it was measured against.

Route-gated against the 24 real band routes, both seats, three seed bands:

| delta | screen 201–220 | confirm 261–300 | HOLDOUT 31–50 |
|---|---|---|---|
| melon12 + wheat31 | — | **+2.4pp**, 15/24 routes | **+1.5pp**, 16/24 routes |
| melon12 | +3.5pp | +1.8pp, 13/24 | +0.8pp, 15/24 |
| wheat31 | +0.2pp | +0.2pp, 24/24 | +0.0pp, 23/24 |
| melon14 | — | +0.8pp, 12/24 | — |

Direct duel vs frozen v18 on holdout seeds 31–40, both seats: **16/20**,
$88,259 vs $86,375, and 0 of 20 episodes identical — the knobs really moved.

**Why melon comes down at all:** melon is in **no shop menu**, so its only
buyer is the town centre, whose drain fell 140 → 30 units a season in 1.32.5.
We sell 132 units into that and melon ends the season at **$10**.

**Why it only comes down 4 tiles:** the curve is a cliff, not a slope —
`melon8` is **−19.7pp** and `melon0` is **−40.9pp** (−$26.6k). Melon still
averages $128/unit on the way into the glut, and the tiles have nowhere better
to go: strawberry, our largest earner at $190/unit and 24.5% of revenue, plants
only 35 of its 39-tile target because tiles run out. `straw42` and `straw48`
therefore move the result by **exactly $0** on 960 games — the knob sits above
the reachable ceiling — while `straw0` is **−27.1pp**.

**Do not spend a submission slot on this.** +1.5–2.4pp is below the >10pp bar
this repo set after v17, and the finals pair is the latest two submissions, so
shipping it would evict v15 to buy an effect the ladder cannot resolve.

**The unexploited variable is the shop draw, not the mix.** With unlocks drawn
with replacement, our bank tracks how many of the 8 instances buy what we
grow: low tercile $63,828 vs high tercile $88,716, a **$24,887 spread**, and
games without `YARN_STORE` (wool's only buyer, absent ~34% of the time) bank
**$58,056 against $77,886**. `main.py` never reads `obs.town["unlocked_shops"]`,
and 7 of 9 sheep are still being bought on days 10–11, after three shop draws
are already visible.

---

## v18 — 2026-08-08 — submitted, id `55346716`

v17 + `pasture_cap_before_land=11`. Bundle `main.py + policy.py`, 17.1 KB.

*(The v18 commit message cites `55332497`, which is v17's id — the submission
had not been made when it was written. `55346716` is correct.)*

`sellrank_pasture11` is the strongest configuration any instrument we own has
measured: **+$6,749** margin over v15 on confirm seeds 281–300 against two real
routes, and the only delta to gain our own bank in **all four** route × seed
cells (+$5,971 … +$9,254).

Shipped despite `pasture11` being v16's change — which the ladder now rates
worse (970.3 over 66 episodes) — for three reasons, all stated in advance:

1. the pair has **never been tested together** on the ladder; v16 was
   `pasture11` alone and v17 was `sellrank` alone;
2. the next submission evicts **v16**, our worst active agent, so the slot
   costs nothing;
3. it is informative either way — near **1020+** the route gate has real
   predictive value; near **970** `pasture11` is genuinely bad and the route
   gate is a better opponent but still not a ship oracle.

173 tests. Bundle smoke-tested through the real Kaggle loader on holdout seeds
31/37/44 (last callable `agent`, no `__file__`, 720 steps, only ACTIVE/DONE).

---

## v17 — RESULT: null on the ladder (2026-08-08, 14h / 55 episodes)

| | score | episodes | win% | our bank | opp bank |
|---|---|---|---|---|---|
| v15 | 1021.8 | 39 | 60.5 | $116,087 | $107,119 |
| v16 | 970.3 | 66 | 52.3 | $105,481 | $97,955 |
| **v17** | **1024.4** | 55 | **59.3** | $77,458 | $72,063 |

**v17 is indistinguishable from v15** (1024.4 vs 1021.8; 59.3% vs 60.5%). This
is exactly what was predicted before shipping — a $1.4–3.8k margin gain against
a −$38k deficit was never going to flip games. The gate was not wrong; the
effect was correctly measured as too small for the ladder to resolve.

**The bank collapse is field-wide, not ours.** Restricted to the wall-clock
window v16 and v17 both played, v16's own bank falls to $86,375 (from a
lifetime $105,481) and v17's is $77,458. Absolute bank is drifting down across
the whole field as the meta shifts. Opponent submissions barely overlap between
versions (1 shared of 50), so **cross-version bank comparisons are confounded —
compare win rate and rating only.**

**v16 is confirmed worse** with 66 episodes: 970.3, 52.3% lifetime and 42.1% in
the shared window. The earlier p=0.256 non-significance was a small-sample
artifact; more data resolved it against v16. The route gate rated `pasture11`
positive in 4/4 cells and the ladder disagrees — a fourth instrument that
outranks our simulations.

**The operational lesson: stop shipping micro-deltas.** NOTES already records
that the ladder needs ~40 submissions to resolve 5pp. Anything whose predicted
effect is a few thousand dollars of margin is unmeasurable there, and our
simulations cannot rank changes that small either. Only changes large enough to
move win rate by >10pp are worth a submission slot.

---

## v17 — 2026-08-08 — submitted, id `55332497`

v15 + `sell_impact_rank=True`. Bundle `main.py + policy.py`, 16.7 KB.

**The first change in this project graded against a real opponent.** The top of
the leaderboard replays transcribed 719-action routes rather than running a
policy (NOTES). `route_mine.py` turns a recorded top-30 episode into a grading
opponent; transcription reproduces recorded banks *exactly* in fastsim. Against
it every version we own loses **0/40 at −$40.6k**, while `field_proxy_v2` — the
opponent most of this file's ablations were graded against — is **inverted by
~$52k**.

The change: among the SELLs already decided this turn, commit the one that
craters its own quote hardest first, `I = q·max(0, p(s) − p(s+q))`. The market
is one shared inventory, so the drop lands on both players. Nothing is created,
resized, split or dropped; no non-SELL order moves; only slots below the
10-order cap participate. `policy.quote` is an independent transcription of the
engine price curve (the bundle cannot import fastsim), differentially tested
against `fastsim.price` on both sides of I0.

| Margin vs 2 real routes | route 90521196 s0 | route 90617680 s1 |
|---|---|---|
| dev 201–240 | +$1,417 | +$3,693 |
| unseen 261–300 | +$2,988 | +$3,843 |
| holdout 31–50 | +$3,517 | +$1,474 |

Positive in **6 of 6** cells. Mechanism verified firing: over a full episode 36
of 719 turns hold ≥2 simultaneous SELLs and **35 of those 36 are reordered**,
796 units promoted.

**Honest limits.** Win rate against those routes stays 0/80 — they bank $141k to
our $103k. The route gate is a *ceiling* test; our real ladder opponents sit
near 950 rating where v15 already wins 62.5%, so the gain need not transfer.

`pasture_cap_before_land=11` (v16) also scores positive against the route gate
and *composes* with this (`sellrank_pasture11` is the only delta to gain our own
bank in all four cells, +$5,971…+$9,254). It was deliberately **left out**: it
is the change the ladder already scored 989.3 against v15's 1025.9, and keeping
it separate is what makes v17's result attributable.

167 tests. Bundle smoke-tested through the real Kaggle loader on holdout seeds
31/37/44 — last callable is `agent`, no `__file__`, 720 steps, only
ACTIVE/DONE. The ERROR scan was re-verified to go red on an injected fault.

---

## v16 — 2026-08-07

v15 + `pasture_cap_before_land=11`. v15 built all 16 pens by day 2, when only
NW is unlocked, so the herd could only spread *away* from the shed and a pen
never moves again: mean distance to shed access 2.81 against the cohort's
1.29. Holding five pens back until land is bought lets them ring the shed —
**2.81 → 1.88, same 16 pens**. Animals carry the highest-frequency job on the
farm (FEED and CARE daily, FEED preceded by a wheat PICKUP at the shed), so
the saving is paid twice a day all season.

| Comparison | Result |
|---|---|
| vs frozen v15, dev 201–240 | 95.0% — $115,582 vs $112,786 |
| vs frozen v15, dev 261–300 (unseen) | 83.8% — $112,826 vs $110,222 |
| vs frozen v15, **holdout 31–50** | 85.0% — $113,696 vs $111,278, split $954 |
| vs frozen v14, **holdout 31–50** | 97.5% — $114,964 vs $108,733 |
| vs 100 real cohort tapes | mean $102,133 → $106,649 |

Threshold-sensitive: cap 10 and cap 15 both score 0.0%; 11/12/13 win
83.8/85.0/71.2 on unseen seeds.

**`pasture_prio=2` was a vacuous test** — 52.5%, and pasture distance stayed
at 2.81 to the decimal. It never changed anything, because the pens were
already placed before any other quadrant existed. Re-measure the thing a
change is supposed to move before believing a flat A/B.

**`wheat_far` reproduces the cohort's crop layout and loses 2.5%** (wheat
2.11 → 5.33, strawberry 5.50 → 4.40, against their 4.84 / 4.47). They buy
~760 wheat an episode; we grow ours, so near-shed wheat is short-hauled for
us and free for them.

---

## v15 — 2026-08-07

v14 + `urgent_feed_prio=-1`. An animal at `consecutive_unfed == 1` escapes in
tonight's refresh (`kaggriculture.py:795`); v14 filed that FEED level with a
routine watering and lost the assignment race on distance. v15 gives it, and
the wheat PICKUP that enables it, priority over everything else.

**Animal losses 1.50/episode → 0.00**, against the top-25 cohort's 0.07.

| Comparison | Result |
|---|---|
| vs frozen v14, dev 201–240 | 85.0% — $111,949 vs $109,556 |
| vs frozen v14, dev 261–300 (unseen) | 83.8% — $111,052 vs $108,513 |
| vs frozen v14, **holdout 31–50** | 80.0% — $108,238 vs $106,115, split $598 |
| vs NOTEBOOK proxy / SEB proxy, holdout | 100% / 100% |
| vs 100 real cohort tapes | 0/200; mean $99,699 → $102,133 |

Rejected alongside it, each tested alone: the same urgency on *watering*
(2.5%), the 4th quadrant (5.0%, its fourth rejection), land day 7 (5.0%),
hand ramp 14 (8.8%), rank-1's whole build (8.8%), and cows 7→8 — which wins
head-to-head 66%/62% but is neutral on the tapes, the same signal that made
v11 look like progress while it lost to the field 5–95.

---

## v10 — 2026-08-06 — learned strategic head (Phase 2 PPO)

**Ship gate PASSED on untouched holdout seeds 31-50** (40 games, both seat orders):

| Checkpoint | Wins | Mean | v9 | |
|---|---|---|---|---|
| **ckpt_120 (SHIPPED)** | **32/40 (80%)** | 80,635 | 74,569 | PASS |
| ckpt_070 | 31/40 (78%) | 84,377 | 81,689 | PASS |
| ckpt_080 | 28/40 (70%) | 83,073 | 81,234 | PASS |
| ckpt_200 (final) | 3/40 (8%) | 62,412 | 89,772 | fail |

ckpt_120 beat ckpt_070 **34/40** head-to-head, so it ships. Bundle:
`main.py` + `policy.py` + `policy_learned.py` + `weights.npz` (archived here as
`*_v10.*`). Submit as tar.gz — bare `main.py` breaks.

### What the network actually learned — seven integers

| Knob | v9 | ckpt_120 |
|---|---|---|
| melon_tiles | 28 | 28 |
| **wheat_tiles** | 30 | **10** |
| cow_target | 8 | 8 |
| **sheep_target** | 6 | **9** |
| hand_cap | 12 | 12 |
| **land_quads** | 3 | **2** |
| sell_hold | 0 | 0 |

Three changes: less wheat, more sheep, two quadrants not three. The other four
match the hand-tuned values — an independent check on v9's tuning.

### Training was not convergent

200 iterations, ~40 min. Duel-vs-v9 curve (wins/20 on training seeds 101-110):
0,0,0,0,0,2,13,**18**,9,8,8,13,9,9,2,2,9,7,0,0. Only 3 of 16 duels passed the
gate. **The final checkpoint is among the worst** — selecting by recency would
have shipped an 8% agent. Training-seed ranking also failed to survive holdout:
ckpt_080 led on training seeds (18/20) but came last of the three on holdout.
20-game duels were too noisy to rank with; only the 40-game holdout is trusted.

Greedy behaviour froze repeatedly (iters 100=110, 130=140, 150=160, 190=200):
weights kept moving (W1 maxdiff 0.011) but 4-bin argmax did not flip — the knob
discretisation is a floor on resolution. Since the whole policy reduces to seven
integers, **CMA-ES over `HeuristicPolicy`'s constructor args searches the same
space far more cheaply** and is the obvious next step.

### Two submission-breaking bugs caught only at packaging

Both invisible to 126 passing tests, because every test imports `main` and asks
for `.agent` by name — neither exercised Kaggle's actual loader:

1. **`__file__` is not defined** when Kaggle execs the agent source. The weights
   probe raised `NameError` at import → `InvalidArgument` → forfeit.
2. **`agent_with_policy` was defined after `agent`.** Kaggle's loader takes the
   *last callable* and calls it with the observation, so it picked the helper and
   passed `(obs, config)` — `config` landed in the policy slot. Introduced by the
   Task 3 refactor and missed by every review since.

`test_policy.py::test_kaggle_loader_resolves_agent_not_a_helper` now uses the
engine's own `get_last_callable` to guard this class permanently.

Seat bias (carried since Task 4, since training is seat-0-only): **empirically
absent** — every candidate split near-evenly across seats (ckpt_120: 16/16).

## Infra note — 2026-08-06: fastsim equivalence gate passed

`fastsim.run_episode` (full-episode fast simulator, `fastsim.py`) now
reproduces the reference engine's final banks exactly on 20/20 held-out seeds
(`test_equivalence.py`, seeds 11-30, same agent both sides). This is the gate
that must pass before fastsim is allowed to inform any tuning/training
decision.

**Speedup measured (seed 1, `main.py` agent both sides, 3 runs):**
engine ~1.95-2.00s vs fastsim ~0.49-0.51s → **~3.9-4.0x**. Clears the plan's
~3x decision threshold, so fastsim work continues rather than falling back to
multiprocessing the reference engine.

**`rollout.duel` throughput:** 631.6 games/minute (20 games in 1.9s, 10 workers, seeds 11–20).

---

## v9 — 2026-08-06 (current) — behaviour-neutral policy refactor

**Zero behaviour change, by construction and by test.** v8's two strategic
decision sites — the crop-planting target loop and the entire market-order
block (sells, hires, land, feed shortfall, seeds, animal purchases) — moved
behind `policy.HeuristicPolicy` (`policy.py`), leaving mechanically-forced
job construction and unit assignment (R1/R2 routing) untouched in `main.py`.
`main.py` now builds a `ctx` dict per turn and calls `POLICY.crop_plan(ctx)` /
`POLICY.market_orders(ctx)`; the executor still turns `crop_plan`'s
`[(crop, count), ...]` into PLANT jobs against the actual free-tile list, so
tile-scarcity capping (e.g. day-0 NW quadrant, only ~10 tiles free after
pasture reservation) is preserved exactly.

**Evidence of equivalence** (`test_policy.py`,
`test_refactored_agent_matches_archived_v8_exactly`): the refactored
`main.py` and the archived `versions/main_v8.py` produce **byte-identical
action streams and equal final rewards** across 5 seeds (11–15) against
`starter`, loaded exactly as Kaggle loads them (`importlib` from file path).
Confirmed separately with the file-path smoke test (`kaggle_environments`
loading `main.py` off disk, `debug=True`): seed 7 gives `[('DONE', 148127.0),
('DONE', 3487.0)]` for both the refactored agent and archived v8 — identical.
Full suite: 91/91 passing (85 pre-existing + 6 new in `test_policy.py`).

This is purely a structural move: every constant that fed the two extracted
decisions kept its exact value, now as `HeuristicPolicy` constructor defaults
(`melon_tiles=28`, `wheat_tiles=30`, `wheat_plant_until=24`,
`melon_plant_until=19`, `targets={"COW":8,"SHEEP":6}`, `hand_ramp=((0,4),
(6,6),(9,12))`, `hires_per_turn=4`, `wheat_buffer_mult=1.5`, `last_day=29`,
`land_quadrants=3`, `land_day=3`, `sellable=("FERTILIZER","WOOL","MILK",
"MELON")`, seed/animal costs mirroring `CROPS`/`ANIMALS`). `main.py` keeps
its own copies of `TARGETS`, `FEED_CARRY`, `LAST_DAY`, `CROPS`, `ANIMALS`
because the untouched executor still reads them directly (pasture-count math,
watering/harvest windows, feed pickups, final-day haul).

**Packaging note:** a Kaggle submission is now two files — `main.py` still
has the required `agent(obs)` entry point and no import-time side effects,
but it imports `policy.py`, so the submission tarball must include both at
the archive root.

**Infra deliverables from this phase** (Tasks 1–6, prerequisite work for the
Phase 2 self-play plan, not part of this refactor's behaviour claim):
`fastsim.run_episode` reproduces the reference engine's final banks exactly
on 20/20 held-out seeds and runs **~3.9–4.0x faster** (seed 1, `main.py`
agent both sides: engine ~1.95–2.00s vs fastsim ~0.49–0.51s).
`rollout.duel` (parallel `ProcessPoolExecutor` runner) throughput: **631.6
games/minute** (20 games in 1.9s, 10 workers, seeds 11–20).

**Archive note (final-review fix wave):** pinned at commit `a3b277f`; archived
with `versions/policy_v9.py` (`main_v9.py` imports it under that name, not the
live `policy.py`, so this archive stays frozen).

## v8 — 2026-08-06 — melon harvest at the real cap

**Beats v7 20–0 on holdout ($99,221 vs $83,993, +18%).** 0 exceptions/10 seeds,
44.7 ms worst turn.

From the organizer discussion thread (#732450) on doc-vs-engine discrepancies.
Staff confirmed **the engine is the source of truth** and the docs have been
corrected — note our re-downloaded `README.md`/`AGENTS.md` were still the Aug 4
versions, so the data bundle lagged the announcement.

**The one actionable item: melon's documented `max_yield_day` of 12 is not when
yield stops rising.** Verified directly against the engine — a watered melon
reaches the cap of 6 at **age 10**; ages 11 and 12 add nothing. We harvested at
`age >= myd` = 12, burning **2 dead tile-days per melon cycle across 28 tiles**.
`CROPS` now carries a separate `cap` (harvest age) alongside `myd` (which still
drives the watering window and must match the engine). It also makes
`MELON_PLANT_UNTIL = 19` correct: 19 + 10 = day 29.

⚠️ **Metric divergence worth remembering:** v8 scores *lower* than v7 against
`starter` ($145.3k vs $157.0k) while winning 20–0 head-to-head. Faster recycling
produces more melons, which crashes the price further in solo play where we are
the only seller. Head-to-head is the honest metric; the solo number is an
artifact of an uncontested market.

**Everything else in the thread we already had right** — care bonus is +1/day
(our model assumed +1), fertilizer is sellable (we sell it), DIG only clears
empty structures (we only dig weeds), shed access is (4,4)/(5,4)/(4,5)/(5,5)
(exactly our constants), market orders need no shed adjacency (we assume this),
strawberry caps at 4 yields (matches our rejected tests). The planting-day
weeding rule they document is the **same bug we independently found and fixed in
v7** — an unwatered seed dies that night.

## v7 — 2026-08-06 (SUBMITTED id `55279538`) — code review fixes

**Beats v6 20–0 on holdout ($95,329 vs $89,992).** vs `starter` mean
**$157,004** — now past the top-quartile real-world median of $156k. 0
exceptions/10 seeds, 19.5 ms worst turn, 332 lines.

Found by a dispatched code review of v6. The routing rewrite itself was
verified clean (no `acts[ui] is None` in 7,190 turns, `hands` length always
correct, no mutation-during-iteration, 0.06% of the timeout budget) — the real
bug was upstream in job construction.

- **`main.py:187` — never PLANT at hour 23.** A seed starts at
  `consecutive_unwatered = 1` and `_end_of_day` runs on that same step, so an
  hour-23 planting is weeded before it can ever be watered. It was **7.5% of
  all plantings** and accounted for essentially every crop death. One condition;
  **+8.6% head-to-head, 20/20 on holdout**. Hour 22 is fine (waterable at 23) —
  cutting at 21 or 22 measurably regresses.
- **`run_match.py` — the harness could not see a crashed agent.** The
  interpreter force-sets `DONE` on the final step, overwriting `ERROR`, so a
  forfeit looked identical to a strategy regression. Now scans every step;
  verified against an injected exception.
- Distinct pastures for cows vs sheep (both sliced from index 0, so one PLACE
  no-oped); `.get` guard on `animal_count`; `or shed_tiles` fallback on
  `shed_access`; default on the `HAND_RAMP` `next()`. Dead COOP machinery removed.

**Process note:** the v6 constants were tuned against the buggy baseline, so
they were re-tuned afterwards. `WHEAT_TILES=60` had looked like a large gain —
post-fix it is noise, because more wheat tiles simply meant more hour-23
plantings. Tuning on top of a bug measures the bug.

## v6 — 2026-08-06 (SUBMITTED id `55278939`) — routing fix, and the land reversal

**Beats v4 20–0 on holdout ($115,049 vs $68,959, +67%)** and v5 20–0
($104,891 vs $71,570). vs `starter` mean **$145,170** — approaching the
top-quartile median of $156k. Productive-action share **18% → 34%** (top
agents ~39%). 0 exceptions/10 seeds, 10/10 DONE, 19.2 ms worst turn, 318 lines.

### The headline: routing changed which strategy is affordable

Two rules, both inside the existing assignment loop:

- **R1 tile-exhaustion** — a unit finishes every job on the tile it already
  stands on before consulting the global list. One walk buys ~4 animal actions
  instead of 1.
- **R2 job-centric matching** — jobs are assigned to their nearest free
  eligible unit globally, instead of units picking in index order. Stability
  falls out of determinism, so it stays stateless per turn.

Then **land reversed**. Extra quadrants lost 10/10 under v4's routing and win
10/10 under v5's — *same purchase, opposite verdict* — because the farm can
finally service tiles it could only previously reach. Melon then scales 11 → 28
tiles (+$6.6k). Every earlier "land is bad" measurement was real but
conditional on routing quality; conclusions about resources are only valid
for the logistics that existed when they were measured.

### Ablation

| Config | vs v4 (seeds 1–5) |
|---|---|
| R2 only | 60,006 **w10** |
| R1+R2 | 59,202 **w10** (wins holdout: 71,320 vs 62,584) |
| R1 only | 56,650 **w10** |
| R3 pre-position idle units | 58,777 **w0** — loses alone, and a **dead knob** alongside R1+R2 (byte-identical results: they already claim every useful unit). Deleted. |
| all rules off | reproduces v4 exactly — harness sanity check |

Then on the 3-quadrant farm: 4th quadrant **worse** (w1 — top agents also stop
at 3), herd 12/10 and 16/12 both **much worse** (w0), hands beyond 12 flat.

### Strawberry: retested on fixed routing, still rejected

The top-agent signature line (40 tiles, 536 sold) lost **0–20** even after the
routing fix ($92,788 vs $110,447). Two independent retests now say our farm
does better on melon. Dropped for good; the code is in
`main_v4_experimental_strawberry_land.py` if it ever warrants a third look.

## v4 — 2026-08-05 (SUBMITTED 2026-08-06) — replay-informed: drop the geese

**Beats v3 20–0 on holdout seeds 11–20 ($80,134 vs $67,986, +18%).** vs `starter`
mean $98,981. 0 exceptions/10 seeds, 10/10 DONE, self-play symmetric, 15.4 ms
worst turn. 282 lines.

Built from analysis of the `kaggriculture-episodes-2026-08-04` dataset
(`analyze_episodes.py`; 60 episodes / 120 agent-games, top quartile banking a
median **$156k** against our $89k in real play).

### What top agents do — and what actually transferred

| Their behaviour | Ours (v3) | Transferred? |
|---|---|---|
| **0 goose tiles** (every agent sampled) | 6 geese | ✅ **the whole win** |
| Hiring ramp 4 → 12 | flat 10 | ✅ marginal (78.8k vs 78.2k flat) |
| **40 strawberry tiles**, 536 sold | none | ❌ no gain at any size tested |
| **3 quadrants** (20/20 unanimous) | 1 | ❌ still loses head-to-head |
| Cows 8 / sheep 6 | 6 / 4 | ✅ folded in |

Changes: `TARGETS = {COW: 8, SHEEP: 6}` (geese removed entirely, along with
`BUILD_COOP` and the egg sell path), `HAND_RAMP = ((0,4),(6,6),(9,12))`,
melon 8 → 11 tiles, and wheat split into a feed claim plus a surplus claim.

### The failed copy is the most useful result

Porting their full strategy (40 strawberry + 3 quadrants) **lost 0–20** to v3
— $66,777 vs $75,023. Diagnosis: on a 3-quadrant farm our movement share jumps
**52% → 75%**, the strawberry beds die unwatered (19 seeds bought, **0 tiles
alive at season end**, 17 berries sold), and land + $100 seeds leave us broke
through day 9.

**Routing is our bottleneck, not crop selection.** Top agents run 39% productive
actions; we run 18–22%. Their composition presupposes logistics we do not have.
Fix assignment/pathing first, and strawberry + land become the payoff — that
experiment is preserved verbatim in `main_v4_experimental_strawberry_land.py`.

A tile-allocation bug nearly hid this: a flat `WHEAT_TILES = 30` claim ran ahead
of strawberry and consumed every free tile, so three "different" strawberry
configs returned byte-identical scores. Ordering is now feed-wheat → cash crops
→ surplus wheat. **Identical results across configs means a dead knob, not a
tie** — the same tell that exposed the v2 price gate.

## v3 — 2026-08-05 (SUBMITTED, id `55277638`) — YAGNI pass

**Submitted to Kaggle 2026-08-05, submission id `55277638`** ("v3 compact herd").
Check with `kaggle competitions submissions kaggriculture`; once it has played,
`kaggle competitions episodes 55277638`, then `kaggle competitions replay <EP>`
and `kaggle competitions logs <EP> 0` to see how it does against real opponents.


Pure deletion. **Strength unchanged** (vs v2 on holdout: 76,272 vs 76,761, 10–10
wins — inside noise; same 20–0 over v1). 282 → 277 lines, five fewer moving parts.

Every constant was neutralized one at a time and measured before cutting:

| Cut | Measured |
|---|---|
| `ANIMAL_DEADLINE` | **exactly 0 delta** — targets are always met long before the deadline |
| Mid-season hauling (`HAUL_AT`) | removing it scored **+$1,079** solo, neutral head-to-head. ⚠️ The reasoning originally recorded here ("end-of-day auto-drop banks everything") is **false** — `_drop_inventories_to_shed` caps at `shedCapacity=100` and silently discards overflow (~158 units, **$1.4k/episode**). The conclusion still holds (a carry-threshold guard measured a wash), but the mechanism does not. Corrected 2026-08-06. |
| `WHEAT_TILES` | never bound **in v3**: `min(28, 2 + n_animals)`, `n_animals ≤ 16`. ⚠️ No longer true — since v6 it is a real third-pass target and it binds. Re-measured post-hour-23-fix: 44 and 60 are both inside noise (12–8 on 20 holdout games), so 30 stands. Corrected 2026-08-06. |
| unused `ANIMALS` fields, `center`, `market` local | never read |
| `SELLABLE` STRAWBERRY/TOMATO/CARROT | never grown, so never in the shed |

**Kept — measured load-bearing:** `FEED_CARRY` (−$39k if set to 1),
`WHEAT_BUFFER_MULT` (−$73k at 0), `MELON_PLANT_UNTIL` (−$1.4k), final-day haul
(inventory held at game end is never sold).

## v2 — 2026-08-05

Compact single-quadrant strategy. **Beats v1 20–0 on holdout seeds 11–20
($80,216 vs $49,297, +63%)** — seeds never used in tuning.

Changes from v1:
- **No land purchases** (deleted `BUY_LAND` + `LAND_BANK`). Head-to-head 10/10,
  $71.9k vs $48.6k. Extra quadrants cost $7k *and* lengthen every walk; movement
  share drops 61% → 52% without them.
- `MAX_HANDS` 13 → **10**. Measured curve: 4→$49.5k, 6→$65.2k, 8→$73k,
  **10→$74.1k**, 12→$69.0k. Note `HIRES_PER_TURN=4` over 3 hours caps effective
  hands at 12, so any value ≥12 is the same agent.
- `TARGETS` 10/8/8 → **6/4/6**, `MELON_TILES` 10 → **8**.
- **Deleted the price gate** (`SELL_GATE`, `GATED`, `_gated_sell_n`, and the
  local price model). It never fired — 0 throttles in 46 calls — and scored
  identically at gate 0.0 / 0.55 / 0.75. It could only ever *block* a sale, and
  unsold stock scores $0 at season end. 330 → 282 lines.

Verification: 0 exceptions / 10 seeds, 10/10 `DONE`, self-play symmetric
(diff $0–563), worst-case turn 13.7 ms vs the 1 s `actTimeout`.

### Key finding: we are production-constrained, not market-constrained

Instrumenting the market showed final inventories **below** `I0` for every
premium good — WOOL at I0−354 → **$250** (above its $200 base), MILK $285,
MELON $283. Town demand outruns our production, so prices *rise* all season.
NOTES.md's "pace sales against town drain" premise does not apply at this scale.
Only FERTILIZER glutted (+321 → $36), exactly as the econ model predicted, since
nothing in town consumes it.

### Dead ends — tested, don't revisit
- Market-order truncation: not happening (0/720 turns hit the 10-order cap).
- Scaling up production: all-land 20/10/10 → $42.2k (0/10); NE-only 12/8/8 →
  $56.5k (0/10). More tiles lose; the farm is labor/routing-bound, not tile-bound.
- Herd retune in isolation is **noise** under competition (62,783 vs 62,432),
  though it wins on win-count. The solo-vs-starter test overstated it.
- Melon *is* real: melon8 vs melon0 → 10/10, +$5.3k.

---

## v1 — 2026-08-05

First working agent. Stateless greedy job assignment, animal engine with daily
CARE, wheat grown for feed, fertilizer sold on sight, premium sales price-gated,
buys all four quadrants, up to 13 hands.

Scores: $56k–77k vs `starter` (mean $68.6k, sd $7.4k over 10 seeds); self-play
symmetric ~$50k/side. Stable, no crashes. Superseded by v2 — its land-buying and
over-hiring were the two big leaks.
