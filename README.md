# Swiggy Campus mode: concept prototype

A mobile-first Streamlit prototype of **Swiggy Campus mode**, a student mode for Swiggy, built for the
**Swiggy Food For Thought 2.0** challenge. It's meant to be shared in class groups to test whether students like the idea.
Every tap and the feedback form are logged to a **Google Sheet, one row per user**.

> ⚠️ Student-made concept prototype, **not an official Swiggy product**. Restaurants, prices and reviews are fictional,
> and no real orders or payments happen. The app shows this notice on the first screen.

## What's inside

| Layer | In the prototype |
|---|---|
| Smart search | Type `₹200, 90 minutes, near campus`, `Dinner for 4 under ₹150 each before 10 PM`, `Plan my lunches this week under ₹800`, etc. |
| 1. Set your limit | Per-meal and monthly budgets, all-in prices (fees included), over-budget warnings |
| 2. Pick with confidence | Student ratings and reviews, half or full portions, hangout tables with café slow-hour student prices |
| 3. Cheapest way | For every dish: regular delivery vs **Campus Drop** (batched slot to a campus drop point) vs **pick up** vs **dine in**, with the cheapest highlighted and the savings shown |
| 4. Better together | Group order: add friends, order from different restaurants, one Campus Drop slot, auto split bill, UPI requests (simulated) |
| Feedback | A 30-second **pop-up** (stars, most useful part, one change) appears right after a tester's first order, or after about 12 taps. It can be postponed ("Maybe later"), comes back after about 15 more taps, and shows at most 3 times. A sticky **"⭐ Rate this idea"** bar stays at the bottom until they submit. The full form (Review tab) has the detailed ratings. |

"Demo controls" on the home screen let testers pretend it's 8 AM, 1 PM, 4 PM, 9 PM or 1 AM, to see Campus Drop slots,
café slow hours and late-night options.

## Files

```
app.py                  # all screens
logic.py                # pricing, routes, smart-search parser, weekly plan, hangout
data.py                 # fictional restaurants, dishes, reviews, slots
activity_log.py         # one-row-per-user logger → Google Sheet (or logs/user_activity.xlsx locally)
requirements.txt
.streamlit/config.toml  # Swiggy-orange theme
.streamlit/secrets.toml.example
```

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Without Google credentials, logs go to `logs/user_activity.xlsx`. Open `http://localhost:8501/?admin=1`
(password `admin` locally) to see and download them.

## Set up the Google Sheet log (about 10 minutes, one time)

1. Go to <https://console.cloud.google.com/>, create a project (for example `swiggy-campus`).
2. **APIs & Services → Library**: enable **Google Sheets API** and **Google Drive API**.
3. **APIs & Services → Credentials → Create credentials → Service account**. Give it a name and click Done.
4. Open the service account, go to **Keys → Add key → Create new key → JSON**. A `.json` file downloads.
5. Create a new Google Sheet (any name). Click **Share** and add the service account's `client_email`
   (from the JSON) as an **Editor**.
6. Keep the JSON file private and **never commit it to GitHub**.

The app creates a `users` tab with all the column headers the first time it runs.

## Deploy on Streamlit Community Cloud

1. Push this folder to a GitHub repo. `.gitignore` already keeps secrets and local logs out.
2. Go to <https://share.streamlit.io> → **Create app** → pick the repo, branch, and `app.py`.
3. **Advanced settings → Secrets**: paste the contents of `.streamlit/secrets.toml.example`, filled in:
   - `admin_password`: anything you like
   - `[sheet] url`: your Google Sheet's URL
   - `[gcp_service_account]`: copy every field from the downloaded JSON
     (keep the `\n` line breaks inside `private_key` exactly as they are)
4. Deploy, then share the app link in your class groups.
5. Watch results live in the Google Sheet (**File → Download → Microsoft Excel** for an .xlsx file),
   or open `<your-app-url>/?admin=1` to view and download.

## What the log records (one row per user)

`user_id, nickname, student_verified, first_seen_ist, last_active_ist, minutes_in_app, total_taps, screens_visited,
searches_count, search_queries, example_chips_tapped, dishes_viewed, portions_chosen, items_added, routes_chosen,
campus_drop_slots, drop_point, budget_per_meal, budget_per_month, budget_warnings_seen, weekly_plan_used,
hangout_searches, tables_reserved, group_created, group_size, group_items, split_requests_sent, orders_placed,
order_total_rs, money_saved_vs_regular_rs, fb_would_use_1to5, fb_favourite_feature, fb_rate_set_limit,
fb_rate_pick_confidence, fb_rate_cheapest_way, fb_rate_better_together, fb_would_recommend, fb_missing_or_comment,
feedback_submitted_ist, activity_trail, fb_source (popup / full form), fb_prompts_shown, fb_prompts_dismissed`

`activity_trail` is a time-stamped list of every tap, for example `14:02:11 search: ₹200, 90 minutes | 14:02:30 add_to_cart: ...`.

Notes:
- Users only enter a nickname, and the first screen asks for consent before anything is recorded.
- Writes are batched every 5 seconds for all users together, to stay within Google Sheets API limits.
  If a user closes the app within a few seconds of their last tap, that last tap may be missed.
- One row per **visit**: a user who reopens the link later shows up as a new row with the same nickname.

## How Swiggy MCP fits in (for the demo video)

The smart search box is a rule-based stand-in for an AI assistant. In the real product, the assistant would call
Swiggy's MCP tools (restaurant and menu search, cart, slots, checkout) to turn
"dinner for 4 under ₹150 each before 10 PM" into a ready group cart.
