import json
import zipfile

import fastsim
import imitation
import replay_imitation


def _replay(rewards=(100.0, 20.0), seed=101, team_names=("a", "b")):
    return {
        "id": 7,
        "rewards": list(rewards),
        "info": {"EpisodeId": 7, "seed": seed, "TeamNames": list(team_names)},
        "statuses": ["DONE", "DONE"],
        "steps": [
            [
                {"action": {"farmer": ["EAST"], "hands": [], "market": []}},
                {"action": {"farmer": ["WEST"], "hands": [], "market": []}},
            ],
            [
                {"action": {"farmer": ["PASS"], "hands": [], "market": []}},
                {"action": {"farmer": ["PASS"], "hands": [], "market": []}},
            ],
        ],
    }


def test_iter_replays_reads_json_and_zip(tmp_path):
    replay = _replay()
    path = tmp_path / "one.json"
    path.write_text(json.dumps(replay))
    zipped = tmp_path / "many.zip"
    with zipfile.ZipFile(zipped, "w") as z:
        z.writestr("one.json", json.dumps(replay))

    assert [r["id"] for r in replay_imitation.iter_replays(path)] == [7]
    assert [r["id"] for r in replay_imitation.iter_replays(zipped)] == [7]


def test_elite_selection_filters_reserved_seeds_and_duplicate_trajectories():
    high = _replay(rewards=(100.0, 10.0), seed=101)
    duplicate = _replay(rewards=(90.0, 5.0), seed=102, team_names=("copy", "d"))
    reserved = _replay(rewards=(200.0, 1.0), seed=31, team_names=("held", "out"))

    elite = replay_imitation.select_elite_players(
        [high, duplicate, reserved], percentile=0.5
    )

    assert [(x.episode_id, x.player, x.reward) for x in elite] == [(7, 0, 100.0)]


def test_tape_agent_returns_recorded_action_and_passes_after_tape_end():
    tape = replay_imitation.ReplayTapeAgent([ ["EAST"], ["HARVEST"] ])
    assert tape({"step": 0}) == {"farmer": ["EAST"], "hands": [], "market": []}
    assert tape({"step": 1}) == {"farmer": ["HARVEST"], "hands": [], "market": []}
    assert tape({"step": 3}) == {"farmer": ["PASS"], "hands": [], "market": []}


def test_tape_validation_detects_matching_and_mismatched_rewards(monkeypatch):
    replay = _replay(rewards=(1.0, 2.0))
    monkeypatch.setattr(fastsim, "run_episode", lambda *_args, **_kwargs: (1.0, 2.0))
    assert replay_imitation.validate_tape_replay(replay).matches

    monkeypatch.setattr(fastsim, "run_episode", lambda *_args, **_kwargs: (1.0, 3.0))
    assert not replay_imitation.validate_tape_replay(replay).matches


def _aligned_replay():
    """steps[i]["observation"] is the state AFTER steps[i]["action"] ran, so
    the action a state produced is recorded at the NEXT index."""
    pass_action = {"farmer": ["PASS"], "hands": [], "market": []}
    return {
        "id": 7,
        "rewards": [10.0, 20.0],
        "info": {"EpisodeId": 7, "seed": 101, "TeamNames": ["a", "b"]},
        "statuses": ["DONE", "DONE"],
        "steps": [
            [
                {"observation": {"day": 0, "tag": "s0"}, "action": dict(pass_action)},
                {"observation": {"day": 0}, "action": dict(pass_action)},
            ],
            [
                {"observation": {"day": 0, "tag": "s1"},
                 "action": {"farmer": ["WATER"], "hands": [], "market": []}},
                {"observation": {"day": 0}, "action": dict(pass_action)},
            ],
            [
                {"observation": {"day": 0, "tag": "s2"},
                 "action": {"farmer": ["HARVEST"], "hands": [], "market": []}},
                {"observation": {"day": 0}, "action": dict(pass_action)},
            ],
        ],
    }


def test_aligned_decisions_pairs_action_with_the_state_that_preceded_it():
    pairs = list(replay_imitation.aligned_decisions(_aligned_replay(), 0))

    assert [(obs["tag"], action["farmer"]) for obs, action in pairs] == [
        ("s0", ["WATER"]),
        ("s1", ["HARVEST"]),
    ]


def test_tape_actions_drop_the_unused_index_zero_action():
    assert [a["farmer"] for a in replay_imitation.tape_actions(_aligned_replay(), 0)] == [
        ["WATER"], ["HARVEST"],
    ]


def test_canonical_market_action_clamps_an_over_request_to_what_can_commit():
    # The engine commits market orders unit-by-unit and drops the order the
    # first time a unit cannot commit (kaggriculture.py:588-600), so
    # SELL WHEAT 5 against a shed holding 2 has exactly the effect of
    # SELL WHEAT 2. Canonicalising recovers the row instead of discarding it.
    ledger = _ledger(shed={"WHEAT": 2}, money=0.0)

    assert replay_imitation.canonical_market_action(["SELL", "WHEAT", 5], ledger) == ["SELL", "WHEAT", 2]


def test_canonical_market_action_drops_an_order_that_cannot_commit_at_all():
    ledger = _ledger(shed={"WHEAT": 0}, money=0.0)

    assert replay_imitation.canonical_market_action(["SELL", "WHEAT", 1], ledger) is None


def test_canonical_market_action_clamps_a_buy_to_affordable_units():
    ledger = _ledger(shed={}, money=70.0, prices={"WHEAT": 25})

    assert replay_imitation.canonical_market_action(["BUY_PRODUCT", "WHEAT", 3], ledger) == ["BUY_PRODUCT", "WHEAT", 2]


def test_canonical_market_action_leaves_atomic_orders_alone():
    ledger = _ledger(shed={}, money=10_000.0)

    assert replay_imitation.canonical_market_action(["HIRE"], ledger) == ["HIRE"]


def _ledger(shed, money, prices=None):
    return imitation.MarketLedger(money=money, shed=dict(shed), seeds={}, hands=0,
                                  hires_today=0, quadrants=1, prices=dict(prices or {}))


def test_tape_validation_tolerance_accepts_sub_one_percent_engine_version_drift():
    validation = replay_imitation.TapeValidation(
        7, 101, (133412.0, 140297.0), (133156.0, 140120.0)
    )

    assert validation.within(0.01)
    assert not validation.within(0.0001)
    assert not validation.matches
