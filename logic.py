"""Pricing, routing, smart-search parsing and planning logic for the Swiggy Campus prototype."""
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from data import CAMPUS_SLOTS, DISHES, RESTAURANTS

IST = ZoneInfo("Asia/Kolkata")
APP_MARKUP = 0.15          # typical extra charged on app menus vs in-store
TAX = 0.05
SLOW_HOUR_DISCOUNT = 0.25  # café student price in slow hours


def now_ist(demo_hour=None) -> datetime:
    n = datetime.now(IST)
    if demo_hour is not None:
        n = n.replace(hour=int(demo_hour), minute=int(round((demo_hour % 1) * 60)), second=0, microsecond=0)
    return n


def _hour(dt: datetime) -> float:
    return dt.hour + dt.minute / 60


def is_open(rest: dict, dt: datetime) -> bool:
    h = _hour(dt)
    if rest["close"] > 24 and h < rest["close"] - 24:
        h += 24
    return rest["open"] <= h < rest["close"]


def in_slow_hours(rest: dict, dt: datetime) -> bool:
    h = _hour(dt)
    return any(a <= h < b for a, b in rest.get("slow_hours", []))


def unit_price(dish: dict, portion: str) -> int:
    return dish["half"] if portion == "Half" and dish.get("half") else dish["price"]


def upcoming_slots(dt: datetime, prep: int = 10, count: int = 4):
    """Next Campus Drop slots that can still be booked (order closes 30 min before)."""
    out = []
    for day in range(2):
        base = (dt + timedelta(days=day)).replace(second=0, microsecond=0)
        for label, h, m in CAMPUS_SLOTS:
            slot = base.replace(hour=h, minute=m)
            if slot - timedelta(minutes=max(30, prep + 20)) >= dt:
                out.append((label, slot))
    return out[:count]


def slot_text(label: str, slot: datetime, dt: datetime) -> str:
    day = "Today" if slot.date() == dt.date() else "Tomorrow"
    return f"{label} · {day} {slot.strftime('%-I:%M %p')}"


def routes_for(dish_id: str, portion: str, dt: datetime, qty: int = 1, slot_choice=None):
    """All ways to get a dish, with an all-in price breakdown for each."""
    d = DISHES[dish_id]
    r = RESTAURANTS[d["rest"]]
    store = unit_price(d, portion) * qty
    regular_food = round(store * (1 + APP_MARKUP))
    student_food = store if r["partner"] else regular_food
    canteen = r["type"] == "canteen"
    open_now = is_open(r, dt)
    walk = max(3, round(r["dist"] * 12))
    routes = []

    def add(key, label, icon, available, reason, eta, food, delivery, platform, packaging, note="", slot=None):
        tax = round(food * TAX)
        routes.append(dict(key=key, label=label, icon=icon, available=available, reason=reason, eta=eta,
                           food=food, delivery=delivery, platform=platform, packaging=packaging, tax=tax,
                           total=food + delivery + platform + packaging + tax, note=note, slot=slot))

    # Regular Swiggy delivery (what students pay today) - used as the comparison baseline
    add("regular", "Regular delivery", "🛵", open_now, "" if open_now else "Restaurant closed now",
        d["prep"] + 15 + round(r["dist"] * 6), regular_food,
        30 + (15 if r["dist"] > 1.5 else 0), 12, 5 if canteen else 15)

    # Campus Drop: batched delivery to a campus drop point at a fixed slot
    slot = None
    if r["campus_drop"]:
        options = [s for s in upcoming_slots(dt, d["prep"], 6) if is_open(r, s[1] - timedelta(minutes=20))]
        if slot_choice:
            options = [s for s in options if slot_text(*s, dt) == slot_choice] or options
        slot = options[0] if options else None
    add("campus_drop", "Campus Drop", "📦", slot is not None,
        "" if slot else ("Not on Campus Drop" if not r["campus_drop"] else "No slot while open"),
        int((slot[1] - dt).total_seconds() // 60) if slot else 999, student_food, 5, 5, 5 if canteen else 10,
        note=f"Batched to your drop point at {slot_text(*slot, dt)}" if slot else "", slot=slot)

    # Pickup: no delivery fee, in-store price at partners
    add("pickup", "Pick up", "🚶", open_now and r["pickup"], "" if open_now else "Restaurant closed now",
        max(d["prep"], walk), student_food, 0, 3, 0 if canteen else 10,
        note=f"{walk} min walk · no delivery fee")

    # Dine in: in-store price, café slow-hour student price
    if r["dine_in"]:
        slow = r["type"] == "cafe" and in_slow_hours(r, dt)
        food = round(store * (1 - SLOW_HOUR_DISCOUNT)) if slow else store
        add("dine_in", "Dine in", "🪑", open_now, "" if open_now else "Closed now", max(d["prep"], walk),
            food, 0, 0, 0, note="Student slow-hour price" if slow else f"{walk} min walk")
    return routes


def best_route(routes, time_limit=None):
    ok = [x for x in routes if x["available"] and x["key"] != "regular" and (time_limit is None or x["eta"] <= time_limit)]
    return min(ok, key=lambda x: x["total"]) if ok else None


def regular_total(routes):
    reg = next(x for x in routes if x["key"] == "regular")
    return reg["total"]


# ---------------- Smart search ----------------
FOOD_WORDS = {"biryani": ["biryani"], "dosa": ["dosa", "idli", "south indian"], "pizza": ["pizza"],
              "maggi": ["maggi"], "roll": ["roll"], "thali": ["thali", "meals"], "coffee": ["coffee", "chai", "shake"],
              "chai": ["chai"], "waffle": ["waffle"], "sandwich": ["sandwich"], "pav": ["pav"], "bowl": ["bowl"],
              "healthy": ["bowl", "healthy", "protein"], "protein": ["protein", "bowl", "egg", "chicken", "paneer"],
              "dessert": ["waffle", "shake", "dessert"], "sweet": ["waffle", "shake", "dessert"], "chicken": ["chicken"],
              "paneer": ["paneer"], "egg": ["egg"], "khichdi": ["khichdi"], "fries": ["fries"], "pasta": ["pasta"],
              "snack": ["snack"], "south indian": ["dosa", "idli", "south indian"]}

WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "ten": 10}


def parse_query(q: str) -> dict:
    """Understands queries like '₹200, 90 minutes, near campus' or 'dinner for 4 under ₹150 each before 10 PM'."""
    t = (q or "").lower().replace(",", " ")
    for w, n in WORD_NUM.items():
        t = re.sub(rf"\b{w}\b", str(n), t)
    p = dict(raw=q, budget=None, per_person=True, time=None, group=1, meal=None, veg=False, mode="food",
             week_plan=False, before=None, foods=[])
    p["foods"] = sorted({k for k in FOOD_WORDS if re.search(rf"\b{k}", t)})

    m = (re.search(r"(?:₹|rs\.?|inr)\s*(\d{2,5})", t) or re.search(r"(?:under|below|within|budget|total|max)\s*(\d{2,5})\b(?!\s*(?:min|hr))", t))
    if m:
        p["budget"] = int(m.group(1))
    m = re.search(r"(\d{1,3})\s*(?:min|mins|minutes)\b", t)
    if m:
        p["time"] = int(m.group(1))
    m = re.search(r"(\d(?:\.\d)?)\s*(?:hr|hrs|hour|hours)\b", t)
    if m:
        p["time"] = int(float(m.group(1)) * 60)
    m = re.search(r"before\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", t)
    if m:
        h = int(m.group(1)) % 12 + (12 if (m.group(3) == "pm" or (m.group(3) is None and int(m.group(1)) < 7)) else 0)
        p["before"] = h + int(m.group(2) or 0) / 60
    m = re.search(r"(?:for|of)\s*(\d{1,2})\b(?!\s*(?:min|hr|am|pm|:))", t) or re.search(r"(\d{1,2})\s*(?:friends|people|ppl|of us)", t)
    if m:
        p["group"] = max(1, min(12, int(m.group(1))))
    if p["budget"] and p["group"] > 1 and not re.search(r"each|per head|per person|pp\b", t) and re.search(r"total|together", t):
        p["per_person"] = False
    for meal in ["breakfast", "lunch", "dinner", "snack"]:
        if meal in t:
            p["meal"] = meal
    if re.search(r"late|midnight|night|2 ?am|1 ?am", t):
        p["meal"] = "late"
    if re.search(r"\bveg\b|vegetarian|pure veg", t) and "non" not in t:
        p["veg"] = True
    if re.search(r"hang ?out|table|sit|cafe|café|chill", t):
        p["mode"] = "hangout"
    if re.search(r"plan|week|weekly|every day|daily", t):
        p["mode"], p["week_plan"] = "plan", True
    return p


def understood_chips(p: dict) -> list:
    chips = []
    if p["budget"]:
        chips.append(f"₹{p['budget']}" + (" each" if p["group"] > 1 and p["per_person"] else (" total" if p["group"] > 1 else "")))
    if p["time"]:
        chips.append(f"within {p['time']} min")
    if p["before"] is not None:
        h = int(p["before"])
        chips.append(f"before {((h - 1) % 12) + 1} {'PM' if 12 <= h < 24 else 'AM'}")
    chips.append(f"{p['group']} {'person' if p['group'] == 1 else 'people'}")
    if p["meal"]:
        chips.append(p["meal"])
    chips += p.get("foods", [])
    if p["veg"]:
        chips.append("veg only")
    chips.append({"food": "near campus", "hangout": "hangout / table", "plan": "weekly plan"}[p["mode"]])
    return chips


def search(p: dict, dt: datetime, meal_budget: int, only_in_budget: bool = False):
    budget = p["budget"] or meal_budget
    if p["budget"] and p["group"] > 1 and not p["per_person"]:
        budget = p["budget"] // p["group"]
    time_limit = p["time"]
    if p["before"] is not None:
        mins = int(((p["before"] - _hour(dt)) % 24) * 60)
        time_limit = min(time_limit, mins) if time_limit else mins
    results = []
    for did, d in DISHES.items():
        if p["veg"] and not d["veg"]:
            continue
        if p["meal"] and p["meal"] not in d["meal"]:
            continue
        if p.get("foods"):
            hay = " ".join([d["name"], RESTAURANTS[d["rest"]]["cuisine"], *d["tags"], *d["meal"]]).lower()
            if not any(w in hay for f in p["foods"] for w in FOOD_WORDS[f]):
                continue
        for portion in (["Half", "Full"] if d.get("half") else ["Full"]):
            routes = routes_for(did, portion, dt)
            best = best_route(routes, time_limit)
            if not best:
                continue
            over = best["total"] - budget
            if only_in_budget and over > 0:
                continue
            results.append(dict(dish_id=did, portion=portion, best=best, regular=regular_total(routes),
                                over=over, budget=budget, time_limit=time_limit))
    # rank: within budget first, then student rating, then price
    results.sort(key=lambda x: (x["over"] > 0, -DISHES[x["dish_id"]]["rating"], x["best"]["total"]))
    # keep one portion per dish (the cheapest within budget)
    seen, out = set(), []
    for r in results:
        if r["dish_id"] in seen:
            continue
        seen.add(r["dish_id"])
        out.append(r)
    return out, budget, time_limit


def week_plan(total_budget: int, dt: datetime, veg=False):
    """Five weekday lunches via the 1 PM Campus Drop slot, cheapest well-rated options, within budget."""
    lunch_time = dt.replace(hour=12, minute=0)
    cands = []
    for did, d in DISHES.items():
        if "lunch" not in d["meal"] or (veg and not d["veg"]):
            continue
        portion = "Half" if d.get("half") else "Full"
        routes = routes_for(did, portion, lunch_time)
        cd = next(r for r in routes if r["key"] == "campus_drop")
        if cd["available"]:
            cands.append((cd["total"], -d["rating"], did, portion))
    per_day = total_budget / 5

    def pick(order):
        chosen, used = [], set()
        for total, _, did, portion in order:
            if DISHES[did]["rest"] in used:
                continue
            chosen.append(dict(dish_id=did, portion=portion, total=total))
            used.add(DISHES[did]["rest"])
            if len(chosen) == 5:
                break
        return chosen

    # Prefer variety close to the per-day budget; fall back to the cheapest mix if that overshoots
    picks = pick(sorted(cands, key=lambda c: (abs(c[0] - per_day * 0.9), c[1])))
    if sum(p["total"] for p in picks) > total_budget:
        picks = pick(sorted(cands))
    days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    return [dict(day=days[i], **p) for i, p in enumerate(sorted(picks, key=lambda p: p["total"]))]


def cafes_for_hangout(meet_dt: datetime, radius_km: float, people: int):
    out = []
    for rid, r in RESTAURANTS.items():
        if not r["dine_in"] or r["dist"] > radius_km or not is_open(r, meet_dt):
            continue
        cap = r.get("tables", 4)
        busy = (meet_dt.hour * 7 + len(r["name"])) % max(cap, 1)   # deterministic "live" availability
        free = max(0, cap - busy) if (13 <= meet_dt.hour <= 14 or 19 <= meet_dt.hour <= 21) else max(1, cap - busy // 2)
        seats_ok = free >= max(1, -(-people // 4))
        out.append(dict(rid=rid, free=free, seats_ok=seats_ok, slow=in_slow_hours(r, meet_dt)))
    out.sort(key=lambda c: (not c["seats_ok"], not c["slow"], RESTAURANTS[c["rid"]]["dist"]))
    return out
