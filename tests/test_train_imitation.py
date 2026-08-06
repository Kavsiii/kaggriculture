import json

import numpy as np

import imitation
import replay_imitation
import train_imitation


def _obs():
    farm = {
        "money": 3000, "tiles": [[None] * 10 for _ in range(10)],
        "farmer": [4, 4], "hands": [], "unlocked_quadrants": ["NW"], "hires_today": 0,
    }
    return {
        "player": 0, "step": 0, "day": 0, "hour": 0, "farms": [farm, farm],
        "private": {"shed": {"WHEAT": 2}, "seeds": {"WHEAT": 1}, "inventories": [{}]},
        "market": {"prices": {x: 10 for x in imitation.MARKET_ITEMS},
                   "inventory": {x: 10000 for x in imitation.MARKET_ITEMS}},
        "town": {"unlocked_shops": []},
    }


def _replay():
    obs = _obs()
    return {
        "id": 42, "rewards": [1000, 10],
        "info": {"EpisodeId": 42, "seed": 101, "TeamNames": ["winner", "loser"]},
        "steps": [[
            {"observation": obs, "action": {"farmer": ["PICKUP", "WHEAT", 1], "hands": [], "market": []}},
            {"observation": {**obs, "player": 1}, "action": {"farmer": ["PASS"], "hands": [], "market": []}},
        ]] * 4,
    }


def test_dataset_builder_and_trainer_round_trip(tmp_path):
    source = tmp_path / "replay.json"
    source.write_text(json.dumps(_replay()))
    data = tmp_path / "train.npz"
    stats = replay_imitation.build_imitation_dataset([source], data, percentile=0.5,
                                                     max_examples=20, negatives_per_choice=3)
    assert stats["examples_saved"] > 1
    weights = tmp_path / "imitation.npz"
    metrics = train_imitation.train(data, weights, epochs=1, batch_size=4)
    assert weights.exists()
    assert 0 <= metrics["validation_choice_accuracy"] <= 1
    assert imitation.load_weights(weights)["W_state"].shape == (imitation.STATE_DIM, imitation.HIDDEN)
