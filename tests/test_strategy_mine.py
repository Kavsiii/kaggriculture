import strategy_mine


def _replay(actions_by_step, hands=(), rewards=(100.0, 50.0)):
    """One-player-of-interest replay in archive layout.

    steps[i]["observation"] is the state AFTER steps[i]["action"], so an
    action at index i responds to the observation at index i-1 -- the
    fixtures below are written in that layout deliberately.
    """
    pass_action = {"farmer": ["PASS"], "hands": [], "market": []}
    steps = [[{"observation": {"day": 0, "hour": 0,
                               "farms": [{"hands": list(hands), "unlocked_quadrants": ["NW"]},
                                         {"hands": [], "unlocked_quadrants": ["NW"]}]},
               "action": dict(pass_action)},
              {"observation": {"day": 0, "hour": 0}, "action": dict(pass_action)}]]
    for index, action in enumerate(actions_by_step, start=1):
        steps.append([
            {"observation": {"day": index // 24, "hour": index % 24,
                             "farms": [{"hands": list(hands), "unlocked_quadrants": ["NW"]},
                                       {"hands": [], "unlocked_quadrants": ["NW"]}]},
             "action": action},
            {"observation": {"day": index // 24, "hour": index % 24}, "action": dict(pass_action)},
        ])
    return {"info": {"EpisodeId": 1, "seed": 7}, "rewards": list(rewards),
            "statuses": ["DONE", "DONE"], "steps": steps}


def test_mine_counts_plant_actions_by_crop():
    replay = _replay([
        {"farmer": ["PLANT", "MELON"], "hands": [["PLANT", "MELON"]], "market": []},
        {"farmer": ["PLANT", "WHEAT"], "hands": [], "market": []},
        {"farmer": ["PASS"], "hands": [], "market": []},
    ])

    mined = strategy_mine.mine([replay])

    assert mined["crop_tile_counts"]["MELON"]["median"] == 2
    assert mined["crop_tile_counts"]["WHEAT"]["median"] == 1


def test_mine_counts_animals_placed():
    replay = _replay([
        {"farmer": ["PLACE", "COW"], "hands": [["PLACE", "SHEEP"]], "market": []},
        {"farmer": ["PLACE", "COW"], "hands": [], "market": []},
    ])

    mined = strategy_mine.mine([replay])

    assert mined["animal_targets"]["COW"]["median"] == 2
    assert mined["animal_targets"]["SHEEP"]["median"] == 1


def test_mine_reports_wasted_market_orders():
    # SELL against an empty shed commits nothing; the engine drops it.
    replay = _replay([
        {"farmer": ["PASS"], "hands": [], "market": [["SELL", "WHEAT", 1]]},
    ])

    mined = strategy_mine.mine([replay])

    assert mined["market_orders"]["total"] == 1
    assert mined["market_orders"]["wasted"] == 1


def test_mine_reports_spread_not_only_a_point_estimate():
    """A knob that varies across episodes is adaptive; one that does not is a
    constant. Task 5 must be able to tell them apart."""
    low = _replay([{"farmer": ["PLANT", "MELON"], "hands": [], "market": []}])
    high = _replay([{"farmer": ["PLANT", "MELON"], "hands": [["PLANT", "MELON"]], "market": []}])

    mined = strategy_mine.mine([low, high])

    melon = mined["crop_tile_counts"]["MELON"]
    assert melon["min"] == 1 and melon["max"] == 2
    assert melon["p25"] < melon["p75"], "spread collapsed to a point estimate"
    assert melon["episodes"] == 2
