# Kaggriculture — Ground Truth & Strategy Notes

> ## ⚠️ EVERY ABLATION NUMBER BELOW DATED BEFORE 2026-08-08 WAS MEASURED
> ## AGAINST AN INVERTED OPPONENT.
>
> `field_proxy_v2` — the opponent most of this file's ablations were graded
> against — is **inverted by ~$52,000**. v15 beats it 100% (+$12.1k) and loses
> **0/40 at −$40.6k** to a real transcribed route. Self-duels against our own
> frozen versions mislead the same way, for the same reason: both sides share an
> executor and a production profile.
>
> Concretely, this already flipped `cows 7→8` (66%/62% against our own lineage,
> loses margin in all four cells against real routes) and closed the knob space
> for real. **Treat every win percentage in the historical sections as
> directional at best, and re-measure with `ablate.py` before acting on one.**
>
> **2026-08-08 — READ THE ROUTE-REPLAY SECTION FIRST.** The top of the
> leaderboard replays a transcribed 719-action route rather than running a
> policy, and every version we own loses **0/40** to a real one at −$40.6k. That
> section supersedes the framing of this handoff and of the "where the gap is"
> table below. `opponent_check.py`'s ordering gate is also not significant
> (p=0.26 on v15 vs v16) — do not treat it as pass/fail.

## START HERE (handoff, 2026-08-07, after the top-25 mining pass)

> **2026-08-14 — building REOPENED on a named instrument change, and the
> deadline is 2026-09-30.** Read "The reopen, and what authorises it" below
> before anything else. Active pair is now **v19 (`55503923`) + v15
> (`55502125`)** — round 1 of a paired ladder A/B. The finals pair is whatever
> is latest on 09-30, so experiments **hard-stop 2026-09-24** and the final pair
> is submitted deliberately that day. There is no Final Submission selection in
> this competition; see "The one action left was based on a mechanism that does
> not exist".

## Round 1 terminated without a verdict; re-roll submitted (2026-08-19)

**Round 1 is over and produced no answer.** Final reading at 114 matched
episodes: fitted difference **−13 ± 47, 0.3σ**. It never approached the ±40
threshold and was ended deliberately, not by its own read date. **`land_day7` is
permanently unresolved** — the only ladder experiment this project ran returned
nothing, and there is no budget for another.

It was ended by submitting **`55625475`**, a byte-identical re-roll of v15, which
evicted the control arm `55502125`. The competing pair is now `55625475` + v19
`55503923`. This was a deliberate trade, made with the cost stated: the
path-dependence question was judged worth more than finishing a measurement that
was 0.3σ from zero.

### The live experiment: three draws of identical code

| draw | submission | score | episodes |
|---|---|---|---|
| 1 | `55316402` | 1021.8 | 39 |
| 2 | `55502125` | 892.9 | 115 |
| 3 | **`55625475`** | pending | — |

Same bundle every time — rebuilt from `cfe8024`, sha256 `07ef73ff…32a0`. Draws 1
and 2 differ by 129 points. Topic 734000 reports another team seeing ~1,400
between two identical agents. Draw 3 is the first datapoint this project has
gathered *deliberately* on that effect rather than stumbling into it.

**What it can and cannot settle.** With n=3 this measures spread, not the
mechanism. It cannot distinguish "rating is noisy" from "rating is
path-dependent through an evolving population" — the −5-voted reply in 734000
argues the latter, and that distinction decides whether re-rolling is a strategy
or a slot machine. Only the hosts can answer whether the final BT refit removes
the advantage; the drafted forum question asks exactly that and is still unposted.

## ⚠️⚠️ The forum says identical agents diverge by 1,400 points (2026-08-19)

**Found nine minutes after the council verdict was delivered, and it contests
that verdict's central premise.**

Discussion topic **734000** (26 votes), posted 2026-08-09 by another competitor:

> "I submitted two byte-identical agents approximately two hours apart. The
> first submission is currently around 1700, while the second, submitted 2h
> later, has climbed >3000. Because the submitted code is identical, this
> difference appears to come from matchmaking, seeds, player positions, and the
> order of early results, not agent quality... It may even incentivize
> repeatedly submitting the same agent in hopes of receiving a better early
> trajectory."

Our own identical-agent spread was **108 points** (v15: 1021.8 vs 913.8). Theirs
is **~1,400**. Corroborating replies in the same thread report that an early
loss from a random weed spawn can persistently suppress the climb, and that
"early losses seem to make subsequent climbing extremely slow".

A later comment: *"had everyone used that same notebook, then nobody gets 3k"* —
i.e. the 3,245 leader may not be a stronger agent, but one that entered the
ladder on a favourable path.

### The error this exposes in the council deliberation

Machiavelli's counterfactual proposed farming resubmissions for a lucky seed.
**It was refuted on a false premise** — the claim that a lucky draw cannot be
kept because only the latest 2 submissions compete. That is wrong: **a lucky
draw is kept by not submitting again.** Stopping is the mechanism.

The refutation was wrong, so the unanimous verdict rests partly on a bad
argument and must be re-examined rather than treated as settled.

**The correct limit, stated precisely.** Slots are the latest two *by date*.
Holding `[A, B]` and submitting `C` gives `[B, C]` — so a good draw survives
exactly one further re-roll. You cannot re-roll one slot while protecting a good
draw in the other indefinitely. The available play is "submit, and stop once
both slots are good draws", which is materially weaker than a free lottery but
far stronger than a single draw. At 5 submissions/day and 42 days remaining the
number of attempts is not the binding constraint; the two-slot ratchet is.

### What cuts against it

- The hosts designed the final evaluation specifically to damp this. Topic
  **731587**, official: a single Bradley-Terry tournament over the two
  post-deadline weeks determines the final ranking, and "this change reduces any
  'hot streaks' that may otherwise influence the final results." Path-dependent
  ladder rating is the hot streak they mean.
- One reply (voted −5) argues the divergence is population/ecosystem dynamics
  rather than rating noise — identical agents entering an evolving field at
  different points. If that is right the draw is less re-rollable than it looks.

**Unresolved and now the highest-value question in the file:** does the final BT
refit wash out entry-path luck, or does matchmaking-by-rating keep the lucky and
unlucky agents in disjoint opponent pools, leaving the BT graph too weakly
connected to equalise them? Everything about whether to re-roll depends on it.

### Two other answers the forum already held

- **The BT mechanic is confirmed** (topic 731587, official). Final ranking is a
  BT fit over post-deadline episodes. Sun Tzu retracted the timing lever for
  lack of verification; the mechanic itself was real.
- **"Expect silence from organizers" is empirically false.** Topic 731953: a
  competitor asked three detailed rules/discrepancy questions on 08-01 and
  `@bovard` answered all three substantively on 08-04 — three days — and updated
  the README. The council planned around non-response; the record shows they
  respond. Machiavelli's forecast was wrong.

## Council verdict: stop building, ship the honest agent (2026-08-19)

A three-seat council (Sun Tzu, domain-weight 1.5x; Machiavelli; Aurelius) was
convened on "how do we win the prize and reach the top". **Unanimous, high
confidence in all three seats: stop building, ship the honest agent.** Weighted
tally 3.5 against a 2.333 threshold.

**The prize is given up as a target.** No member could name a fundable path
across ~2,300 rating points in six weeks. Every escape route was proposed and
died:

| lever | why it died |
|---|---|
| submission timing (ship late to load the BT window) | retracted by the member who proposed it — rested on an unverified refit mechanic, and matchmaking pairs by current rating so a fresh 600 draws weak opponents |
| fresh self-replay of our own episodes | a replay is bounded above by the policy that generated it; replay only wins when the route came from a *stronger* agent. Already measured: −$1,433, −$5,703 over 48 plans |
| farming resubmissions for a lucky rating seed | only the latest 2 submissions compete, so a lucky one cannot be kept, and the final standing is refit post-deadline anyway |
| decoy submission to pollute rivals' route harvesting | mechanically void — harvesters transcribe *winning* episodes and we have never played an opponent above 1,250, so we supply no material. Also out of bounds: degrading a submission to damage other competitors is a cost imposed on them, not paid by us |

The convergence was stress-tested rather than accepted. Round 2 ran with member
identities masked, under which Machiavelli selected **its own** position as the
one it most disagreed with and downgraded it. At >70% agreement the mandatory
counterfactual fired and both counterfactuals failed on flip conditions stated
*before* the evidence was gathered.

**Binding constraint, independent of the vote:** ship no transcribed route and
build no decoy, whatever the organizers answer.

**Still genuinely unknown, and the reason the one action below exists:** nobody
has ever asked whether rule 3.14(a) actually prohibits route transcription. Our
reading is a private opinion that has silently capped the strategy space for
weeks, and it is a *convenient* one.

⚠️ Honest discount on this verdict: only Anthropic models were available, so all
three seats and the chairman shared a provider — provider diversity 1/5. And all
three may share one unexamined premise, that the top of the board is route
replay, which nothing available could falsify.

### What was deployed on 2026-08-19

No submission. Any upload evicts a competing slot and forfeits the A/B read.

1. **`versions/fallback_v15.tar.gz`** — the known-good fallback the 09-30 kill
   criterion assumes exists. Rebuilt from `cfe8024`, `policy.py` byte-identical
   to `versions/policy_v15.py`, 13,096 bytes, loader-validated clean
   ($101,111 / $104,104 on seed 31). sha256
   `07ef73ff466af1222e9b5ceffd632719780e9bfa582094879063dee912fb32a0`.
2. **`status.py`** — one command printing the active pair, the A/B at matched
   episodes, days to every dated gate, and the eviction warning.

**A trap worth keeping.** Validating the fallback from the repo root CRASHED
with `AttributeError: 'HeuristicPolicy' object has no attribute
'urgent_water_prio'`. The cause was the repo's current `policy.py` (v18-era)
shadowing the bundle's own on `sys.path` — v15's `main.py` against v18's
`policy.py`. The bundle is fine; validated from its own directory it runs clean.
**Always validate a bundle from its own extracted directory**, never from the
repo root, or the harness silently tests a chimera of two versions.

## The reopen, and what authorises it (2026-08-14)

`kill_check.py` returned RETIRE and still does — 42.6% on 162 episodes. That
verdict is not being overturned. What reopened is narrower and is permitted by
this file's own standing rule: **a closed row reopens on the capability or
instrument change named in its last column.** Two such changes are now in hand,
and neither is a hunch.

**1. The instrument the council itself named was never built.** The REOPEN
branch's instruction was to rebuild the band gate on **all 28** opponent seats
rather than the strongest three, "that sampling error is what broke it". The
band gate that was discarded used three. `route_mine.write_route_agent` already
accepts a `replay_dir` and its own docstring already names `episodes/ours`
"whose OPPONENT seats are agents at the 900-1200 rating" band — the capability
was designed and never driven.

**2. The time budget was wrong by 20x, and it is the reason the ship threshold
was set where it was.** This file says the ladder "needs ~40 submissions to
resolve 5pp" and sets a >10pp ship threshold on that basis. **v18 accrued 162
episodes in 6 days** — about 27/day while active. A 40-episode read is ~1.5
days and a 100-episode read is ~4. The honest instrument was always affordable;
we rationed it as if it were not. Combined with the corrected deadline (09-30,
not the invented 09-16) that is ~47 days and room for roughly a dozen
sequential paired A/Bs.

### The specific claim being reopened: `land_day7`

`land_day7` is recorded above as "the first reproducible denial result in this
file" and then closed as **too small** — $4–7k of margin flips no game. That
number was produced against top-30 routes, where every version we own is
**0/80 at −$35k**. Nothing is big enough in that cell. The instrument audit in
this same file calls `route_mine` "honest, and **off-band**", and across 162
rated games we have met exactly **one** opponent above 1250.

At the band we actually play the arithmetic inverts:

| | opponent bank | our bank | mean margin | our win rate |
|---|---|---|---|---|
| top-30 routes (`ablate.py`) | $158–163k | ~$102–120k | **−$35k**, 0/80 | 0.0% |
| our real games, v15 (32 games) | $111,946 | $120,976 | **+$9,030** | 62.5% |

A $4–7k denial swing is 44–78% of the margin that actually decides our games,
and invisible in the cell it was measured in. It was also rejected once before
at 5.0% against `frozen_v14` — a mirror match, where **denial is invisible by
construction** because both sides share an executor and a production profile.

**This is the same error as the finals mechanism**: a load-bearing conclusion
measured against the wrong reference and never re-checked.

### Correction to a standing rule: on the ladder, read score, not win rate

"Grade on win rate" was derived from the band-gate back-test, where the opponent
set was **fixed**. On the ladder it does not transfer: the rating system drives
every agent's win rate toward 50% by construction. v18 sits at 42.6% precisely
*because* it is still sinking, and v15 read 60.5% while still rising. At a fixed
episode count score is the measure and win rate is the transient. Both channels
get recorded; score decides.

### Protocol: paired ladder A/B

The error behind three bad calls is comparing agents at different episode
counts — v18 read 1120 → 1036.5 → 1015.9 → 928.2 as games accrued. So a round
runs a **control and one challenger as the tracked pair**, maturing together
against the same matchmaking, compared only at **matched episode counts**. One
delta per round, never a bundle.

Pre-registered before round 1, and not to be adjusted afterwards:

- **SHIP** — challenger beats control by **≥40 rating points** at **≥100 matched
  episodes**, win-rate sign agreeing.
- **REJECT** — trails by ≥40 on the same reading.
- **NULL** — anything between; keep the control and move on.

40 points is the spread this lineage actually resolves (v15 1021.8 vs v18 928.2
= 94 points at 162 episodes). Adjacent pairs such as v16 970.3 vs v17 974.8 are
inside the noise and were never significant — see the `opponent_check` finding.

## ⚠️⚠️ v15 was re-run and scored 108 points lower. The lineage is noise. (2026-08-15)

**This supersedes every ordering claim in this file.**

v15 was re-submitted as `55502125`, rebuilt byte-exact from the ship commit
`cfe8024` — identical `main.py` and `policy.py`, verified against
`versions/policy_v15.py` and `versions/frozen_v15.py` before upload.

| run | submission | score | episodes |
|---|---|---|---|
| original | `55316402` | **1021.8** | 39 |
| re-run, identical code | `55502125` | **913.8** | 43 |

**−108 points, same agent, near-matched episode counts.** This is the first
almost-matched comparison this project has ever had, and it is a self-
comparison, so the entire difference is run-to-run variance in the ladder.

### What that costs

Every scored version in the lineage sits inside that band:

| version | score | episodes |
|---|---|---|
| v16 `55319646` | 970.3 | 66 |
| v18 `55346716` | 921.3 | 162 |
| v17 `55332497` | 916.8 | 55 |
| v15 `55502125` | 913.8 | 43 |
| v19 `55503923` | 873.3 | 36 |

A spread of 97 points across five versions, against 108 points of measured
same-agent variance. **The lineage is statistically indistinguishable.**
Specifically retracted:

- *"v15 is our best agent, ever"* — it is not distinguishable from v16, v17 or
  v18, and on today's numbers **v16 has the highest score of any version we
  have shipped**.
- *"v16 is a regression every simulated gate missed"* — v16 was reverted on a
  937.2-vs-1017.8 comparison. Both numbers are inside the noise. The revert was
  not justified, and neither was the lesson drawn from it.
- *"v17 is null"* and *"v18 is 11.9pp worse than v15"* — same.
- The RETIRE verdict's arithmetic. It compared v18's 48.6% against a 60.5%
  floor taken from v15's 39-episode reading. That floor was inflated.

**RETIRE itself still stands** — v18 has since read 42.6% on 162 episodes, and
the case for stopping never rested on v15's exact number. But the *margin* by
which it was decided was an artifact.

### Accrual decays: one round, read at the deadline (2026-08-19)

**The 48/day figure the 640-episode floor was sized on was the new-submission
burst, not the steady rate.** The competition rules say plainly that newer bots
play more frequently; the burst number was used anyway. Measured over round 1's
full life:

| arm | overall | last 2 days |
|---|---|---|
| v19 `55503923` | 22.7/day | 18.0/day |
| v15 `55502125` | 22.2/day | 13.5/day |

Two consequences, one worse than expected and one better.

**Worse: there is no round 2.** At these rates a single round occupies the whole
remaining budget. The candidate queue is closed at one entry; `land_day7` is the
only delta this project will ever test on the ladder.

**Better: round 1 effectively completes.** Projecting episodes *by 09-24* rather
than days-to-640, the slower arm reaches ~599 matched episodes, se_diff ~21, and
a smallest detectable effect of **~42 points** — within a whisker of the 640/20/40
the protocol was designed for. An earlier reading of this same data concluded
round 1 would not finish; that was computed the wrong way round and was too
pessimistic.

So the floor stands at 640 and a **deadline read** is added instead of a second
threshold change — each re-registration erodes what makes the answer worth
having. On **2026-09-24** the round is read at whatever precision exists, with
the smallest detectable effect printed beside the verdict. Low power gets
reported, not hidden.

Round 1 at 113 matched episodes: fitted difference **−13 ± 48 (0.3σ)**. Second
consecutive null, slightly negative both times.

### The protocol, re-registered on a measured variance (2026-08-15)

Rather than guess a new threshold, the episode record was used to fit a rating
with an error bar. `ladder_ab.elo_fit` maximises the Elo log-likelihood
`P(win) = 1/(1 + 10**((R_opp − R)/400))` over every graded episode and takes the
standard error from the Fisher information. That is comparable across arms
regardless of episode count or opponent mix — which the published score is not.

Round 1 at 54 matched episodes:

| arm | score | win% | mean opp | **fitted** | ±1se |
|---|---|---|---|---|---|
| v19 `land_day7` | 877.8 | 53.7 | 860 | **887** | 49 |
| v15 control | 905.8 | 44.4 | 947 | **907** | 49 |

**Fitted difference −20 ± 69 — 0.3σ. Nothing.** Note the raw win rates point the
*opposite* way to the scores: v19 wins more games (53.7% vs 44.4%) purely
because it is drawing weaker opponents (860 vs 947). That is the confound the
fit removes and the reason win rate cannot be the primary channel here.

`se_diff` is 69 at 54 episodes and scales as 1/√N, so resolving 40 points at 2σ
needs `se_diff ≤ 20`, i.e. **~640 episodes per arm**. Measured accrual is
**48/day per arm**, so a round is ~13 days and about **three rounds** fit before
the 09-24 stop.

Re-registered accordingly, while round 1 still read UNREADABLE:

- floor **640 matched episodes**, was 100
- **SHIP** — fitted difference ≥ +40 points **and** ≥ 2σ
- **REJECT** — ≤ −40 points and ≥ 2σ
- **NULL** — anything else, including a large gap that fails significance

**The change makes the test harder, not easier.** Under the old rule round 1's
persistent ~30-point score gap would have called REJECT at 100 episodes on a
0.3σ difference. Raising the floor prevents a false REJECT and cannot rescue a
challenger, because every verdict now has to clear two sigma as well.

⚠️ **This is the honest cost of the whole programme**: three rounds, not twelve,
and only deltas worth ≥40 points are detectable at all. A 40-point move does not
change our standing against a leaderboard whose top is 3245. The value here is
the measurement discipline, not the placement.

### What it means for the A/B protocol

The pre-registered SHIP threshold is **≥40 rating points at ≥100 matched
episodes**. That threshold was calibrated on between-version gaps this file
treated as signal — the 94-point v15↔v18 gap — and we now know a 108-point gap
can be the same agent twice.

**40 points is inside the noise at these episode counts.** The threshold, the
episode floor, or both are wrong. This is information about the *instrument*,
not about any candidate, and round 1 is still UNREADABLE, so it can be
re-registered without it being a post-hoc rescue — but it must be done
deliberately and before round 1 reads, not after.

One paired observation is not a standard deviation. The honest next step is to
estimate the variance rather than guess at a threshold: the cheapest estimator
available is **submitting the same agent twice and reading both arms**, which is
what a control-vs-control round would measure directly.

### The `_score` bug this nearly hid

`kill_check._score` read the submissions CSV, split each row on commas, and
scanned backwards for the last parseable float. Descriptions containing a
newline shatter the row across `splitlines()`, so the scan fell through to the
first field and returned **the submission id as the score** — `_score(55503923)`
returned `55503923.0` instead of `873.3`. Verified by replaying the old parse
against a multi-line row.

It failed silently, straight into a verdict. Now reads JSON, pinned by
`tests/test_kill_check.py::test_score_survives_commas_and_newlines_in_a_description`.

### The band gate failed its calibration. Fifth instrument, fifth failure.

Built as specified — all usable opponent seats, not the strongest three. 24 of
28 donors from `episodes/ours` replay to the dollar; 23 distinct teams; both
seats; `python route_mine.py band` regenerates it. Then graded the four configs
the ladder has already scored, one delta each, 960 games apiece over 24 routes:

| config | delta | ladder score (episodes) | band Δwin | band rank | ladder rank |
|---|---|---|---|---|---|
| v18 | `sellrank_pasture11` | 928.2 (162) | **+2.9** | **1st** | 3rd |
| v17 | `sellrank` | 916.8 (55) | +1.5 | 2nd | 4th |
| v16 | `pasture11` | 970.3 (66) | +0.4 | 3rd | 2nd |
| **v15** | baseline | **1021.8 (39)** | +0.0 | **4th** | **1st** |

**The gate ranks our best agent last and our worst first.** It is close to a
straight inversion of the ladder, and — the damning part — it is the *same*
ordering the four already-retired instruments produced. A fifth independent
construction reproducing the same error is evidence about the class of
instrument, not about this one's wiring.

Per the pre-registered rule this gate is now retired unbuilt: it joins the
instrument audit and nothing is screened through it. **Ladder-only from here.**

**But the sharpest finding is about the calibration itself.** Against the band
pool v15 wins **44.1%**; across the 28 real games those routes were transcribed
from, we won **12/28 = 42.9%**. The pool models our absolute standing to within
1.2 percentage points and is still worthless for ranking our own variants.

> **Absolute calibration is not differential validity.** Every instrument in
> this file was checked — when it was checked at all — on whether it reproduced
> our level. None was ever checked on whether it reproduced an *ordering*. That
> is the single defect common to all five, and it is why "faithful opponent"
> kept failing to mean "useful gate".

### ⚠️ No matched-episode comparison exists for any pair in this lineage

The calibration table above compares 39 episodes against 162. This file's own
data shows score decaying monotonically with episodes — v18 read 1120 → 1036.5
→ 1015.9 → 928.2 — so those four numbers are not on a common scale.

That means **every ordering claim in this file is unresolved**, including "v16
is a regression", "v17 is null", and "v18 is 11.9pp worse than v15". Each
compares agents at different maturities. The 94-point v15↔v18 gap used as the
calibration target above may itself be an artifact of v15 having been frozen at
39 episodes.

This does not rescue the band gate — an instrument that inverts the ladder's
best and worst is not made useful by the reference being noisy — but it does
mean the paired A/B protocol is the fix for a deeper problem than the one it
was designed for. Round 1 will be **the first matched-episode comparison this
project has ever run.**

### Experiment log

| round | control | challenger | delta | status |
|---|---|---|---|---|
| 1 | v15 `55502125` | **v19 `55503923`** | `land_day=7` | **running**, submitted 2026-08-14 |

**Pre-registered prediction, recorded before the ladder answered.** The band
gate — retired one section above for inverting the ladder — was run on
`land_day7` anyway, precisely so its prediction is on the record in advance:

| | win% | Δwin | margin | Δmargin | our bank better on |
|---|---|---|---|---|---|
| baseline (v15) | 44.1 | — | $5,473 | — | — |
| **`land_day7`** | **56.9** | **+12.8** | $9,766 | +$4,293 | **13/24 routes** |

960 games per arm, so the standard error on that difference is ~2.3pp and
+12.8pp is roughly 5σ *within the instrument*. It is also over four times
anything else the gate measured — v18's config managed +2.9.

The shape is the denial signature and not a production gain: our own bank
improves on only 13 of 24 routes while the margin rises $4,293. We win more
without banking more, because theirs falls. That is the same mechanism the
route gate reported (ours flat, theirs −$3,518…−$10,505), now with a win-rate
channel attached.

**None of this is evidence.** The instrument that produced it ranks v15 last of
four. It is written down so that when round 1 reads at matched episodes there is
a falsifiable prediction to compare against, rather than a story assembled
afterwards. Two outcomes are informative:

- ladder confirms → the band gate is differentially valid for *denial-shaped*
  deltas while inverting production-shaped ones, which would explain all five
  failures at once.
- ladder says null → sixth failure, and the class is closed for good.

**v19 is reproducible as** commit `cfe8024` (the v15 ship commit) with
`land_day=7` added to the `HeuristicPolicy(...)` call in `_build_policy`, bundled
as `main.py` + `policy.py`. Verified firing before submission: `BUY_LAND` moves
from days 5/7 to days 7/9 — `land_day` is a floor and v15's day-3 setting is
money-gated in practice, so the real shift is +2 days on both quadrants.

⚠️ **v19's mirror-match bank is $132k against v15's $101k on seed 31. That is
not evidence of strength.** It is what mutual denial produces in a mirror: both
sides delay land, both produce less early, neither crashes the other's prices,
both bank more. This file records the same inversion three times (v8 vs v7
banked $145.3k vs $157.0k solo while winning 20–0). Self-play bank is a mirror
statistic.

**Shipped: v17** (`55332497`, submitted 2026-08-08) — v15 + price-impact SELL ranking.
v15 (`55316402`) holds public **1025.9**, rank ~944/2650, and is our best scored agent.
v16 was submitted and is a **regression** (937.2); the repo is reverted to v15.
Entry deadline **2026-09-23**. 154 tests green.

**Grade on real games, not on simulation.** Fetch any submission's episodes by
id through `competitions.EpisodeService/ListEpisodes` and its replays by
episode id; `episodes/ours` holds 14 per version. Every simulated gate we own
ranked v16 above v15 and the leaderboard, the win rate and our own real
replays all disagree. See the v16 section.

### Read this before trusting any older number in this file

**A measurement bug invalidated much of the "we are tidier than the field"
story.** The interpreter applies every unit action *before* running the market
queue (`kaggriculture.py:912-918`), so a unit that DROPs its load on a
shed-access tile has already deposited it when that same turn's SELL is
quoted. Every ledger here clamped SELL against the *observed* shed instead,
reporting those legal sales as committing nothing. The cohort DROPs ~4× as
often as we do, so the error fell almost entirely on them.

Corrected by `replay_imitation.premarket_shed`, guarded by
`tests/test_premarket_shed.py` and verified to go red when re-injected:

| Claim in older sections | Corrected |
|---|---|
| "field wastes 16.9% of its market orders" | 9.05 per 1k actions, not 24.23 |
| "field sells 74 wool / 126 milk / 54 melon" | 146 / 213 / 144 — roughly double |
| "we are cleaner on 8 of 9 counters" | **False.** We lose *more* crops (4.30/1k vs 2.89) and far more animals (0.23/1k vs 0.01) |

### The current field, measured (`episodes/top25`, 271 replays, 2026-08-07)

**Still one shared notebook: 97.3% of 264 player-episodes** carry one of four
near-identical opening signatures — strawberry 42 standing tiles, melon 12,
cows 8, sheep 6, 3 quadrants, land bought day 7 and day 11, hands to ~14.
`runs/strategy_mine_top25.json`.

**The rank-1 agent wins by suppressing the market, not by out-banking it.**
Over 185 recorded games "Seb (allegedly)" wins **94.6%** — best in the top-25
— while banking **less** than the notebook ($118,223 mean vs ~$125,000) and
holding the two-player total to $220,892 against a typical $238,000. Four
quadrants bought days 4/6/10, 13 cows, almost no wheat.

That is the effect this file kept filing as a trap ("self-play bank inverts
head-to-head": v8 vs v7, v12 vs v11, v13 vs v11). It is not a trap. It is
what the leaderboard rewards.

### Grade changes on the tapes. Every proxy is saturated.

v14 beats `field_proxy` (95%), `field_proxy_v2` (the current notebook's
constants, 100%) and `seb_proxy` (rank 1's constants, 100%). A proxy running
*our* executor is simply a weak opponent — our productive-action share is
35.0% against the cohort's 40.7%. Use `tape_gate.py` on `runs/tapes_100.txt`
and **read the mean/median bank, not the win count** (still 0/200 at a ~20%
deficit).

### What is already ruled out — do not re-litigate without new capability

| Hypothesis | Verdict |
|---|---|
| Strategy knobs | Searched to convergence twice; every 2026-08-07 cohort constant loses as a single delta (table under v15) |
| Job assignment | Greedy is **0.14%** from optimal (Hungarian) |
| Target thrash | 22% handoffs, 47–77% job vanished, true waste 30%/**0%** |
| Idle time | 62% is "no job exists"; 5 of 6 levers to fill it lost money |
| Operation size | Identical: 7,341 vs 7,354 unit-actions |
| **4th quadrant** | Rejected in a **fourth** regime: 5.0% vs v14 |
| Rank-1's whole build on our executor | 8.8% vs v14, tape median $77k — its strength is routing, not constants |
| **Scheduler ordering** | Recovered from service latency and reproduced; CARE completion 82.5% → 88.8% and the tape gate *fell* $2,464 |
| Activity metrics generally | PASS%, moves-per-productive and service completion have each shown a gap that carried no money |
| **State-keyed strategy** | Their decisions are a day schedule: day alone collapses the spread, and the only state they react to (unfed count, free tiles, shed level) we already condition on |

### Where the gap now is

Not waste in general, and not the knobs. Two specific leaks, both visible only
after the ledger fix, and only one is closed:

- **animals lost 1.50/episode against the cohort's 0.07** — fixed in v15, now 0.
- **the herd sat 2.81 tiles from the shed against their 1.29** — fixed in v16,
  now 1.88, and it was invisible to every tile-ordering knob (see v16).
- **crops died unwatered ~31/episode against their ~20** — still open, and the
  obvious fix (prioritise dying tiles) *loses* 2.5%.
- **34.8% productive-action share against their 40.7%** — CLOSED as a target.
  Their scheduler ordering was recovered, reproduced, and verified to move the
  metric; the bank did not follow, because yield caps absorb the extra work.
  See "Stage 4" below.

**When a change should move a measurable and the A/B is flat, re-measure the
measurable before believing the A/B.** `pasture_prio=2` scored 52.5% and left
pasture distance at 2.81 *to the decimal* — it never did anything. The real
lever was two knobs away.

### Tools you will want

| File | Use |
|---|---|
| `tape_gate.py` | The only unsaturated benchmark. Pass a `.txt` tape list, never a directory — "first N of a directory" changes set as the cache grows and produced an $11k phantom here. |
| `tools/fetch_episodes.py` | leaderboard → team-submissions → episodes → replay, all official CLI. |
| `mine_conditional.py` | Net revenue per product, spending, per-day capital curve, action mix by phase, routing — ours and theirs through one function. |
| `ablate.py` | One-delta variants duelled against a REAL transcribed route (`route_mine.py`), reporting margin -- win% is 0.0% in every cell. Never bundle deltas. The old frozen_v14 + tape_gate version was deleted: it graded against `field_proxy_v2`, which is inverted by ~$52k. |
| `rollout.duel_many` | 602 games/min, one pool. Never call `duel` in a loop. |
| `versions/frozen_v14.py`, `versions/field_proxy_v2.py`, `versions/seb_proxy.py` | ⛔ **Do not grade with these** — the proxies are inverted by ~$52k and frozen self-duels cannot show denial. Kept only to reproduce historical numbers. Frozen opponents. `frozen_v14` loads `policy_v14.py` **by path**, so unlike `frozen_v13.py` it cannot drift when `policy.py` changes. |
| `audit.py`, `diff_field.py` | Waste counters; both now use the corrected shed. |

### Traps that have already cost time

- `field_proxy.py` imports `main` → executor changes move the opponent. Use a frozen one.
- Beating our own lineage proves nothing: v11 beat v10 **100%** and lost to the field **5–95**. Cows 7→8 repeated this exactly (66%/62% head-to-head, neutral on tapes) and was **not** shipped.
- Archive `steps[i]["action"]` responds to `steps[i-1]["observation"]` — off-by-one.
- The market sees the shed **after** this turn's unit actions — see above.
- Never hold stock in the shed: cap is 100 and overflow is silently discarded.
- Rating score ≠ bank. The 600→3000 climb is rating maturation: the whole field's median moved 669→2767 over the same days. Compare banks.
- Seeds 31–50 are holdout. Dev seeds 201–300.

## FINAL: v18 read RETIRE. Building is over. (2026-08-09)

`kill_check.py` evaluated the council's pre-registered criteria and returned
**RETIRE** — 48.6% win rate on 72 episodes, against a floor of 60.5%.

| version | score | episodes | win% | what it was |
|---|---|---|---|---|
| **v15** | **1021.8** | 39 | **60.5** | **our best agent, ever** |
| v18 | 1015.9 | 72 | 48.6 | v17 + pasture11 — the strongest config any instrument measured |
| v17 | 974.8 | 55 | 59.3 | price-impact SELL ranking |
| v16 | 970.3 | 66 | 52.3 | pasture11 alone |

v18's trajectory was **1120 → 1036.5 → 1015.9** as episodes accrued — the same
monotonic decline v16 and v17 showed. Early ladder readings inflate; nothing
below ~40 episodes should ever have been read.

**Re-checked 2026-08-14, five days on. RETIRE reprinted, harder** — v18 is now
**42.6% on 162 episodes** (score 928.2). The decay did not stop where the
verdict was called:

| version | at RETIRE (08-09) | 08-14 | episodes |
|---|---|---|---|
| v15 (`55316402`) | 1021.8 | **1021.8 — frozen, evicted** | 39 |
| v18 | 1015.9 | **928.2** | 162 |
| v17 | 974.8 | **916.8** | 55 |
| v16 | 970.3 | 970.3 | 66 |

The same run settled the other live criterion early: **PREMISE holds.** Across
162 episodes v18 met exactly **1** opponent rated above 1250, against a
threshold of 5, with a mean opponent rating of 1,000. "We never play the top" is
confirmed at nearly double the sample that first established it, and the
2026-09-01 premise check no longer needs revisiting.

**This is the third consecutive simulated gate to point the wrong way.**
`field_proxy_v2` was inverted by $52k. The band gate failed its own
pre-registered margin test. And now the route gate — the honest one — rated
`sellrank_pasture11` strongest of everything it ever measured (+$6,749 margin,
positive in all four route × seed cells) and the ladder came back **11.9pp
worse than v15**.

The pattern is now unambiguous and is the single most important thing in this
file:

> **No simulator we have built, however faithful its opponent, has ever
> predicted a ladder outcome for a change of this size.** Four instruments,
> four failures. The only signal that has never lied is a submitted episode
> read at ≥40 games.

### What the RETIRE branch means, and what was done

1. Instruments retired — `field_proxy.py`, `versions/field_proxy_v2.py`,
   `versions/seb_proxy.py`, `opponent_check.py` carry retirement banners.
   `route_mine.py` and `ablate.py` stay for the record but grade nothing.
2. Measurement work stopped. No further ablation, no further search.
3. **v15 is the agent.** Lock it as the primary Final Submission.

### ⛔ The one action left was based on a mechanism that does not exist (2026-08-14)

**There is no Final Submission selection in this competition.** The section
below originally said to nominate two submissions in the web UI by 2026-09-16.
That is wrong on both the mechanism and the date, and acting on it would have
sent our two worst agents to the finals. Corrected from the competition's own
Evaluation section:

> "only the latest 2 submissions are tracked. The latest 2 submissions are also
> used for final leaderboard evaluation."

There is no CLI verb because there is no UI control either — the Submissions
page carries no selection element at all (checked 2026-08-14, accessibility
tree included). **Finals are automatic: whatever your latest two submissions
are at the deadline.** The eviction badge on older rows marks exactly this.

The real timeline, also from the official Overview:

| date | what |
|---|---|
| 2026-09-23 | Entry + team merger deadline — rules acceptance only |
| **2026-09-30** | **Final Submission Deadline.** Submissions lock. |
| 2026-10-01 → ~10-15 | games continue, then a final Bradley-Terry tournament produces the final leaderboard |

`kill_check.py`'s `LOCK FINALS = 2026-09-16` was invented and is corrected there
too. We had 47 days, not 33.

**Why this mattered.** Our latest 2 were v18 (928.2) and v17 (916.8) — the two
decayed regressions. v15 (`55316402`, 1021.8) had been evicted and *could not be
nominated into the finals by any means*. Re-submitting it was never a
contingency; it was the only way for our best agent to compete.

### What was done, 2026-08-14

**v15 re-submitted as `55502125`.** The active pair — and therefore the finals
pair — is now **v15 (`55502125`) + v18 (`55346716`)**. v17 was evicted. v18 was
deliberately left alone so it keeps its 162 episodes instead of restarting.

⚠️ **Do not submit again.** Any further submission evicts v18 and changes the
finals pair. The pair is correct as it stands.

**Build provenance.** The bundle was rebuilt from the v15 ship commit
`cfe8024`, **not from the working tree.** `a680b51` ("revert to v15") did not
restore v15's source: it kept v16's `pasture_cap_before_land` plumbing and
rewrote the dying-tile water branch from `if dying / elif in_window` to
`if in_window / elif dying`. That rewrite is behaviourally identical *only*
because `urgent_water_prio=0` collapsed both branches to prio 0 — a coincidence,
not a revert. Verified: `cfe8024:policy.py` is byte-identical to
`versions/policy_v15.py`, and `cfe8024:main.py` matches `versions/frozen_v15.py`
except for the frozen-import shim. Bundle is 13,096 bytes, `main.py` +
`policy.py` at root, validated through the real loader (seed 31, both DONE,
$101,111 / $104,104), with an injected-fault run confirming the validator
actually goes red.

⚠️ **Expect 1021.8 not to reproduce.** It was recorded at **39 episodes** and
then froze when eviction stopped v15's games — one below this file's own
≥40-episode readability floor. Every sibling allowed to keep playing decayed
monotonically to 920–970. The re-submitted v15 will most likely settle in that
band, and that is its true strength, not a regression. Nothing follows from it:
it is still the best agent we have, and the finals pair does not change.

## What is closed, with its evidence (standing table, 2026-08-08)

Every row carries its sample size. A row is reopened only by the capability or
instrument change named in its last column — not by a hunch, and not by a
re-run against an instrument the audit below marks as inverted.

| claim | evidence | n | reopens if |
|---|---|---|---|
| **Our rating is converged at ~1020, not immature** | win rate crosses 50% at exactly our own band; v16 drifted 989.3→970.3 and v17 1024.4→1017.4 as games accrued | 93 rated games | we win >50% at 1000–1100 |
| **We never play the top** | zero games above rating 1,198; matchmaking pins us to 900–1200 | 93 rated games | ≥5 games above 1,250 |
| **Win rate decays monotonically with opponent strength** | 100% under 900 · 65.7% at 900–1000 · 37.9% at 1000–1100 · 0.0% at 1100–1500 | 21/35/29/8 | — |
| **Knob space is closed** | no delta gains >$2k of our own bank on both real routes | 15 deltas × 2 routes × 80 games | a capability change, per the standing rule |
| **4th land quadrant is dead** | rejected in a 6th and 7th regime, −$8k…−$9.6k margin | 4 route × seed cells | — |
| **cows 7→8 is dead** | won 66%/62% vs our own lineage; loses margin in all four cells vs real routes *and raises the opponent's bank* | 4 cells × 80 games | — |
| **Job assignment is solved** | greedy R2 is 0.14% from Hungarian-optimal | full episodes | the job *set* changes, not the matching |
| **Their scheduler ordering is worth nothing** | recovered, reproduced, verified to move its own metric (CARE 82.5%→88.8%), bank **fell $2,464** | tape gate | — |
| **Plan search cannot work** | a plan is strictly worse than the policy that generated it (−$1,433, −$5,703); we may only record ourselves | 48 plans, 3 seed sets | we obtain a stronger *legal* teacher |
| **Route replay is unshippable** | rules 3.14(a) own-original-work; 2.5(a)/3.8 winner licence | — | an organizer artifact, not our re-reading |
| **Micro-deltas are unmeasurable on the ladder** | v17: positive in 6/6 simulated cells, null live (1017.4 vs 1021.8; 59.3% vs 60.5%) | 55 episodes | — |
| **Margin is the misleading metric** | every failed instrument optimised margin/bank; win rate alone reproduced the v17 null | band-gate back-test | — |
| **Band opponents are buildable from our own games** | opponent-seat transcription exact | 6/6 tested of 28 | — |

**Still genuinely open** (not closed, just unfunded): in-agent lookahead — the
foundation is built and gated exact 20/20, but no seat on the council could
judge whether a search is *buildable and how strong*, so it was rejected on
opportunity cost rather than on engineering grounds. And market suppression at
the marginal band, which Aurelius' arithmetic defended and nobody refuted.

## Instrument audit — every opponent this project has graded against (2026-08-08)

Five instruments. Two mislead outright, one was right about magnitude and
distrusted anyway, one is honest but measures a matchup we never play, and one
was discarded by its own pre-registered test. Read this before believing any
A/B in this file.

| instrument | what it is | verdict |
|---|---|---|
| **self-duel** vs `frozen_vNN` | our executor against a frozen copy of itself | **misleads.** Both sides share an executor *and* a production profile, so prices move symmetrically and neither side can deny the other. This is why `cows 7→8` won 66%/62% here and loses in all four cells against a real route, and why v11 beat v10 100% while losing to the field 5–95. **Denial is invisible to a mirror match by construction.** |
| **`field_proxy_v2` / `seb_proxy`** | the cohort's *constants* inside *our* executor | **INVERTED by ~$52,000.** v15 beats `field_proxy_v2` 100% (+$12.1k) and loses 0/40 (−$40.6k) to a real route. Carrying their knobs while running our worse executor makes a *weaker* opponent than the real thing, not a faithful one. |
| **`tape_gate.py`** | open-loop replay of real cohort episodes | **right about magnitude, saturated on wins.** It always reported ~0/200 and a ~20% bank deficit, and the closed-loop route duel later confirmed the magnitude ($102k vs $141k). The file distrusted it for being open-loop — but the cohort's real agents are open-loop replays too, so that objection was weaker than believed. |
| **`route_mine.py`** (2026-08-08) | a real transcribed top-30 route, closed-loop | **honest, and off-band.** Transcription is exact. But across 93 real ladder games we have **never played an opponent above 1,198** — this measures a matchup we never face. |
| **band gate** (2026-08-08) | opponent seats from our own 28 games | **discarded by a pre-registered test.** See the band-gate section. Margin channel failed; win-rate channel passed on one point. |

### The pattern, and the one rule worth carrying

Every instrument that failed optimised **margin or bank**. The ladder pays
**win rate**. When the band gate was read on both channels, margin said v17 was
+$1,994 (wrong — the ladder said null) and win rate said 31.7% vs 31.7% (right).

**Grade on win rate. Treat every margin/bank figure in this file as
directional at best.**

### What this invalidates downstream

Everything below the Phase 3 section was measured against a self-duel or an
inverted proxy. Specifically **revoked**:

- *"Add a field-proxy duel to every future gate"* — actively harmful; the proxy
  is inverted. Use `ablate.py` against a real route.
- v13's selection rationale (*"fitness is scored against `field_proxy.py`"*) —
  v13 was selected against an inverted opponent.
- the hand-ceiling search (*"12 is optimal, vs field-proxy on dev 261–300"*) —
  measured against an inverted opponent; unverified.
- every `100% vs field-proxy` / `vs NOTEBOOK proxy` row in the v11–v16 tables.

These sections are **kept, not deleted** — the reasoning and the traps in them
are still instructive, and this file's discipline is that findings are the
artifact. They are simply no longer evidence of strength.

> **Legend: a ⛔ in a results table marks a row measured against an inverted
> proxy.** Treat that number as evidence about the proxy, not about the agent.
> Every such row below this section has been marked; nothing was deleted.

### How to grade a change from here

1. `ablate.py` against a real transcribed route (`route_mine.py write …`).
2. Read **win rate**, not margin, not bank.
3. Ship only if the expected effect is **>10pp of win rate** — the ladder needs
   ~40 submissions to resolve 5pp, and v17 is the worked example: positive in
   6 of 6 simulated cells, null on the ladder.

## ⚠️⚠️ The top of the leaderboard replays a route. It does not run a policy. (2026-08-08)

**This supersedes the framing of every section below it.** Read it first.

`kaitofukami/44-46-strict-future-top-30-v22-price-impact` (rank ~14, **3028.6**)
publishes its agent and method in full. The agent is **18,609 bytes, 719
actions, stdlib only** — an action sequence *transcribed from another team's
recorded episode* (`roma`, submission `55299523`, episode `90473746`, seat 0)
and replayed open-loop, plus one layer that re-orders already-planned SELLs by
price impact `I = q·max(0, p(s) − p(s+q))`.

Their own ablation, and the whole story:

| variant | wins |
|---|---|
| old route + old market layer | **1/46** |
| current route, market unchanged | **36/46** |
| current route + price-impact SELL ranking | **44/46** |

**Route freshness dominates everything else.** Top-30 boundary was 2910.4 on
2026-08-07. There is a public ecosystem of forks citing each other's routes, and
their notebook warns the meta can decay within hours.

### What this retroactively explains

- *"97.3% of player-episodes carry one of four near-identical opening
  signatures"* — they are replaying the same recorded route.
- **`mine_decisions.py` was right and we drew the wrong lesson.** "Their strategy
  is a day schedule, not a policy" is correct. We concluded "no state-keyed value
  to learn, avenue closed". The correct conclusion was *it is an open-loop
  replay, so replay it.*
- **Their constants never transported into our executor because the constants
  were never the strategy.** The route is.
- Their notebook independently rejects **fertilizer dumping 0/16**; we rejected
  it 0/80. Our instruments work — they were pointed at the wrong object.

### Measured on our side (`route_mine.py`, new)

Transcription is exact. `replay_imitation.tape_actions` + `validate_tape_replay`
reproduce recorded banks **to the dollar** in fastsim on top-vs-top episodes
(90521196: recorded (163446, 152566), replayed (163446, 152566); 90617680 likewise).
Routes are 719 actions, matching their published length.

Every version we own loses **0/40** to a real route, on holdout seeds the route
was never recorded on:

| v15 vs | games | win% | v15 mean | opp mean | margin |
|---|---|---|---|---|---|
| route 90521196 s0 | 40 | **0.0** | $100,557 | $141,156 | **−$40,599** |
| route 90617680 s1 | 40 | **0.0** | $103,566 | $144,163 | **−$40,597** |
| `field_proxy_v2` | 40 | 100.0 | $116,473 | $104,351 | +$12,122 ⛔ |

Two independent routes agree on the margin to within **$2**, and reproduce the
$141k cohort bank this file measured from tapes. **The tape gate was right about
the magnitude all along.** `field_proxy_v2` is inverted by ~$52k — beating it
100% meant nothing, exactly as this file suspected but could never demonstrate.

### The measurement crisis was half a label problem

NOTES distrusts `tape_gate.py` for being open-loop against a market their sell
schedule never saw. **Their real agents are open-loop too** — they do not react
to us either — so a tape agent from a current route is a near-exact opponent
model, not a proxy.

But a faithful opponent still fails `opponent_check.py`: margin against both
real routes ranks **v16 > v15 > v14**, the same order as our self-duels. That is
evidence about the *label*, not the opponent — the ordering is not significant:

| pair | z | two-sided p |
|---|---|---|
| v15 vs v16 | +1.14 | **0.256** |
| v15 vs v14 | +0.93 | 0.354 |
| v14 vs v16 | +0.24 | 0.809 |

And the labels were read mid-maturation: **v16 has since climbed 52.1 points
(937.2 → 989.3) while v15 climbed 8.1 (1017.8 → 1025.9)**, narrowing the gap
from 80.6 to 36.6. "v16 is a regression every simulated gate missed" is not
established. **Stop ranking our own variants** — at −$40k they are equally dead
and the ordering among them is seed noise.

### ⛔ We may NOT ship a transcribed route. Rules checked 2026-08-08.

The rules gate was run and it **fails for shipping**, while passing for grading.

| Clause | Text | Effect |
|---|---|---|
| **§3.14(a)** | "You warrant that your Submission is **your own original work** and, as such, you are the **sole and exclusive owner** and rights holder" | A copied 719-action route makes this warranty false |
| **§2.5(a)** | winner licenses the Submission **and its source code** under CC-BY 4.0 | Cannot license another team's route |
| **§3.8 / §2.8** | winner must "represent that you have the **unrestricted right** to grant that license" | Same |
| §3.8(d) | Sponsor may disqualify for "unfair playing practices" at its discretion | Discretionary risk |

**The path breaks exactly where it succeeds**: top 10 is a $5,000 prize, which
triggers the winner obligations. That the rank-14 team does this openly is not
evidence it is permitted — they sit below the prize line, so the obligations have
never bitten them.

**What the rules DO allow, and it is most of the value:**

- **§2.11** — "A replay of each episode... which includes the actions taken by
  your Submission... may be publicly available and downloadable." Reading
  replays and using them to **grade** is explicitly fine.
- **§3.6(b)** — publicly shared Competition Code is deemed OSI-licensed to all
  Participants. Learning a *mechanism* from a public notebook and reimplementing
  it independently is normal practice; kaitofukami describes doing exactly that
  with Rayk's SELL-ranking idea ("independently reimplemented here").
- **§2.2** — "five (5) Submissions per day", "up to **two (2) Final
  Submissions** for judging". This confirms the ~2-active-slot eviction pattern:
  it is the two-Final-Submissions mechanism, not an inference.

### What follows

Plan: `~/.claude/plans/full-this-was-the-hidden-star.md`.

1. **`route_mine.py` is a grading instrument, never a submission.** This is the
   session's real win: the first opponent we have ever owned that behaves like
   the field, worth ~$52k of corrected measurement against `field_proxy_v2`.
2. **Reimplement the price-impact SELL ranking ourselves** and apply it to our
   own orders — a mechanism, independently written, legitimate under §3.6(b).
3. **Re-test previously rejected deltas against the real-route gate.** Three
   verdicts in this file already reversed when capability changed; every one of
   them was measured against an opponent now known to be inverted by $52k.

An 18-seat council reviewed the learned tile-value field and rejected it 18/18
on non-overlapping grounds, and ruled 18/18 against CMA-ES on the existing pool.

An 18-seat council reviewed the learned tile-value field and rejected it 18/18
on non-overlapping grounds, and ruled 18/18 against CMA-ES on the existing pool.

## The rejected-delta table, re-run against a REAL opponent (2026-08-08)

`ablate_route.py`. Every ablation in this file was graded against our own
executor or against `field_proxy_v2`, which is inverted by ~$52k. Three verdicts
here already reversed when *capability* changed; this changes the *instrument*.
15 deltas on top of v15, two independent routes, dev 201–240, then the movers
re-run on unseen dev 261–300. Win% is 0.0% in every cell, so the readout is our
mean bank and the **margin** (ours − theirs).

**Our own bank: no delta gains >$2k on both routes. The knob space is closed,
now confirmed against a real opponent rather than against ourselves.**

But on margin — which is what a head-to-head ladder actually pays — two deltas
move in **all four** route × seed cells:

| delta | Δmargin (4 cells) | Δours | Δtheirs | verdict |
|---|---|---|---|---|
| **land_day7** | **+3,964 … +7,337** | −3,168 … +2,304 | **−3,518 … −10,505** | denial, real |
| **pasture11** (= v16) | +537 … +3,579 | +1,284 … +9,868 | +273 … +6,289 | positive |
| cow8 | −2,024 … −4,937 | — | +2,043 … +7,616 | **dead** |
| land4 | −8,057 … −9,635 | −4,213 … −7,170 | +887 … +4,004 | **dead** |

Seat splits 21–1,191, no seat artifact.

### Market denial is real, measured, and too small

**`land_day7` is the first reproducible denial result in this file.** It gains
margin in every cell and the mechanism is unambiguous: *our* bank is flat
(−3,168 … +2,304) while *theirs* drops in all four cells (−3,518 … −10,505).
Buying land on day 7 instead of day 3 caps the opponent at ~$133–137k against a
baseline $137–147k, regardless of route or seed.

This file rejected `land_day7` at **5.0%** head-to-head against frozen v14. That
test could not have found this: both sides shared an executor and a production
profile, so neither could deny the other. **Denial is invisible to a mirror
match by construction.**

It is also **not enough**. Every cell is still 0/80 at −$35k. A $4–7k margin gain
does not flip a single game. Denial is a real mechanism and a small one.

### cows 7→8 was the instrument, not the knob

`cow8` won **66.2% / 62.5%** head-to-head against our own lineage and was never
shipped under the "don't trust our own lineage" rule. Against real routes it
loses margin in all four cells (−2,024 … −4,937) while *raising* the opponent's
bank $2,043–$7,616. **The rule paid for a third time**, and this is the cleanest
demonstration in the file that the old instrument was inverted.

`land4` is now rejected in a **sixth and seventh** regime, against a real
opponent, at −$8k to −$9.6k margin. Stop testing land.

### v16 may not have been a regression

`pasture11` *is* v16's change, and it gains margin in all four cells and our own
bank in all four. Set against: v16 scored 989.3 to v15's 1025.9 on the real
ladder — but that difference is **not significant (p=0.256)**, and v16 has since
climbed 52.1 points to v15's 8.1.

So two instruments disagree: a real-opponent simulation says positive, ~35 real
games say negative but cannot resolve it. Neither is conclusive, and the
tiebreaker costs a submission slot (§2.2: 5/day, 2 Finals). **Do not re-ship v16
on this evidence alone** — the same simulation direction is what shipped it the
first time; what changed is only that the opponent is no longer inverted.

## Price-impact SELL ranking — a mechanism, and it works (2026-08-08)

`policy.sell_impact_rank`, default False so v15's stream is byte-identical.
Independently reimplemented from the engine's own price curve — the bundle
cannot import `fastsim`, so `policy.quote` is a second transcription of
`MARKET_PARAMS`, differentially tested against `fastsim.price` across both
sides of I0 (`tests/test_sell_impact.py`, 13 tests).

Among the SELLs we have **already decided to make**, commit the one that will
crater its own quote hardest first:

    I = q * max(0, quote(item, s) - quote(item, s + q))

The market is one shared inventory (`kaggriculture.py:522,589,636`), so after
our order lands the price is lower for *both* players. Ranking by total
self-inflicted damage rather than by unit price means a large cheap order can
outrank a small dear one.

**Safety contract** (all asserted, not reviewed): identical multiset of orders
in and out; every non-SELL order keeps its exact index; same SELL products and
quantities, nothing created, resized, split or dropped; only slots below the
engine's 10-order cap participate. Moving a SELL ahead of a BUY/HIRE would
change cash availability and fork the production trajectory — deliberately
refused.

**The mechanism fires**: instrumented over a full episode, 36 of 719 turns have
≥2 simultaneous SELL slots and **35 of those 36 are reordered**, promoting 796
units into earlier slots. The reach is inherently narrow because we sell on
sight and rarely hold two products at once.

### Results, four cells (2 routes × dev 201–240 / unseen 261–300)

| delta | Δmargin, worst … best | Δour bank, worst … best |
|---|---|---|
| `sellrank` | **+1,417 … +3,843** (all 4 positive) | −1,139 … +3,031 |
| `land_day7` | **+3,964 … +7,337** (all 4 positive) | −3,168 … +2,304 |
| `pasture11` | +537 … +3,579 (all 4 positive) | +1,284 … +9,868 |
| **`sellrank_pasture11`** | **+3,466 … +8,169** | **+5,971 … +9,254** |
| `sellrank_land7` | best margins overall (−32.3k, flat) | −3,919 … +4,621 |

`sellrank` and `pasture11` **compose** — the pair beats `pasture11` alone on
margin in all four cells, and is the only delta this session to gain our own
bank in all four. `sellrank_land7` does not: it produces the best margins we
have ever measured (−32.3k, remarkably stable across route and seed) but by
suppressing rather than earning, and our own bank falls.

### Caveats that matter before shipping any of this

- **Still 0/80 in every cell.** A $3–8k margin gain against a −$38k deficit
  flips no games against a top-30 route.
- **The route gate is a ceiling test, not a representative-opponent test.** Our
  real ladder opponents sit at ~950 median rating, where v15 already wins 62.5%.
  A change that helps against a top-30 route need not help there.
- **`pasture11` is v16.** The route gate now says it is good; the ladder said
  (non-significantly, p=0.256) it was worse. Shipping `sellrank_pasture11`
  re-runs the v16 experiment with a layer on top. `sellrank` alone is the
  cleaner ship: a genuinely new mechanism, never tested on the ladder, and it
  leaves the contested pasture question isolated.
- **Submission budget is now known** (§2.2): 5/day, 2 Final Submissions.

## Generating our OWN plan — tried, and it cannot work (2026-08-08)

`plan_search.py`. Since the rules bar shipping a transcribed route but not
generating one, the obvious move is to search for our own 719-action plan. It
was built, gated, and it fails for a structural reason worth keeping.

**Transfer is fine — that was never the problem.** Recorded open-loop and
replayed on its own seed, a plan reproduces the reactive run *exactly*
(self-delta 0.00 on 3 of 3). Across unseen seeds the mean cost is only
−$4,173 … +$1,613. Plans survive the seed RNG.

**But a plan is strictly worse than the policy that generated it.** On confirm
seeds 281–300, vs both real routes, both seats:

| agent | margin | vs v15 |
|---|---|---|
| reactive v15 | −38,542 | — |
| reactive `land_day7` | −34,010 | **+4,532** |
| reactive `sellrank_pasture11` | −31,793 | **+6,749** |
| PLAN from `land_day7` s205 | −35,443 | +3,099 |
| PLAN from `sellrank_pasture11` s204 | −37,496 | +1,046 |

The plan costs $1,433 and $5,703 against simply running its own policy live.
A 48-plan pool (8 configs × 6 record seeds), screened on 15 seeds, re-ranked on
30, confirmed on 20 never used for selection, found nothing that beat the best
live policy in the pool.

**Why the meta works for them and cannot for us.** A recorded plan is not
better than the policy that produced it — it is better than *our* policy. The
top of the leaderboard imports strength through the recording, from a stronger
player. We can only record ourselves, so plan search recovers the best config we
already had, minus the open-loop tax. **Plan selection is closed.** Only true
trajectory *editing* could go further, and it would start $1.4–5.7k in the hole.

**One trap confirmed on the way**: the plan with the best recorded bank
($105,661) transferred *worst* (−$4,173 mean) while a plan from a $98,806
episode transferred *best* (+$1,613). Own-seed bank is not fitness — select
plans on held-out seeds or you are selecting seed noise, exactly as the 20-seed
ES run did.

## Lookahead: the one genus never tried, and it is affordable (2026-08-08)

`lookahead.py`. Every hypothesis in this file belongs to one genus — a
stateless reflex policy scoring each turn in isolation. Its within-turn
assignment is 0.14% from Hungarian-optimal and it still loses 0/40 to a real
route. That is a **horizon** problem, not an assignment problem.

**The wall-clock objection was never measured. It does not hold.**

| | |
|---|---|
| fastsim | **0.617 ms** per simulated step, 1 core |
| one 24-step (day) rollout | **~14.8 ms** |
| engine `actTimeout` | **1 s per step** |
| engine `runTimeout` | **1200 s per episode** |
| fastsim imports | `copy`, `math`, `random` — **stdlib, so it can ship** |

A turn affords tens of day-long rollouts and still finishes inside budget.

**What the observation gives us.** `build_obs` hands over both farms, the
market, the town and our own private state. It withholds the opponent's private
state (shed, seeds, carried inventory) and the episode seed (which drives weed
spawning at end of day). Neither is fatal: lookahead **ranks our own
candidates**, so a bias applying equally to every candidate does not change
their order. The opponent is therefore modelled as passive and one fixed seed is
reused across a turn's candidate rollouts.

**That argument is only valid if the rebuild is exact**, and this is where a
silent bug would be invisible — the same shape as the clamp bug that hid half
the field's sales. So the gate came before the search:

`verify_reconstruction` rebuilds state from a live observation mid-episode,
steps it once with the real actions, and compares field by field against the
engine's own next state (injecting the opponent's true private state, to
isolate rebuild correctness from the opponent model).

- **20 of 20 probes exact**, across a full episode against a real route.
- **Fault-injected and confirmed able to fail**: market inventory off by one →
  20/20 caught; our shed zeroed → 5/20 caught; opponent farm ignored → 20/20
  caught.
- Guarded by `tests/test_lookahead.py` (6 tests), including the fault-detection
  cases, so the gate cannot rot into a vacuous pass.

`step_state` reuses fastsim's own helpers rather than reimplementing the loop,
including the atomic PLANT rule.

**Next:** candidate generation and rollout scoring at decision points, a hard
per-turn time budget with fallback to the reactive path on overrun (a step over
`actTimeout` forfeits the episode, which is far worse than a weak strategy),
and bundling fastsim.

## We never play the opponents we grade against (2026-08-08)

Across **93 real ladder games** with a known opponent rating:

| opponent rating | games | our win% | mean margin |
|---|---|---|---|
| under 900 | 21 | **100.0** | +$39,272 |
| 900–1000 | 35 | 65.7 | +$7,105 |
| 1000–1100 | 29 | **37.9** | −$8,542 |
| 1100–1500 | 8 | **0.0** | −$25,828 |
| 1500+ | **0** | — | — |

**We have never played an opponent rated above 1,198.** Matchmaking pins us to
900–1200, so the top-30 route — the only opponent we now trust — is a matchup we
never actually face. Three consequences:

1. **The route gap is corroborated, not inverted.** Losing 0/8 at −$25,828 to
   merely 1100–1500 play extrapolates cleanly to 0/40 at −$40,600 against a
   top-30 route. That instrument is honest.
2. **Our rating is converged, not immature.** ~1020 is where our win rate crosses
   50%. The hope that rank 944 was mostly youth is dead; if anything the 37.9% at
   our own band says we drift down.
3. **The decision-relevant gap is −$8,542, not −$40,600.**

### The band-matched gate, and why it was discarded

Opponents built from the OPPONENT seat of our own 28 recorded games
(`route_mine.write_route_agent(..., replay_dir="episodes/ours")`; transcription
exact 6/6). A test was **pre-registered before running it**: calibrate against
the known ladder result, then back-test v17 — *if the gate reads v17 positive it
is the old instrument rescaled and must be discarded.*

| | band gate | | top-30 route | |
|---|---|---|---|---|
| | win% | margin | win% | margin |
| v15 | 31.7 | −$273 | 0.0 | −$38,547 |
| v17 | **31.7** | **+$1,721 (+1,994)** | 0.0 | −$37,130 |
| v18 | 35.8 | +$5,694 (+5,967) | 0.0 | −$35,081 |

**On margin it failed: v17 reads +$1,994 → the kill switch fired.** Calibration
confirms it — the gate reports −$273 where the ladder reports −$8,542, off by
$8,269. Two causes, both ours: the three band opponents were chosen as the
**strongest three** tapes rather than a representative sample, and **a tape
replayed off-seed plays worse than the live agent did**, so band-level tape
opponents are systematically flattered. Top-30 routes hid this because they
crush us regardless.

**On win rate it was correct** — v17 at 31.7% against v15's 31.7%, null,
matching the ladder. That is one confirmed point on a strength-biased
three-tape sample, not a validated instrument, and rescuing the gate on the one
metric that survived is precisely the post-hoc move the pre-registration existed
to block. Discarded.

**The durable finding: margin is the misleading metric and always was.** Every
instrument this project has trusted optimised margin or bank. The ladder pays
win rate. Grade on win rate.

## ES over the knob space against a mixed pool — overfit, not shipped (2026-08-07)

First run of `tune_cmaes.pool_fitness`: opponents `frozen_v15`, `frozen_v14`
and 12 real tapes, fitness = mean of win rates and tape bank share, 15
generations x popsize 10 on dev seeds 201-220. It converged and beat v15's
baseline 0.5825 -> **0.6657**.

Best knobs: melon 16 -> 14, wheat 23 -> 22, hires_per_turn 7 -> 8,
strawberry 39 -> 38 (cows 7, sheep 9, 3 quadrants unchanged).

It does not survive contact with anything it was not selected on:

| Measure | Result |
|---|---|
| fitness seeds 201–220 (selected on) | **70.0%** vs frozen v15 |
| unseen dev 261–300 | **48.8%** |
| holdout 31–50 | 57.5%, seat split $1,703 |
| 200 tape games, bank share | 0.4212 against v15's **0.4215** |

**The fitness breakdown showed it before the validation did**: vs frozen_v15
70.0%, vs frozen_v14 87.5%, tapes 0.422 — every point of gain came from the
head-to-head axis and the tape axis never moved. That is the v16 signature,
and it is what to look for in any future candidate.

Cause is the fitness sample: 20 seeds is 40 games per opponent, and 15
generations of selection on 40 games finds seed noise. NOTES already recorded
this for PPO — "20-game duels are too noisy to rank with; use the 40-game
holdout" — and the knob search inherited the same mistake.

### Rerun at 60 fitness seeds: the search never beats v15

Same searcher, same pool but 30 tapes, seeds 201–260 (261–300 kept unseen),
15 generations x popsize 10, ~35 s per evaluation. **v15 baselines at 0.5970
and the best candidate of the whole run scores 0.5445** — the search never
found anything better than the incumbent, and best-of-run stopped improving
after generation 2.

The best candidate (melon 15, wheat 22, cows 6, sheep 7, hires 5, buffer 14,
strawberry 37) is worse than v15 on **every** component:

| Component | v15 | best found |
|---|---|---|
| vs frozen_v15 | 0.500 | **0.467** |
| vs frozen_v14 | 0.858 | **0.742** |
| tape share (30 tapes) | 0.433 | **0.425** |

So the 20-seed run's 0.6657 was entirely seed noise, and **v15's knobs are a
local optimum of this objective**. The knob space is now exhausted with a
properly sized fitness sample, not just at fixed values.

Acceptance criteria were fixed in advance — fitness above baseline, ≥60% on
unseen dev, and a tape share strictly above v15's — and the run failed the
first one, so the rest were never reached. Nothing shipped.

## ⚠️ v16 is a regression, and every simulated gate said it was an improvement

**This is the most important finding in this file. Read it before trusting any
A/B in this repo.**

| | LB score | real games | win% | our bank | opp bank |
|---|---|---|---|---|---|
| v14 (`55311306`) | 947.0 | 37 | 51.4% | $112,951 | $113,306 |
| **v15 (`55316402`)** | **1017.8** | 32 | **62.5%** | $120,976 | **$111,946** |
| v16 (`55319646`) | 937.2 | 33 | 48.5% | $120,856 | $116,545 |

Opponent strength was comparable (median rating 953 vs 981), both started at
600, both played ~32 games.

**The mechanism fired exactly as designed and backfired.** Auditing our own 14
real replays per version (`episodes/ours`, fetched by submission id):

| | pens mean dist | animals lost | crops died | PASS/1k | productive/1k |
|---|---|---|---|---|---|
| v15 | 2.81 | 0.00 | 31.6 | 153 | 352 |
| v16 | **1.88** | 0.00 | **35.1** | **173** | 348 |

The herd did ring the shed. Doing so took the shed-adjacent ground the crops
needed, pushing them outward: **+11% crop deaths, +13% idling.**

### What the gates said, and why they were wrong

All three ranked v16 above v15:

| Gate | v15 | v16 | verdict |
|---|---|---|---|
| holdout 31–50 vs frozen v15 | — | 85.0% | v16 |
| tape gate, our mean | $102,133 | $106,649 | v16 |
| tape gate, **margin** (ours − theirs) | −$38,008 | −$34,532 | v16 |

Even the margin — the market-denial measure — pointed the wrong way. The
common cause is that **we own no opponent that behaves like the real field**:

- The holdout duel is our executor against our executor. Two of our variants
  split a shared market between two *similar* production profiles. The
  notebook's profile is different (42 strawberry / 12 melon against our 39/16),
  so prices move differently and a change that helps against ourselves can hurt
  against them.
- The tape gate is open-loop *and* mistuned: the tape's sell schedule was
  recorded against a different opponent shaping a different market.
- `field_proxy_v2` and `seb_proxy` are saturated at 100%.

**No submission was spent reverting.** The leaderboard scores our best *active*
submission and v15 holds 1017.8 (rank 944/2650, up from 994); re-uploading the
same code would only start a third agent at 600. The repo baseline is reverted
to v15 and `versions/frozen_v16.py` is kept as the rejected variant.

### The one thing this unlocks

We now have a **validation criterion for a simulated opponent that we have
never had**: a candidate opponent is faithful if its ranking of v14 / v15 / v16
reproduces the real one (v15 > v14 > v16). Every opponent we own fails it.
That test is the gate on any future opponent, and on any RL training partner.

## Their strategy is a schedule, not a policy (2026-08-07)

The last idea standing was that their constants are a *schedule* — buy land day
7, hold 42 strawberry tiles — and that a schedule assumes the state trajectory
it was tuned on. Ours differs, so copying the value alone would fail while
copying the *rule* might work. That predicts their decisions vary with cash,
tiles or prices at a given day.

`mine_decisions.py` measures it directly over 120 player-episodes / 3,600
player-days: the spread of each decision overall, once the day is known, and
once the day plus one state bucket is known.

| Decision | best key | sd all | sd\|day | sd\|day,key | explained |
|---|---|---|---|---|---|
| buy_wheat | unfed | 27.38 | 10.38 | 6.30 | **39.3%** |
| plant_MELON | free tiles | 2.86 | 0.56 | 0.35 | 36.3% |
| plant_WHEAT | free tiles | 3.97 | 1.35 | 0.86 | 36.1% |
| sell_WHEAT | shed wheat | 21.67 | 10.12 | 7.12 | 29.7% |
| buy_seed | free tiles | 7.17 | 2.06 | 1.55 | 24.7% |
| plant_STRAWBERRY | free tiles | 3.90 | 0.72 | 0.55 | 23.4% |
| buy_land | cash | 0.25 | 0.06 | 0.05 | 14.0% |
| **hire** | hands | 4.14 | 1.12 | 1.10 | **1.9%** |
| **sell_WOOL** | shed wool | 6.09 | 2.65 | 2.64 | **0.6%** |
| **buy_animal** | herd | 0.89 | 0.24 | 0.24 | **0.4%** |
| **sell_MELON** | shed melon | 10.60 | 3.39 | 3.39 | **0.2%** |
| **sell_STRAWBERRY** | shed straw | 15.04 | 3.04 | 3.13 | **−2.8%** |
| **sell_MILK** | price | 7.67 | 2.71 | 2.98 | **−9.9%** |

Two readings, and they close the question together.

**Day alone explains most of everything.** `sd all` collapses to `sd|day` on
every row — hire 4.14 → 1.12, sell_STRAWBERRY 15.04 → 3.04. Their strategy is
a day-indexed schedule, which is exactly the set of constants we have already
copied and rejected.

**Every decision that state *does* explain is one we already condition on, and
mechanically rather than strategically.** Feed-wheat sized to unfed animals is
`need_feed` in `market_orders`. Plantings clamped by free tiles is
`min(want, avail)` in `crop_plan`. Selling wheat by shed level is
`surplus = shed - buffer`. Seeds by queued plant jobs. There is no rule there
we do not have.

**Premium selling is not price-reactive at all** — 0.6%, 0.2%, −2.8%, −9.9%.
They sell on sight, which is what `policy.py` already does and what NOTES
already recorded when the price gate was removed. The gate has now been ruled
out from their side too, not just ours.

So there is no state-keyed value to select: the only situations their policy
responds to are inventory and tile availability, and our executor already
responds to both. `TablePolicy` was not built — the kill switch in the plan
fired, which is what it was for.

## Stage 4: their scheduler recovered, matched, and worth nothing (2026-08-07)

The productive-share gap (34.8% against 40.7%) was the last hypothesis
standing. Stage 4 was planned as a reactive reimplementation of the cohort's
routing, to serve as a better opponent. **That justification died** —
`tape_gate.py` plays their real recorded episodes, which no reimplementation
can improve on. So it was re-scoped to the question that was actually left:
*what does their scheduler order differently?*

**Method (`mine_schedule.py`).** A scheduler's ordering is latent — what a
unit walks *toward* is not in the action stream. But it has an observable
shadow: if FEED outranks WATER, animals get served earlier and more
completely. So measure, per demand type, the share met the same day and the
mean hour it was met. Definitions come from observations alone and are
identical on both sides.

| Demand | raised/ep ours | theirs | met% ours | theirs | mean hour ours | theirs |
|---|---|---|---|---|---|---|
| WATER | 1290 | 1400 | **73.2** | 65.5 | 11.6 | 12.6 |
| FEED | 352 | 351 | 89.6 | 91.0 | 10.9 | **6.9** |
| CARE | 352 | 351 | 82.5 | **92.8** | 12.2 | **8.1** |
| HARVEST | 819 | 870 | 29.2 | 29.5 | 12.7 | 13.8 |

**They clear the herd at dawn and give the rest of the day to crops.** We
interleave by distance, finish 17.5% of animal-days with no CARE, and water
*more* of our crops than they do.

### The engine bug in our own code, and why fixing it loses money

`main.py` gated the CARE job on `fed_today`. **The engine does not.** The
daily refresh tests `cared_today and fed_today` (`kaggriculture.py:806`) at
nightfall, so either order banks the bonus. Our gate serialised every CARE
behind the wheat pipeline — PICKUP at the shed, then a feeding walk — which is
exactly why our CARE landed at hour 12.2 against their 8.1.

Dropping the gate works, mechanically: **CARE met 82.5% → 88.8%, mean hour
12.2 → 9.7**, with watering untouched (73.2% → 73.0%). It closes most of the
distance to their 92.8% / 8.1.

It also **loses $2,464 of tape-gate mean** (106,649 → 104,185) and is 42.5%
head-to-head. Animal yield caps at `max_held = 6`, so the extra care displaces
watering and harvesting to bank a bonus that is frequently discarded — the
same shape as the fertiliser result, where doubling the approach to a cap you
already reach bought nothing.

A time-gated version (animal work outranks crop work before hour H, H ∈
{4,6,8,10,12}) scores 55.0/56.2/48.8/37.5/40.0 and barely moves the mechanism
at all (CARE 82.5% → 82.8%). Both deleted.

### What Stage 4 settles

Their ordering has now been recovered from data, reproduced in our executor,
and **verified to move the metric it targets** — and the bank does not follow.
So the productive-share gap is not a defect to be closed: their extra
productive actions are substantially absorbed by per-animal and per-crop
yield caps.

Three metrics have now failed the same way — PASS%, moves-per-productive, and
service completion. **A gap in an activity metric is not evidence of lost
money.** Only the tape gate has ever been right about that.

## The knob space is closed, and so is pre-positioning (2026-08-07)

Everything below was measured **on top of v16**, after the layout change moved
the farm's labour economics enough to justify re-opening settled questions
(self-play median $103,924 → $120,412). 40 both-seat games, dev 201–240,
against `versions/frozen_v16.py`. Nothing survived.

| Retested delta | vs v14 (earlier) | vs v16 (now) |
|---|---|---|
| cows 7 → 8 | 75.0% | 50.0% |
| sheep 9 → 6 | 32.5% | 22.5% |
| herd → 8/6 | 33.8% | 22.5% |
| strawberry 39 → 42 | 35.0% | 26.2% |
| melon 16 → 12 | 55.0% | 36.2% |
| wheat 23 → 31 | 42.5% | 62.5% (means equal — near no-op) |
| **4th quadrant** | 5.0% | **0.0%** (fifth rejection) |
| hand ramp → 14 | 8.8% | 1.2% |
| urgent watering | 2.5% | 0.0% |
| wheat on far tiles | — | 11.2% |
| CARE prio 2 → 1 / 0 | — | 53.8% / 50.0% (noise) |

**Cows 7 → 8 is now dead too.** It won 75%/66%/62% against v14 and v15 and
scores exactly 50.0% against v16 — the tighter pasture ring already bought
whatever the extra cow was buying. It was never shipped, which is the second
time that rule paid.

### Pre-positioning idle units: wins head-to-head, worth exactly nothing

NOTES recorded "pre-positioning toward pending work" as a dead knob, and it
is — R1+R2 claim every unit that has a job available, so nothing is pending.
The untested half is walking toward work that does not exist *yet*, which is
where 62% of our idling lives. Three targets, on top of v16:

| Park target | vs v16 |
|---|---|
| shed access | 63.8% |
| nearest animal | 70.0% → 68.8% on unseen seeds |
| tomorrow's watering | 50.0% |

Nearest-animal held up head-to-head across two seed ranges and is **exactly
neutral against real cohort tapes: mean $106,650 against v16's $106,649.**

The mechanism says why. It does not shorten trips — it lengthens them. Moves
per productive action went **1.37 → 1.54** while the productive share stayed
at 34.8%. All it does is relabel a PASS as a MOVE.

**So moves-per-productive is not a defect metric either**, for the same reason
PASS% is not. The cohort's 1.15 comes from having more productive work per
trip, not from walking less between the same jobs. Chasing the ratio directly
optimises the denominator.

Every losing knob here was **deleted rather than left behind a flag**, as the
fertiliser round established. The findings are the artefact; the code is not.

## Current: v16 — the herd rings the shed (2026-08-07)

`pasture_cap_before_land=11`. Layout, measured at day 18 as mean Manhattan
distance to the nearest shed-access tile, over 120 cohort player-episodes
against 8 of ours:

| | ours (v15) | cohort |
|---|---|---|
| PASTURE | 2.81 | **1.29** |
| WHEAT | 2.11 | 4.84 |
| STRAWBERRY | 5.47 | 4.47 |

**This is not a tile-ordering bug and no ordering knob can fix it.** v15
builds all 16 pens by day 2, when only NW is unlocked, so they can only spread
*away* from the shed — and a pen never moves again. Raising BUILD_PASTURE's
priority above PLANT changes nothing (52.5%, pasture distance still 2.81
exactly — the test was vacuous until the layout was re-measured).

Capping the pre-land build at 11 lets the last five pens ring the shed from
the quadrants bought later: **2.81 → 1.88, same 16 pens.** Animals are the
highest-frequency job on the farm — FEED and CARE daily, and FEED needs a
wheat PICKUP at the shed first — so every tile saved is paid twice a day.

| Comparison | Result |
|---|---|
| vs frozen v15, dev 201–240 | **95.0%** — $115,582 vs $112,786 |
| vs frozen v15, dev 261–300 (unseen) | **83.8%** — $112,826 vs $110,222 |
| vs frozen v15, **holdout 31–50** | **85.0%** — $113,696 vs $111,278, split $954 |
| vs frozen v14, **holdout 31–50** | **97.5%** — $114,964 vs $108,733 |
| vs NOTEBOOK / SEB proxy, holdout | **100% / 100%** ⛔ |
| vs 100 real cohort tapes | 0/200; mean $102,133 → **$106,649** |

Self-play median $103,924 → $120,412.

**Threshold-sensitive, not monotone**: cap 10 scores 0.0% and cap 15 scores
0.0%, while 11/12/13 win 83.8/85.0/71.2 on unseen seeds. A plateau with
cliffs on both sides, the same shape as `haul_threshold`.

### Copying their crop layout loses — and the reason is worth keeping

`wheat_far` (hand wheat the far end of the free list) reproduces the cohort's
crop layout almost exactly — wheat 2.11 → 5.33, strawberry 5.50 → 4.40
against their 4.84 / 4.47 — and **loses 2.5%**.

Because they don't grow their feed. The cohort *buys* ~760 wheat an episode,
so where their wheat sits costs them nothing; we grow ours, and near-shed
wheat is short-hauled. Their layout is right for their economy and wrong for
ours. Land near the shed is only worth what the job on it costs to reach.

## Previous: v15 — feed the animal that dies tonight, first (2026-08-07)

`urgent_feed_prio=-1`. An animal already at `consecutive_unfed == 1` escapes
in tonight's refresh (`kaggriculture.py:795`). v14 filed that FEED at prio 0,
level with a routine bonus-window watering, so the animal lost the race on
distance and starved. v15 gives it — and the wheat PICKUP that enables it —
priority over everything else.

| Comparison | Result |
|---|---|
| vs frozen v14, dev 201–240 | **85.0%** — $111,949 vs $109,556 |
| vs frozen v14, dev 261–300 (unseen) | **83.8%** — $111,052 vs $108,513 |
| vs frozen v14, **holdout 31–50** | **80.0%** — $108,238 vs $106,115, split $598 |
| vs NOTEBOOK proxy / SEB proxy, holdout | **100% / 100%** ⛔ |
| vs 100 real cohort tapes | still 0/200; mean $99,699 → **$102,133** |

**Animal losses go 1.50/episode → 0.00.** Crop deaths are unchanged (31.25 →
32.42) — the point is that this only re-orders work that already exists, and
every previous attempt to close a gap by *creating* work lost money.

**The same urgency applied to watering loses 2.5%** ($103,907 vs $115,788) and
was rejected: rescuing a dying tile drags a unit across the farm and displaces
a bonus-window watering worth more than the tile. Both halves looked equally
obvious; only one is real, which is why `urgent_feed_prio` and
`urgent_water_prio` are separate knobs.

### Everything else the top-25 does, tested alone and rejected

40 both-seat games on dev 201–240 against frozen v14:

| Delta (v14 → cohort value) | Win % |
|---|---|
| strawberry 39 → 42 | 35.0% (tiles saturate ~40; near no-op) |
| melon 16 → 12 | 55.0% |
| wheat 23 → 31 | 42.5% |
| sheep 9 → 6 | 32.5% |
| cows 7 → 8 | 75.0% (see below) |
| herd → 8 cows / 6 sheep | 33.8% |
| **4th quadrant** | **5.0%** |
| land day 3 → 7 | 5.0% |
| hand ramp → 14 | 8.8% |
| rank-1's whole build | 8.8% |

**Cows 7 → 8 is the near-miss worth remembering.** On top of v15 it wins 66.2%
(dev 201–240) and 62.5% (unseen 261–300) head-to-head, and is neutral to
negative on the tapes (mean $99,864 vs $102,133, median down $1,843). A herd
sweep around it (cows 8–12 × sheep 8–10) peaks at exactly 8/9 and falls away
on both sides, so it is a narrow optimum rather than a trend. Rejected under
the standing rule that head-to-head against our own lineage is the signal that
misled v11.

### The wheat mirage, recorded so nobody re-runs it

Gross wheat "revenue" looked like a $27k lever: the cohort sells 780 units an
episode at ~$40 against our 146, and wheat's glut penalty is logarithmic
(`above_target 0.20`) so its price *rises* all season, 27 → 52. It is a wash.
They also **buy** 760 units for feed, netting +$998. Rank 1 nets −$13,163 on
wheat. Growing feed wheat rather than churning it is already the better play.


*Engine: kaggle-environments 1.32.4, source at
`/opt/anaconda3/lib/python3.13/site-packages/kaggle_environments/envs/kaggriculture/kaggriculture.py`.
Packaged README/AGENTS.md are byte-identical to the competition download — docs describe this exact engine.*

## Resolved rule ambiguities (verified in source)

| Question | Answer | Source |
|---|---|---|
| Where does SELL draw from? | **Shed only** — unit inventories are ignored (`kaggriculture.py:630-634`) | verified |
| Where does FEED get wheat? | **Acting unit's carried inventory only**, not the shed (`kaggriculture.py:482-490`) | verified |
| First shop unlock day | **Day 3**, then every 3 days (`next_day % 3 == 0`); all 8 shops active by day 24 (`kaggriculture.py:862-868`) | investigator |
| `hands` list arity | Flexible: shorter → extra hands PASS; longer → extras ignored (`kaggriculture.py:914-916`) | investigator |
| MARKET_PARAMS vs README table | **Exact match**, all 9 resources (`kaggriculture.py:41-51`) | investigator |

**Logistics implications:**
- Harvested produce must reach the shed before it can be sold → hauling routes matter. End-of-day auto-drop deposits everything, so worst case produce sells the next day.
- Feeding requires `PICKUP WHEAT n` at the shed, then a feeding walk. Plan animal layout around shed access (shed-adjacent tiles: (4,4),(5,4),(4,5),(5,5)).
- Shed cap (100, overflow silently discarded) + sell-from-shed-only → sell down continuously, every turn if needed (10 orders/turn, any quantity each).

## Economic model (reproduces engine price table exactly)

Scripts: `market.py`, `econ.py` in session scratchpad.

> **⚠️ Regime check (measured 2026-08-05, v2).** Everything below describes the
> *glut* regime — what happens if you produce at scale. Our agent never gets
> there. Measured end-of-season inventories sit **below `I0`** for every premium
> good (WOOL I0−354 → **$250**, above its $200 base; MILK $285; MELON $283):
> town demand outruns our production and prices **rise** all season. We are
> production-constrained, not market-constrained, so "pace sales against town
> drain" is solving a problem we don't have — sell everything on sight. Only
> FERTILIZER glutted (+321 → $36), as predicted. Re-read this section only if a
> real opponent starts flooding the market. See `versions/VERSIONS.md`.

### Price regimes — dump revenue from I0 (cumulative $ / avg $ per unit)

| Product | Base | 50u | 100u | 200u | Floors at |
|---|---|---|---|---|---|
| Egg | 50 | 2,244/$45 | 4,371/$44 | 8,510/$43 | never |
| Wheat | 25 | 1,127/$23 | 2,193/$22 | 4,293/$21 | never |
| Melon | 250 | 12,098/$242 | 21,721/$217 | 26,527/$133 | 159 |
| Tomato | 60 | 2,411/$48 | 4,318/$43 | 7,221/$36 | 530 |
| Carrot | 35 | 1,482/$30 | 2,738/$27 | 4,832/$24 | 843 |
| Wool | 200 | 7,655/$153 | 7,969/$80 | 8,069/$40 | **60** |
| Milk | 160 | 5,430/$109 | 6,205/$62 | 6,305/$32 | **77** |
| Strawberry | 120 | 3,648/$73 | 3,847/$38 | 3,947/$20 | **63** |

Premium goods (wool/milk/strawberry/melon) crash to the $1 floor fast — pace sales against town drain. Eggs and wheat never floor (log above-curve): the scalable lines.

### Season town drain (sustainable sell volume, expected values)

Shops unlock d3..d24, ~16.5 expected active days each; town center = 134/product.

| Product | Season drain | Drain × base |
|---|---|---|
| Milk | 431 | $68,960 |
| Wool | 332 | $66,400 |
| Strawberry | 530 | $63,600 |
| Melon | 134 (town center only — **no shop demand**) | $33,500 |
| Tomato | 332 | $19,920 |
| Egg | 332 | $16,600 |
| Wheat | 629 | $15,725 |
| Carrot | 431 | $15,085 |
| Fertilizer | **0 — nothing consumes it; sell early, price never recovers** | — |

Drain is shared with the opponent. Opponent farm + market inventory are public → watch what they saturate, pivot.

### Production lines

| Line | $/action @ base | Note |
|---|---|---|
| Sheep + daily CARE | $110 | 4× base rate; ~10 sheep saturate the whole wool market |
| Melon | $109 | best crop, but demand-capped ~134/season (~22 tiles/season) |
| Cow + daily CARE | $97 | 3× base rate; ~13 cows saturate milk |
| Goose + CARE | $50 | 2× rate; **uncapped** — the volume base |
| Carrot | $14 | filler |
| Wheat | $13 | grow for feed, not for profit |

CARE banks +1/fed-and-cared day, paid on next production — the highest-leverage action for cows/sheep.

### Labor & feed

- Hands: fib pricing, resets daily. ≤13 hands ≈ <$10/action (day cost $609, 336 actions/day). Steep cliff after ~16.
- Wheat feed tax: buying 500 wheat costs ~$20k and drives price $25→$47 (also inflates opponent's wheat sells). Grow feed wheat.
- Land $1k/$2k/$4k on $3k start. NE first (first daily hire spawns at locked (5,4)).

### Key gotchas

- Seed starts `consecutive_unwatered=1` → **water the same day you plant** or it weeds overnight.
- New animal starts `consecutive_unfed=0` → survives day 1 unfed.
- Watering only *needed* every other day for survival; daily watering only pays inside bonus window (`ceil(max_yield_day/2)` onward).
- Tomato/strawberry cap at 4 scheduled yields, then decay to weed.
- Buy-then-sell nets exactly $0 — no arbitrage.

## Baselines (720-step local run)

- `starter`: **$3,508** final (+$508). PASSes 671/720 turns, farms one carrot patch. Trivial to beat.
- `random`: $0 (spends itself broke).
- Replay: `replay.json` in session scratchpad.

## Agent — see `versions/VERSIONS.md` for the full changelog

**Current: v10 — learned strategic head (PPO).** Submitted 2026-08-06, id
`55303794`. Beats v9 **32/40 (80%)** on untouched holdout seeds 31–50.

**Submission is a BUNDLE, not a bare file.** v13 is a pure heuristic, so it
is two files:
```
tar -czf submission.tar.gz main.py policy.py
```
Verified identical on seed 31 with and without `policy_learned.py`
(121555/121700, zero ERROR statuses): `_build_policy` only imports it inside
the `weights.npz` branch, and v13 ships no weights. Shipping it anyway is
324 dead lines and one more file for Kaggle's loader to trip over.

Only if a *learned* head ever ships again:
```
tar -czf submission.tar.gz main.py policy.py policy_learned.py weights.npz
```
with `weights.npz` copied from `versions/weights_vNN.npz` — the repo keeps
no `weights.npz`, so the byte-identical stream tests still guard v8.

**What the network learned is seven integers**, three of which differ from v9:
`wheat_tiles` 30→**10**, `sheep_target` 6→**9**, `land_quads` 3→**2**. The other
four match the hand-tuned values.

**Two Kaggle-loader traps, both invisible to a green test suite.** Every test
imports `main` and asks for `.agent` by name; Kaggle's loader does neither.
1. It execs the source with **no `__file__`** — referencing it forfeits the episode.
2. It takes the **last callable** in the module. A helper defined after `agent()`
   gets called with `(obs, config)` instead.
Guarded by `test_policy.py::test_kaggle_loader_resolves_agent_not_a_helper`,
which uses the engine's own `get_last_callable`. **Always smoke-test a
submission by extracting the actual tarball and running it through
`env.run(['main.py', ...])`** — not via importlib.

**Training was not convergent.** Only 3 of 16 duels passed the gate and the
final checkpoint scored 8% on holdout — selecting by recency would have shipped
a large regression. Training-seed ranking also failed to survive holdout (the
checkpoint that led on training seeds came last). 20-game duels are too noisy to
rank with; use the 40-game holdout. Full curve in `versions/VERSIONS.md`.

**Next step, well-motivated by the above:** the entire learned policy is seven
integers, so **CMA-ES over `HeuristicPolicy`'s constructor args** searches the
same space far more cheaply than PPO did. Infra is ready — `rollout.duel`
(631 games/min) as fitness, `fastsim` verified against the engine.

**Previous: v8.** Beat v7 **20–0 on holdout** ($99.2k vs $84.0k). Three
quadrants, cows 8 / sheep 6, 28 melon tiles, hiring ramp 4→12.

⚠️ **Do not compare versions using the vs-`starter` score.** v8 scores *lower*
than v7 solo ($145.3k vs $157.0k) while beating it 20–0 head-to-head: more
melon throughput crashes the price further when nobody contests it. Solo scores
also are not comparable to the $156k top-quartile figure, which comes from
agents playing each other. Head-to-head, both seats, holdout seeds — always.

**The engine is the source of truth, not the docs** (confirmed by organizers in
discussion #732450; the data bundle still shipped the old docs afterwards). The
one discrepancy that cost us: melon's documented `max_yield_day = 12` is not
when yield stops rising — it caps at **age 10**, so harvesting at 12 burned two
dead tile-days per cycle. `CROPS` now separates `cap` (harvest age) from `myd`
(watering window).

**Never PLANT at hour 23** — a seed starts at `consecutive_unwatered = 1` and
the end-of-day refresh runs on that same step, so it is weeded before it can be
watered. This was 7.5% of all plantings and nearly every crop death; fixing it
was worth +8.6%. Local harness now scans *every* step for `ERROR` status: the
interpreter force-sets `DONE` on the final step, so a crashed agent otherwise
looks exactly like a bad strategy.

**Routing was the bottleneck, and fixing it changed what strategy is
affordable.** Productive-action share went 18% → **34%** (top agents ~39%) via
two rules: finish every job on the tile you already stand on, and match jobs to
their nearest free unit globally instead of letting units pick in index order.

**The lesson worth keeping:** land lost 10/10 under v4's routing and wins 10/10
under v5's — *same purchase, opposite verdict*. Resource conclusions are only
valid for the logistics that existed when they were measured. Strawberry,
retested on the fixed routing, still loses 0–20; melon suits our farm better.
Full ablation tables in `versions/VERSIONS.md`.

**Methodology warning:** solo scores vs `starter` are misleading — it barely
trades, leaving the whole shared market free. The herd retune looked like +$5k
solo and was **noise** under competition. Always confirm with head-to-head
duels in both seat orders.

## Agent v1 (superseded, `versions/main_v1.py`)

Stateless greedy job-assignment agent + `run_match.py` harness. Strategy: 10 geese / 8 sheep / 8 cows with daily CARE, wheat grown for feed (acreage = 2 + herd size), 10 melon tiles on far land, fertilizer sold on sight, premium sales price-gated at 55% of base (self-paces to town drain), ≤13 hands, build-all-pens-upfront, feed-money reserve of $40/animal before any animal purchase.

**Results (720 steps, seeds 1–6):** vs `starter` 56k–74k final bank, all wins (~16–21× its profit). Self-play both sides 46k–62k, near-symmetric, sides trade wins — mirror-fair. Self-play totals run ~15k below solo: shared town drain split between players, as the econ model predicts.

**Tuning findings (measured, 3 seeds each):**
- Build-on-demand pens < build-all-upfront: crops squatting near-shed tiles delay herd placement; herd beats melons.
- Feed starvation was the big leak: animal buys drained cash to ~$25, feed buys then failed → base-1 production, voided care bonuses, goose escapes (14 bought for 10 pens). Feed reserve fixed it.
- Front-loading wheat acreage (4+2×herd) destabilized self-play — reverted.
- Seed-to-seed noise is ±8k; differences below that are not signal. Use ≥5 seeds for future A/Bs.

**Known v1 limits (upgrade paths):** no opponent modeling (public farm + market inventory unused); no tomato/strawberry lines; hires fixed at 13 (no late-season taper); melon second wave partially unrealized.

## Phase 2 infrastructure (branch merged 2026-08-06)

| Module | What it does | Verified by |
|---|---|---|
| `fastsim.py` | Full engine reimplementation | 20/20-seed exact equivalence gate; 3.9x faster |
| `rollout.py` | Parallel duels, both seat orders + per-seat split | 631 games/min; seat attribution hand-checked against `fastsim.run_episode` |
| `policy.py` | `HeuristicPolicy` — strategic knobs behind an interface | byte-identical streams vs v8 |
| `policy_learned.py` | `LearnedPolicy` — numpy MLP over 7 knob heads, **no torch** | AST import guard |
| `features.py` | 32-dim feature vector, `FIELD_INDEX` | differential tests |
| `collector.py` | Parallel self-play trajectories | per-day/per-farm pairing verified |
| `ppo.py` | torch actor-critic + clipped PPO (**training only**) | torch/numpy agreement 1.9e-06 post-training |
| `train.py` | Training loop, frozen opponent pool, checkpoints | resume produces zero duplicate seeds |

**Seed discipline:** 1–30 burned (tuning + equivalence gate). **31–50 reserved
as ship-gate holdout — never train or tune on them.** 101–110 are the
in-training duel seeds. Training draws ≥1000.

**Seat bias:** the engine draws weeds for both players from one shared RNG walked
in player order, and training is seat-0-only — so a seat artifact was plausible.
Measured absent: every gate candidate split near-evenly (ckpt_120: 16/16).

## Phase 3: what the official replays actually say (measured 2026-08-07)

Source: `episodes/kaggriculture-episodes-2026-08-04.zip` — 756 episodes,
485 MB compressed, **21.5 GB uncompressed**. Never extract it; stream ZIP
members. Mined output: `runs/strategy_mine_v1.json` (40 episodes / 80
player-episodes).

**We are far behind the field.** Final-bank distribution over 120 sampled
player-episodes: median **$132,311**, p75 $143,976, p90 $154,965, p95
**$156,987**, max $163,480. v8 self-play sits at ~$99k. This gap is the
whole reason Phase 3 exists.

**The field is one shared public notebook.** Across 80 player-episodes there
are **2 distinct opening farmer-op signatures, one holding 98.75%**.
Per-episode mirror rate (both seats submitting identical actions) runs
0.85–1.00 across 12 distinct team names. Consequence: *"top 5% by final
bank" selects the luckiest seeds of a single policy, not the best
strategies* — and de-duplicating by action fingerprint cannot collapse them,
because different seeds produce different tapes. Read the strategy off the
tapes instead of cloning a network onto it.

**Replay format trap — actions are stored one index later than the state
that produced them.** `steps[i]["observation"]` is the state *after*
`steps[i]["action"]` ran, so the action a state produced sits at `i+1`.
Same-index pairing scores **(28351, 28357)** against a recorded
**(133412, 140297)**; the shift gives **(133156, 140120)**. This is silent:
it inflates held-out action accuracy while producing a policy that cannot
act. Legal-candidate coverage of teacher actions went 59.8% → **99.1%**
(unit) and 64.9% → **100%** (market) once corrected. Guarded by
`tests/test_replay_alignment_archive.py`, verified to go red when
re-injected.

**Exact tape reproduction is impossible** — archives are engine **1.32.3**,
we run **1.32.4**. Drift over 40 aligned tapes: median 0.32%, p75 1.48%,
p90 2.16%, tail to 16%. `TapeValidation.within()` is a per-tape *filter*
(1% keeps 68%, 3% keeps 97%), never a pass/fail on alignment.

**`fastsim` is confirmed against the real engine out-of-distribution.** Both
return exactly (28351, 28357) on a replay tape — an action distribution
nothing like our own agent's. The 20/20 equivalence gate only ever saw our
behaviour; this is independent evidence.

### What the field notebook does, beside us

| Knob | Field (median, IQR≈0) | v8 | v10 |
|---|---|---|---|
| Melon tiles | 21 | 28 | 28 |
| **Strawberry tiles** | **44** | **0** | **0** |
| Wheat tiles | 66 | 30 | 10 |
| Carrot / tomato | 0 / 0 | 0 / 0 | 0 / 0 |
| Cows / sheep / geese | 8 / 6 / 0 | 8 / 6 / 0 | 8 / 9 / 0 |
| Land quadrants | 3 (bought day 7, day 10) | 3 (day 3) | 2 |
| Hands | 4 → 12 by day 9 | 4 → 12 by day 9 | same |
| Wheat sold | **795 units/episode** | feed only | feed only |
| Strawberry sold | 221 | 0 | 0 |

**Strawberry is the headline — and it reversed completely.** We rejected it
("still loses 0–20; melon suits our farm better"), but that verdict was
measured under v5 routing, exactly like land losing 10/10 before winning
10/10 one version later. Re-tested, it is the single biggest lever we have.

### v11 = strawberry 40 / melon 12 — ship gate PASSED 2026-08-07

Ablations vs **v10** (`versions/weights_v10.npz`), 120 both-seat games on dev
seeds 201–260, each delta applied **alone** on top of v8:

| Delta | Win % | Mean bank |
|---|---|---|
| v8 baseline | 25.8% | $74,206 |
| **strawberry 22** | **70.8%** | $88,536 |
| **strawberry 44** | **65.0%** | $89,800 |
| melon 21 | 54.2% | $78,439 |
| wheat 66 | 21.7% | $75,941 |
| land day 7 | **0.0%** | $70,978 |

Only strawberry passed. Copying the field's *other* constants would have
lost — `wheat_tiles=66` and buying land on day 7 are both actively bad for
us. This is why deltas are ablated one at a time and never as a bundle.

Tile-allocation sweep (same seeds) then showed melon must **shrink**, the
opposite of the old conclusion — and that melon 0 is catastrophic, so it is
a narrow optimum, not a monotone trend:

| | melon 0 | melon 7 | melon 12 | melon 14 | melon 21 | melon 28 |
|---|---|---|---|---|---|---|
| straw 22 | — | — | — | 92.5% | 72.5% | 70.8% |
| straw 28 | 0.0% | 33.3% | — | 94.2% | 90.8% | 65.0% |
| straw 40 | 0.0% | 43.3% | — | **100%** | — | — |
| straw 46 | 0.0% | 41.7% | — | 100%* | — | — |

*straw 46 is identical to straw 40 — tiles saturate around 40.

**Generalisation checked, then the gate.** 100% on tuning seeds is exactly
the overfitting signature NOTES warns about, so it was validated twice:

| Seeds | Games | s40_m12 | s40_m14 |
|---|---|---|---|
| 261–300 (unseen dev) | 80 | **100%** | 95.0% |
| **31–50 (untouched holdout)** | 40 | **100%**, $103,694 vs $92,384 | 95.0%, $101,347 |

Seat split on holdout 1.3% (s40_m12) and 0.2% (s40_m14) — no seat artifact.
Bundle verified by extracting the tarball and running it through
`env.run(['main.py', ...])`, zero ERROR statuses on every step of three
holdout seeds; the ERROR scan was itself verified to go red on an agent
that raises.

**v11 ships as a pure heuristic — no `weights.npz`.** The bundle is
`main.py + policy.py + policy_learned.py`. `HeuristicPolicy`'s constructor
defaults stay pinned to v8 so `test_policy.py` keeps proving the refactor
reproduces v8 byte-for-byte; the v11 knobs live in `main._build_policy()`.

### Where v11 actually stands, and where the rest of the gap is

**Compare like with like.** "100% vs v10" flatters us — v10 is our own
lineage. The field's $132k is a *mirror match*, so the comparable number is
our self-play bank, seeds 31–50, 40 player-episodes:

| | median | mean | vs field median |
|---|---|---|---|
| Field (official replays) | $132,311 | — | — |
| **v11 self-play** | **$112,635** | $111,991 | **−14.9%** |
| v8 self-play | $84,296 | $80,691 | −36.3% |

v11 closed roughly **half** the gap. About $20k remains.

**Tile allocation is already solved — we independently rediscovered the
field's own answer.** Measuring *standing* tiles (not plantings) from replay
observations: field peaks at strawberry **40**, melon **11**. v11's sweep
landed on strawberry 40, melon 12 from scratch.

> ⚠️ `strategy_mine`'s `crop_tile_counts` counts **PLANT actions** (flow),
> not simultaneous tiles (stock) — crops get replanted, and wheat caps at 4
> days. The field's "66 wheat" is 66 *plantings*, about 31 standing tiles.
> Do not map those numbers onto `wheat_tiles`/`melon_tiles` knobs, which are
> stock targets. The `wheat 66` ablation above tested the wrong quantity.

**The remaining gap is idle labour, not strategy.** Productive-action share
(non-PASS, non-move), field vs v11:

| | productive | moving | **PASS** |
|---|---|---|---|
| Field | 38.9% | 56.0% | **5.1%** |
| v11 | 33.9% | 48.4% | **17.7%** |

We idle **3.5× more**. Roughly 12.6% of every unit-action we issue is a
wasted PASS: we have more hands than jobs, while the field keeps its hands
walking toward the next task. Closing this is the highest-value remaining
work, and it is an **executor** change (job assignment / pre-positioning in
`main.py`), not a knob.

**Knob fixes for the idle surplus were tested and all failed** (80 both-seat
games each, dev seeds 201–240, against v11):

| Config | Win % |
|---|---|
| 4th land quadrant | **0.0%** |
| 4th quadrant + strawberry 46 | 0.0% |
| 4th quadrant + melon 20 | 0.0% |
| hand ramp → 8 | 0.0% |
| hand ramp → 16 | 50.0% (byte-identical to v11 — 12 hands is capped elsewhere) |

The 4th quadrant **still** loses even with strawberry, so that rejection
survives the capability change that reversed strawberry. Wheat timing is
also already optimal: `wheat_plant_until` ∈ {10, 14, 18} and
`wheat_tiles` ∈ {0, 15} all lose to v11's 24/30.

**v11's own mechanics are clean** — it does not share the field's leaks:
0% wasted market orders (field 16.9%), 0 hour-23 plantings, shed peaks at
97/100 and never caps.

### ⚠️ v11 loses to the field. Never rank a version against our own lineage.

Built a **field-proxy** opponent — `HeuristicPolicy` with the field's
*measured standing tiles* (strawberry 40, melon 11, wheat 31, cows 8, sheep
6, 3 quadrants, land day 7) — and duelled our whole lineage against it,
both seats:

| Agent | vs field-proxy (holdout 31–50) | vs field-proxy (dev 261–300) ⛔ |
|---|---|---|
| v8 | 0.0% | 0.0% |
| v10 | 0.0% | 0.0% |
| **v11** | **5.0%** | **2.5%** |
| **v12** | **85.0%** | **85.0%** |

**v11 beat v10 on 100% of holdout games and still loses to the field.** Our
whole ranking ladder was measuring the wrong thing. The proxy is if anything
*optimistic* about us: it runs in our executor, and the field's real
productive-action share (38.9%) beats ours (33.9%).

**⛔ REVOKED 2026-08-08 — `field_proxy_v2` is INVERTED by ~$52k. Beating it
is evidence of nothing; v15 wins 100% here and loses 0/40 to a real route.
Use `ablate.py` against a transcribed route instead. See the instrument
audit at the top of this file.**

~~Add a field-proxy duel to every future gate.~~ Beating the previous
version is necessary and nowhere near sufficient.

## ⚠️ The idling is mostly correct. Stop trying to fill it. (2026-08-07)

v14 idles **15.9%** of unit-actions. Instrumented breakdown of why:

| Cause | Share of PASSes |
|---|---|
| **no job existed at all** | **62.2%** |
| FEED pending, unit carries no wheat | ~21% |
| PLANT job queued, seeds not bought yet | ~18% |
| PLACE pending, unit carries no animal | 6.8% |

**Every attempt to convert idle time into work has lost money**, across six
independent levers now:

| Lever | Result vs frozen v13 |
|---|---|
| Fertilise crops (6 variants) | 0/80, best $81,390 vs $108,661 |
| Seed buffer 2 / 5 / 10 | 3.8% / 2.5% / **0.0%** — monotonic |
| Carrier sizing to shortfall | no-op (`ceil(16/8)` = the old hardcoded 2) |
| 4 carriers × 4 wheat | PASS 18.2% → 17.9%, bank down |
| 4th land quadrant | 0.0% (three separate regimes) |
| Hand ceiling 8 / 14 / 16 / 20 | 17.5% / 40% / 0% / 0% (bankrupt) |
| **Mid-season hauling ≥8** | **88.8% — the one that won** |

The farm is **capital- and tile-constrained, not labour-constrained.** Idle
hands are cheap; everything that would occupy them (seeds, fertilizer, land,
more hands) costs cash the early game needs more. The seed buffer is the
cleanest demonstration: it provably removes the 18% seed-blocked idling and
still loses, because $80–100 per seed bought a turn early starves the animal
and hire ramp.

**Do not treat PASS% as a defect metric.** It is a symptom of a farm that is
correctly sized to its capital. The field idles 5.1% because it runs a bigger
operation, not because its scheduler is better.

## We are not losing to waste either (2026-08-07)

Built `audit.py` (counters over `(obs, action)` streams) and `diff_field.py`,
and compared v13 against the field's **recorded archive episodes** — not
re-simulated tapes, which desynchronise against a novel opponent and would
report our replay artefact as their waste.

**The field wastes MORE than us on nearly every counter, and wins by 27%.**
Per 1,000 unit-actions, 15 v13 episodes vs 30 field player-episodes:

| Counter | v13 | field |
|---|---|---|
| wasted market orders | **0.03** | 24.23 |
| partial market orders | **0.00** | 7.56 |
| unsold value at end | **0.01** | 5.34 |
| shed at cap (overflow risk) | **0.02** | 1.55 |
| hour-23 plantings | **0.00** | 0.81 |
| care voided | **0.00** | 0.29 |
| crops died unwatered | 4.42 | 4.44 |
| seeds left unplanted | 0.55 | 0.44 |
| **PASS** | **180.11** | **50.89** |
| **productive** | **348.02** | **388.72** |
| market orders issued | 71.08 | **144.17** |

We are the tidier agent by a wide margin and lose anyway. **"No wasted
effort" is already true of v13 and is not where the money is** — the field
is simply *busier*, issuing twice the market orders and idling a third as
much. Optimising our waste further cannot close a gap we are already
winning on.

### Action-mix gaps (ours − field, percentage points of all unit-actions)

`PASS +12.92` · `SOUTH −4.45` · `EAST −4.06` · `PICKUP −2.98` ·
**`FERTILIZE −1.46`** · `DROP −0.93`

### Fertilizer: the best-looking lead of the session, and it fails

We `FERTILIZE` **0.00%** of the time; the field does 1.46%. We
`COLLECT_FERTILIZER` at the same rate they do (4.61% vs 4.33%) and sell
every unit. The engine makes this look decisive — `bonus = 2 if fertilized
else 1` when watering (`kaggriculture.py:386`) and `+2 vs +1` on the daily
refresh for ongoing crops (`:777`), for one unit covering three days.

**Tested six variants; all lose 0/80 against frozen v13.** Bank vs v13's
$108,661:

| Variant | Bank |
|---|---|
| prio-2 jobs + dedicated fetch trips, reserve 20 / 50 / 100 | 64,226 / 60,435 / 60,196 |
| prio-4 opportunistic, no fetch, reserve 0 / 5 / 10 | **81,390** / 71,730 / 69,164 |

Two distinct failures, both instructive:
1. **`fertilizer_reserve` is a trap.** Damage scaled monotonically with it
   because the **shed caps at 100** — reserving fertilizer there keeps the
   shed full and every other deposit is silently discarded. Never hold
   inventory in the shed.
2. **Even at reserve 0 it loses $27k.** Fertilizer revenue (~676 units per
   episode) exceeds the yield gain, because the doubling mostly races toward
   a `max_yield` cap (melon 6, strawberry 4) that daily watering already
   reaches. Doubling the rate of approach to a cap you already hit is worth
   little.

Code deleted rather than left behind a flag. Finding kept.

### What this means for where to look next

Three executor hypotheses have now been measured and killed:

| Hypothesis | Verdict |
|---|---|
| Strategy knobs | Field's own knobs on our executor: $98,326 vs $133,969 |
| Job assignment | Greedy R2 is **0.14–0.15%** from optimal (Hungarian) |
| Target thrash | Of abandonments, 22% handoffs, 47–77% job vanished; true waste 30% / **0%** |
| Waste generally | We are cleaner than the field on 8 of 9 counters |

What survives: **we idle 18% of unit-actions where the field idles 5%**, and
64% of our idling is "no job existed at all". The farm generates too little
work for the labour it hires — and the fertilizer result shows that simply
inventing more work is not automatically profitable. The next candidate is
therefore *what kind* of work: the field's `PICKUP` at 4.6% against our
1.6%, and its `DROP` at 1.1% against our 0.2%, i.e. hauling. NOTES already
records mid-season hauling as net-negative, measured under the old routing —
that verdict is now the last untested one on the list.

## Current: v14 — v13 + mid-season hauling (2026-08-07)

**Submitted 2026-08-07, id `55311306`.** Bundle `main.py + policy.py`, 11.8 KB.

`haul_threshold=8`: a unit carrying 8+ units of produce walks it to the shed
mid-season, instead of holding it for the end-of-day auto-drop.

**"Mid-season hauling is net-negative" was measured under the old routing and
is now false** — the third verdict to reverse this way, after strawberry
(0–20 → our biggest lever) and land (10/10 losses → 10/10 wins). It is
**threshold-sensitive, not monotone**, which is why the original test missed
it: `>=2`, `>=4`, `>=6` all still lose; `>=8` wins; `>=10`, `>=12` are neutral.

| Comparison | Result |
|---|---|
| vs frozen v13, dev 201–240 | **88.8%** — $112,812 vs $109,243 |
| vs frozen v13, dev 261–300 (unseen) | **82.5%** — $109,004 vs $105,875 |
| vs frozen v13, **holdout 31–50** | **85.0%** — $106,569 vs $103,630, seat split 0.9% |
| vs `field_proxy`, holdout | **100%** — $118,446 vs $107,317 ⛔ |
| vs **real field tapes** | still 0/28, but our median rises **$107,456 → $112,251** |

Waste is equal or better on every Class A counter: crop deaths 32.2 → 31.2,
animals lost 2.7 → 1.8, PASS 18.0% → 16.0%, hour-23 plantings 0.

**On the tape gate.** Win count stayed 0/28 because we remain ~19% behind in
absolute bank; that metric has no resolution at this deficit. The
field-measured *median* improving by $4,795 is the real signal, and it is
evidence against the field rather than against our own lineage.

## Previous: v13 — CMA-ES optimised against the field (2026-08-07)

```
strawberry 39, melon 16, wheat 23, cows 7, sheep 9,
3 quadrants, hires_per_turn 7, wheat_buffer_mult 1.3
```

**Submitted 2026-08-06, id `55308306`**, bundle `main.py + policy.py` (11.1 KB).
Prior best public score: **878.5** (v10). Standing before this submission:
**rank 994 / 2586**.

`runs/cmaes_v3`. Same searcher as v12, one change that mattered: **fitness
is scored against `field_proxy.py`, not against our own incumbent.**
> ⛔ **2026-08-08: that opponent is INVERTED by ~$52k, so v13 was selected
> against a weaker-than-real opponent. The knobs it found are not validated.**
Selected on dev seeds 201–240 and 261–300; holdout confirmatory only.

| Opponent (holdout 31–50, both seats) | v13 | v12 |
|---|---|---|
| **field-proxy** | **100%** (40/40), $118,203 vs $108,109 | 85% ⛔ |
| v12 | 60.0%, $108,040 vs $106,943 | — |
| v10 | 100%, $101,105 vs $78,389 | 100% |

Seat split 0.5%. Bundle clean through the real Kaggle loader.

**Opponent-specific overfitting is real and was visible in the candidates.**
Two siblings beat the field-proxy 97.5% and 88.8% but *lost to v12* (9.0%,
13.8%). v13 was chosen because it is the only candidate strong against both.
**Screen every candidate against at least two different opponents** — a
single-opponent win rate does not distinguish a better agent from one
specialised to that opponent.

Note the optimum genuinely moves with the opponent: against v11 the search
wanted strawberry 46 / melon 12; against the field it wants strawberry 39 /
melon 16.

### ⚠️ Do not read "100% vs field-proxy" as "we beat the field"

The proxy carries the field's **strategy** but runs on **our executor**, and
our executor is the worse one: productive-action share 34.9% against the
field's 38.9%, PASS 18.2% against its 5.1%. So the proxy is a *weaker*
opponent than the real notebook, and beating it does not settle the
question.

The mirror-match comparison is the pessimistic — and probably more honest —
read of absolute strength, because both sides share an executor there:

| Self-play median, seeds 31–50 | |
|---|---|
| Field (official replays) | **$132,311** |
| v13 | $107,226 (**−19.0%**) |
| v11 | $112,635 (−14.9%) |
| v8 | $84,296 (−36.3%) |

v13's mirror bank is *below* v11's while beating it head-to-head — the same
aggression/price-crash effect as v12. Head-to-head is what the leaderboard
scores, so v13 is still the right ship; but on absolute capability we remain
roughly 19% behind the field.

**The single highest-value remaining work is the executor, not the knobs.**
Knob search has been run to convergence twice and the PASS rate did not
move (17.7% → 18.2%). We have more hands than jobs while the field keeps
its hands walking toward the next task. Every knob remedy failed: 4th
quadrant 0.0%, hand ramp to 8 0.0%, hand ramp to 16 byte-identical.

**Labour is the binding constraint, not land — settled.** Strawberry price
runs 120 → **247 by day 17**, i.e. we underproduce it all season, which
looks like a land shortage. It is not. The 4th quadrant has now been
rejected in three different capability regimes (v5 routing, v11+strawberry,
v13 vs field-proxy: 56.2% / 66.2% / 48.8% against v13's 98.8%, and 0–3.8%
head-to-head against v13). Extra tiles sit far from the shed and we already
cannot service the ones we own — PASS 18.2%. **Stop re-testing land.**

A price-scaled strawberry acreage was tried and reverted: the rule fires
(247/120 → +40% target) but `min(want, avail)` clamps it away, and the
downside never triggers because premium prices only rise. Byte-identical
results. Any adaptivity has to buy *labour efficiency*, not acreage.

### The PASS gap is mostly not a defect — attempted and reverted

Instrumented every PASS across 3 episodes (7,910 of them):

| Cause | Share |
|---|---|
| **no job existed at all** | **64.3%** |
| blocked: unit carries no wheat for a pending FEED | ~18% |
| blocked: unit carries no animal for a pending PLACE | 7.3% |
| blocked: seeds not bought yet | ~9% |

So two thirds of our idling is *correct* — the farm is fully serviced and
there is genuinely nothing to do. Labour demand is spiky (watering and
harvest come in bursts); we size for the peak and idle off-peak.

**Hand ceiling is already optimal at 12** *(⛔ measured vs the INVERTED
field-proxy; unverified against a real opponent)* — `hand_ramp` was never in
`KNOB_SPACE`, so this was the first time it was searched. vs field-proxy on
dev 261–300: ceiling 8 → 17.5%, **10 → 100%**, **12 → 98.8%**, 14 → 40.0%,
16 → 0.0%, 20 → 0.0% (mean $5,178 — bankrupted by hire costs). Not
over-hired, not under-hired.

*(Corrects an earlier note: `hand_ramp=16` looked "byte-identical, capped at
12" only because v11's `hires_per_turn=4` × 3 hire-hours caps at 12/day. It
was a rate limit, not a ceiling.)*

**Two carrier-sizing fixes were tried on the ~18% wheat-blocked slice and
both reverted.** Sizing carriers to the shortfall is a no-op in the common
case (`ceil(16 unfed / 8 wheat) = 2`, exactly the old hardcoded 2). Spreading
into 4 carriers × 4 wheat moved PASS 18.2% → 17.9% and cost bank. The
blockage is an instantaneous inventory mismatch, not a carrier count.

### ⚠️ Executor A/Bs against `field_proxy` are confounded

`field_proxy.py` imports `main`, so **changing the executor changes the
opponent too**. Measured: "old vs field_proxy" reported 100% and then 80% on
byte-identical old code, purely because the proxy had moved. Freeze a
snapshot (`git show HEAD:main.py > frozen.py`) before any executor work.
Knob-only changes are unaffected — the proxy's knobs are fixed.

**A better field opponent would settle it.** The replay tapes reproduce
their episodes to ~0.3% median when correctly aligned, but they are
open-loop and cannot play a new opponent. A faithful reactive
reimplementation of the notebook's *routing* — not just its crop constants
— is what would turn the proxy into real evidence.

## Previous: v12 — CMA-ES over the knob space (2026-08-07)

```
strawberry 46, melon 12, wheat 25, cows 8, sheep 8,
3 quadrants, hires_per_turn 6, wheat_buffer_mult 1.5
```

Found by `tune_cmaes.py` (sep-CMA-ES, 8 knobs, fitness = both-seat duel vs
v11 on dev seeds 201–240), selected on dev seeds only.

| Comparison | Result |
|---|---|
| vs v11, unseen dev 261–300 | **100%** |
| vs v11, untouched holdout 31–50 | **100%** (40/40), $119,058 vs $109,303 |
| vs field-proxy | **85%** on both dev and holdout ⛔ |
| Seat split (holdout) | 0.9% |
| Bundle via real Kaggle loader | clean, zero ERROR statuses |

**Do not judge v12 by self-play.** Its mirror-match median is *lower* than
v11's ($106,710 vs $112,635) even though it beats v11 100% head-to-head —
an aggressive strategy crashes prices against a copy of itself. This is the
same trap NOTES already records for v8 vs v7 ($145.3k vs $157.0k solo while
winning 20–0). Self-play bank is a mirror statistic; the leaderboard pairs
you against *other* agents.

**Selection protocol note:** v12 was chosen on fitness seeds 201–240 plus
unseen dev 261–300; holdout 31–50 was confirmatory only and must not be
iterated against.

**Open, and now the top priority:** the CMA-ES run that produced v12 used
**v11 as its fitness opponent** — an agent we now know loses to the field.
Re-run the search with the **field-proxy as the fitness opponent**. Also
still open: the 17.7%-vs-5.1% PASS gap, which is an executor change.

**The field is strong but sloppy — two exploitable leaks.**
1. **16.9% of its market orders commit nothing** (14,359 of 85,120). The
   engine fills orders unit-by-unit and abandons one at the first unit that
   cannot commit (`kaggriculture.py:588-600`), with slots parsed fresh so a
   failed order does not poison later ones (`:540-546`). It over-requests
   constantly.
2. **It plants at hour 23** — 481 times across 40 episodes. A seed starts at
   `consecutive_unwatered=1` and the end-of-day refresh runs on that same
   step, so those seeds are weeded before they can ever be watered. We fixed
   this in v6 for +8.6%; the field still pays it.

### `versions/main_v10.py` is v8 in disguise — do not use it as a baseline

It probes for a file literally named `weights.npz` beside itself
(`main.py:53`), but the archived weights are `versions/weights_v10.npz`, so
it silently falls back to `HeuristicPolicy`. Measured: `main_v10.py` vs
`main_v8.py` is **4–4 with identical means ($80,657.5 each)**, while
`weights_v10.npz` beats `main_v8.py` **12–0** ($81,051.7 vs $73,931.3).
**Duel v10 via `versions/weights_v10.npz`** — `rollout._load` accepts `.npz`.

**v10 is not a fixed 7-tuple.** NOTES previously described the learned
policy as "seven integers"; `LearnedPolicy` re-derives them per day, and a
static `HeuristicPolicy` built from v10's reported constants scores only
**0.33** against the real v10. Knob search covers a strictly smaller space
than v10 occupies.

**Seed ledger, extended:** 201–300 are Phase 3 development seeds (tuning and
selection). 31–50 remain untouchable.

## Engine 1.32.7 (2026-08-19) — the announced change is the small one

Upgraded Anaconda from `kaggle-environments` 1.32.4 to **1.32.7**. Discussion
#735311 announces only the scarcity **hinge** on carrot/tomato/egg
(`u + 8·max(0, u−1)²`, `u = x/T`; below the knee it is linear in `x/T`). Two
larger changes shipped unannounced in 1.32.5/1.32.6 and are visible only in the
engine source — diff the package, do not read the forum:

1. **`TOWN_CENTER_DEMAND_SCHEDULE` deleted** and `townCenterSellInterval`
   default moved **12 → 24**. Town-centre drain per product falls from
   **140 units/season to 30** (was 2 ticks/day at ×1/×2/×4 after days 10/20;
   now 1 tick/day, flat).
2. **Shop unlocks are drawn WITH replacement**, capped at `MAX_SHOP_INSTANCES
   = 8`. Expected *unique* shops per game is **5.25 of 8**, and any given shop
   is absent in **34.4%** of games — including `YARN_STORE`, the only shop that
   consumes wool.
3. `PLACE` and `DROP` now resolve **before** the `tile == "LOCKED"` guard, so
   shed access from a locked shed-adjacent tile works.

Attribution on archived tape `89819683` (recorded on 1.32.3/1.32.4, both sides
replaying their own recorded actions, so no agent of ours is in the loop):

| engine | banks |
|---|---|
| recorded | $133,412 / $140,297 |
| 1.32.7 as shipped | $34,651 / $37,924 |
| revert town centre only | $87,315 / $93,446 |
| revert shop unlock only | $78,350 / $86,044 |
| revert both | $133,156 / $140,120 — recorded pair within **0.2%** |
| revert market curves only | **$0 change** |

**The hinge is worth exactly nothing to us.** We farm cows and sheep and never
plant carrot or tomato, so we touch none of the three changed curves. The
demand cuts are what moved, and they are the whole story.

Our own agents on holdout seeds 31–50, both seats, v18 vs frozen v15:

| engine | v18 | v15 | margin | v18 wins |
|---|---|---|---|---|
| 1.32.4 | $117,428 | $108,709 | +$8,719 | 38/40 |
| 1.32.7 | $84,940 | $73,826 | +$11,114 | 40/40 |

**Ordering survives — v18 is still the better of the submitted pair — but every
absolute bank in this file is now ~28% high.**

### The open strategic question: we produce what the town no longer buys

v18 self-play on seed 31, end-of-season price, 1.32.4 → 1.32.7:
**melon $113 → $10**, **wool $55 → $1**, milk $267 → $323, strawberry $272 →
$296. Melon appears in **no shop menu** (only the town centre buys it, now 30
units a season) and wool in exactly one, which is missing from a third of
games. Milk has three shops, strawberry four, wheat five.

`main.py` never reads `obs.town["unlocked_shops"]`. That was defensible when
every shop unlocked eventually; now the draw is random, absent shops stay
absent, and the demand side of the market is a per-game observable we ignore.

### The mix retune: measured, small, and finished

Route-gated against the 24 real band routes, both seats, on three seed bands.
**`melon_tiles` 16 → 12 with `wheat_tiles` 23 → 31 is the whole win: +2.4pp on
seeds 261–300 and +1.5pp on holdout 31–50.** Shipped into `main.py` as v19 and
**not submitted** — it is below the >10pp bar this repo set after v17.

Everything else in the mix is already at a wall, and the walls are informative:

| tried | result | what it means |
|---|---|---|
| `melon8` / `melon0` | −19.7pp / **−40.9pp** | melon is a cliff, not a slope |
| `straw42` / `straw48` | **exactly $0** over 960 games | knob is above the reachable ceiling |
| `straw0` | −27.1pp | strawberry is the backbone it caps |
| `sheep6` / `sheep4` / `cow12_sheep2` | −1.6 / −8.1 / −6.7pp | the herd is not oversized, even with wool cratering |

Where the money comes from (10 games vs a real route, order-time prices):
strawberry **$25.8k at $190/unit**, wool $24.6k, milk $17.2k, melon $16.9k,
fertilizer $14.7k, wheat $5.8k. Set that against the demand the town actually
posts across a season — strawberry ~700 units, wheat ~914, milk ~522, wool
~459, **melon ~30**. Melon is the only product we oversupply, by roughly 4x,
and strawberry is the only one we could sell four times more of if tiles
existed. That is the argument for re-testing `land_quadrants=4`, which was
rejected in five regimes that all predate this demand structure.

### The shop draw is worth more than the whole mix

Our bank tracks how many of the 8 shop instances buy what we grow: bottom
tercile **$63,828**, top tercile **$88,716**, a **$24,887 spread**. Games
without `YARN_STORE` — wool's only buyer, absent ~34% of games — bank
**$58,056 against $77,886**, a −$19,830 swing on a coin we do not look at.
Mean unique shops is 5.15 of 8 (min 3, max 7).

We buy 7 of 9 sheep on **days 10–11**, by which point three draws (days 3, 6,
9) are already on the board. Nothing in the agent reads them. That is the next
mechanism worth building, and unlike the mix it has room: the knob sweep is
exhausted, this channel is untouched.

Retest the production mix before trusting any pre-2026-08-19 tile allocation —
see the standing rule that conclusions are conditional on capability.

## Setup status

- kaggle CLI 2.2.4 (`/opt/anaconda3/bin/kaggle`), token at `~/.kaggle/access_token`
- `kaggle-environments` **1.32.7** in Anaconda base (was 1.32.4 until 2026-08-19) — run local sims with `/opt/anaconda3/bin/python`
- Entry deadline **2026-09-23**

## v20 — we finally read the demand side (2026-08-23)

`main.py` had never touched `obs.town["unlocked_shops"]`. It does now, and the
mechanism is the first one this project has shipped that reads a per-game
observable rather than tuning a constant.

**The setup.** WOOL has exactly one buyer, `YARN_STORE`. Shop unlocks are drawn
WITH replacement (1.32.5), so it is absent from 34.4% of games, and without it
wool ends the season at $1. We were committing 9 sheep blind on days 10–11 —
after three of the eight draws are already visible.

**The mechanism.** The sheep target tracks `YARN_STORE` instances the town has
*already* unlocked: the flock is deferred while wool has no confirmed buyer and
restored the moment one appears. `market_orders` buys at most one animal per
turn while under target, so recomputing the target each turn is the entire
implementation. Deferral, not a cut — over-buying is irreversible, waiting is
nearly free, and money not spent is banked.

**Why not a one-shot gate at the purchase.** Only 3 of 8 draws have resolved by
day 10. Having seen none, a `YARN_STORE` still appears later **48.7%** of the
time, so a cut would be wrong about half the times it fired.

### The result, and the two channels disagree

Paired per route against a v19 control, 24 band routes, both seats:

| | screen 201–220 | confirm 261–300 | HOLDOUT 31–50 |
|---|---|---|---|
| win% | +2.29 ± 1.12 | +2.92 ± 1.01 | **+1.15 ± 1.00 (1.1σ)** |
| bank | +$1,685 ± 240 | +$1,757 ± 137 | **+$1,843 ± 305 (6σ)** |
| routes bank-up | 21/24 | 24/24 | 22/24 |

Win% — the channel the ladder pays — is **not significant on holdout**, and it
softened from the two tuning bands. Bank is highly significant and agrees to
within $160 across three independent bands. Do not report this as a clean win;
report it as a real mechanism whose ladder-relevant size is unresolved.

### The mechanism check is what carries it

On the 20 holdout seeds: gate fires 65% (predicted 67%), early-`YARN_STORE`
games are **byte-identical 7/7**, and the herd ends smaller in only **6** —
the other gated games get their flock back when a yarn store lands late. All 6
no-yarn-all-season games gain (mean **+$7,513**); the one loss (seed 39,
−$3,451) ended with three yarn stores, exactly where deferring should cost.

### ⚠️ The herd was never oversized — the problem was timing

`sheep_floor=0`, which defers the *whole* flock until wool confirms, is
**−21.0pp on 2/24 routes**. Sheep bought after a late confirmation make almost
no wool, and wool is $24.6k of revenue, so abstaining forfeits far more than
the glut costs. The curve is single-peaked: 0 → −21.0, 3 → +1.0, 5 → +2.3,
6 → +1.9, 7 → +0.5, 9 → 0.0 (v19).

**This retroactively explains the 08-19 sweep.** `sheep4` (−8.1pp),
`sheep6` (−1.6pp) and `cow12_sheep2` (−6.7pp) all lost, and the entry above
read that as "the herd is not oversized, even with wool cratering". That was
right, and now there is a reason: cutting *volume* forfeits wool revenue in the
66% of games that do get a buyer. Only cutting *timing* is free.

### ⚠️ Our own actions move the shop draw

Shop unlocks and weed spawns come from **one shared RNG stream**, so changing
our action stream changes which shops unlock. Seed 31 ended with one
`YARN_STORE` under one variant and zero under another. **A same-seed A/B does
not hold the draw fixed.** This undercuts self-play for anything demand-related
and is a further argument for the route gate as the instrument of record. It
also means the $24,887 tercile spread recorded on 08-19 is not a clean
exogenous variable — some of it is our own behaviour feeding back.

### What verification killed before it could mislead

The approved design spent the freed pens on cows. Removed pre-measurement: it
overruns the pen budget (**22 animals for 16 pens** once a late `YARN_STORE`
restores the sheep target) and **lost $12.7k on seed 32**, the exact case it
existed to serve — milk demand is finite too. Both targets are now capped at
v19's so the herd can only shrink.

### The unexploited variable is now the mix, not the herd

Melon appears in **no shop menu** and we still plant 12 tiles of it. Strawberry
has four buyer shops and wheat five, and both are tile-bound. Conditioning the
*planting mix* on the shop draw is untouched — but note the mix knobs are at a
measured wall (`straw42`/`straw48` moved 960 games by exactly $0), so the
opportunity is in making them conditional, not in re-sweeping them.
