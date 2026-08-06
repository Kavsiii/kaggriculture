# Fastsim + Policy Interface Implementation Plan (Phase 1 of 2)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a fast simulator that provably matches the reference engine, and refactor v8 so its strategic decisions come from a pluggable policy — the two prerequisites for self-play PPO in Phase 2.

**Architecture:** `fastsim.py` reimplements the engine for training throughput and is verified *differentially* against `kaggle_environments` (the engine is the source of truth — organizers confirmed this in discussion #732450). `policy.py` exposes the ~9.5% of emissions that are real decisions (crop choice, market orders) behind a narrow interface, with a heuristic implementation that reproduces v8 exactly. `main.py` keeps its job-assignment executor, which handles the mechanically-forced 97.4%.

**Tech Stack:** Python 3.13 (`/opt/anaconda3/bin/python`), pytest 8.4.2, kaggle-environments 1.32.4, multiprocessing (stdlib). No new dependencies.

## Global Constraints

- Run everything with `/opt/anaconda3/bin/python` — system `python3` lacks `kaggle-environments`.
- **Git is available** (repo initialised 2026-08-06, work happens on branch `fastsim-policy-interface`). Commit at the end of each task with a descriptive message. `episodes/` and `kaggriculture-data/` are gitignored — never `git add -f` them, they are ~479MB of re-downloadable data. "Checkpoint" steps mean: run the full test suite, commit, and copy the agent to `versions/` if it changed.
- The reference engine is authoritative. Never assert hand-computed expectations for engine behaviour — always compare against `kaggle_environments`.
- `main.py` must remain a valid Kaggle submission: a module exposing `agent(obs)`, no import-time side effects, worst-case turn well under the 1 s `actTimeout`.
- Agent behaviour changes must be validated head-to-head, both seat orders, on holdout seeds 11–20. Never trust a solo score vs `starter`.
- Engine source for reference: `/opt/anaconda3/lib/python3.13/site-packages/kaggle_environments/envs/kaggriculture/kaggriculture.py`

**On the three "port from the engine" steps (Tasks 2, 3, 7).** Those steps cite
an exact file and line range instead of reproducing 200+ lines inline. This is
deliberate, not an omission: transcribing the engine into this document would
add a second place for it to drift and a chance to introduce a typo the tests
would then enshrine. The differential test in each task is the real
specification — if the port is wrong, the test names the exact op that diverged.
Read the cited lines, translate faithfully, let the test arbitrate.

---

## File Structure

| File | Responsibility | Status |
| --- | --- | --- |
| `fastsim.py` | Fast engine reimplementation: pricing, plant/animal refresh, unit actions, market, town | Exists (price, refresh_plant) |
| `test_fastsim.py` | Differential tests vs `kaggle_environments` | Exists (14 tests) |
| `policy.py` | Strategic decision interface + `HeuristicPolicy` reproducing v8 | Create |
| `test_policy.py` | Policy interface tests + v8 non-regression | Create |
| `main.py` | Job-assignment executor; delegates strategic choices to a policy | Modify |
| `run_match.py` | Duel harness (already has `check_no_errors`) | Unchanged |

---

### Task 1: Animal daily refresh in fastsim

**Files:**
- Modify: `fastsim.py`
- Test: `test_fastsim.py`

**Interfaces:**
- Consumes: nothing from earlier tasks.
- Produces: `fastsim.refresh_animal(animal, placed_day, fed_today, cared_today, consecutive_unfed, pending_care_bonus, yield_units, day) -> dict` returning keys `kind` (`"PASTURE"`/`"COOP"` if escaped, else `"ANIMAL"`), `yield_units`, `consecutive_unfed`, `pending_care_bonus`, `fertilizer_available`.

- [ ] **Step 1: Write the failing test**

Add to `test_fastsim.py`:

```python
def _engine_refresh_animal(animal, placed_day, fed, cared, unfed, bonus, yield_units, day):
    farm = ref._new_farm(10, 3000)
    tile = ref._new_animal(animal, placed_day)
    tile["fed_today"] = fed
    tile["cared_today"] = cared
    tile["consecutive_unfed"] = unfed
    tile["pending_care_bonus"] = bonus
    tile["yield_units"] = yield_units
    farm["tiles"][0][0] = tile
    ref._daily_refresh_animals(farm, day)
    return farm["tiles"][0][0]


@pytest.mark.parametrize("animal", ["GOOSE", "COW", "SHEEP"])
def test_animal_daily_refresh_matches_engine(animal):
    """End-of-day animal update must match the engine: production schedule,
    care-bonus payout (+1/day, engine value), escape after 2 unfed days."""
    for age in range(0, 14):
        for fed in (False, True):
            for cared in (False, True):
                for unfed in (0, 1):
                    for bonus in (0, 2):
                        want = _engine_refresh_animal(
                            animal, 0, fed, cared, unfed, bonus, 0, age)
                        got = fastsim.refresh_animal(
                            animal, 0, fed, cared, unfed, bonus, 0, age)
                        escaped = "animal" not in want
                        assert (got["kind"] != "ANIMAL") == escaped, (
                            f"{animal} age={age} fed={fed} unfed={unfed}: "
                            f"escape mismatch")
                        if not escaped:
                            for f in ("yield_units", "consecutive_unfed",
                                      "pending_care_bonus", "fertilizer_available"):
                                assert got[f] == want[f], (
                                    f"{animal} age={age} fed={fed} cared={cared} "
                                    f"unfed={unfed} bonus={bonus}: {f} "
                                    f"{got[f]} != {want[f]}")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/anaconda3/bin/python -m pytest test_fastsim.py -k animal -q`
Expected: FAIL with `AttributeError: module 'fastsim' has no attribute 'refresh_animal'`

- [ ] **Step 3: Write minimal implementation**

Add to `fastsim.py`:

```python
ANIMALS = {
    "GOOSE": {"cost": 300, "structure": "COOP",    "first": 4, "interval": 1, "held": 4, "product": "EGG"},
    "COW":   {"cost": 400, "structure": "PASTURE", "first": 8, "interval": 2, "held": 6, "product": "MILK"},
    "SHEEP": {"cost": 500, "structure": "PASTURE", "first": 6, "interval": 3, "held": 6, "product": "WOOL"},
}


def refresh_animal(animal, placed_day, fed_today, cared_today,
                   consecutive_unfed, pending_care_bonus, yield_units, day):
    """One animal's end-of-day update. Mirrors _daily_refresh_animals."""
    a = ANIMALS[animal]
    next_day = day + 1
    unfed = 0 if fed_today else consecutive_unfed + 1
    if unfed >= 2:
        return {"kind": a["structure"]}          # animal escaped, structure remains

    y = yield_units
    bonus_bank = pending_care_bonus
    days_since_first = next_day - placed_day - a["first"]
    if days_since_first >= 0 and days_since_first % a["interval"] == 0:
        bonus = bonus_bank if fed_today else 0
        y = min(a["held"], y + 1 + bonus)
        bonus_bank = 0
    if cared_today and fed_today:
        bonus_bank += 1
    return {"kind": "ANIMAL", "yield_units": y, "consecutive_unfed": unfed,
            "pending_care_bonus": bonus_bank, "fertilizer_available": True}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/anaconda3/bin/python -m pytest test_fastsim.py -q`
Expected: PASS, all tests (was 14, now 17)

- [ ] **Step 5: Mutation check**

Run:
```bash
cp fastsim.py /tmp/fs.bak
/opt/anaconda3/bin/python - <<'EOF'
s = open('fastsim.py').read()
open('fastsim.py','w').write(s.replace('if unfed >= 2:', 'if unfed >= 3:'))
EOF
/opt/anaconda3/bin/python -m pytest test_fastsim.py -k animal -q
cp /tmp/fs.bak fastsim.py
```
Expected: the mutated run FAILS (≥1 failure). If it passes, the test is not
exercising escape — fix the test before continuing.

- [ ] **Step 6: Checkpoint**

Run: `/opt/anaconda3/bin/python -m pytest test_fastsim.py -q`
Expected: all pass, no warnings.

---

### Task 2: Unit action application in fastsim

**Files:**
- Modify: `fastsim.py`
- Test: `test_fastsim.py`

**Interfaces:**
- Consumes: `fastsim.CROPS`, `fastsim.ANIMALS` from Tasks 0–1.
- Produces: `fastsim.apply_unit_action(farm, private, idx, action, board_size, day, turns_per_day, shed_capacity=100) -> None`, mutating `farm`/`private` in place using the **same dict shapes as the reference engine** (so states are directly comparable).

- [ ] **Step 1: Write the failing test**

Add to `test_fastsim.py`:

```python
import copy
import random


def _fresh_state(seed):
    """A mid-game farm/private pair with plants, animals, weeds and stock."""
    rng = random.Random(seed)
    farm = ref._new_farm(10, 3000)
    private = ref._new_private()
    for _ in range(12):
        x, y = rng.randrange(5), rng.randrange(5)
        farm["tiles"][y][x] = ref._new_plant(
            rng.choice(["WHEAT", "MELON", "STRAWBERRY"]), rng.randrange(0, 8), 24)
    for _ in range(4):
        x, y = rng.randrange(5), rng.randrange(5)
        farm["tiles"][y][x] = ref._new_animal(rng.choice(["COW", "SHEEP"]), 0)
    private["shed"].update({"WHEAT": 20, "FERTILIZER": 5, "COW": 1})
    private["seeds"].update({"WHEAT": 5, "MELON": 3})
    private["inventories"][0] = {"WHEAT": 4, "FERTILIZER": 2, "COW": 1}
    farm["farmer"] = [rng.randrange(5), rng.randrange(5)]
    return farm, private


ACTIONS = [["NORTH"], ["SOUTH"], ["EAST"], ["WEST"], ["PASS"], ["WATER"],
           ["HARVEST"], ["FERTILIZE"], ["DIG"], ["FEED"], ["CARE"],
           ["COLLECT_FERTILIZER"], ["BUILD_PASTURE"], ["BUILD_COOP"],
           ["PLANT", "WHEAT"], ["PLANT", "MELON"], ["PICKUP", "WHEAT", 3],
           ["PLACE", "COW"], ["DROP"]]


@pytest.mark.parametrize("action", ACTIONS, ids=lambda a: "_".join(map(str, a)))
def test_unit_action_matches_engine(action):
    """Every unit op must leave farm+private identical to the engine's result."""
    for seed in range(6):
        f_ref, p_ref = _fresh_state(seed)
        f_fast, p_fast = copy.deepcopy(f_ref), copy.deepcopy(p_ref)
        ref._apply_unit_action(f_ref, p_ref, 0, action, 10, 5, 24, 100)
        fastsim.apply_unit_action(f_fast, p_fast, 0, action, 10, 5, 24, 100)
        assert f_fast == f_ref, f"{action} seed={seed}: farm diverged"
        assert p_fast == p_ref, f"{action} seed={seed}: private diverged"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/anaconda3/bin/python -m pytest test_fastsim.py -k unit_action -q`
Expected: FAIL with `AttributeError: module 'fastsim' has no attribute 'apply_unit_action'`

- [ ] **Step 3: Write minimal implementation**

Port `_apply_unit_action` from the engine into `fastsim.py`. Read
`/opt/anaconda3/lib/python3.13/site-packages/kaggle_environments/envs/kaggriculture/kaggriculture.py`
lines 298–507 and translate faithfully. Key behaviours that MUST be preserved
(each has burned this project before):

- A new plant starts `consecutive_unwatered = 1` (`_new_plant`).
- `FEED` takes WHEAT from the **acting unit's inventory**, not the shed.
- `SELL` is not a unit action; it draws from the shed in market processing.
- `DIG` no-ops on a structure with an animal on it.
- `PICKUP`/`DROP`/shed-`PLACE` require standing on one of
  `(4,4)`, `(5,4)`, `(4,5)`, `(5,5)`; the shed is not a tile.
- Tile ops no-op on `"LOCKED"`; movement onto locked tiles is allowed.
- `WATER` adds the bonus only inside `window_start = (myd + 1) // 2 <= age <= myd`,
  and `+2` instead of `+1` when `fertilized_until_day >= day`.

Start the function with:

```python
def apply_unit_action(farm, private, idx, action, board_size, day,
                      turns_per_day, shed_capacity=100):
    if not isinstance(action, list) or not action:
        return
    op = action[0]
    pos = farm["farmer"] if idx == 0 else (
        farm["hands"][idx - 1] if idx - 1 < len(farm["hands"]) else None)
    if pos is None:
        return
    fx, fy = pos[0], pos[1]
    while len(private["inventories"]) <= idx:
        private["inventories"].append({})
    inv = private["inventories"][idx]
    # ... port the remaining branches from the engine ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/anaconda3/bin/python -m pytest test_fastsim.py -q`
Expected: PASS. If a single op diverges, the assertion names it — fix that
branch only.

- [ ] **Step 5: Mutation check**

Run:
```bash
cp fastsim.py /tmp/fs.bak
/opt/anaconda3/bin/python - <<'EOF'
s = open('fastsim.py').read()
open('fastsim.py','w').write(s.replace('"consecutive_unwatered": 1', '"consecutive_unwatered": 0'))
EOF
/opt/anaconda3/bin/python -m pytest test_fastsim.py -q
cp /tmp/fs.bak fastsim.py
```
Expected: FAILS. This is the hour-23 bug class; if the suite misses it, add a
test that plants and refreshes without watering.

- [ ] **Step 6: Checkpoint**

Run: `/opt/anaconda3/bin/python -m pytest test_fastsim.py -q`
Expected: all pass.

---

### Task 3: Market order processing in fastsim

**Files:**
- Modify: `fastsim.py`
- Test: `test_fastsim.py`

**Interfaces:**
- Consumes: `fastsim.price` from the existing code.
- Produces: `fastsim.process_market(farms, privates, market, queues, max_orders=10, hire_mult=1, shed_capacity=100, board_size=10) -> None`, mutating `farms`, `privates` and `market` in place. Note the argument order — `market` is third, matching the test call `process_market(f_fast, p_fast, m_fast, queues)`.

- [ ] **Step 1: Write the failing test**

Add to `test_fastsim.py`:

```python
def test_market_processing_matches_engine_for_concurrent_sells():
    """Both players selling the same product must interleave one unit at a time,
    with the price re-quoted from the shared inventory after each pair."""
    import types

    def build():
        farms = [ref._new_farm(10, 3000) for _ in range(2)]
        privates = [ref._new_private() for _ in range(2)]
        for p in privates:
            p["shed"].update({"MELON": 30, "WHEAT": 40})
        market = ref._new_market()
        return farms, privates, market

    queues = [[["SELL", "MELON", 25], ["BUY_PRODUCT", "WHEAT", 5]],
              [["SELL", "MELON", 20], ["HIRE"]]]

    # reference path
    f_ref, p_ref, m_ref = build()
    state = [types.SimpleNamespace(
        observation=types.SimpleNamespace(private=p_ref[i], player=i),
        action={"market": queues[i]}) for i in range(2)]
    state[0].observation.farms = f_ref
    state[0].observation.market = m_ref
    env = types.SimpleNamespace(configuration={
        "boardSize": 10, "maxMarketOrdersPerTurn": 10,
        "farmHandCostMult": 1, "shedCapacity": 100})
    ref._process_market(state, env)

    # fastsim path
    f_fast, p_fast, m_fast = build()
    fastsim.process_market(f_fast, p_fast, m_fast, queues)

    for i in range(2):
        assert f_fast[i]["money"] == f_ref[i]["money"], f"player {i} money"
        assert p_fast[i]["shed"] == p_ref[i]["shed"], f"player {i} shed"
        assert len(f_fast[i]["hands"]) == len(f_ref[i]["hands"]), f"player {i} hands"
    assert m_fast["inventory"] == m_ref["inventory"]
    assert m_fast["prices"] == m_ref["prices"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/anaconda3/bin/python -m pytest test_fastsim.py -k market_processing -q`
Expected: FAIL with `AttributeError: module 'fastsim' has no attribute 'process_market'`

- [ ] **Step 3: Write minimal implementation**

Port `_process_market`, `_parse_order`, `_commit_unit`, `_do_hire`,
`_do_buy_land`, `_fib`, `_hire_cost`, `_spawn_hand`, `_refresh_prices` from
engine lines 510–703 into `fastsim.py`. Behaviours that must hold:

- Atomic orders (`HIRE`, `BUY_LAND`) are handled once, in player order, before
  the per-unit loop.
- `SELL`/`BUY_*` proceed one unit at a time; both players are quoted from the
  **same pre-commit inventory** each round.
- `SELL` draws from the shed only; a sale at the `$1` floor does **not** add to
  market inventory.
- `BUY_PRODUCT` is quoted at the **post-buy** inventory (`inventory - 1`).
- `BUY_PRODUCT`/`BUY_ANIMAL` fail when the shed is at `shed_capacity`.
- Hire cost is `hire_mult * fib(hires_today)` with `fib` starting `1, 1, 2, 3, 5`.
- Prices refresh after each order index.

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/anaconda3/bin/python -m pytest test_fastsim.py -q`
Expected: PASS.

- [ ] **Step 5: Mutation check**

Run:
```bash
cp fastsim.py /tmp/fs.bak
/opt/anaconda3/bin/python - <<'EOF'
s = open('fastsim.py').read()
open('fastsim.py','w').write(s.replace('market["inventory"][item] - 1', 'market["inventory"][item]'))
EOF
/opt/anaconda3/bin/python -m pytest test_fastsim.py -k market_processing -q
cp /tmp/fs.bak fastsim.py
```
Expected: FAILS (buy price must be quoted post-buy, or a buy/sell round trip
would not net zero).

- [ ] **Step 6: Checkpoint**

Run: `/opt/anaconda3/bin/python -m pytest test_fastsim.py -q`

---

### Task 4: Town consumption, weeds, and end-of-day in fastsim

**Files:**
- Modify: `fastsim.py`
- Test: `test_fastsim.py`

**Interfaces:**
- Consumes: `fastsim.refresh_plant`, `fastsim.refresh_animal`, `fastsim.price`.
- Produces: `fastsim.town_consume(market, unlocked_shops, step, day) -> None` and `fastsim.end_of_day(farms, privates, town, day, seed, board_size=10, weed_chance=0.005, shed_capacity=100) -> None`.

- [ ] **Step 1: Write the failing test**

Add to `test_fastsim.py`:

```python
def test_town_consume_matches_engine():
    """Shops tick every 4 steps, town centre every 12, scaling after days 10/20."""
    import types
    for step in (0, 4, 12, 24, 240, 480, 700):
        for shops in ([], ["BAKERY"], ["YARN_STORE", "PIZZA_SHOP"]):
            m_ref = ref._new_market()
            m_fast = ref._new_market()
            town = {"unlocked_shops": list(shops)}
            state = [types.SimpleNamespace(
                observation=types.SimpleNamespace(market=m_ref, town=town))]
            state[0].observation.farms = []
            env = types.SimpleNamespace(configuration={
                "townShopSellInterval": 4, "townCenterSellInterval": 12,
                "turnsPerDay": 24})
            ref._town_consume(env, state, step)
            fastsim.town_consume(m_fast, shops, step, step // 24)
            assert m_fast["inventory"] == m_ref["inventory"], (
                f"step={step} shops={shops}")


def test_weed_spawn_matches_engine_for_same_seed():
    """End-of-day weed spawning must reproduce the engine's RNG stream."""
    for seed in (0, 1, 532644006):
        for day in (0, 3, 17):
            f_ref = ref._new_farm(10, 3000)
            f_fast = ref._new_farm(10, 3000)
            rng = __import__("random").Random((seed * 1_000_003) ^ day)
            ref._spawn_weeds(f_ref, 10, 0.005, rng)
            fastsim.spawn_weeds(f_fast, 10, 0.005, seed, day)
            assert f_fast["tiles"] == f_ref["tiles"], f"seed={seed} day={day}"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/anaconda3/bin/python -m pytest test_fastsim.py -k "town_consume or weed_spawn" -q`
Expected: FAIL with `AttributeError` for `town_consume` / `spawn_weeds`.

- [ ] **Step 3: Write minimal implementation**

Add to `fastsim.py`:

```python
import random

SHOPS = {
    "BAKERY":         ["EGG", "WHEAT"],
    "PIZZA_SHOP":     ["MILK", "TOMATO", "WHEAT"],
    "BRUNCH_SPOT":    ["EGG", "WHEAT", "STRAWBERRY"],
    "YARN_STORE":     ["WOOL"],
    "ICE_CREAM_SHOP": ["STRAWBERRY", "MILK", "WHEAT"],
    "PET_CAFE":       ["CARROT"],
    "SMOOTHIE_SHOP":  ["STRAWBERRY", "MILK"],
    "FARMERS_MARKET": ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY"],
}
PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON",
            "EGG", "MILK", "WOOL", "FERTILIZER"]
TOWN_CENTER_PRODUCTS = [p for p in PRODUCTS if p != "FERTILIZER"]
TOWN_CENTER_SCHEDULE = [(20, 4), (10, 2), (0, 1)]


def town_consume(market, unlocked_shops, step, day,
                 shop_interval=4, center_interval=12):
    if step % shop_interval == 0:
        for shop in unlocked_shops:
            products = SHOPS[shop]
            mult = 2 if len(products) == 1 else 1
            for item in products:
                market["inventory"][item] -= mult
    if step % center_interval == 0:
        mult = next(m for thr, m in TOWN_CENTER_SCHEDULE if day >= thr)
        for item in TOWN_CENTER_PRODUCTS:
            market["inventory"][item] -= mult
    refresh_prices(market)


def refresh_prices(market):
    for item in PRODUCTS:
        market["prices"][item] = price(item, market["inventory"][item])


def spawn_weeds(farm, board_size, weed_chance, seed, day):
    rng = random.Random((seed * 1_000_003) ^ day)
    for y in range(board_size):
        for x in range(board_size):
            if farm["tiles"][y][x] is None and rng.random() < weed_chance:
                farm["tiles"][y][x] = {"kind": "WEED"}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/anaconda3/bin/python -m pytest test_fastsim.py -q`
Expected: PASS.

- [ ] **Step 5: Note the RNG-ordering hazard**

The engine builds ONE `Random` per day and `_spawn_weeds` consumes it
sequentially across players, so player 0 and player 1 get different weed
patterns from identical farms. Add this comment above `spawn_weeds`:

```python
# The engine creates one RNG per day and walks players in order, so p0 and p1
# draw from the same stream. end_of_day() must therefore spawn weeds for both
# players from a single shared RNG, in player order — not per-player RNGs.
```

- [ ] **Step 6: Checkpoint**

Run: `/opt/anaconda3/bin/python -m pytest test_fastsim.py -q`

---

### Task 5: Full-episode equivalence gate

**Files:**
- Create: `test_equivalence.py`
- Modify: `fastsim.py`

**Interfaces:**
- Consumes: everything from Tasks 1–4.
- Produces: `fastsim.run_episode(agent0, agent1, seed, episode_steps=720) -> (reward0, reward1)`, plus the state constructors and helpers it needs, none of which exist yet and all of which must be written in this task:
  - `new_farm(board_size, starting_money) -> dict` — same shape as the engine's `_new_farm`: `money`, `tiles` (NW unlocked, rest `"LOCKED"`), `farmer` at `(4,4)`, `hands`, `unlocked_quadrants`, `hires_today`.
  - `new_private() -> dict` — `shed`, `seeds`, `inventories` (list with one empty dict).
  - `new_market() -> dict` — `inventory` at `I0` for every product, `prices` at base.
  - `build_obs(player, farms, privates, market, town, step, day, hour) -> dict` — the documented observation schema: `player`, `step`, `day`, `hour`, `farms`, `market`, `town`, `private`.
  - `decay_plants(farm, step) -> None` — mirrors the engine's `_decay_plants`: once `step >= max_lifespan_step` and `(step - max_lifespan_step) % 2 == 0`, drop `yield_units` by 1; at 0 the tile becomes a weed.
  - `end_of_day(farms, privates, town, day, seed, board_size=10, weed_chance=0.005, shed_capacity=100) -> None` — per-player plant/animal refresh, weeds (single shared RNG in player order), inventory drop to shed capped at `shed_capacity` with overflow discarded, reset farmer to `(4,4)`, clear hands/`hires_today`, then unlock one random shop when `(day + 1) % 3 == 0`.

**This is the gate.** Until it passes, `fastsim` must not inform any tuning or
training decision — a subtly wrong simulator would optimise the agent toward the
wrong game, invisibly.

- [ ] **Step 1: Write the failing test**

Create `test_equivalence.py`:

```python
"""fastsim must reproduce the reference engine's episode outcomes exactly."""
import importlib.util

import pytest
from kaggle_environments import make

import fastsim


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


AGENT = _load("main.py", "agent_main")


@pytest.mark.parametrize("seed", list(range(11, 31)))
def test_fastsim_reproduces_engine_episode(seed):
    """Same agent, same seed -> identical final banks in both simulators."""
    env = make("kaggriculture",
               configuration={"episodeSteps": 720, "seed": seed})
    env.run([AGENT.agent, AGENT.agent])
    want = [s.reward for s in env.steps[-1]]
    got = fastsim.run_episode(AGENT.agent, AGENT.agent, seed)
    assert list(got) == list(want), (
        f"seed={seed}: fastsim={got} engine={want}")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/anaconda3/bin/python -m pytest test_equivalence.py -q -x`
Expected: FAIL with `AttributeError: module 'fastsim' has no attribute 'run_episode'`

- [ ] **Step 3: Write minimal implementation**

Add `run_episode` to `fastsim.py`, mirroring the engine's `interpreter` order
exactly (engine lines 871–942):

1. Apply each player's `farmer` action then `hands` actions, with the atomic
   PLANT rule: if total PLANT requests for a crop exceed available seeds that
   turn, drop **all** PLANT requests for that crop.
2. `process_market`
3. `town_consume`
4. `decay_plants` for each farm
5. If `(step + 1) % turns_per_day == 0`: `end_of_day`
6. Advance `day`/`hour`; build the next observation dict matching the documented
   schema (`player`, `step`, `day`, `hour`, `farms`, `market`, `town`, `private`).

```python
def run_episode(agent0, agent1, seed, episode_steps=720, turns_per_day=24,
                board_size=10, starting_money=3000):
    farms = [new_farm(board_size, starting_money) for _ in range(2)]
    privates = [new_private() for _ in range(2)]
    market = new_market()
    town = {"unlocked_shops": []}
    agents = [agent0, agent1]
    for step in range(episode_steps - 1):
        day, hour = step // turns_per_day, step % turns_per_day
        actions = [agents[i](build_obs(i, farms, privates, market, town,
                                       step, day, hour)) for i in range(2)]
        # ... apply, market, town, decay, end-of-day per the order above ...
    return (farms[0]["money"], farms[1]["money"])
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/anaconda3/bin/python -m pytest test_equivalence.py -q`
Expected: 20 PASSED. Any single-seed divergence is a `fastsim` bug — bisect by
comparing per-day farm state between the two simulators rather than guessing.

- [ ] **Step 5: Measure the speedup**

Run:
```bash
/opt/anaconda3/bin/python -c "
import importlib.util, time
from kaggle_environments import make
import fastsim
s=importlib.util.spec_from_file_location('m','main.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
t0=time.perf_counter(); env=make('kaggriculture',configuration={'episodeSteps':720,'seed':1}); env.run([m.agent,m.agent]); ref_dt=time.perf_counter()-t0
t0=time.perf_counter(); fastsim.run_episode(m.agent,m.agent,1); fast_dt=time.perf_counter()-t0
print(f'engine {ref_dt:.2f}s | fastsim {fast_dt:.2f}s | speedup {ref_dt/fast_dt:.1f}x')
"
```
Record the number in `VERSIONS.md`. **Decision point:** if the speedup is under
~3×, stop extending `fastsim` and use multiprocessing over the reference engine
instead — the spec's scope-control rule.

- [ ] **Step 6: Checkpoint**

Run: `/opt/anaconda3/bin/python -m pytest -q`
Expected: all tests in both files pass.

---

### Task 6: Parallel rollout runner

**Files:**
- Create: `rollout.py`
- Test: `test_rollout.py`

**Interfaces:**
- Consumes: `fastsim.run_episode`.
- Produces: `rollout.duel(agent_a_path, agent_b_path, seeds, workers=10) -> dict` with keys `wins_a`, `wins_b`, `mean_a`, `mean_b` — running both seat orders per seed.

- [ ] **Step 1: Write the failing test**

Create `test_rollout.py`:

```python
import rollout


def test_duel_runs_both_seat_orders_and_counts_wins():
    """A duel of an agent against itself must be symmetric in seat count."""
    res = rollout.duel("main.py", "main.py", seeds=[11, 12], workers=2)
    assert res["games"] == 4, "2 seeds x 2 seat orders"
    assert res["wins_a"] + res["wins_b"] == res["games"]
    assert abs(res["mean_a"] - res["mean_b"]) < 1e-6, (
        "self-duel means must match when both seats are played")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/anaconda3/bin/python -m pytest test_rollout.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'rollout'`

- [ ] **Step 3: Write minimal implementation**

Create `rollout.py`:

```python
"""Parallel head-to-head duels over fastsim."""
import importlib.util
from concurrent.futures import ProcessPoolExecutor

import fastsim

_CACHE = {}


def _load(path):
    if path not in _CACHE:
        spec = importlib.util.spec_from_file_location(f"ag_{abs(hash(path))}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _CACHE[path] = mod
    return _CACHE[path]


def _one(args):
    path_a, path_b, seed, swap = args
    a, b = _load(path_a).agent, _load(path_b).agent
    r = fastsim.run_episode(b, a, seed) if swap else fastsim.run_episode(a, b, seed)
    return (r[1], r[0]) if swap else (r[0], r[1])


def duel(agent_a_path, agent_b_path, seeds, workers=10):
    jobs = [(agent_a_path, agent_b_path, s, sw) for s in seeds for sw in (False, True)]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(_one, jobs))
    wins_a = sum(1 for a, b in results if a > b)
    wins_b = sum(1 for a, b in results if b > a)
    return {"games": len(results), "wins_a": wins_a, "wins_b": wins_b,
            "mean_a": sum(a for a, _ in results) / len(results),
            "mean_b": sum(b for _, b in results) / len(results)}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/anaconda3/bin/python -m pytest test_rollout.py -q`
Expected: PASS.

- [ ] **Step 5: Measure throughput**

Run:
```bash
/opt/anaconda3/bin/python -c "
import time, rollout
t0=time.perf_counter(); r=rollout.duel('main.py','main.py',seeds=list(range(11,21)),workers=10)
print(r, f'{time.perf_counter()-t0:.1f}s for {r[\"games\"]} games')
"
```
Record games/minute in `VERSIONS.md` — Phase 2 sizing depends on it.

- [ ] **Step 6: Checkpoint**

Run: `/opt/anaconda3/bin/python -m pytest -q`

---

### Task 7: Extract the strategic policy interface

**Files:**
- Create: `policy.py`
- Create: `test_policy.py`
- Modify: `main.py` (crop-choice site in the tile-allocation loop; market-order site)

**Interfaces:**
- Consumes: nothing from Tasks 1–6 (independent of `fastsim`).
- Produces: `policy.HeuristicPolicy` with methods
  `crop_for_tile(ctx) -> str | None` and `market_orders(ctx) -> list[list]`,
  where `ctx` is a dict carrying `day`, `hour`, `money`, `n_animals`,
  `n_have` (crop -> planted count), `shed`, `seeds`, `farm`, `market`.
  `main.py` exposes a module-level `POLICY` that Phase 2 swaps for a learned one.

**This task must not change behaviour.** It is a refactor: v8's decisions move
behind an interface, and the non-regression test proves the agent is unchanged.

- [ ] **Step 1: Write the failing test**

Create `test_policy.py`:

```python
"""The policy refactor must not change v8's behaviour at all."""
import importlib.util

import pytest
from kaggle_environments import make


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("seed", [11, 12, 13, 14, 15])
def test_refactored_agent_matches_archived_v8_exactly(seed):
    """Same seed, same opponent -> byte-identical action streams and rewards."""
    cur = _load("main.py", "cur")
    v8 = _load("versions/main_v8.py", "v8")

    def stream(mod):
        env = make("kaggriculture",
                   configuration={"episodeSteps": 720, "seed": seed})
        env.run([mod.agent, "starter"])
        return ([s[0].get("action") for s in env.steps],
                env.steps[-1][0].reward)

    got_actions, got_reward = stream(cur)
    want_actions, want_reward = stream(v8)
    assert got_reward == want_reward, f"seed={seed}: reward changed"
    assert got_actions == want_actions, f"seed={seed}: action stream changed"


def test_policy_exposes_the_two_decision_hooks():
    import policy
    p = policy.HeuristicPolicy()
    assert hasattr(p, "crop_for_tile")
    assert hasattr(p, "market_orders")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/anaconda3/bin/python -m pytest test_policy.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'policy'`

- [ ] **Step 3: Write minimal implementation**

Create `policy.py` holding the crop-priority and market-order logic currently
inline in `main.py`:

```python
"""Strategic decisions — the ~9.5% of emissions that are real choices.

The executor in main.py handles the mechanically-forced 97.4% (water a dry
plant, feed a hungry animal, harvest a ripe crop). Only the decisions below are
learnable, so only these are behind an interface that Phase 2 can swap.
"""


class HeuristicPolicy:
    """Reproduces v8 exactly. The floor that any learned policy must beat."""

    def __init__(self, melon_tiles=28, wheat_tiles=30, targets=None,
                 hand_ramp=((0, 4), (6, 6), (9, 12)), land_quadrants=3,
                 land_day=3, wheat_buffer_mult=1.5):
        self.melon_tiles = melon_tiles
        self.wheat_tiles = wheat_tiles
        self.targets = targets or {"COW": 8, "SHEEP": 6}
        self.hand_ramp = hand_ramp
        self.land_quadrants = land_quadrants
        self.land_day = land_day
        self.wheat_buffer_mult = wheat_buffer_mult

    def crop_plan(self, ctx):
        """Return [(crop, count), ...] claims in nearest-first tile order."""
        # Move the existing loop body from main.py verbatim.
        raise NotImplementedError

    def crop_for_tile(self, ctx):
        plan = self.crop_plan(ctx)
        return plan[0][0] if plan else None

    def market_orders(self, ctx):
        """Return the ordered market list. Move main.py's market block here."""
        raise NotImplementedError
```

Then in `main.py`, replace the inline tile-allocation loop and market block with
calls into a module-level `POLICY = policy.HeuristicPolicy()`. Keep every
constant's value identical so behaviour does not move.

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/anaconda3/bin/python -m pytest test_policy.py -q`
Expected: PASS — identical action streams and rewards on all 5 seeds. Any
difference means the refactor changed behaviour; fix `policy.py` until the
streams match rather than updating the test.

- [ ] **Step 5: Confirm the submission still works end to end**

Run:
```bash
/opt/anaconda3/bin/python -c "
from kaggle_environments import make
env = make('kaggriculture', configuration={'episodeSteps':720,'seed':7}, debug=True)
env.run(['main.py','starter'])
print([(s.status, s.reward) for s in env.steps[-1]])
"
```
Expected: both `DONE`; player 0 reward matches v8's on seed 7. This exercises
Kaggle's own file-path loading, which the importlib tests do not.

- [ ] **Step 6: Checkpoint**

Run: `/opt/anaconda3/bin/python -m pytest -q`
Then: `cp main.py versions/main_v9.py` and add a `VERSIONS.md` entry recording
that v9 is a behaviour-neutral refactor, with the fastsim speedup and duel
throughput measured in Tasks 5 and 6.

---

## Phase 2 (separate plan, written after Task 7)

Self-play PPO over `policy.LearnedPolicy`, trained against a frozen pool that
includes `HeuristicPolicy`. Sizing depends on the throughput measured in Tasks 5
and 6, which is why it is not planned yet. Ship gate: the learned policy
replaces v8 only if it wins head-to-head on holdout seeds, both seat orders.
Fallback if self-play is not beating v8 by **2026-09-09**: CMA-ES over
`HeuristicPolicy`'s constructor arguments, reusing `rollout.duel` as fitness.
