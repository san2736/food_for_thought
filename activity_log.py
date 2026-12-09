"""Activity logging: one row per user, saved to a Google Sheet (or a local Excel file as a fallback).

How it works
- Every tap is recorded into the user's row (counts, lists of what they did, a time-stamped activity trail).
- Rows are buffered in memory and written in ONE batch every few seconds by a background thread,
  so many students using the app at once stay well inside Google Sheets' API limits.
- If no Google credentials are configured (e.g. running locally), rows go to logs/user_activity.xlsx.
"""
import io
import os
import re
import threading
import time
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

IST = ZoneInfo("Asia/Kolkata")
SHEET_TAB = "users"
LOCAL_FILE = os.path.join(os.path.dirname(__file__), "logs", "user_activity.xlsx")
FLUSH_EVERY_SEC = 5

COLUMNS = [
    "user_id", "nickname", "student_verified", "first_seen_ist", "last_active_ist", "minutes_in_app",
    "total_taps", "screens_visited", "searches_count", "search_queries", "example_chips_tapped",
    "dishes_viewed", "portions_chosen", "items_added", "routes_chosen", "campus_drop_slots", "drop_point",
    "budget_per_meal", "budget_per_month", "budget_warnings_seen", "weekly_plan_used",
    "hangout_searches", "tables_reserved", "group_created", "group_size", "group_items",
    "split_requests_sent", "orders_placed", "order_total_rs", "money_saved_vs_regular_rs",
    "fb_would_use_1to5", "fb_favourite_feature", "fb_rate_set_limit", "fb_rate_pick_confidence",
    "fb_rate_cheapest_way", "fb_rate_better_together", "fb_would_recommend", "fb_missing_or_comment",
    "feedback_submitted_ist", "activity_trail", "fb_source", "fb_prompts_shown", "fb_prompts_dismissed",
]
LIST_FIELDS = {"screens_visited", "search_queries", "example_chips_tapped", "dishes_viewed", "portions_chosen",
               "items_added", "routes_chosen", "campus_drop_slots", "group_items"}
COUNT_FIELDS = {"total_taps", "searches_count", "budget_warnings_seen", "hangout_searches", "tables_reserved",
                "split_requests_sent", "orders_placed",
                "fb_prompts_shown", "fb_prompts_dismissed"}


def _now():
    return datetime.now(IST)


def _col_letter(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


class _Store:
    """Process-wide buffer + background writer shared by all user sessions."""

    def __init__(self):
        self.lock = threading.Lock()
        self.dirty = {}          # user_id -> row values (list)
        self.row_of = {}         # user_id -> sheet row number
        self.mode, self.ws, self.error = "local", None, ""
        self._connect()
        threading.Thread(target=self._loop, daemon=True).start()

    # ---------- backends ----------
    def _connect(self):
        try:
            creds = dict(st.secrets["gcp_service_account"])
            sheet_url = st.secrets["sheet"]["url"]
        except Exception:
            self.mode = "local"
            return
        try:
            import gspread
            gc = gspread.service_account_from_dict(creds)
            sh = gc.open_by_url(sheet_url)
            try:
                ws = sh.worksheet(SHEET_TAB)
            except gspread.WorksheetNotFound:
                ws = sh.add_worksheet(SHEET_TAB, rows=2000, cols=len(COLUMNS))
            if ws.row_values(1) != COLUMNS:
                ws.update(range_name=f"A1:{_col_letter(len(COLUMNS))}1", values=[COLUMNS])
            ids = ws.col_values(1)[1:]
            self.row_of = {uid: i + 2 for i, uid in enumerate(ids) if uid}
            self.ws, self.mode = ws, "google_sheet"
        except Exception as e:  # fall back but remember why
            self.mode, self.error = "local", f"Google Sheet connection failed: {e}"

    def _flush_sheet(self, batch):
        new = [(uid, row) for uid, row in batch.items() if uid not in self.row_of]
        if new:
            resp = self.ws.append_rows([row for _, row in new], value_input_option="RAW")
            rng = resp.get("updates", {}).get("updatedRange", "")
            m = re.search(r"![A-Z]+(\d+)", rng)
            start = int(m.group(1)) if m else None
            for i, (uid, _) in enumerate(new):
                if start:
                    self.row_of[uid] = start + i
        updates = [{"range": f"A{self.row_of[uid]}:{_col_letter(len(COLUMNS))}{self.row_of[uid]}", "values": [row]}
                   for uid, row in batch.items() if uid in self.row_of and uid not in dict(new)]
        if updates:
            self.ws.batch_update(updates, value_input_option="RAW")

    def _flush_local(self, batch):
        os.makedirs(os.path.dirname(LOCAL_FILE), exist_ok=True)
        df = pd.read_excel(LOCAL_FILE, dtype=object) if os.path.exists(LOCAL_FILE) else pd.DataFrame(columns=COLUMNS)
        df = df.reindex(columns=COLUMNS).astype(object)
        for uid, row in batch.items():
            row = ["" if v is None else str(v) for v in row]
            if (df["user_id"] == uid).any():
                df.loc[df["user_id"] == uid, COLUMNS] = row
            else:
                df.loc[len(df)] = row
        df.to_excel(LOCAL_FILE, index=False)

    def flush(self):
        with self.lock:
            batch, self.dirty = self.dirty, {}
        if not batch:
            return
        try:
            self._flush_sheet(batch) if self.mode == "google_sheet" else self._flush_local(batch)
            self.error = "" if self.mode == "google_sheet" else self.error
        except Exception as e:
            self.error = f"Write failed, will retry: {e}"
            with self.lock:                       # put rows back (newer edits win)
                for uid, row in batch.items():
                    self.dirty.setdefault(uid, row)

    def _loop(self):
        while True:
            time.sleep(FLUSH_EVERY_SEC)
            self.flush()

    def queue(self, uid, row):
        with self.lock:
            self.dirty[uid] = row

    def read_all(self) -> pd.DataFrame:
        self.flush()
        if self.mode == "google_sheet":
            df = pd.DataFrame(self.ws.get_all_records(expected_headers=COLUMNS))
        elif os.path.exists(LOCAL_FILE):
            df = pd.read_excel(LOCAL_FILE, dtype=object).fillna("")
        else:
            df = pd.DataFrame(columns=COLUMNS)
        return df.reindex(columns=COLUMNS)


@st.cache_resource
def get_store():
    return _Store()


# ---------- per-session API ----------
def _rec():
    if "activity" not in st.session_state:
        now = _now()
        r = {c: "" for c in COLUMNS}
        r.update(user_id=uuid.uuid4().hex[:10], first_seen_ist=now.strftime("%Y-%m-%d %H:%M:%S"))
        for c in COUNT_FIELDS:
            r[c] = 0
        for c in LIST_FIELDS:
            r[c] = []
        r["_trail"], r["_start"] = [], now
        st.session_state.activity = r
    return st.session_state.activity


def set_field(field, value, flush=True):
    r = _rec()
    r[field] = value
    if flush:
        _queue()


def add_to_list(field, value):
    r = _rec()
    if value and (not r[field] or r[field][-1] != value):
        r[field].append(str(value))


def log(event: str, detail: str = "", **fields):
    """Record one tap. `fields` can update list/count/plain columns."""
    r = _rec()
    now = _now()
    r["total_taps"] += 1
    r["_trail"].append(f"{now.strftime('%H:%M:%S')} {event}" + (f": {detail}" if detail else ""))
    for k, v in fields.items():
        if k in LIST_FIELDS:
            add_to_list(k, v)
        elif k in COUNT_FIELDS:
            r[k] += int(v)
        else:
            r[k] = v
    _queue()


def _queue():
    r = _rec()
    if not r.get("nickname"):
        return  # only start writing once the user has signed in
    now = _now()
    r["last_active_ist"] = now.strftime("%Y-%m-%d %H:%M:%S")
    r["minutes_in_app"] = round((now - r["_start"]).total_seconds() / 60, 1)
    row = []
    for c in COLUMNS:
        v = r.get(c, "")
        if c == "activity_trail":
            v = " | ".join(r["_trail"])[-45000:]
        elif c in LIST_FIELDS:
            v = "; ".join(v)
        row.append(v if isinstance(v, (int, float)) else str(v))
    get_store().queue(r["user_id"], row)


def excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    return buf.getvalue()
