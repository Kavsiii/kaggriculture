"""The field-proxy must stay a real opponent, not drift into a copy of us."""
import field_proxy
import main


def test_proxy_uses_the_measured_standing_tile_constants():
    # Measured from replay observations, not from PLANT actions: the field's
    # 66 wheat plantings are only ~31 simultaneous tiles.
    assert field_proxy.POLICY.strawberry_tiles == 40
    assert field_proxy.POLICY.melon_tiles == 11
    assert field_proxy.POLICY.wheat_tiles == 31
    assert field_proxy.POLICY.targets == {"COW": 8, "SHEEP": 6}


def test_proxy_is_not_our_shipped_agent():
    """A proxy that drifts into our own config would silently turn every
    gate back into a self-duel -- the exact failure that let v11 ship while
    losing to the field."""
    ours = main.POLICY
    theirs = field_proxy.POLICY
    differing = [
        name for name in ("strawberry_tiles", "melon_tiles", "wheat_tiles",
                          "targets", "hires_per_turn")
        if getattr(ours, name) != getattr(theirs, name)
    ]

    assert differing, "field proxy has converged onto our shipped knobs"


def test_proxy_exposes_a_callable_agent():
    action = field_proxy.agent({
        "player": 0, "step": 0, "day": 0, "hour": 0,
        "farms": [{"money": 3000, "tiles": [[None] * 10 for _ in range(10)],
                   "farmer": [4, 4], "hands": [], "unlocked_quadrants": ["NW"],
                   "hires_today": 0}] * 2,
        "private": {"shed": {}, "seeds": {}, "inventories": [{}]},
        "market": {"prices": {}, "inventory": {}},
        "town": {"unlocked_shops": []},
    })

    assert set(action) == {"farmer", "hands", "market"}
