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
