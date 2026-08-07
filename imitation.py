"""Structured, legality-masked full-action imitation policy.

The model scores legal candidates rather than generating free-form action
strings.  It is deliberately NumPy-only so it can live in a Kaggle submission
bundle.  ``train_imitation.py`` is the optional Torch training counterpart.
"""
from __future__ import annotations

import copy
import dataclasses
import math

import numpy as np


BOARD_SIZE = 10
MAX_UNITS = 17                 # farmer + enough slots for all legal hands
HIDDEN = 64
MARKET_ITEMS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL", "FERTILIZER")
CROPS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON")
ANIMALS = ("GOOSE", "COW", "SHEEP")
SHOPS = ("BAKERY", "PIZZA_SHOP", "BRUNCH_SPOT", "YARN_STORE", "ICE_CREAM_SHOP", "PET_CAFE", "SMOOTHIE_SHOP", "FARMERS_MARKET")
UNIT_OPS = ("PASS", "NORTH", "SOUTH", "EAST", "WEST", "PICKUP", "DROP", "PLACE", "PLANT", "WATER", "HARVEST", "FERTILIZE", "BUILD_COOP", "BUILD_PASTURE", "FEED", "COLLECT_FERTILIZER", "CARE", "DIG")
MARKET_OPS = ("STOP", "BUY_SEED", "BUY_PRODUCT", "BUY_ANIMAL", "SELL", "HIRE", "BUY_LAND")
ALL_OPS = UNIT_OPS + MARKET_OPS
PASS_ACTION = {"farmer": ["PASS"], "hands": [], "market": []}
ARGS = MARKET_ITEMS + CROPS + ANIMALS
_OP_INDEX = {name: i for i, name in enumerate(ALL_OPS)}
_ARG_INDEX = {name: i for i, name in enumerate(ARGS)}

# Per cell: kind, crop, animal, yield, watered, consecutive-unwatered/unfed,
# fertilizer, occupied-animal, then board positions and compact global state.
TILE_CHANNELS = 8
STATE_DIM = 2 * BOARD_SIZE * BOARD_SIZE * TILE_CHANNELS + 2 * MAX_UNITS * 2 + 66
CANDIDATE_DIM = len(ALL_OPS) + len(ARGS) + 5  # op, arg, amount, actor, phase, slot, has-arg


@dataclasses.dataclass(frozen=True)
class Candidate:
    action: list
    features: np.ndarray


def _get(d, key, default=0):
    return d.get(key, default) if isinstance(d, dict) else default


def _tile_features(tile):
    """Normalised fixed representation of one public board cell."""
    out = np.zeros(TILE_CHANNELS, dtype=np.float32)
    if tile is None:
        return out
    if tile == "LOCKED":
        out[0] = 1.0
        return out
    if not isinstance(tile, dict):
        return out
    kind = tile.get("kind")
    kind_id = {"WEED": 2, "PLANT": 3, "PASTURE": 4, "COOP": 5}.get(kind, 6)
    out[0] = kind_id / 6
    out[1] = (_ARG_INDEX.get(tile.get("crop"), -1) + 1) / (len(ARGS) + 1)
    out[2] = (_ARG_INDEX.get(tile.get("animal"), -1) + 1) / (len(ARGS) + 1)
    out[3] = min(1.0, float(tile.get("yield_units", 0)) / 6)
    out[4] = float(bool(tile.get("watered_today") or tile.get("fed_today")))
    out[5] = min(1.0, float(tile.get("consecutive_unwatered", tile.get("consecutive_unfed", 0))) / 2)
    out[6] = float(bool(tile.get("fertilizer_available")))
    out[7] = float("animal" in tile)
    return out


def state_vector(obs):
    """Observation -> fixed float32 vector with board, private, market and town."""
    farms = _get(obs, "farms", []) or []
    values = []
    for player in range(2):
        farm = farms[player] if player < len(farms) else {}
        tiles = _get(farm, "tiles", []) or []
        for y in range(BOARD_SIZE):
            row = tiles[y] if y < len(tiles) else []
            for x in range(BOARD_SIZE):
                values.extend(_tile_features(row[x] if x < len(row) else "LOCKED"))
    for player in range(2):
        farm = farms[player] if player < len(farms) else {}
        positions = [_get(farm, "farmer", [-1, -1])] + list(_get(farm, "hands", []) or [])
        for unit in range(MAX_UNITS):
            pos = positions[unit] if unit < len(positions) else [-1, -1]
            values.extend([(_get(pos, 0, -1) + 1) / BOARD_SIZE if isinstance(pos, dict) else (pos[0] + 1) / BOARD_SIZE if isinstance(pos, (list, tuple)) and len(pos) > 0 else 0,
                           (_get(pos, 1, -1) + 1) / BOARD_SIZE if isinstance(pos, dict) else (pos[1] + 1) / BOARD_SIZE if isinstance(pos, (list, tuple)) and len(pos) > 1 else 0])
    private = _get(obs, "private", {}) or {}
    market = _get(obs, "market", {}) or {}
    prices, inventory = _get(market, "prices", {}) or {}, _get(market, "inventory", {}) or {}
    farms_summary = []
    for player in range(2):
        farm = farms[player] if player < len(farms) else {}
        farms_summary.extend([float(_get(farm, "money", 0)) / 100_000,
                              len(_get(farm, "hands", []) or []) / 16,
                              len(_get(farm, "unlocked_quadrants", []) or []) / 4,
                              float(_get(farm, "hires_today", 0)) / 16])
    values.extend([float(_get(obs, "day", 0)) / 30, float(_get(obs, "hour", 0)) / 24,
                   float(_get(obs, "player", 0))])
    values.extend(farms_summary)
    shed, seeds, invs = _get(private, "shed", {}) or {}, _get(private, "seeds", {}) or {}, _get(private, "inventories", []) or []
    values.extend([float(_get(shed, item, 0)) / 100 for item in MARKET_ITEMS + ANIMALS])
    values.extend([float(_get(seeds, crop, 0)) / 100 for crop in CROPS])
    values.extend([min(1.0, sum(float(_get(inv, item, 0)) for inv in invs) / 100) for item in MARKET_ITEMS + ANIMALS])
    values.extend([float(_get(prices, item, 0)) / 500 for item in MARKET_ITEMS])
    values.extend([np.clip((10_000 - float(_get(inventory, item, 10_000))) / 10_000, -1, 1) for item in MARKET_ITEMS])
    shops = set(_get(_get(obs, "town", {}) or {}, "unlocked_shops", []) or [])
    values.extend([float(shop in shops) for shop in SHOPS])
    # Keep the public contract fixed; reserve slots make extensions backward-compatible.
    if len(values) > STATE_DIM:
        raise AssertionError(f"state encoder overflow: {len(values)} > {STATE_DIM}")
    values.extend([0.0] * (STATE_DIM - len(values)))
    return np.asarray(values, dtype=np.float32)


def _action_features(action, actor=0, phase=0, slot=0):
    out = np.zeros(CANDIDATE_DIM, dtype=np.float32)
    op = action[0] if action else "PASS"
    out[_OP_INDEX.get(op, _OP_INDEX["PASS"])] = 1.0
    arg = action[1] if len(action) > 1 and isinstance(action[1], str) else None
    if arg in _ARG_INDEX:
        out[len(ALL_OPS) + _ARG_INDEX[arg]] = 1.0
    base = len(ALL_OPS) + len(ARGS)
    amount = action[2] if len(action) > 2 and isinstance(action[2], (int, float)) else 1 if op in ("PICKUP", "PLACE") else 0
    out[base:base + 5] = [min(1.0, float(amount) / 100), actor / max(1, MAX_UNITS - 1), float(phase), slot / 9, float(arg is not None)]
    return out


def _candidate(action, actor=0, phase=0, slot=0):
    return Candidate(list(action), _action_features(action, actor, phase, slot))


def _unit_position(obs, unit_index):
    player = int(_get(obs, "player", 0))
    farms = _get(obs, "farms", []) or []
    farm = farms[player] if player < len(farms) else {}
    positions = [_get(farm, "farmer", [0, 0])] + list(_get(farm, "hands", []) or [])
    if unit_index >= len(positions):
        return None, None
    pos = positions[unit_index]
    if not isinstance(pos, (list, tuple)) or len(pos) < 2:
        return None, None
    return (int(pos[0]), int(pos[1])), farm


def _at_shed(pos):
    return pos in {(4, 4), (5, 4), (4, 5), (5, 5)}


def unit_candidates(obs, unit_index):
    """Enumerate conservative legal actions for one currently active unit."""
    pos, farm = _unit_position(obs, unit_index)
    if pos is None:
        return [_candidate(["PASS"], unit_index)]
    private = _get(obs, "private", {}) or {}
    invs = _get(private, "inventories", []) or []
    inv = invs[unit_index] if unit_index < len(invs) and isinstance(invs[unit_index], dict) else {}
    shed, seeds = _get(private, "shed", {}) or {}, _get(private, "seeds", {}) or {}
    x, y = pos
    actions = [["PASS"]]
    for name, dx, dy in (("NORTH", 0, -1), ("SOUTH", 0, 1), ("WEST", -1, 0), ("EAST", 1, 0)):
        if 0 <= x + dx < BOARD_SIZE and 0 <= y + dy < BOARD_SIZE:
            actions.append([name])
    tiles = _get(farm, "tiles", []) or []
    tile = tiles[y][x] if y < len(tiles) and x < len(tiles[y]) else "LOCKED"
    if tile is None:
        for crop in CROPS:
            if _get(seeds, crop, 0) > 0:
                actions.append(["PLANT", crop])
        if _get(farm, "money", 0) >= 200:
            actions.append(["BUILD_COOP"])
        if _get(farm, "money", 0) >= 300:
            actions.append(["BUILD_PASTURE"])
    elif isinstance(tile, dict):
        kind = tile.get("kind")
        if kind == "WEED":
            actions.append(["DIG"])
        elif kind == "PLANT":
            if not tile.get("watered_today"):
                actions.append(["WATER"])
            if tile.get("yield_units", 0) > 0:
                actions.append(["HARVEST"])
            if _get(inv, "FERTILIZER", 0) > 0:
                actions.append(["FERTILIZE"])
            actions.append(["DIG"])
        elif kind in ("PASTURE", "COOP"):
            animal = tile.get("animal")
            if animal:
                if _get(inv, "WHEAT", 0) > 0 and not tile.get("fed_today"):
                    actions.append(["FEED"])
                # CARE needs an animal on the tile and cared_today false --
                # nothing more (kaggriculture.py:501-506). fed_today only
                # decides whether the bonus banks (refresh_animal), so gating
                # enumeration on it lost 37 of 39 residual teacher actions.
                if not tile.get("cared_today"):
                    actions.append(["CARE"])
                if tile.get("fertilizer_available"):
                    actions.append(["COLLECT_FERTILIZER"])
                if tile.get("yield_units", 0) > 0:
                    actions.append(["HARVEST"])
            else:
                required = "COOP" if kind == "COOP" else "PASTURE"
                for animal in ANIMALS:
                    if _get(inv, animal, 0) > 0 and ((animal == "GOOSE") == (required == "COOP")):
                        actions.append(["PLACE", animal])
    if _at_shed(pos):
        for item in MARKET_ITEMS + ANIMALS:
            count = int(_get(shed, item, 0))
            for amount in range(1, min(100, count) + 1):
                actions.append(["PICKUP", item, amount])
        if inv:
            actions.append(["DROP"])
    seen = set()
    return [_candidate(a, unit_index) for a in actions if not (tuple(a) in seen or seen.add(tuple(a)))]


@dataclasses.dataclass
class MarketLedger:
    money: float
    shed: dict
    seeds: dict
    hands: int
    hires_today: int
    quadrants: int
    prices: dict

    @classmethod
    def from_observation(cls, obs, shed=None):
        """Ledger for one observation.

        `shed` overrides the observation's own shed. Callers that are pricing
        a turn's market orders must pass
        ``replay_imitation.premarket_shed(obs, action)``: the interpreter runs
        every unit action before the market queue, so a same-turn DROP is
        already in the shed when SELL is quoted. The default is kept for
        callers that only want the observed state.
        """
        player = int(_get(obs, "player", 0))
        farms = _get(obs, "farms", []) or []
        farm = farms[player] if player < len(farms) else {}
        private, market = _get(obs, "private", {}) or {}, _get(obs, "market", {}) or {}
        if shed is None:
            shed = _get(private, "shed", {}) or {}
        return cls(float(_get(farm, "money", 0)), dict(shed),
                   dict(_get(private, "seeds", {}) or {}), len(_get(farm, "hands", []) or []),
                   int(_get(farm, "hires_today", 0)), len(_get(farm, "unlocked_quadrants", []) or []),
                   dict(_get(market, "prices", {}) or {}))

    def apply(self, action):
        op = action[0] if action else "STOP"
        item = action[1] if len(action) > 1 else None
        amount = int(action[2]) if len(action) > 2 else 1
        if op == "SELL":
            self.shed[item] = max(0, self.shed.get(item, 0) - amount)
        elif op == "BUY_SEED":
            cost = {"WHEAT": 10, "CARROT": 20, "TOMATO": 50, "STRAWBERRY": 100, "MELON": 80}.get(item, 0)
            self.money -= cost * amount
            self.seeds[item] = self.seeds.get(item, 0) + amount
        elif op == "BUY_PRODUCT":
            self.money -= self.prices.get(item, 0) * amount
            self.shed[item] = self.shed.get(item, 0) + amount
        elif op == "BUY_ANIMAL":
            cost = {"GOOSE": 300, "COW": 400, "SHEEP": 500}.get(item, 0)
            self.money -= cost * amount
            self.shed[item] = self.shed.get(item, 0) + amount
        elif op == "HIRE":
            self.money -= _fib(self.hires_today)
            self.hires_today += 1
            self.hands += 1
        elif op == "BUY_LAND":
            self.money -= (1000, 2000, 4000)[max(0, self.quadrants - 1)]
            self.quadrants += 1
        self.money = max(0.0, self.money)


def _fib(n):
    a, b = 1, 1
    for _ in range(max(0, n)):
        a, b = b, a + b
    return a


def market_candidates(obs, ledger, slot=0):
    """Legal market orders for the current projected ledger, plus STOP."""
    actions = [["STOP"]]
    for item in MARKET_ITEMS:
        for amount in range(1, min(100, int(ledger.shed.get(item, 0))) + 1):
            actions.append(["SELL", item, amount])
    seed_cost = {"WHEAT": 10, "CARROT": 20, "TOMATO": 50, "STRAWBERRY": 100, "MELON": 80}
    for crop, cost in seed_cost.items():
        for amount in range(1, min(100, int(ledger.money // cost)) + 1):
            actions.append(["BUY_SEED", crop, amount])
    for item in ("WHEAT", "FERTILIZER"):
        price = max(1, ledger.prices.get(item, 1))
        for amount in range(1, min(100, int(ledger.money // price)) + 1):
            actions.append(["BUY_PRODUCT", item, amount])
    for animal, cost in (("GOOSE", 300), ("COW", 400), ("SHEEP", 500)):
        for amount in range(1, min(10, int(ledger.money // cost)) + 1):
            actions.append(["BUY_ANIMAL", animal, amount])
    if ledger.money >= _fib(ledger.hires_today):
        actions.append(["HIRE"])
    if ledger.quadrants < 4 and ledger.money >= (1000, 2000, 4000)[ledger.quadrants - 1]:
        actions.append(["BUY_LAND"])
    return [_candidate(a, actor=0, phase=1, slot=slot) for a in actions]


def random_weights(rng, scale=0.05):
    return {
        "W_state": rng.normal(0, scale, (STATE_DIM, HIDDEN)).astype(np.float32),
        "b_state": np.zeros(HIDDEN, dtype=np.float32),
        "W_candidate": rng.normal(0, scale, (CANDIDATE_DIM, HIDDEN)).astype(np.float32),
        "b_candidate": np.zeros(HIDDEN, dtype=np.float32),
    }


def save_weights(path, arrays):
    np.savez(path, **arrays)


def load_weights(path):
    with np.load(path) as saved:
        arrays = {key: saved[key].astype(np.float32) for key in saved.files}
    wanted = {"W_state", "b_state", "W_candidate", "b_candidate"}
    if set(arrays) != wanted:
        raise ValueError(f"Not an imitation weight file; expected {sorted(wanted)}")
    if arrays["W_state"].shape != (STATE_DIM, HIDDEN) or arrays["W_candidate"].shape != (CANDIDATE_DIM, HIDDEN):
        raise ValueError("Imitation weight shape does not match this runtime")
    return arrays


def score_candidates(arrays, state, candidate_matrix):
    h = np.tanh(np.asarray(state, dtype=np.float32) @ arrays["W_state"] + arrays["b_state"])
    c = np.asarray(candidate_matrix, dtype=np.float32) @ arrays["W_candidate"] + arrays["b_candidate"]
    return c @ h


class ImitationAgent:
    """NumPy candidate scorer; ``fallback`` is only used if no candidate exists."""

    def __init__(self, weights_path, fallback=None):
        self.arrays = load_weights(weights_path)
        self.fallback = fallback

    def __call__(self, obs):
        state = state_vector(obs)
        fallback = self.fallback(obs) if self.fallback else copy.deepcopy(PASS_ACTION)
        player = int(_get(obs, "player", 0))
        farms = _get(obs, "farms", []) or []
        farm = farms[player] if player < len(farms) else {}
        n_units = 1 + len(_get(farm, "hands", []) or [])
        unit_actions = []
        for unit in range(n_units):
            candidates = unit_candidates(obs, unit)
            if not candidates:
                unit_actions.append((fallback.get("farmer") if unit == 0 else (fallback.get("hands") or [["PASS"]] * n_units)[unit - 1]) or ["PASS"])
                continue
            scores = score_candidates(self.arrays, state, np.stack([c.features for c in candidates]))
            unit_actions.append(copy.deepcopy(candidates[int(np.argmax(scores))].action))
        ledger = MarketLedger.from_observation(obs)
        orders = []
        for slot in range(10):
            candidates = market_candidates(obs, ledger, slot)
            scores = score_candidates(self.arrays, state, np.stack([c.features for c in candidates]))
            action = candidates[int(np.argmax(scores))].action
            if action == ["STOP"]:
                break
            orders.append(copy.deepcopy(action))
            ledger.apply(action)
        return {"farmer": unit_actions[0] if unit_actions else ["PASS"], "hands": unit_actions[1:], "market": orders}


def make_agent(weights_path, fallback=None):
    return ImitationAgent(weights_path, fallback=fallback)
