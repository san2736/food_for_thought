"""Swiggy Campus mode — concept prototype (Swiggy Food For Thought 2.0).
Not an official Swiggy product. No real orders or payments are made."""
import random
from datetime import timedelta

import streamlit as st

import activity_log as al
from data import DISHES, DROP_POINTS, FEATURES, RESTAURANTS, REVIEWS, DEFAULT_REVIEWS
from logic import (best_route, cafes_for_hangout, now_ist, parse_query, regular_total, routes_for, search,
                   slot_text, understood_chips, unit_price, upcoming_slots, week_plan)

st.set_page_config(page_title="Swiggy Campus · concept", page_icon="🍽️", layout="centered",
                   initial_sidebar_state="collapsed")

ORANGE = "#FC8019"
CSS = f"""
<style>
#MainMenu, header[data-testid="stHeader"], footer, [data-testid="stToolbar"] {{visibility:hidden; height:0;}}
.block-container {{max-width: 460px; padding: 0.4rem 0.8rem 4rem 0.8rem;}}
html, body, [class*="css"] {{font-family: 'Inter', 'Proxima Nova', -apple-system, 'Segoe UI', Roboto, sans-serif;}}
div[data-testid="stHorizontalBlock"] {{flex-wrap: nowrap !important; gap: 0.4rem;}}
div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"], div[data-testid="stHorizontalBlock"] > div[data-testid="column"]
  {{min-width: 0 !important; width: auto !important; flex: 1 1 0 !important;}}
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {{border-radius: 12px; font-weight: 600;
  width: 100%; padding: 0.45rem 0.5rem;}}
[data-testid="stVerticalBlockBorderWrapper"] {{border-radius: 16px !important;}}
.topbar {{background:{ORANGE}; color:#fff; border-radius: 0 0 18px 18px; padding: 12px 14px 10px; margin: -0.4rem -0.8rem 8px;}}
.topbar .t {{font-size: 1.25rem; font-weight: 800; letter-spacing: -0.2px;}}
.topbar .s {{font-size: 0.78rem; opacity: 0.95;}}
.pill {{display:inline-block; background:#fff3; border:1px solid #fff8; border-radius: 999px; padding: 1px 8px;
  font-size: 0.68rem; margin-left: 6px; vertical-align: middle;}}
.chip {{display:inline-block; background:#FFF1E6; color:#B85C00; border-radius:999px; padding:2px 9px; font-size:0.75rem;
  margin: 2px 4px 2px 0; font-weight:600;}}
.chip.g {{background:#E8F6EE; color:#1B7F45;}}
.chip.r {{background:#FDECEC; color:#C0392B;}}
.chip.b {{background:#EEF1FF; color:#3949AB;}}
.dish {{font-weight:700; font-size:1rem; color:#282C3F;}}
.sub {{color:#686B78; font-size:0.8rem;}}
.price {{font-weight:800; font-size:1.15rem; color:#282C3F;}}
.save {{color:#1B7F45; font-size:0.78rem; font-weight:700;}}
.veg, .nonveg {{display:inline-block; width:11px; height:11px; border:1.5px solid; border-radius:2px; margin-right:5px; position:relative; top:1px;}}
.veg {{border-color:#1B7F45; background: radial-gradient(circle,#1B7F45 35%,transparent 40%);}}
.nonveg {{border-color:#C0392B; background: radial-gradient(circle,#C0392B 35%,transparent 40%);}}
.small {{font-size:0.74rem; color:#93959F;}}
.banner {{background:#FFF7F0; border:1px dashed {ORANGE}; border-radius:14px; padding:10px 12px; font-size:0.82rem; margin:6px 0;}}
div[data-testid="stElementContainer"]:has(.stButton), div[data-testid="stElementContainer"]:has(.stFormSubmitButton),
div[data-testid="stElementContainer"]:has(.stDownloadButton),
.stButton, .stFormSubmitButton, .stDownloadButton, .stButton div, .stFormSubmitButton div, .stButton button, .stFormSubmitButton button
  {{width: 100% !important;}}
div[class*="st-key-ex_"], div[class*="st-key-ex_"] .stButton, div[class*="st-key-ex_"] div, div[class*="st-key-ex_"] button
  {{width: auto !important;}}
[data-testid="stHeaderActionElements"], .stMarkdown a.anchor-link {{display: none !important;}}
.st-key-navbar button {{font-size:0.72rem; padding: 0.3rem 0.1rem; border-radius: 10px;}}
.st-key-fbbar {{position: fixed; bottom: 0; left: 0; right: 0; z-index: 999; background: #fff; max-width: 460px;
  margin: 0 auto; padding: 8px 12px 12px; box-shadow: 0 -4px 14px rgba(0,0,0,0.08); border-radius: 16px 16px 0 0;}}
.st-key-fbbar button {{background: #282C3F !important; color: #fff !important; border: none !important;}}
.block-container {{padding-bottom: 6rem !important;}}
.st-key-navbar {{position: sticky; top: 0; z-index: 99; background: white; padding: 4px 0 6px;}}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------ state
def init_state():
    d = dict(page="login", nickname="", verified=False, query="", parsed=None, sel=None, cart=[], orders=[],
             meal_budget=150, month_budget=4000, spent_before=2150, drop_point=DROP_POINTS[1], demo_hour=None,
             only_in_budget=False, group=None, last_saved=0, feedback_done=False, fb_prompts=0, fb_next_tap=12,
             force_fb=False)
    for k, v in d.items():
        st.session_state.setdefault(k, v)


init_state()
S = st.session_state


def now():
    return now_ist(S.demo_hour)


def go(page, **kw):
    S.page = page
    for k, v in kw.items():
        S[k] = v
    al.log("open_screen", page, screens_visited=page)


def month_spent():
    return S.spent_before + sum(o["total"] for o in S.orders)


def veg_dot(d):
    return f"<span class='{'veg' if d['veg'] else 'nonveg'}'></span>"


def rupees(x):
    return f"₹{int(round(x))}"


def topbar(subtitle=None):
    nick = f" · Hi {S.nickname}" if S.nickname else ""
    badge = " ✅ verified student" if S.verified else ""
    st.markdown(f"<div class='topbar'><div class='t'>Swiggy Campus <span class='pill'>concept prototype</span></div>"
                f"<div class='s'>📍 {S.drop_point}{nick}{badge}</div>"
                + (f"<div class='s' style='margin-top:3px'>{subtitle}</div>" if subtitle else "") + "</div>",
                unsafe_allow_html=True)


def navbar():
    with st.container(key="navbar"):
        cols = st.columns(5)
        items = [("🏠", "Home", "home"), ("👥", "Group", "group"), ("💰", "Budget", "budget"),
                 (f"🛒{len(S.cart) or ''}", "Cart", "cart"), ("⭐", "Review", "feedback")]
        for c, (icon, label, page) in zip(cols, items):
            c.button(f"{icon}  \n{label}", key=f"nav_{page}", on_click=go, args=(page,),
                     type="primary" if S.page == page else "secondary")


def budget_meter():
    spent, cap = month_spent(), S.month_budget
    pct = min(spent / cap, 1.0) if cap else 0
    left = cap - spent
    st.progress(pct, text=f"This month: {rupees(spent)} of {rupees(cap)} · {rupees(max(left, 0))} left")
    if left < 0:
        st.markdown(f"<span class='chip r'>Over monthly budget by {rupees(-left)}</span>", unsafe_allow_html=True)
    elif pct >= 0.8:
        st.markdown("<span class='chip r'>⚠️ You've used 80%+ of this month's food budget</span>", unsafe_allow_html=True)


def fee_breakdown(rt):
    st.markdown(
        f"<div class='sub'>Food {rupees(rt['food'])} · Delivery {rupees(rt['delivery'])} · Platform {rupees(rt['platform'])}"
        f" · Packaging {rupees(rt['packaging'])} · Taxes {rupees(rt['tax'])}</div>", unsafe_allow_html=True)


# ------------------------------------------------------------------ pages
def page_login():
    st.markdown(f"<div class='topbar'><div class='t'>Swiggy Campus <span class='pill'>concept prototype</span></div>"
                f"<div class='s'>A student mode for Swiggy · built for the Food For Thought 2.0 challenge</div></div>",
                unsafe_allow_html=True)
    st.markdown("#### Food that fits a student's budget, timetable and friend group")
    st.markdown(
        "- 💰 **Set your limit:** every price is the *all-in* price, fees included\n"
        "- ⭐ **Pick with confidence:** dishes rated by other students\n"
        "- 🚶 **Get it the cheapest way:** pick up, dine in or a batched **Campus Drop**\n"
        "- 👥 **Better together:** group orders from different restaurants, auto split bill")
    st.markdown("<div class='banner'>⚠️ <b>This is a student-made concept prototype, not the official Swiggy app.</b> "
                "Restaurants, prices and reviews are fictional. No real orders or payments happen.<br><br>"
                "To evaluate the idea, we record <b>which buttons you tap</b> and <b>your feedback</b>, linked only to the "
                "nickname you choose. Please don't enter your real name or any personal details.</div>",
                unsafe_allow_html=True)
    with st.form("login", border=False):
        nick = st.text_input("Pick a nickname", max_chars=24, placeholder="e.g. hostel_hungry")
        agree = st.checkbox("I understand this is a prototype and agree to my taps and feedback being recorded")
        ok = st.form_submit_button("Continue", type="primary")
    if ok:
        if not nick.strip():
            st.error("Please enter a nickname.")
        elif not agree:
            st.error("Please tick the box to continue.")
        else:
            S.nickname = nick.strip()
            al.set_field("nickname", S.nickname, flush=False)
            al.log("sign_in", S.nickname)
            go("verify")
            st.rerun()


def page_verify():
    topbar()
    st.markdown("#### Verify you're a student")
    st.caption("In the real product you'd verify once with your college email OTP or student ID. "
               "Here it's simulated, so nothing is uploaded.")
    with st.container(border=True):
        st.markdown("🎓 **College ID / college email**")
        st.markdown("<span class='small'>Unlocks student prices, Campus Drop and student reviews.</span>",
                    unsafe_allow_html=True)
        if st.button("Verify (simulated)", type="primary", key="verify_btn"):
            S.verified = True
            al.log("verify_student", "simulated", student_verified="yes")
            go("home")
            st.rerun()
    if st.button("Skip for now", key="verify_skip"):
        al.log("verify_skipped", student_verified="skipped")
        go("home")
        st.rerun()


EXAMPLES = ["₹200, 90 minutes, near campus", "Dinner for 4 under ₹150 each before 10 PM", "Late night veg under ₹100",
            "Hangout for 3 at a café", "Plan my lunches this week under ₹800"]


def run_search(q, source="typed"):
    S.query = q
    S.parsed = parse_query(q)
    al.log("search", q, searches_count=1, search_queries=q,
           **({"example_chips_tapped": q} if source == "chip" else {}))
    if S.parsed["mode"] == "plan":
        go("plan")
    elif S.parsed["mode"] == "hangout":
        go("hangout")
    else:
        go("results")


def page_home():
    topbar()
    navbar()
    st.markdown("##### What do you feel like? Tell us your budget and time")
    with st.form("search", border=False):
        q = st.text_input("Smart search", placeholder="₹200, 90 minutes, near campus", label_visibility="collapsed")
        if st.form_submit_button("🔍 Search", type="primary") and q.strip():
            run_search(q.strip())
            st.rerun()
    st.markdown("<span class='small'>Try one of these:</span>", unsafe_allow_html=True)
    for i, ex in enumerate(EXAMPLES):
        st.button(ex, key=f"ex_{i}", on_click=run_search, args=(ex, "chip"))

    with st.container(border=True):
        st.markdown(f"**💰 Your limit:** {rupees(S.meal_budget)} per meal")
        budget_meter()

    slots = upcoming_slots(now(), 10, 3)
    with st.container(border=True):
        st.markdown("**📦 Next Campus Drop slots** · one rider, one drop point, tiny fees")
        st.markdown(" ".join(f"<span class='chip b'>{slot_text(l, s, now())}</span>" for l, s in slots),
                    unsafe_allow_html=True)
        st.markdown("<span class='small'>Order in the morning, get lunch at 1 PM at your drop point, no gate rush.</span>",
                    unsafe_allow_html=True)

    st.markdown("##### ⭐ Top-rated by students, under your limit")
    p = parse_query("")
    res, _, _ = search(p, now(), S.meal_budget, only_in_budget=True)
    for r in res[:4]:
        result_card(r, prefix="home")

    c1, c2 = st.columns(2)
    c1.button("🪑 Plan a hangout", key="home_hang", on_click=go, args=("hangout",), kwargs=dict(parsed=parse_query("hangout")))
    c2.button("👥 Start a group order", key="home_group", on_click=go, args=("group",))
    with st.expander("🛠 Demo controls (pretend it's a different time)"):
        choice = st.radio("Time", ["Now", "8 AM", "1 PM", "4 PM", "9 PM", "1 AM"], horizontal=True, key="demo_time")
        hours = {"Now": None, "8 AM": 8, "1 PM": 13, "4 PM": 16, "9 PM": 21, "1 AM": 1}
        if hours[choice] != S.demo_hour:
            S.demo_hour = hours[choice]
            al.log("demo_time", choice)
            st.rerun()


def result_card(r, prefix):
    d = DISHES[r["dish_id"]]
    rest = RESTAURANTS[d["rest"]]
    b = r["best"]
    with st.container(border=True):
        portion = f" · {r['portion']} portion" if d.get("half") else ""
        st.markdown(f"<div class='dish'>{veg_dot(d)}{d['name']}</div>"
                    f"<div class='sub'>{rest['name']} · {rest['dist']} km{portion}</div>"
                    f"<div class='sub'>⭐ {d['rating']} from {d['n']} students · "
                    + " ".join(f"<span class='chip'>{t}</span>" for t in d["tags"][:2]) + "</div>",
                    unsafe_allow_html=True)
        saved = r["regular"] - b["total"]
        over = (f"<span class='chip r'>Over budget by {rupees(r['over'])}</span>" if r["over"] > 0
                else "<span class='chip g'>Within budget</span>")
        eta = f"ready in {b['eta']} min" if b["key"] != "campus_drop" else b["note"].replace("Batched to your drop point at ", "")
        st.markdown(f"<span class='price'>{rupees(b['total'])}</span> <span class='small'>all-in</span> {over}<br>"
                    f"<span class='sub'>{b['icon']} Cheapest: <b>{b['label']}</b> · {eta}</span><br>"
                    + (f"<span class='save'>Saves {rupees(saved)} vs regular delivery</span>" if saved > 0 else ""),
                    unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        c1.button("Details", key=f"{prefix}_det_{r['dish_id']}", on_click=open_dish, args=(r["dish_id"], r["portion"]))
        c2.button("Add", key=f"{prefix}_add_{r['dish_id']}", type="primary", on_click=add_to_cart,
                  args=(r["dish_id"], r["portion"], b["key"], slot_text(*b["slot"], now()) if b.get("slot") else ""))


def open_dish(did, portion):
    S.sel = dict(dish_id=did, portion=portion)
    al.log("view_dish", DISHES[did]["name"], dishes_viewed=DISHES[did]["name"])
    go("dish")


def add_to_cart(did, portion, route_key, slot_label="", member="You"):
    routes = routes_for(did, portion, now(), slot_choice=slot_label or None)
    rt = next(x for x in routes if x["key"] == route_key)
    if not rt["available"]:
        st.toast(f"{rt['label']} isn't available right now")
        return
    item = dict(dish_id=did, portion=portion, route=route_key, slot=slot_text(*rt["slot"], now()) if rt["slot"] else "",
                total=rt["total"], regular=regular_total(routes), member=member)
    S.cart.append(item)
    name = DISHES[did]["name"]
    al.log("add_to_cart", f"{name} ({portion}) via {rt['label']}", items_added=f"{name} ({portion})",
           routes_chosen=rt["label"], **({"campus_drop_slots": item["slot"]} if item["slot"] else {}))
    if rt["total"] > S.meal_budget:
        al.log("budget_warning", f"{name} {rupees(rt['total'])} > {rupees(S.meal_budget)}", budget_warnings_seen=1)
        st.toast(f"⚠️ {name} is {rupees(rt['total'] - S.meal_budget)} over your per-meal limit")
    else:
        st.toast(f"Added {name} · {rupees(rt['total'])} all-in")


def page_results():
    p = S.parsed or parse_query(S.query)
    topbar()
    navbar()
    st.markdown(f"**You searched:** “{S.query}”")
    st.markdown("<span class='small'>Understood as</span> " +
                " ".join(f"<span class='chip'>{c}</span>" for c in understood_chips(p)), unsafe_allow_html=True)
    only = st.toggle("Show only options within my budget", value=S.only_in_budget, key="tog_budget")
    if only != S.only_in_budget:
        S.only_in_budget = only
        al.log("toggle_within_budget", str(only))
    res, budget, tl = search(p, now(), S.meal_budget, only_in_budget=S.only_in_budget)
    st.caption(f"{len(res)} options · budget {rupees(budget)} per person"
               + (f" · arriving within {tl} min" if tl else "") + " · prices include all fees")
    if p["group"] > 1:
        st.markdown(f"<div class='banner'>👥 Ordering for {p['group']}? Start a <b>group order</b> so everyone picks "
                    f"from any restaurant and the bill splits automatically.</div>", unsafe_allow_html=True)
        st.button("Start group order", key="res_group", on_click=go, args=("group",))
    if not res:
        st.warning("Nothing open fits this right now. Try a bigger budget, more time, or a Campus Drop slot later today.")
    for r in res[:12]:
        result_card(r, prefix="res")


def page_dish():
    sel = S.sel
    d = DISHES[sel["dish_id"]]
    rest = RESTAURANTS[d["rest"]]
    topbar()
    navbar()
    st.button("← Back", key="dish_back", on_click=go, args=("results" if S.parsed else "home",))
    st.markdown(f"### {veg_dot(d)}{d['name']}", unsafe_allow_html=True)
    st.markdown(f"<div class='sub'>{rest['name']} · {rest['cuisine']} · {rest['dist']} km"
                + (" · <span class='chip g'>Campus Price partner: in-store prices</span>" if rest["partner"] else "")
                + "</div>", unsafe_allow_html=True)
    st.markdown(f"⭐ **{d['rating']}** from {d['n']} verified students")

    if d.get("half"):
        portion = st.radio("Portion", ["Half", "Full"], index=0 if sel["portion"] == "Half" else 1, horizontal=True,
                           key="portion_radio",
                           captions=[f"{rupees(d['half'])} · student size", f"{rupees(d['price'])} · regular"])
        if portion != sel["portion"]:
            sel["portion"] = portion
            al.log("choose_portion", f"{d['name']}: {portion}", portions_chosen=f"{d['name']}: {portion}")
    else:
        portion = "Full"

    st.markdown("##### How do you want it? (all-in prices)")
    slot_opts = [slot_text(l, s, now()) for l, s in upcoming_slots(now(), d["prep"], 4)]
    routes = routes_for(sel["dish_id"], portion, now(), slot_choice=S.get("slot_pick"))
    reg = regular_total(routes)
    best = best_route(routes)
    labels, keys = [], []
    for rt in routes:
        tag = " · 🏆 cheapest" if best and rt["key"] == best["key"] else ""
        if rt["available"]:
            when = rt["note"].replace("Batched to your drop point at ", "") if rt["key"] == "campus_drop" else f"{rt['eta']} min"
            labels.append(f"{rt['icon']} {rt['label']} — {rupees(rt['total'])} · {when}{tag}")
        else:
            labels.append(f"{rt['icon']} {rt['label']} — unavailable ({rt['reason']})")
        keys.append(rt["key"])
    default = keys.index(best["key"]) if best else 0
    choice = st.radio("Route", labels, index=default, key=f"route_{sel['dish_id']}_{portion}", label_visibility="collapsed")
    rt = routes[labels.index(choice)]
    if rt["key"] == "campus_drop" and rt["available"]:
        pick = st.selectbox("Campus Drop slot", slot_opts, key="slot_pick")
        st.caption(f"Delivered to **{S.drop_point}** · order in the morning for lunch at 1 PM")
    fee_breakdown(rt)
    if rt["available"] and rt["key"] != "regular" and reg > rt["total"]:
        st.markdown(f"<span class='save'>You save {rupees(reg - rt['total'])} vs regular delivery ({rupees(reg)})</span>",
                    unsafe_allow_html=True)
    if rt["total"] > S.meal_budget:
        st.markdown(f"<span class='chip r'>{rupees(rt['total'] - S.meal_budget)} over your per-meal limit</span>",
                    unsafe_allow_html=True)
    if st.button("Add to cart", type="primary", key="dish_add", disabled=not rt["available"]):
        add_to_cart(sel["dish_id"], portion, rt["key"], S.get("slot_pick", "") if rt["key"] == "campus_drop" else "")
        go("cart")
        st.rerun()

    st.markdown("##### 💬 What students say")
    for nick, yr, text, tags in REVIEWS.get(sel["dish_id"], DEFAULT_REVIEWS):
        with st.container(border=True):
            st.markdown(f"**{nick}** <span class='small'>· {yr} · ✅ verified student</span><br>{text}<br>"
                        + " ".join(f"<span class='chip'>{t}</span>" for t in tags), unsafe_allow_html=True)


def page_cart():
    topbar()
    navbar()
    st.markdown("### 🛒 Your cart")
    if not S.cart:
        st.info("Your cart is empty. Search for something to eat!")
        st.button("Go to search", key="cart_empty_home", on_click=go, args=("home",))
        return
    total = reg = 0
    for i, it in enumerate(S.cart):
        d = DISHES[it["dish_id"]]
        with st.container(border=True):
            route_label = {"campus_drop": "📦 Campus Drop", "pickup": "🚶 Pick up", "dine_in": "🪑 Dine in",
                           "regular": "🛵 Regular delivery"}[it["route"]]
            st.markdown(f"<div class='dish'>{veg_dot(d)}{d['name']} <span class='small'>({it['portion']})</span></div>"
                        f"<div class='sub'>{RESTAURANTS[d['rest']]['name']} · {route_label}"
                        + (f" · {it['slot']}" if it["slot"] else "") + (f" · for {it['member']}" if it["member"] != "You" else "")
                        + f"</div><span class='price'>{rupees(it['total'])}</span> <span class='small'>all-in</span>",
                        unsafe_allow_html=True)
            if st.button("Remove", key=f"rm_{i}"):
                S.cart.pop(i)
                al.log("remove_from_cart", d["name"])
                st.rerun()
        total += it["total"]
        reg += it["regular"]
    if any(it["route"] == "campus_drop" for it in S.cart):
        S.drop_point = st.selectbox("Campus Drop point", DROP_POINTS, index=DROP_POINTS.index(S.drop_point), key="dp_sel")
    st.markdown(f"### Total {rupees(total)} <span class='small'>all-in, no surprises</span>", unsafe_allow_html=True)
    if reg > total:
        st.markdown(f"<span class='save'>You save {rupees(reg - total)} vs regular delivery</span>", unsafe_allow_html=True)
    left = S.month_budget - month_spent()
    if total > left:
        st.warning(f"This order takes you {rupees(total - left)} over your monthly budget.")
    elif total > S.meal_budget * max(1, len({i['member'] for i in S.cart})):
        st.warning(f"Heads up: this is above your {rupees(S.meal_budget)} per-meal limit.")
    st.caption("Payment is simulated. No money is charged.")
    if st.button("Place order (simulated)", type="primary", key="place_order"):
        place_order(total, reg)
        st.rerun()


def place_order(total, reg, group=False):
    code = random.randint(1000, 9999)
    order = dict(items=list(S.cart), total=total, regular=reg, code=code, drop=S.drop_point, group=group)
    S.orders.append(order)
    S.last_order = order
    S.cart = []
    r = al._rec()
    S.force_fb = not S.feedback_done
    al.log("place_order", f"{rupees(total)}{' (group)' if group else ''}", orders_placed=1,
           order_total_rs=int(r.get("order_total_rs") or 0) + int(total),
           money_saved_vs_regular_rs=int(r.get("money_saved_vs_regular_rs") or 0) + int(max(reg - total, 0)),
           drop_point=S.drop_point)
    go("order_done")


def page_order_done():
    o = S.last_order
    topbar()
    st.balloons()
    st.markdown("### 🎉 Order placed (simulated)")
    slots = sorted({it["slot"] for it in o["items"] if it["slot"]})
    with st.container(border=True):
        for it in o["items"]:
            st.markdown(f"- {DISHES[it['dish_id']]['name']} ({it['portion']})" + (f" · {it['member']}" if it["member"] != "You" else ""))
        if slots:
            st.markdown(f"📦 **Campus Drop:** {', '.join(slots)} at **{o['drop']}**<br>Pickup code: **{o['code']}**",
                        unsafe_allow_html=True)
        if any(it["route"] == "pickup" for it in o["items"]):
            st.markdown("🚶 **Pick up:** we'll ping you when it's ready. No queue, no delivery fee.")
        st.markdown(f"Paid **{rupees(o['total'])}**" + (f" · saved **{rupees(o['regular'] - o['total'])}** vs regular delivery"
                                                    if o["regular"] > o["total"] else ""))
    st.markdown("<div class='banner'>⭐ <b>Got 1 minute?</b> Tell us what you think of this idea. It really helps!</div>",
                unsafe_allow_html=True)
    st.button("Give feedback", type="primary", key="od_fb", on_click=go, args=("feedback",))
    st.button("Back to home", key="od_home", on_click=go, args=("home",))


def page_group():
    topbar("👥 Group order: different restaurants, one drop, auto split bill")
    navbar()
    g = S.group
    if not g:
        st.markdown("### Start a group order")
        st.caption("For hangouts, birthdays, or a hostel floor dinner. Everyone picks what they want, even from different "
                   "restaurants. It all arrives together in one Campus Drop slot, and the bill splits automatically.")
        with st.form("grp_create", border=False):
            name = st.text_input("Group name", placeholder="e.g. Hostel B Friday night")
            if st.form_submit_button("Create group", type="primary"):
                S.group = dict(name=name.strip() or "My group", members=["You"], items=[], slot=None)
                al.log("create_group", S.group["name"], group_created="yes", group_size=1)
                st.rerun()
        return

    st.markdown(f"### {g['name']}")
    st.markdown(" ".join(f"<span class='chip b'>{m}</span>" for m in g["members"]), unsafe_allow_html=True)
    with st.form("grp_add", border=False, clear_on_submit=True):
        c1, c2 = st.columns([3, 2])
        friend = c1.text_input("Add friend", placeholder="Friend's name", label_visibility="collapsed")
        if c2.form_submit_button("➕ Add") and friend.strip() and friend.strip() not in g["members"]:
            g["members"].append(friend.strip())
            al.log("add_friend", group_size=len(g["members"]))
            st.rerun()
    if len(g["members"]) == 1:
        if st.button("Add 3 demo friends (to try it quickly)", key="grp_demo"):
            g["members"] += ["Riya", "Arjun", "Kabir"]
            for m, did, por in [("Riya", "d5", "Half"), ("Arjun", "d9", "Full"), ("Kabir", "d19", "Full")]:
                g["items"].append(dict(member=m, dish_id=did, portion=por))
                al.add_to_list("group_items", f"{m}: {DISHES[did]['name']}")
            al.log("add_demo_friends", group_size=len(g["members"]))
            st.rerun()

    st.markdown("##### Add what each person wants")
    opts = {f"{d['name']} – {RESTAURANTS[d['rest']]['name']}": did for did, d in DISHES.items()}
    with st.form("grp_item", border=False, clear_on_submit=True):
        who = st.selectbox("Who", g["members"])
        dish_label = st.selectbox("Dish", list(opts.keys()))
        por = st.radio("Portion", ["Full", "Half"], horizontal=True)
        if st.form_submit_button("Add to group cart", type="primary"):
            did = opts[dish_label]
            por = por if DISHES[did].get("half") else "Full"
            g["items"].append(dict(member=who, dish_id=did, portion=por))
            al.log("group_add_item", f"{who}: {DISHES[did]['name']}", group_items=f"{who}: {DISHES[did]['name']}")
            st.rerun()

    if not g["items"]:
        return
    from logic import is_open
    rests = {RESTAURANTS[DISHES[i["dish_id"]]["rest"]]["name"]: RESTAURANTS[DISHES[i["dish_id"]]["rest"]] for i in g["items"]}
    slots = [s for s in upcoming_slots(now(), 15, 10)
             if all(r["campus_drop"] and is_open(r, s[1] - timedelta(minutes=20)) for r in rests.values())][:4]
    if not slots:
        st.warning("No single Campus Drop slot works for all these restaurants (some aren't on Campus Drop or are "
                   "closed at slot times). Try swapping a dish.")
        return
    slot_lbls = [slot_text(l, s, now()) for l, s in slots]
    g["slot"] = st.selectbox("📦 One Campus Drop slot for everyone", slot_lbls,
                             index=slot_lbls.index(g["slot"]) if g.get("slot") in slot_lbls else 0, key="grp_slot")

    # price everything with Campus Drop; one shared ₹10 batch delivery fee instead of one fee per restaurant
    rows, n_rest = {}, len({DISHES[i["dish_id"]]["rest"] for i in g["items"]})
    group_fee, regular_all = 10, 0
    for it in g["items"]:
        rts = routes_for(it["dish_id"], it["portion"], now(), slot_choice=g["slot"])
        cd = next(x for x in rts if x["key"] == "campus_drop")
        regular_all += regular_total(rts)
        base = cd["food"] + cd["packaging"] + cd["tax"] + cd["platform"]
        rows.setdefault(it["member"], dict(items=[], amount=0))
        rows[it["member"]]["items"].append(DISHES[it["dish_id"]]["name"] + (" (½)" if it["portion"] == "Half" else ""))
        rows[it["member"]]["amount"] += base
    payers = len(rows)
    total = sum(r["amount"] for r in rows.values()) + group_fee
    st.markdown("##### 🧾 Auto split bill")
    for m, r in rows.items():
        share = r["amount"] + group_fee / payers
        warn = " <span class='chip r'>over limit</span>" if m == "You" and share > S.meal_budget else ""
        st.markdown(f"**{m}** · {', '.join(r['items'])}<br><span class='price'>{rupees(share)}</span>"
                    f" <span class='small'>incl. share of fees</span>{warn}", unsafe_allow_html=True)
    st.markdown(f"<div class='banner'>{n_rest} restaurant(s), <b>one rider, one drop</b>. Shared delivery fee "
                f"{rupees(group_fee)} split {payers} ways.<br>Group total <b>{rupees(total)}</b> vs about "
                f"<b>{rupees(regular_all)}</b> if everyone ordered separately with regular delivery.</div>",
                unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    if c1.button("Send UPI split requests", key="grp_split"):
        al.log("send_split_requests", f"{payers} people", split_requests_sent=1)
        st.toast("Split requests sent (simulated) 💸")
    if c2.button("Place group order", type="primary", key="grp_place"):
        S.cart = [dict(dish_id=i["dish_id"], portion=i["portion"], route="campus_drop", slot=g["slot"], member=i["member"],
                       total=0, regular=0) for i in g["items"]]
        al.set_field("group_size", len(g["members"]), flush=False)
        place_order(total, regular_all, group=True)
        S.group = None
        st.rerun()


def page_budget():
    topbar()
    navbar()
    st.markdown("### 💰 Set your limit")
    st.caption("Every price in Swiggy Campus is all-in (fees included), so your budget is real.")
    with st.form("budget_form", border=False):
        meal = st.number_input("Per-meal limit (₹)", 30, 2000, int(S.meal_budget), step=10)
        month = st.number_input("Monthly food budget (₹)", 500, 50000, int(S.month_budget), step=250)
        if st.form_submit_button("Save limits", type="primary"):
            S.meal_budget, S.month_budget = int(meal), int(month)
            al.log("set_budget", f"meal {meal} / month {month}", budget_per_meal=int(meal), budget_per_month=int(month))
            st.toast("Limits saved")
            st.rerun()
    budget_meter()
    days_left = 30 - now().day if now().day < 30 else 1
    left = S.month_budget - month_spent()
    st.markdown(f"That's about **{rupees(max(left, 0) / max(days_left, 1))} per day** for the rest of the month.")
    st.markdown("##### This month")
    st.markdown(f"<div class='sub'>Earlier orders (sample data): {rupees(S.spent_before)}</div>", unsafe_allow_html=True)
    for o in S.orders:
        st.markdown(f"- {rupees(o['total'])} · {len(o['items'])} item(s)" + (" · group" if o["group"] else ""))


def page_hangout():
    topbar("🪑 Hangout: tables ready nearby + student slow-hour prices")
    navbar()
    p = S.parsed or parse_query("hangout")
    with st.form("hang_form", border=False):
        mins = st.select_slider("When?", options=[0, 30, 60, 90, 120, 180], value=30,
                                format_func=lambda m: "Now" if m == 0 else f"In {m} min")
        radius = st.select_slider("How far?", options=[0.5, 1.0, 1.5, 2.0, 3.0], value=1.0, format_func=lambda r: f"{r} km")
        people = st.number_input("People", 1, 12, int(p.get("group", 2) or 2))
        submitted = st.form_submit_button("Find tables", type="primary")
    if submitted:
        al.log("hangout_search", f"in {mins} min, {radius} km, {people} ppl", hangout_searches=1)
    meet = now() + timedelta(minutes=mins)
    cafes = cafes_for_hangout(meet, radius, people)
    if not cafes:
        st.warning("No dine-in spots open in that radius at that time. Try a wider radius.")
    for c in cafes:
        r = RESTAURANTS[c["rid"]]
        with st.container(border=True):
            st.markdown(f"<div class='dish'>{r['name']}</div><div class='sub'>{r['cuisine']} · {r['dist']} km · "
                        f"{'🟢' if c['seats_ok'] else '🟠'} {c['free']} tables free at {meet.strftime('%-I:%M %p')}</div>"
                        + ("<span class='chip g'>Student slow-hour prices: 25% off</span>" if c["slow"] else
                           (f"<span class='chip'>Slow hours: " + ", ".join(f"{a}:00–{b}:00" for a, b in r['slow_hours'])
                            + "</span>" if r.get("slow_hours") else "")), unsafe_allow_html=True)
            menu = [(did, d) for did, d in DISHES.items() if d["rest"] == c["rid"]][:3]
            if menu:
                line = " · ".join(f"{d['name']} {rupees(d['price'] * (0.75 if c['slow'] else 1))}" for _, d in menu)
                st.markdown(f"<span class='small'>{line}</span>", unsafe_allow_html=True)
            if st.button("Reserve a table (simulated)", key=f"res_{c['rid']}", disabled=not c["seats_ok"]):
                al.log("reserve_table", r["name"], tables_reserved=1)
                st.toast(f"Table held at {r['name']} for {people} at {meet.strftime('%-I:%M %p')} (simulated)")


def page_plan():
    p = S.parsed
    topbar("🗓 Weekly lunch plan via the 1 PM Campus Drop")
    navbar()
    budget = p["budget"] or 800
    plan = week_plan(budget, now(), veg=p["veg"])
    total = sum(x["total"] for x in plan)
    st.markdown(f"### Your lunches this week · {rupees(total)} of {rupees(budget)}")
    st.caption("Pre-ordered each morning, delivered at 1 PM to your drop point. All-in prices.")
    for x in plan:
        d = DISHES[x["dish_id"]]
        with st.container(border=True):
            st.markdown(f"**{x['day']}** · {veg_dot(d)}{d['name']} ({x['portion']})<br>"
                        f"<span class='sub'>{RESTAURANTS[d['rest']]['name']} · ⭐ {d['rating']}</span> · "
                        f"<span class='price'>{rupees(x['total'])}</span>", unsafe_allow_html=True)
    if total > budget:
        st.warning(f"The cheapest plan is {rupees(total - budget)} over your budget.")
    if st.button("Schedule all 5 lunches (simulated)", type="primary", key="plan_sched"):
        al.log("schedule_week_plan", rupees(total), weekly_plan_used="yes")
        st.toast("Lunches scheduled for 1 PM, Mon–Fri (simulated) 🗓")


def page_feedback():
    topbar()
    navbar()
    st.markdown("### ⭐ What do you think?")
    st.caption("Takes 1 minute. Be honest, critical feedback helps most!")
    scale = [1, 2, 3, 4, 5]
    with st.form("fb", border=False):
        use = st.select_slider("How likely are you to use Swiggy Campus mode?", scale, value=3,
                               format_func=lambda v: {1: "1 · Never", 2: "2", 3: "3 · Maybe", 4: "4", 5: "5 · Definitely"}[v])
        fav = st.selectbox("Favourite feature", FEATURES)
        st.markdown("**Rate each part** (1 = not useful, 5 = very useful)")
        r1 = st.select_slider("💰 Set your limit (budgets, all-in prices)", scale, value=3)
        r2 = st.select_slider("⭐ Pick with confidence (student ratings, hangout tables)", scale, value=3)
        r3 = st.select_slider("🚶 Cheapest way (pickup, dine in, Campus Drop)", scale, value=3)
        r4 = st.select_slider("👥 Better together (group orders, split bill)", scale, value=3)
        rec = st.radio("Would you recommend it to friends?", ["Yes", "Maybe", "No"], horizontal=True)
        comment = st.text_area("What's missing or what would you change?", max_chars=1000)
        sent = st.form_submit_button("Submit feedback", type="primary")
    if sent:
        al.log("submit_feedback", f"use={use}, fav={fav}",
               fb_would_use_1to5=use, fb_favourite_feature=fav, fb_rate_set_limit=r1, fb_rate_pick_confidence=r2,
               fb_rate_cheapest_way=r3, fb_rate_better_together=r4, fb_would_recommend=rec,
               fb_missing_or_comment=comment.strip(),
               feedback_submitted_ist=al._now().strftime("%Y-%m-%d %H:%M:%S"), fb_source="full form")
        S.feedback_done = True
        go("thanks")
        st.rerun()


def page_thanks():
    topbar()
    st.markdown("### 🙏 Thank you!")
    st.markdown("Your feedback was recorded. Feel free to keep exploring, and share the link with friends in your class group.")
    st.button("Back to home", type="primary", key="th_home", on_click=go, args=("home",))


def page_admin():
    st.markdown("### 🔒 Admin · activity log")
    pw = st.text_input("Admin password", type="password")
    try:
        expected = st.secrets["admin_password"]
    except Exception:
        expected = "admin"
    if pw != expected:
        st.caption("Set `admin_password` in Streamlit secrets. (Locally the default is `admin`.)")
        return
    store = al.get_store()
    st.markdown(f"Storage: **{store.mode}**" + (f" · ⚠️ {store.error}" if store.error else ""))
    df = store.read_all()
    st.metric("Users", len(df))
    if len(df):
        fb = df[df["fb_would_use_1to5"].astype(str).str.len() > 0]
        st.metric("Feedback submitted", len(fb))
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.download_button("Download as Excel", al.excel_bytes(df), "swiggy_campus_user_activity.xlsx", type="primary")


# ------------------------------------------------------------------ feedback nudges
MAX_PROMPTS = 3


@st.dialog("⭐ Quick question · 30 seconds", dismissible=False)
def quick_feedback():
    st.markdown("We're testing whether students would actually want **Swiggy Campus mode**. Your honest answer helps a lot!")
    st.markdown("**How likely are you to use it?**")
    stars = st.feedback("stars", key=f"qf_stars_{S.fb_prompts}")
    fav = st.selectbox("Most useful part so far", ["Not sure yet"] + FEATURES, key=f"qf_fav_{S.fb_prompts}")
    change = st.text_input("One thing you'd change (optional)", key=f"qf_txt_{S.fb_prompts}", max_chars=300)
    c1, c2 = st.columns(2)
    if c1.button("Maybe later", key=f"qf_later_{S.fb_prompts}"):
        al.log("feedback_popup_later", f"prompt {S.fb_prompts}", fb_prompts_dismissed=1)
        st.rerun()
    if c2.button("Submit", type="primary", key=f"qf_send_{S.fb_prompts}"):
        if stars is None:
            st.error("Tap the stars to rate first 🙂")
            return
        al.log("submit_feedback", f"popup: use={stars + 1}, fav={fav}", fb_would_use_1to5=stars + 1,
               fb_favourite_feature=fav, fb_missing_or_comment=change.strip(), fb_source="popup",
               feedback_submitted_ist=al._now().strftime("%Y-%m-%d %H:%M:%S"))
        S.feedback_done = True
        st.toast("Thank you! 🙏 You can add more detail anytime from the Review tab.")
        st.rerun()


def feedback_nudges():
    if S.feedback_done or S.page in ("login", "verify", "feedback", "thanks"):
        return
    with st.container(key="fbbar"):
        st.button("⭐ Rate this idea · takes 30 sec", key="fbbar_btn", on_click=go, args=("feedback",))
    taps = al._rec()["total_taps"]
    if S.fb_prompts < MAX_PROMPTS and (S.force_fb or taps >= S.fb_next_tap):
        S.fb_prompts += 1
        S.fb_next_tap = taps + 15
        S.force_fb = False
        al.log("feedback_popup_shown", "after order" if S.page == "order_done" else f"after {taps} taps",
               fb_prompts_shown=1)
        quick_feedback()


# ------------------------------------------------------------------ router
try:
    admin = st.query_params.get("admin")
except Exception:
    admin = None
if admin:
    page_admin()
else:
    al.get_store()  # start the background writer
    if not S.nickname and S.page != "login":
        S.page = "login"
    {"login": page_login, "verify": page_verify, "home": page_home, "results": page_results, "dish": page_dish,
     "cart": page_cart, "order_done": page_order_done, "group": page_group, "budget": page_budget,
     "hangout": page_hangout, "plan": page_plan, "feedback": page_feedback, "thanks": page_thanks,
     }.get(S.page, page_home)()
    feedback_nudges()
