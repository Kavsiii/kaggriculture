import audit


def _obs(hour=5, tiles=None, shed=None, seeds=None, prices=None, inventories=None):
    board = tiles if tiles is not None else [[None] * 10 for _ in range(10)]
    return {
        "player": 0, "day": 3, "hour": hour,
        "farms": [{"money": 1000.0, "tiles": board, "farmer": [4, 4], "hands": [],
                   "unlocked_quadrants": ["NW"], "hires_today": 0}] * 2,
        "private": {"shed": shed or {}, "seeds": seeds or {},
                    "inventories": inventories or [{}]},
        "market": {"prices": prices or {}, "inventory": {}},
        "town": {"unlocked_shops": []},
    }


def _act(farmer=None, hands=None, market=None):
    return {"farmer": farmer or ["PASS"], "hands": hands or [], "market": market or []}


def test_hour23_planting_is_counted():
    """A seed starts consecutive_unwatered=1 and the end-of-day refresh runs
    on that same step, so an hour-23 plant is weeded before it can be watered."""
    out = audit.audit_stream([(_obs(hour=23), _act(["PLANT", "MELON"]))])

    assert out["hour23_plantings"] == 1


def test_planting_at_hour_22_is_not_counted():
    out = audit.audit_stream([(_obs(hour=22), _act(["PLANT", "MELON"]))])

    assert out.get("hour23_plantings", 0) == 0


def test_crop_turning_into_a_weed_is_counted_as_a_death():
    live = [[None] * 10 for _ in range(10)]
    live[1][1] = {"kind": "PLANT", "crop": "MELON", "yield_units": 0}
    dead = [[None] * 10 for _ in range(10)]
    dead[1][1] = {"kind": "WEED"}

    out = audit.audit_stream([(_obs(tiles=live), _act()), (_obs(tiles=dead), _act())])

    assert out["crop_died_unwatered"] == 1


def test_unsold_stock_is_valued_because_it_scores_zero():
    out = audit.audit_stream([(_obs(shed={"MILK": 4}, prices={"MILK": 160},
                                    inventories=[{"MILK": 1}]), _act())])

    assert out["unsold_value_final"] == 800


def test_market_order_that_commits_nothing_is_counted_as_waste():
    out = audit.audit_stream([(_obs(shed={}), _act(market=[["SELL", "WHEAT", 3]]))])

    assert out["market_orders_wasted"] == 1


def test_op_mix_and_pass_rate_are_reported():
    pairs = [(_obs(), _act(["PASS"], hands=[["WATER"], ["NORTH"]]))]

    out = audit.audit_stream(pairs)

    assert out["unit_actions"] == 3 and out["productive"] == 1
    assert out["moving"] == 1 and out["pass"] == 1


def test_summarise_reports_prevalence_not_only_totals():
    out = audit.summarise([{"hour23_plantings": 2, "unit_actions": 100},
                           {"hour23_plantings": 0, "unit_actions": 100}])

    assert out["hour23_plantings"]["mean"] == 1.0
    assert out["hour23_plantings"]["episodes_affected"] == 1
    assert out["episodes"] == 2


def test_executor_internal_counters_are_absent_by_design():
    """Whether a unit idled while eligible for a pending job needs the
    executor's job list, which is unobservable for the field. Reporting it
    would be a false comparison."""
    out = audit.audit_stream([(_obs(), _act())])

    assert "idle_with_eligible_job" not in out
