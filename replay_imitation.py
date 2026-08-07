"""Replay ingestion, elite-teacher selection, and tape-agent validation.

This module only consumes official replay JSON/ZIP files.  It never downloads
or executes another competitor's code.  The compact manifest written by
``write_elite_manifest`` records the provenance and action tape of each
selected teacher so future training runs can be audited and reproduced.
"""
from __future__ import annotations

import copy
import dataclasses
import gzip
import hashlib
import json
import math
from pathlib import Path
import zipfile

import fastsim
import imitation
import numpy as np


RESERVED_SEEDS = frozenset(range(31, 51))
PASS_ACTION = {"farmer": ["PASS"], "hands": [], "market": []}


@dataclasses.dataclass(frozen=True)
class ElitePlayer:
    """One replay participant selected as a behavior-cloning teacher."""

    episode_id: int | str
    player: int
    team: str
    seed: int | None
    reward: float
    fingerprint: str
    actions: tuple


@dataclasses.dataclass(frozen=True)
class TapeValidation:
    episode_id: int | str
    seed: int
    expected: tuple[float, float]
    actual: tuple[float, float]

    @property
    def matches(self):
        return self.expected == self.actual

    def within(self, tolerance=0.01):
        """Selection filter for tapes usable as fixed-seed benchmarks.

        Exact reproduction is unattainable and must never be gated on: the
        public archives were produced by kaggle-environments 1.32.3
        (``module_version`` in every replay) and we simulate with 1.32.4.

        Measured over 40 correctly aligned player-tapes, reproduction drift
        is median 0.32%, p75 1.48%, p90 2.16%, with a tail to 16% -- so this
        is a per-tape *filter*, not a pass/fail on alignment.  The default
        keeps 68% of tapes; 3% would keep 97%.  Alignment itself is checked
        by comparison instead (see tests/test_replay_alignment_archive.py):
        a correctly aligned tape lands within a few percent while the
        same-index pairing is off by ~79%.
        """
        return all(abs(a - e) <= tolerance * max(1.0, abs(e))
                   for e, a in zip(self.expected, self.actual))


def iter_replays(path):
    """Yield replay dicts from a JSON replay, a ZIP of them, or a directory.

    ZIP members are decoded one at a time.  The official archive expands to
    tens of gigabytes, so this deliberately never extracts it to disk.

    ``.json.gz`` is the on-disk form used by ``tools/fetch_episodes.py``: a
    raw replay is ~14 MB and compresses ~22x, so per-episode downloads are
    stored compressed.  A directory yields every replay it contains, sorted,
    which is how the cohort cache is read.
    """
    path = Path(path)
    if path.is_dir():
        for child in sorted(path.iterdir()):
            if child.name.endswith((".json", ".json.gz")):
                yield from iter_replays(child)
        return
    if path.name.endswith(".json.gz"):
        with gzip.open(path, "rt") as fh:
            yield json.load(fh)
        return
    if path.suffix.lower() == ".json":
        with path.open() as fh:
            yield json.load(fh)
        return
    if path.suffix.lower() != ".zip":
        raise ValueError(
            f"Unsupported replay source {path}; expected .json, .json.gz, "
            f".zip or a directory")
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if not name.endswith(".json"):
                continue
            try:
                with archive.open(name) as fh:
                    yield json.load(fh)
            except (OSError, ValueError, json.JSONDecodeError, UnicodeDecodeError):
                # Public archives occasionally contain malformed/partial files;
                # they cannot be reliable behavior-cloning teachers.
                continue


def _episode_id(replay):
    info = replay.get("info") or {}
    return info.get("EpisodeId", replay.get("id", replay.get("title", "unknown")))


def _seed(replay):
    seed = (replay.get("info") or {}).get("seed")
    try:
        return int(seed) if seed is not None else None
    except (TypeError, ValueError):
        return None


def _player_actions(replay, player):
    actions = []
    for step in replay.get("steps") or []:
        entry = step[player] if isinstance(step, list) and player < len(step) else {}
        action = entry.get("action") if isinstance(entry, dict) else None
        actions.append(action if isinstance(action, dict) else PASS_ACTION)
    return tuple(actions)


def aligned_decisions(replay, player):
    """Yield ``(observation, action)`` where ``action`` is the RESPONSE to
    ``observation``.

    The archive stores ``steps[i]["observation"]`` as the state *after*
    ``steps[i]["action"]`` was applied, so the action a state produced is
    recorded at the NEXT index.  Pairing them at the same index leaks the
    action's own effect into its features -- and does so silently, because
    it inflates held-out action accuracy while producing a policy that
    cannot act.

    Verified two ways on episode 89819683:
      * At index 1 the recorded money is 2058 = 3000 - 2 (two HIRE) - 400
        (COW) - 480 (6 MELON seed) - 60 (6 WHEAT seed), exactly the cost of
        index 1's *own* market orders.
      * Replaying the tapes through the real engine at the recorded seed
        scores (28351, 28357) at shift 0 against a recorded (133412,
        140297), and (133156, 140120) at shift +1.
    """
    steps = replay.get("steps") or []
    for index in range(len(steps) - 1):
        here, following = steps[index], steps[index + 1]
        if not (isinstance(here, list) and isinstance(following, list)):
            continue
        if player >= len(here) or player >= len(following):
            continue
        observation = (here[player] or {}).get("observation")
        action = (following[player] or {}).get("action")
        if isinstance(observation, dict) and isinstance(action, dict):
            yield observation, action


def tape_actions(replay, player):
    """Action tape indexed by engine step.

    Index 0 of a replay holds the environment's own reset entry, whose
    action no agent produced; dropping it is what shifts the tape into
    alignment with the engine's step numbering.
    """
    return tuple(action for _, action in aligned_decisions(replay, player))


def action_fingerprint(actions):
    """Stable hash used to collapse copied/open-loop teacher trajectories."""
    encoded = json.dumps(list(actions), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def _is_active(actions):
    for action in actions:
        if action.get("farmer") not in (None, ["PASS"]):
            return True
        if action.get("hands") or action.get("market"):
            return True
    return False


def replay_players(replay):
    """Return valid, active replay participants with their full action tape."""
    rewards = replay.get("rewards") or []
    names = ((replay.get("info") or {}).get("TeamNames")) or []
    statuses = replay.get("statuses") or []
    seed = _seed(replay)
    if seed in RESERVED_SEEDS:
        return []
    out = []
    for player, raw_reward in enumerate(rewards[:2]):
        try:
            reward = float(raw_reward)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(reward):
            continue
        # Some exported formats hold final statuses; reject an explicit error.
        if player < len(statuses) and str(statuses[player]).upper() == "ERROR":
            continue
        actions = _player_actions(replay, player)
        if not _is_active(actions):
            continue
        out.append(ElitePlayer(
            episode_id=_episode_id(replay), player=player,
            team=str(names[player]) if player < len(names) else "?",
            seed=seed, reward=reward, fingerprint=action_fingerprint(actions),
            actions=actions,
        ))
    return out


def select_elite_players(replays, percentile=0.05):
    """Select a de-duplicated elite slice by final bank across ``replays``.

    At least one player is retained when valid examples exist.  Deduplication
    happens after ranking, retaining the highest-bank representative of an
    identical trajectory.
    """
    if not 0 < percentile <= 1:
        raise ValueError("percentile must be in (0, 1]")
    players = [p for replay in replays for p in replay_players(replay)]
    players.sort(key=lambda p: (-p.reward, str(p.episode_id), p.player))
    seen = set()
    unique = []
    for player in players:
        if player.fingerprint in seen:
            continue
        seen.add(player.fingerprint)
        unique.append(player)
    return unique[:max(1, math.ceil(len(unique) * percentile))] if unique else []


def write_elite_manifest(sources, output_path, percentile=0.05):
    """Create a gzip JSONL provenance/action manifest from replay sources."""
    replays = []
    for source in sources:
        replays.extend(iter_replays(source))
    elite = select_elite_players(replays, percentile=percentile)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    opener = gzip.open if output_path.suffix == ".gz" else open
    with opener(output_path, "wt") as fh:
        for player in elite:
            fh.write(json.dumps({
                "episode_id": player.episode_id, "player": player.player,
                "team": player.team, "seed": player.seed, "reward": player.reward,
                "fingerprint": player.fingerprint, "actions": player.actions,
            }, separators=(",", ":")) + "\n")
    return elite


class ReplayTapeAgent:
    """A deterministic agent that emits one recorded player's action tape."""

    def __init__(self, actions):
        self.actions = tuple(copy.deepcopy(list(actions)))

    def __call__(self, obs):
        step = int((obs or {}).get("step", 0))
        if 0 <= step < len(self.actions):
            action = self.actions[step]
            if isinstance(action, dict):
                return copy.deepcopy(action)
            # A short form is convenient in hand-written tests and notebooks.
            if isinstance(action, list):
                return {"farmer": copy.deepcopy(action), "hands": [], "market": []}
        return copy.deepcopy(PASS_ACTION)


def validate_tape_replay(replay):
    """Replay both recorded sides in fastsim and compare final banks exactly."""
    rewards = replay.get("rewards") or []
    if len(rewards) < 2:
        raise ValueError("Replay has no two-player reward vector")
    seed = _seed(replay)
    if seed is None:
        raise ValueError("Replay is missing a numeric seed")
    actual = tuple(float(x) for x in fastsim.run_episode(
        ReplayTapeAgent(tape_actions(replay, 0)),
        ReplayTapeAgent(tape_actions(replay, 1)),
        seed,
    ))
    expected = (float(rewards[0]), float(rewards[1]))
    return TapeValidation(_episode_id(replay), seed, expected, actual)


def _normalise_action(action):
    """Normalise optional one-unit PICKUP/PLACE arity for candidate matching."""
    if not isinstance(action, list) or not action:
        return ["PASS"]
    action = list(action)
    if action[0] == "PICKUP" and len(action) == 2:
        action.append(1)
    return action


SEED_COSTS = {"WHEAT": 10, "CARROT": 20, "TOMATO": 50, "STRAWBERRY": 100, "MELON": 80}
ANIMAL_COSTS = {"GOOSE": 300, "COW": 400, "SHEEP": 500}


SHED_CAPACITY = 100


def _shed_access_tiles(board_size=10):
    half = board_size // 2
    return {(half - 1, half - 1), (half, half - 1),
            (half - 1, half), (half, half)}


def premarket_shed(observation, action, player=None, board_size=10):
    """The shed as `_process_market` will see it, not as the observation shows.

    The interpreter applies every unit action *before* running the market
    queue (`kaggriculture.py:912-918`), so a unit that DROPs eight melons on a
    shed-access tile has already deposited them when that same turn's
    ``SELL MELON 8`` is quoted.  Clamping SELL against the observation's shed
    therefore reports a legal order as committing nothing.

    This is not a rounding error on agents that haul: it silently erased most
    of the top cohort's income when their episodes were priced from their
    tapes, because they DROP roughly four times as often as we do.  Any
    counter that asks "could this order commit?" -- market waste especially --
    must be computed against this shed.

    Positions are ``[x, y]`` and tiles index ``tiles[y][x]``
    (`kaggriculture.py:131`, `:306`).
    """
    private = observation.get("private") or {}
    shed = dict(private.get("shed") or {})
    inventories = private.get("inventories") or []
    farms = observation.get("farms") or []
    index = observation.get("player", 0) if player is None else player
    farm = farms[index] if index < len(farms) else {}
    positions = [farm.get("farmer")] + list(farm.get("hands") or [])
    access = _shed_access_tiles(board_size)

    unit_actions = [action.get("farmer") or ["PASS"]] + list(action.get("hands") or [])
    for idx, unit_action in enumerate(unit_actions):
        if not isinstance(unit_action, list) or not unit_action:
            continue
        op = unit_action[0]
        if op not in ("DROP", "PICKUP"):
            continue
        pos = positions[idx] if idx < len(positions) else None
        if not (isinstance(pos, list) and len(pos) == 2):
            continue
        if (pos[0], pos[1]) not in access:
            continue
        if op == "DROP":
            carried = inventories[idx] if idx < len(inventories) else {}
            for item, count in (carried or {}).items():
                if count <= 0:
                    continue
                room = max(0, SHED_CAPACITY - sum(shed.values()))
                shed[item] = shed.get(item, 0) + min(int(count), room)
        else:
            if len(unit_action) < 2:
                continue
            item = unit_action[1]
            count = int(unit_action[2]) if len(unit_action) >= 3 else 1
            shed[item] = max(0, shed.get(item, 0) - max(0, count))
    return shed


def canonical_market_action(action, ledger):
    """Clamp a teacher's market order to the units that can actually commit.

    The engine fills market orders unit-by-unit and abandons the order the
    first time a unit fails (kaggriculture.py:588-600), so an over-request
    has exactly the effect of the clamped request -- ``SELL WHEAT 5`` against
    a shed holding 2 *is* ``SELL WHEAT 2``.  Slots are independent: each is
    parsed and run fresh (kaggriculture.py:540-546), so a failed order does
    not poison the ones after it.

    Teachers over-request constantly, which is why 31 of 32 residual market
    misses were SELL.  Clamping recovers those rows and, more importantly,
    trains the model to emit the achievable order rather than the wasteful
    one.  Returns ``None`` when not a single unit could commit.

    Quantities are clamped against a static price snapshot; the engine
    re-quotes after every unit, so this is exact for SELL/BUY_SEED/BUY_ANIMAL
    and approximate for BUY_PRODUCT.
    """
    if not isinstance(action, list) or not action:
        return None
    op = action[0]
    if op in ("HIRE", "BUY_LAND", "STOP"):
        return list(action)
    if len(action) < 3:
        return list(action)
    item = action[1]
    try:
        requested = int(action[2])
    except (TypeError, ValueError):
        return None
    if requested <= 0:
        return None
    if op == "SELL":
        affordable = int(ledger.shed.get(item, 0))
    elif op == "BUY_SEED":
        affordable = int(ledger.money // SEED_COSTS[item]) if item in SEED_COSTS else 0
    elif op == "BUY_ANIMAL":
        affordable = int(ledger.money // ANIMAL_COSTS[item]) if item in ANIMAL_COSTS else 0
    elif op == "BUY_PRODUCT":
        affordable = int(ledger.money // max(1, ledger.prices.get(item, 1)))
    else:
        return list(action)
    allowed = min(requested, affordable)
    return [op, item, allowed] if allowed > 0 else None


def _find_candidate(candidates, action):
    target = _normalise_action(action)
    for index, candidate in enumerate(candidates):
        if candidate.action == target:
            return index
    return None


def _decision_rows(replay, player, rng, negatives_per_choice):
    """Yield sampled-softmax imitation rows for one replay participant.

    A row contains one expert choice and uniformly sampled *legal* competing
    candidates.  This keeps the persisted corpus compact while training the
    same candidate scorer used at submission time.

    Pairing comes from ``aligned_decisions``: the teacher's action lives one
    index later than the state that produced it.
    """
    for obs, action in aligned_decisions(replay, player):
        state = imitation.state_vector(obs)
        unit_actions = [action.get("farmer", ["PASS"])] + list(action.get("hands") or [])
        for unit, teacher_action in enumerate(unit_actions):
            candidates = imitation.unit_candidates(obs, unit)
            label = _find_candidate(candidates, teacher_action)
            if label is not None:
                yield _sampled_row(state, candidates, label, rng, negatives_per_choice)
        ledger = imitation.MarketLedger.from_observation(obs)
        for slot, teacher_action in enumerate(action.get("market") or []):
            if slot >= 10:
                break
            # Clamp before matching AND before projecting: applying an order
            # the engine would only partially fill desynchronises the ledger
            # from reality for every later slot.
            committed = canonical_market_action(teacher_action, ledger)
            if committed is None:
                continue
            candidates = imitation.market_candidates(obs, ledger, slot)
            label = _find_candidate(candidates, committed)
            if label is not None:
                yield _sampled_row(state, candidates, label, rng, negatives_per_choice)
            ledger.apply(committed)


def _sampled_row(state, candidates, label, rng, negatives_per_choice):
    choices = [i for i in range(len(candidates)) if i != label]
    if choices:
        selected = rng.choice(choices, size=negatives_per_choice, replace=len(choices) < negatives_per_choice)
        negatives = np.stack([candidates[int(i)].features for i in selected]).astype(np.float16)
        mask = np.ones(negatives_per_choice, dtype=np.bool_)
    else:
        negatives = np.zeros((negatives_per_choice, imitation.CANDIDATE_DIM), dtype=np.float16)
        mask = np.zeros(negatives_per_choice, dtype=np.bool_)
    return (state.astype(np.float16), candidates[label].features.astype(np.float16), negatives, mask)


def build_imitation_dataset(sources, output_path, percentile=0.05, max_examples=50_000,
                            negatives_per_choice=15, seed=0):
    """Stream public archives into a compact sampled-softmax ``.npz`` corpus.

    Selection is calculated independently per source (one source is normally
    one daily official archive).  A deterministic reservoir sample bounds
    storage and makes reruns reproducible without extracting any archive.
    """
    if max_examples <= 0 or negatives_per_choice <= 0:
        raise ValueError("max_examples and negatives_per_choice must be positive")
    selected = {}
    for source in sources:
        for teacher in select_elite_players(iter_replays(source), percentile=percentile):
            selected[(str(teacher.episode_id), teacher.player)] = teacher
    rng = np.random.default_rng(seed)
    rows, seen = [], 0
    for source in sources:
        for replay in iter_replays(source):
            episode_id = str(_episode_id(replay))
            for player in range(2):
                if (episode_id, player) not in selected:
                    continue
                for row in _decision_rows(replay, player, rng, negatives_per_choice):
                    seen += 1
                    if len(rows) < max_examples:
                        rows.append(row)
                    else:
                        replace = int(rng.integers(seen))
                        if replace < max_examples:
                            rows[replace] = row
    if not rows:
        raise ValueError("No trainable teacher decisions found in selected replays")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output_path,
        states=np.stack([r[0] for r in rows]),
        positives=np.stack([r[1] for r in rows]),
        negatives=np.stack([r[2] for r in rows]),
        negative_mask=np.stack([r[3] for r in rows]),
        metadata=np.array(json.dumps({
            "examples_seen": seen, "examples_saved": len(rows),
            "teachers": len(selected), "percentile": percentile,
            "negatives_per_choice": negatives_per_choice, "seed": seed,
        })),
    )
    return {"examples_seen": seen, "examples_saved": len(rows), "teachers": len(selected)}
