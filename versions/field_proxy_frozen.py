"""Field-proxy pinned to a frozen executor.

`field_proxy.py` imports the live `main`, so any executor change silently
changes the opponent too -- measured producing 100% and then 80% for
byte-identical code. Executor A/Bs must duel THIS module instead, which
imports `versions/frozen_v13.py` and therefore cannot drift.

Knobs are the field's measured standing tiles; see field_proxy.py for
their provenance.
"""
import importlib.util
import os

import policy


def _load_frozen():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frozen_v13.py")
    spec = importlib.util.spec_from_file_location("frozen_v13_executor", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_FROZEN = _load_frozen()

FIELD_KNOBS = {
    "strawberry_tiles": 40,
    "melon_tiles": 11,
    "wheat_tiles": 31,
    "targets": {"COW": 8, "SHEEP": 6},
    "land_quadrants": 3,
    "land_day": 7,
    "hires_per_turn": 4,
    "wheat_buffer_mult": 1.5,
}

POLICY = policy.HeuristicPolicy(**FIELD_KNOBS)


def agent(obs):
    return _FROZEN.agent_with_policy(obs, POLICY)
