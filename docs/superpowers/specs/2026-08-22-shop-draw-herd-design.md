# Shop-draw-aware herd composition — design

Date: 2026-08-22
Status: implemented; cow-sink half rejected in verification (see CORRECTION)
Baseline: v19 (`main.py` at `4daa842`) = v15 + `sell_impact_rank` +
`pasture_cap_before_land=11` + `melon_tiles=12` + `wheat_tiles=31`

## Problem

Engine 1.32.5 changed shop unlocks to be drawn **with replacement** from the
8-shop table, capped at `MAX_SHOP_INSTANCES = 8`. Draws land on days 3, 6, 9,
12, 15, 18, 21, 24 — eight draws, one per interval. Expected *unique* shops per
game is 5.25 of 8, and any given shop is absent in 34.4% of games.

`YARN_STORE` is the only shop that consumes WOOL. When it is absent, wool's
sole remaining buyer is the town centre, whose per-product drain fell from 140
units/season to 30 in the same engine bump. Wool then ends the season at **$1**.

Measured on our own play: games without `YARN_STORE` bank **$58,056** against
**$77,886** — a $19,830 swing. Across the full shop draw, bottom tercile banks
$63,828 and top tercile $88,716, a **$24,887 spread**.

`main.py` never reads `obs.town["unlocked_shops"]`. We buy 7 of our 9 sheep on
days 10–11, by which point three draws are already visible on the board. The
demand side of the market is a per-game observable we currently ignore.

## What is capturable

Less than the $24,887 spread. That figure is what the draw does *to* us, not
what reacting recovers. At the day-10 purchase only 3 of 8 draws are visible.
Seeing three draws with no `YARN_STORE` moves P(no wool buyer all season) from
34.4% to 51.3% — a real update, but a soft one. A one-shot cut at day 10 would
be wrong 48.7% of the times it fired.

The design therefore does not cut sheep. It **defers** them.

## Mechanism

Over-buying an animal is irreversible; deferring a purchase is nearly free.
`market_orders` already buys at most one animal per turn while under target, so
making the target a function of shops confirmed *at that moment* produces
deferral for free:

- no yarn buyer yet → sheep target sits low, the money stays banked
- a `YARN_STORE` lands on day 12 or 15 → target rises, sheep get bought then

A sheep bought on day 15 rather than day 10 loses roughly five days of wool
yield. In the games where the gate fires and no yarn store ever appears, that
wool would have sold at $1, so the loss is nominal. In the games where one
appears late, the sheep is still bought.

## Design

### Plumbing — `main.py`, one line

```python
ctx["unlocked_shops"] = list((obs.get("town") or {}).get("unlocked_shops") or [])
```

A 22nd ctx field. Verified present on every player's observation: the engine
assigns `state[i].observation.town = town` (`kaggriculture.py:273`, `:954`), and
a live probe on seed 31 confirms the agent sees the list growing on schedule.

`HeuristicPolicy` reads it via `ctx.get("unlocked_shops", ())`, so the existing
21-field ctx shape used by `fastsim.py` and the test suite keeps working.

### Knob — `policy.py`

New constructor argument `shop_demand_herd=False`. When false, behaviour is
byte-identical to v19; this follows how `sell_impact_rank` and
`pasture_cap_before_land` were introduced, and keeps `test_policy.py`'s
byte-identical v8 stream assertions valid.

When true, `market_orders` recomputes herd targets each turn instead of reading
the static `self.targets` dict:

```
yarn         = number of YARN_STORE instances currently unlocked
sheep_target = min(9, sheep_floor + sheep_per_yarn * yarn)
cow_target   = 7                      # v19's, never raised
```

Two new numbers, `sheep_floor` and `sheep_per_yarn`, starting at **3** and
**6**: zero yarn instances gives 3 sheep, and one or more restores v19's 9.

### CORRECTION 2026-08-23 — cows are not the sink

The design first specified `cow_target = 16 - sheep_target`, holding the herd
at v19's 16 so the freed pens went to cows. **Verification found that unsound
and it has been removed.** Two independent failures, both on the probe:

1. **It overruns the pen budget.** The pinned-sum invariant only holds if
   composition never changes after buying starts. It does: the gate closes,
   13 cows are bought irreversibly, a `YARN_STORE` lands on day 12, the sheep
   target snaps back to 9, and 9 sheep are bought on top — **22 animals for
   16 pens** (observed on seed 31).
2. **It loses money in the case it exists to serve.** Seed 32 unlocks no
   `YARN_STORE` all season, the ideal case for the swap, and the cow-sink
   variant banked **$67,677 against v19's $80,399** — a $12.7k loss. Milk
   demand is finite too; 13 cows glut it.

Both targets are now capped at v19's, so the herd can only shrink and the pen
budget cannot be overrun for any draw order. Money not spent on a sheep is
simply banked, and bank is score — a sheep deferred into a game that never
unlocks `YARN_STORE` would have returned $1-a-unit wool against its $500.

`test_shop_demand_herd_never_exceeds_v19_herd` walks an 8-draw sequence and
asserts the invariant at every step.

### Shop draws are not fixed per seed

Also found during verification: the shop draw and the weed spawns come from
**one shared RNG stream**, so changing our own action stream changes which
shops unlock. Seed 31 ended with one `YARN_STORE` under the cow-sink variant
and zero under the sheep-only one. Same-seed A/B does not hold the draw fixed,
which is a further reason the route-gated ablation, not self-play, is the
instrument of record.

## Measurement

`ablate.py`, one delta on top of the v19 base, never a bundle. Against the 24
real band routes, both seat orders:

1. screen — seeds 201–220, also used to sweep `sheep_floor` / `sheep_per_yarn`
2. confirm — seeds 261–300
3. **holdout — seeds 31–50**, untouched by any tuning

Readout is our own mean bank and the margin, not win%: against a real route
every variant we own scores 0.0%.

## Verification

The standing rule is that a flat A/B usually means the change did nothing.
Before reporting any null result:

- log the **fire rate** (fraction of games where the gate is active at day 10)
  and the **realized herd composition** at end of season
- assert that games with an early `YARN_STORE` come out **byte-identical** to
  v19 — if they do not, the delta is leaking into games it should not touch
- if the herd did not move, report that the intervention failed to take effect
  rather than reporting that the mechanism does not work

## Submission bar

User direction for 2026-08-22: submit if the holdout result beats v19 by any
positive margin. If it does not, convene `/council` and iterate until it does.

Submitting evicts `55503923` (v19 + `land_day=7`, 162 episodes), leaving
`55625475` (v15 re-roll #3) plus the new agent as the competing pair. This is
irreversible and requires explicit approval at the moment of submission.

Expected effect size is mid-single-digit pp — below the >10pp bar this repo set
after v17, above the bar the user set for today.

## Out of scope

Planting mix is not touched. Melon, wheat, and strawberry tile counts stay at
v19 values even though melon appears in no shop menu at all. The mix was retuned
on 2026-08-19 and is at a measured wall; conditioning it on the shop draw is a
separate delta for a separate day.
