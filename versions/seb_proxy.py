"""⛔ RETIRED 2026-08-09 — DO NOT GRADE WITH THIS.

The kill criteria in `kill_check.py` returned RETIRE: v18 read 48.6% win rate
on 72 ladder episodes against a 60.5% floor. Four instruments have now been
built and all four failed to predict a ladder outcome — this one worst of all.

Rank-1's constants inside our executor. Saturated at 100% and inverted for
the same reason as field_proxy_v2.

Kept only so the historical numbers in NOTES.md can be reproduced. See the
instrument audit at the top of NOTES.md before using anything here.
"""

"""The rank-1 agent's strategy as a duel opponent.

Separate module because `rollout._load` resolves one `agent` per path. The
constants and their provenance live in `field_proxy_v2.py`.
"""
import importlib.util
import os

_spec = importlib.util.spec_from_file_location(
    "field_proxy_v2_for_seb",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "field_proxy_v2.py"))
_proxy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_proxy)


def agent(obs):
    return _proxy._frozen.agent_with_policy(obs, _proxy.SEB)
