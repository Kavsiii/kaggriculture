"""Mine Kaggriculture replays for what strong agents actually do.

Reads replays straight out of the daily-dataset zip (they unpack to ~21 GB, so
we never extract). Usage:
    python analyze_episodes.py episodes/kaggriculture-episodes-2026-08-04.zip [n]
    python analyze_episodes.py episodes/episode-90231159-replay.json
"""
import collections
import json
import sys
import zipfile

I0 = 10000
PREMIUM = ("WOOL", "MILK", "MELON", "STRAWBERRY", "TOMATO", "CARROT", "EGG", "WHEAT", "FERTILIZER")
TURNS_PER_DAY = 24


def fingerprint(rep):
    """One replay -> per-player dict of what that agent did."""
    steps = rep["steps"]
    rewards = rep.get("rewards") or [None, None]
    names = (rep.get("info") or {}).get("TeamNames") or ["?", "?"]
    out = []
    for p in range(2):
        acts = collections.Counter()
        market = collections.Counter()
        sold = collections.Counter()
        bought = collections.Counter()
        first_day = {}          # market op -> first day seen
        hands_by_day = {}
        quadrants = 1
        for t, step in enumerate(steps):
            if p >= len(step):
                continue
            day = t // TURNS_PER_DAY
            entry = step[p]
            a = entry.get("action")
            if isinstance(a, dict):
                units = [a.get("farmer")] + list(a.get("hands") or [])
                for u in units:
                    if isinstance(u, list) and u:
                        acts[u[0]] += 1
                for o in a.get("market") or []:
                    if not (isinstance(o, list) and o):
                        continue
                    op = o[0]
                    market[op] += 1
                    key = op if len(o) < 2 else f"{op} {o[1]}"
                    first_day.setdefault(key, day)
                    if op == "SELL" and len(o) > 2:
                        sold[o[1]] += int(o[2])
                    elif op in ("BUY_ANIMAL", "BUY_SEED", "BUY_PRODUCT") and len(o) > 2:
                        bought[f"{op[4:]} {o[1]}"] += int(o[2])
            # observations live on player 0's entry (shared state)
            obs = steps[t][0].get("observation") or {}
            farms = obs.get("farms")
            if farms and p < len(farms):
                f = farms[p]
                hands_by_day[day] = max(hands_by_day.get(day, 0), len(f.get("hands") or []))
                quadrants = max(quadrants, len(f.get("unlocked_quadrants") or ["NW"]))
        # final board composition + market state
        last = steps[-1][0].get("observation") or {}
        comp = collections.Counter()
        farms = last.get("farms") or []
        if p < len(farms):
            for row in farms[p].get("tiles") or []:
                for tile in row:
                    if tile is None:
                        comp["empty"] += 1
                    elif tile == "LOCKED":
                        comp["locked"] += 1
                    elif isinstance(tile, dict):
                        if tile.get("kind") == "PLANT":
                            comp[tile["crop"]] += 1
                        elif tile.get("animal"):
                            comp[tile["animal"]] += 1
                        elif tile.get("kind") == "WEED":
                            comp["weed"] += 1
                        else:
                            comp[tile.get("kind", "?") + "_empty"] += 1
        mkt = last.get("market") or {}
        out.append({
            "name": names[p] if p < len(names) else "?",
            "reward": rewards[p] if p < len(rewards) else None,
            "acts": acts, "market": market, "sold": sold, "bought": bought,
            "first_day": first_day, "hands": hands_by_day, "quadrants": quadrants,
            "comp": comp, "prices": mkt.get("prices") or {}, "inv": mkt.get("inventory") or {},
        })
    return out


def iter_replays(path, limit=None):
    if path.endswith(".json"):
        yield json.load(open(path))
        return
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.endswith(".json")]
        for i, n in enumerate(names):
            if limit and i >= limit:
                break
            with z.open(n) as fh:
                try:
                    yield json.load(fh)
                except Exception:
                    continue


def main(path, limit=None):
    agents = []
    n_eps = 0
    for rep in iter_replays(path, limit):
        n_eps += 1
        agents.extend(fingerprint(rep))
    # rank by final bank; "strong" = top quartile
    agents.sort(key=lambda a: a["reward"] or 0, reverse=True)
    print(f"episodes: {n_eps}   agent-games: {len(agents)}")
    banks = [a["reward"] for a in agents if a["reward"] is not None]
    if banks:
        print(f"final bank: max={max(banks):,.0f}  p90={banks[len(banks)//10]:,.0f}  "
              f"median={banks[len(banks)//2]:,.0f}  min={min(banks):,.0f}")
    top = agents[: max(1, len(agents) // 4)]

    print("\n--- A1. MARKET REGIME (end-of-episode inventory vs I0; +glut / -scarcity) ---")
    for item in PREMIUM:
        d = [a["inv"].get(item, I0) - I0 for a in top if a["inv"]]
        pr = [a["prices"].get(item) for a in top if a["prices"].get(item)]
        if d:
            d.sort()
            print(f"  {item:11s} median {d[len(d)//2]:+7.0f}   price median "
                  f"${sorted(pr)[len(pr)//2] if pr else '?'}")

    print("\n--- A2. LAND (quadrants unlocked) ---")
    q = collections.Counter(a["quadrants"] for a in top)
    print("  top-quartile:", dict(sorted(q.items())))
    q_all = collections.Counter(a["quadrants"] for a in agents)
    print("  all agents  :", dict(sorted(q_all.items())))

    print("\n--- B1. HIRING CURVE (median hands alive, top quartile) ---")
    curve = []
    for day in range(0, 30, 3):
        v = sorted(a["hands"].get(day, 0) for a in top)
        curve.append(f"d{day}:{v[len(v)//2] if v else 0}")
    print("  " + "  ".join(curve))

    print("\n--- B2. FINAL BOARD COMPOSITION (mean tiles, top quartile) ---")
    agg = collections.Counter()
    for a in top:
        agg.update(a["comp"])
    print("  " + "  ".join(f"{k}:{v/len(top):.1f}" for k, v in agg.most_common(12)))

    print("\n--- B3. UNITS SOLD (median per agent, top quartile) ---")
    for item in PREMIUM:
        v = sorted(a["sold"].get(item, 0) for a in top)
        if v and v[-1]:
            print(f"  {item:11s} median {v[len(v)//2]:5.0f}   max {v[-1]:5.0f}")

    print("\n--- B4. OPENING BOOK (median first day of each market op, top quartile) ---")
    keys = collections.Counter()
    for a in top:
        keys.update(a["first_day"].keys())
    for k, cnt in keys.most_common(14):
        v = sorted(a["first_day"][k] for a in top if k in a["first_day"])
        print(f"  {k:22s} day {v[len(v)//2]:2d}   used by {100*cnt/len(top):3.0f}% of top agents")

    print("\n--- B5. ACTION MIX (top quartile) ---")
    agg = collections.Counter()
    for a in top:
        agg.update(a["acts"])
    tot = sum(agg.values()) or 1
    mv = sum(agg[k] for k in ("NORTH", "SOUTH", "EAST", "WEST"))
    print(f"  movement {100*mv/tot:.0f}%   PASS {100*agg['PASS']/tot:.0f}%   "
          f"productive {100*(tot-mv-agg['PASS'])/tot:.0f}%")
    print("  " + "  ".join(f"{k}:{100*v/tot:.1f}%" for k, v in agg.most_common(14)
                           if k not in ("NORTH", "SOUTH", "EAST", "WEST", "PASS")))


if __name__ == "__main__":
    p = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else None
    main(p, n)
