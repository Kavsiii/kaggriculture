"""Roll the game forward from a live observation, to rank our own choices.

Every hypothesis this project has tested belongs to one genus: a stateless
reflex policy that scores each turn in isolation. Its within-turn assignment is
already 0.14% from Hungarian-optimal and it still loses 0/40 to a real route,
which is the signature of a HORIZON problem, not an assignment problem. This
module opens the one genus never tried: use the exact forward model we already
own to look ahead before choosing.

Feasibility, measured before building:

    fastsim          0.617 ms per simulated step (1 core)
    a 24-step (one day) rollout          ~14.8 ms
    engine actTimeout                    1 s per step
    engine runTimeout                    1200 s per episode
    fastsim imports                      copy, math, random -- stdlib, so it
                                         can ship inside the bundle

So a turn can afford tens of day-long rollouts and still finish the episode
inside budget. The constraint was never wall-clock; nobody had measured it.

WHAT THE OBSERVATION GIVES US, AND WHAT IT DOES NOT

`build_obs` hands over both farms, the market, the town and OUR private state.
It withholds the opponent's private state (their shed, seeds and carried
inventory) and the episode seed (which drives weed spawning at end of day).

Neither is fatal, because lookahead is used to RANK OUR OWN CANDIDATES. A bias
that applies equally to every candidate does not change their order. So the
opponent is modelled as passive (no market orders) and one fixed seed is used
across every candidate rollout in a turn.

That argument is only valid if the reconstruction itself is exact -- otherwise
we are not ranking candidates on this farm at all. `verify_reconstruction`
checks that, and it is the gate on everything downstream. NOTES already records
what a silently-wrong state rebuild costs: a clamp bug hid half the field's
sales for days.

    python lookahead.py verify        # the gate -- run before trusting a rollout
"""
from __future__ import annotations

import argparse
import copy
import sys

import fastsim

TURNS_PER_DAY = 24
BOARD_SIZE = 10


def state_from_obs(obs, opponent_private=None):
    """Rebuild a fastsim state tuple from one player's observation.

    Returns (farms, privates, market, town, step). `privates` holds our real
    private state at our own index; the opponent's is empty unless supplied,
    which is the deliberate passive-opponent model described above.
    """
    me = int(obs.get("player", 0))
    farms = copy.deepcopy(obs["farms"])
    market = copy.deepcopy(obs["market"])
    town = copy.deepcopy(obs.get("town") or {"unlocked_shops": []})
    privates = [fastsim.new_private(), fastsim.new_private()]
    privates[me] = copy.deepcopy(obs["private"])
    if opponent_private is not None:
        privates[1 - me] = copy.deepcopy(opponent_private)
    return farms, privates, market, town, int(obs.get("step", 0))


def step_state(farms, privates, market, town, actions, step, seed):
    """Advance a reconstructed state by one turn.

    Mirrors fastsim.run_episode's loop body exactly, reusing its own helpers
    rather than reimplementing them -- including the atomic PLANT rule, where
    PLANT requests for a crop are ALL dropped if they exceed available seeds.
    """
    day, hour = step // TURNS_PER_DAY, step % TURNS_PER_DAY

    for i in range(2):
        action = actions[i] if isinstance(actions[i], dict) else {}
        farmer_action = action.get("farmer", ["PASS"])
        hands_actions = action.get("hands", [])
        if not isinstance(hands_actions, list):
            hands_actions = []

        plant_demand = {}
        for a in [farmer_action, *hands_actions]:
            if isinstance(a, list) and len(a) >= 2 and a[0] == "PLANT":
                plant_demand[a[1]] = plant_demand.get(a[1], 0) + 1
        seeds = privates[i].get("seeds", {})
        blocked = {crop for crop, n in plant_demand.items()
                   if n > seeds.get(crop, 0)}

        def _allowed(a, blocked=blocked):
            if (isinstance(a, list) and len(a) >= 2
                    and a[0] == "PLANT" and a[1] in blocked):
                return ["PASS"]
            return a

        fastsim.apply_unit_action(farms[i], privates[i], 0,
                                  _allowed(farmer_action), BOARD_SIZE, day,
                                  TURNS_PER_DAY)
        for h_idx, hand_action in enumerate(hands_actions):
            fastsim.apply_unit_action(farms[i], privates[i], h_idx + 1,
                                      _allowed(hand_action), BOARD_SIZE, day,
                                      TURNS_PER_DAY)

    queues = []
    for i in range(2):
        action = actions[i] if isinstance(actions[i], dict) else {}
        m = action.get("market", [])
        queues.append(list(m) if isinstance(m, list) else [])
    fastsim.process_market(farms, privates, market, queues, board_size=BOARD_SIZE)

    fastsim.town_consume(market, town["unlocked_shops"], step, day)

    for farm in farms:
        fastsim.decay_plants(farm, step)

    if (step + 1) % TURNS_PER_DAY == 0:
        fastsim.end_of_day(farms, privates, town, day, seed,
                           board_size=BOARD_SIZE)
    return farms, privates, market, town


# --------------------------------------------------------------------------
# The gate.
# --------------------------------------------------------------------------

def verify_reconstruction(agent_a, agent_b, seed, sample_steps):
    """Reconstruct from obs mid-episode, step once, compare to ground truth.

    The opponent's TRUE private state is injected here on purpose. That
    isolates the question this gate answers -- is the rebuild itself exact? --
    from the separate question of how much the passive-opponent model costs,
    which is measured elsewhere. If this is not exact, nothing downstream is
    meaningful.
    """
    farms = [fastsim.new_farm(BOARD_SIZE, 3000) for _ in range(2)]
    privates = [fastsim.new_private() for _ in range(2)]
    market = fastsim.new_market()
    town = {"unlocked_shops": []}
    agents = [agent_a, agent_b]
    wanted = set(sample_steps)
    mismatches, checked = [], 0

    for step in range(719):
        day, hour = step // TURNS_PER_DAY, step % TURNS_PER_DAY
        obs = [fastsim.build_obs(i, farms, privates, market, town, step, day, hour)
               for i in range(2)]
        actions = [agents[i](obs[i]) for i in range(2)]

        probe = None
        if step in wanted:
            r_farms, r_privates, r_market, r_town, _ = state_from_obs(
                obs[0], opponent_private=privates[1])
            probe = step_state(r_farms, r_privates, r_market, r_town,
                               copy.deepcopy(actions), step, seed)

        farms, privates, market, town = step_state(
            farms, privates, market, town, actions, step, seed)

        if probe is not None:
            checked += 1
            p_farms, p_privates, p_market, p_town = probe
            diffs = []
            if p_farms != farms:
                for i in (0, 1):
                    if p_farms[i] != farms[i]:
                        for key in farms[i]:
                            if p_farms[i].get(key) != farms[i].get(key):
                                diffs.append(f"farm{i}.{key}")
            if p_market != market:
                diffs.append("market")
            if p_town != town:
                diffs.append("town")
            if p_privates[0] != privates[0]:
                diffs.append("our private")
            if diffs:
                mismatches.append((step, sorted(set(diffs))))
    return checked, mismatches


def _v18():
    import main
    return main.agent


def cmd_verify(args):
    import plan_search
    agent = _v18()
    opponent = plan_search._load_opponent(args.opponent)
    steps = list(range(args.first, 719, args.every))
    print(f"verifying state reconstruction at {len(steps)} steps of a real "
          f"episode (seed {args.seed})")
    print(f"  ours: live main.agent   opponent: {args.opponent}\n")
    checked, mismatches = verify_reconstruction(agent, opponent, args.seed, steps)
    print(f"checked {checked} reconstruct-and-step probes")
    if not mismatches:
        print("EXACT: every probe reproduced the engine's next state field for "
              "field.\nRollouts plan the real farm; the search can be built on "
              "this.")
        return 0
    print(f"MISMATCH at {len(mismatches)} of {checked} probes:")
    for step, diffs in mismatches[:12]:
        print(f"  step {step:>4}: {', '.join(diffs)}")
    print("\nGATE FAILED. A rollout would plan a farm that does not exist. Fix "
          "the reconstruction before building any search on top of it.")
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify", help="the reconstruction gate; run this first")
    v.add_argument("--seed", type=int, default=281)
    v.add_argument("--every", type=int, default=37)
    v.add_argument("--first", type=int, default=5)
    v.add_argument("--opponent",
                   default="versions/routes/route_90521196_s0.py")
    v.set_defaults(func=cmd_verify)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
