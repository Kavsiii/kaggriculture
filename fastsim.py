"""Fast Kaggriculture simulator — must match the reference engine exactly.

Every behaviour here is verified against kaggle_environments in test_fastsim.py.
The engine is the source of truth (organizers confirmed this in discussion
#732450), so tests compare against it rather than hand-computed values.
"""
import math

# base, I0, T, below_func, below_target, above_func, above_target
_MARKET = {
    "WHEAT":      (25, 10000, 400, "sqrt", 0.80, "log", 0.20),
    "CARROT":     (35, 10000, 450, "log", 0.20, "sqrt", 0.70),
    "TOMATO":     (60, 10000, 200, "linear", 0.40, "sqrt", 0.60),
    "STRAWBERRY": (120, 10000, 100, "sqrt", 0.70, "linear", 1.60),
    "MELON":      (250, 10000, 300, "log", 0.20, "sq", 3.60),
    "EGG":        (50, 10000, 332, "linear", 0.40, "log", 0.20),
    "MILK":       (160, 10000, 122, "sqrt", 0.60, "linear", 1.60),
    "WOOL":       (200, 10000, 105, "log", 0.20, "sq", 3.20),
    "FERTILIZER": (100, 10000, 200, "linear", 0.40, "linear", 0.40),
}
PRICE_FLOOR = 1


CROPS = {
    "WHEAT":      {"seed": 10, "first": 2, "myd": 4, "interval": 0, "max": 6, "ongoing": False},
    "CARROT":     {"seed": 20, "first": 2, "myd": 3, "interval": 0, "max": 4, "ongoing": False},
    "TOMATO":     {"seed": 50, "first": 8, "myd": 8, "interval": 1, "max": 4, "ongoing": True},
    "STRAWBERRY": {"seed": 100, "first": 10, "myd": 10, "interval": 2, "max": 4, "ongoing": True},
    "MELON":      {"seed": 80, "first": 10, "myd": 12, "interval": 0, "max": 6, "ongoing": False},
}


def refresh_plant(crop, planted_day, watered_today, consecutive_unwatered,
                  fertilized_until_day, day, yield_units, turns_per_day=24):
    """One plant's end-of-day update. Mirrors the engine's _daily_refresh_plants.

    Returns either {"kind": "WEED"} or the updated plant fields.
    """
    cd = CROPS[crop]
    next_day = day + 1
    was_watered = watered_today
    cu = 0 if was_watered else consecutive_unwatered + 1
    if cu >= 2:
        return {"kind": "WEED"}

    out = {"kind": "PLANT", "consecutive_unwatered": cu, "watered_today": False,
           "yield_units": yield_units, "max_lifespan_step": None}
    if not cd["ongoing"]:
        return out

    days_since_first = next_day - planted_day - cd["first"]
    if days_since_first < 0 or days_since_first % cd["interval"] != 0:
        return out
    production_count = days_since_first // cd["interval"] + 1
    if production_count > cd["max"]:
        return out
    # Fertilizer bonus only lands on a day the plant was also watered.
    fertilized = was_watered and fertilized_until_day >= day
    out["yield_units"] = min(cd["max"], yield_units + (2 if fertilized else 1))
    if production_count == cd["max"]:
        out["max_lifespan_step"] = (next_day + 1) * turns_per_day
    return out


def _shape(func, x):
    x = max(0.0, x)
    if func == "linear":
        return x
    if func == "sq":
        return x * x
    if func == "sqrt":
        return math.sqrt(x)
    if func == "log":
        return math.log(1.0 + x)
    if func == "log10":
        return math.log10(1.0 + x)
    return x


ANIMALS = {
    "GOOSE": {"cost": 300, "structure": "COOP",    "first": 4, "interval": 1, "held": 4, "product": "EGG"},
    "COW":   {"cost": 400, "structure": "PASTURE", "first": 8, "interval": 2, "held": 6, "product": "MILK"},
    "SHEEP": {"cost": 500, "structure": "PASTURE", "first": 6, "interval": 3, "held": 6, "product": "WOOL"},
}


def refresh_animal(animal, placed_day, fed_today, cared_today,
                   consecutive_unfed, pending_care_bonus, yield_units, day):
    """One animal's end-of-day update. Mirrors _daily_refresh_animals."""
    a = ANIMALS[animal]
    next_day = day + 1
    unfed = 0 if fed_today else consecutive_unfed + 1
    if unfed >= 2:
        return {"kind": a["structure"]}          # animal escaped, structure remains

    y = yield_units
    bonus_bank = pending_care_bonus
    days_since_first = next_day - placed_day - a["first"]
    if days_since_first >= 0 and days_since_first % a["interval"] == 0:
        bonus = bonus_bank if fed_today else 0
        y = min(a["held"], y + 1 + bonus)
        bonus_bank = 0
    if cared_today and fed_today:
        bonus_bank += 1
    return {"kind": "ANIMAL", "yield_units": y, "consecutive_unfed": unfed,
            "pending_care_bonus": bonus_bank, "fertilizer_available": True}


def price(item, inv):
    base, I0, T, bf, bt, af, at = _MARKET[item]
    if inv < I0:
        amp = bt * base / _shape(bf, T)
        p = base + amp * _shape(bf, I0 - inv)
    else:
        amp = at * base / _shape(af, T)
        p = base - amp * _shape(af, inv - I0)
    return max(PRICE_FLOOR, int(round(p)))
