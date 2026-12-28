"""Desk cards: each feature is one function that returns plain tables and tiles; one page renders them all.

A card function takes (store, **params) and returns {"tiles": [[label, value, note]], "tables": [{"title", "columns", "rows"}],
"notes": [text], "asof": text}. Cells are already formatted text, or {"text", "href"} for a link. Every card names its source (D-022)."""
from __future__ import annotations

import json
import math
import re
from difflib import get_close_matches
from functools import cached_property
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from nifty_analyser.config import DATA_PROCESSED_DIR, REPORTS_DIR
from nifty_analyser.data.instrument_master import NIFTY50
from nifty_analyser.desk.help import USE, how
from nifty_analyser.ops.routes.common import current_symbol

IST = "Asia/Kolkata"
CARDS: dict[str, dict] = {}
# companies renamed since the files were first written: today's ticker -> the one the price, result and study files still use
RENAMED = {i.symbol: k.split(":")[-1] for k, i in NIFTY50.items() if i.symbol != k.split(":")[-1]}
_CURRENT = {old: new for new, old in RENAMED.items()}


# The desk's groups, by the moment a reader would want the card. Every card is in exactly one.
WHEN = {
    "Before the open": "digest regime clock shock results-calendar memory checklist ban expiry myevents",
    "During the session (replay)": "reminders inplay surprise quiet gap touch cone quiettime volume why tape spikes absorption scan",
    "After the close": "recap impact flags limits delivery sympathy results clarifications indexchanges orders changed deals",
    "My money": "cost sizer exposure correlation factors mytrades execution brake",
    "Research and practice": "eventstudy analogs trainer backtest trackrecord",
}


def next_step(message: str) -> dict:
    """What a reader can do about an empty card: fill the form, or let the daily update fetch the data."""
    if re.match(r"(Enter|Type|Choose|Write)\b|.* must be ", message):
        return {"text": "Fill in the boxes above, then press Show."}
    if message.startswith("No red-flag") or message.startswith("No results meeting"):
        return {"text": "Nothing is wrong: try more days, or another company.", "href": None}
    return {"text": "The daily update fetches stored data. See what ran, or run it, on the System page.", "href": "#/system"}


class NoData(Exception):
    """The stored data a card needs is missing or does not cover the request; the text is shown to the reader."""


def card(key: str, title: str, group: str, about: str, source: str, params: tuple = ()) -> Callable:
    def register(fn):
        CARDS[key] = {"key": key, "title": title, "group": group, "about": about, "source": source,
                      "params": [dict(p) for p in params], "fn": fn}
        return fn
    return register


def param(name: str, label: str, default="", kind: str = "text", options: list | None = None, lo: float | None = None, hi: float | None = None,
          required: bool = False) -> dict:
    extra = {"options": options, "min": lo, "max": hi, "required": required or None}
    return {"name": name, "label": label, "type": kind, "default": default, **{k: v for k, v in extra.items() if v is not None}}


def number(value, name: str, lo: float = 0.0, hi: float = 1e12) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise NoData(f"{name} must be a number.") from None
    if not (math.isfinite(v) and lo <= v <= hi):
        raise NoData(f"{name} must be between {lo:g} and {hi:g}.")
    return v


def day_label(at, now, clock: bool = True) -> str:
    """"26 Dec 19:46"; the year is added when it is not the year of `now`."""
    return at.strftime("%d %b" + ("" if at.year == now.year else " %Y") + (" %H:%M" if clock else ""))


def pct(v, d: int = 1) -> str:
    return "–" if v is None or pd.isna(v) else f"{v * 100:.{d}f}%".replace("-", "−")


def signed(v, d: int = 2) -> str:
    return "–" if v is None or pd.isna(v) else ("+" if v > 0 else "") + pct(v, d)


def times(v) -> str:
    return "–" if v is None or pd.isna(v) else f"{v:.1f}×"


def money(v) -> str:
    return "–" if v is None or pd.isna(v) else f"₹{v:,.0f}".replace("-", "−")


def table(columns: list, rows: list, title: str = "") -> dict:
    return {"title": title, "columns": columns, "rows": rows}


def symbol_of(text: str) -> str:
    """A typed ticker, cleaned; NoData when it is empty or not a ticker."""
    s = str(text).strip().upper().removeprefix("NSE:")
    if not s or len(s) > 20 or not all(c.isalnum() or c in "&-" for c in s):
        raise NoData("Type a stock symbol, for example INFY.")
    return _CURRENT.get(s, s)


def stored(symbol: str) -> str:
    """The ticker the stored Nifty 50 files know this company by."""
    return RENAMED.get(symbol, symbol)


def day_text(times_: pd.Series) -> pd.Series:
    """YYYY-MM-DD of each time in its own zone. strftime on zoned times took seconds per card (B-224)."""
    if times_.dt.tz is not None:
        times_ = times_.dt.tz_localize(None)
    return pd.Series(times_.to_numpy().astype("datetime64[D]").astype(str), index=times_.index, dtype=object)


def valid_day(text: str) -> bool:
    if not re.fullmatch(r"20\d\d-\d\d-\d\d", text):
        return False
    try:
        pd.Timestamp(text)
    except ValueError:
        return False
    return True


def stock_link(symbol: str) -> dict:
    return {"text": symbol, "href": f"#/m500/{symbol}"}


class Store:
    """Read-only view of the stored files a card may use. `now` is injected so tests and replays can set the clock."""

    def __init__(self, processed: Path = DATA_PROCESSED_DIR, now_fn: Callable | None = None, baselines: Path | None = None):
        self.processed = Path(processed)
        self.raw = self.processed.parent / "raw"
        self.now_fn = now_fn or (lambda: pd.Timestamp.now(tz=IST))
        self._baselines = Path(baselines) if baselines else Path(__file__).with_name("baselines.json")
        self._cache: dict = {}

    @property
    def now(self) -> pd.Timestamp:
        t = pd.Timestamp(self.now_fn())
        return t.tz_localize(IST) if t.tzinfo is None else t.tz_convert(IST)

    @cached_property
    def base(self) -> dict:
        return json.loads(self._baselines.read_text())

    @cached_property
    def tables(self) -> dict:
        """The measured type-level tables (reports/catalogue_tables*.json, rule in docs/CATALOGUE_RULE.md)."""
        out: dict = {}
        for name in ("catalogue_tables.json", "catalogue_tables2.json", "catalogue_tables3.json"):
            path = REPORTS_DIR / name
            if path.exists():
                out |= json.loads(path.read_text())
        return out

    def symbols(self) -> list[str]:
        """Every ticker with stored daily prices: the Nifty 50 files and the Nifty 500 store."""
        names = {p.stem.removeprefix("NSE_") for p in self.raw.glob("NSE_*.parquet") if "INDEX" not in p.stem}
        path = self.processed / "m500_days.parquet"
        if path.exists():
            names |= set(pd.read_parquet(path, columns=["symbol"]).symbol.unique())
        return sorted(names)

    def data_to(self, kind: str) -> str | None:
        """The last stored date of one kind of file, read without running any card."""
        files = {"filings": ("raw/announcements_nifty50.parquet", "event_time"), "index": ("raw/NSE_NIFTY50_INDEX.parquet", "event_time"),
                 "m500": ("processed/m500_days.parquet", "event_time")}
        if kind == "bars":
            months = sorted((self.raw / "intraday_bars" / "interval=5m").glob("*.parquet"))
            path, column = (months[-1] if months else self.raw / "none"), "event_time"
        else:
            name, column = files[kind]
            path = self.processed.parent / name
        if not path.exists():
            return None
        key = ("data_to", kind, path.stat().st_mtime_ns)
        if key not in self._cache:
            last = pd.read_parquet(path, columns=[column])[column].max()
            self._cache[key] = None if pd.isna(last) else str(pd.Timestamp(last).tz_convert(IST).date())
        return self._cache[key]

    def parquet(self, name: str) -> pd.DataFrame | None:
        """A raw parquet file, re-read only when it changes; None when absent."""
        path = self.raw / name
        if not path.exists():
            return None
        stamp = path.stat().st_mtime_ns
        hit = self._cache.get(name)
        if not hit or hit[0] != stamp:
            hit = self._cache[name] = (stamp, pd.read_parquet(path))
        return hit[1]

    def sessions(self) -> list[str]:
        """Dates the Nifty 50 index traded, up to now; a weekend or holiday is simply absent."""
        d = self.parquet("NSE_NIFTY50_INDEX.parquet")
        if d is None:
            raise NoData("No index history is stored on this computer.")
        return [x for x in day_text(d.event_time) if x <= str(self.now.date())]

    def daily_index(self) -> pd.DataFrame:
        d = self.parquet("NSE_NIFTY50_INDEX.parquet")
        if d is None:
            raise NoData("No index history is stored on this computer.")
        d = d.sort_values("event_time")
        d.index = day_text(d.event_time)
        return d[d.index <= str(self.now.date())]

    def daily(self, symbol: str) -> pd.DataFrame:
        """Daily bars of one stock, oldest first, indexed by date text: the Nifty 50 file, else the Nifty 500 store."""
        name = "".join(c if c.isalnum() else "_" for c in stored(symbol))
        d = self.parquet(f"NSE_{name}.parquet")
        if d is None:
            path = self.processed / "m500_days.parquet"
            if path.exists():
                d = pd.read_parquet(path, filters=[("symbol", "==", symbol)])
        if d is None or not len(d):
            raise NoData(f"No daily prices are stored for {symbol}.")
        d = d.sort_values("event_time")
        d.index = day_text(d.event_time)
        return d[d.index <= str(self.now.date())]

    def filings(self) -> pd.DataFrame:
        """Filings from both stored feeds as one table (id, symbol, at, category, text, url, doc_id), newest first."""
        frames = []
        for name in ("announcements_nifty50.parquet", "announcements500.parquet"):
            d = self.parquet(name)
            if d is None or not len(d):
                continue
            at = d["available_time"] if "available_time" in d else d["event_time"]
            frames.append(pd.DataFrame({"id": d.instrument_id, "doc_id": d.doc_id, "at": pd.to_datetime(at, utc=True).dt.tz_convert(IST).dt.as_unit("ns"),
                                        "category": d.category.fillna(""), "text": d["text" if "text" in d else "headline"].fillna(""),
                                        "url": d["attachment_url"] if "attachment_url" in d else None}))
        if not frames:
            raise NoData("No filings are stored on this computer.")
        out = pd.concat(frames, ignore_index=True).drop_duplicates("doc_id")
        out = out[out["at"] <= self.now]
        symbols = {i: current_symbol(i) for i in out.id.unique()}
        return out.assign(symbol=out.id.map(symbols)).sort_values("at", ascending=False)


def replay_of(store: Store, day: str, at: str) -> dict | None:
    """The stored session a replay card read: its day, the last completed bar time used, and every day and bar time that can be asked for."""
    from nifty_analyser.desk.bars import clock, cube, view      # bars imports this module

    try:
        days = [d for d in cube(store).days if d <= str(store.now.date())]
        whole = view(store, day)
        used = view(store, day, at)
    except NoData:
        return None
    return {"day": used.day, "at": clock(used.n), "days": days, "times": [clock(n) for n in range(1, whole.n + 1)]}


# what each card reads; cards over typed figures or your own file have no stored date
READS = {"filings": "impact flags digest clarifications checklist", "index": "regime recap eventstudy",
         "m500": "limits delivery", "bars": "inplay surprise quiet gap touch cone quiettime volume why tape spikes absorption analogs sympathy trainer"}


def dated(store: Store) -> list[dict]:
    """The card list with the last stored date behind each, and whether that is more than five weekdays old."""
    kinds = {key: kind for kind, keys in READS.items() for key in keys.split()}
    out = listing()
    for spec in out:
        day = store.data_to(kinds[spec["key"]]) if spec["key"] in kinds else None
        if day:
            spec["data_to"], spec["old"] = day, bool(np.busday_count(day, str(store.now.date())) > 5)
    return out


def run(store: Store, key: str, args: dict) -> dict:
    spec = CARDS[key]
    given = {p["name"]: args.get(p["name"], p["default"]) for p in spec["params"]}
    try:
        for p in spec["params"]:
            if p["type"] == "date" and given[p["name"]] and not valid_day(str(given[p["name"]])):
                raise NoData(f"{p['label']}: write the date as YYYY-MM-DD, for example {store.now.date()}.")
        out = spec["fn"](store, **given)
    except NoData as exc:
        out = {"empty": str(exc)}
    asked = str(given.get("symbol", "")).strip().upper().removeprefix("NSE:")
    if "empty" in out and asked and asked not in (known := store.symbols()) and (near := get_close_matches(asked, known, 3)):
        out["empty"] += f" No stored symbol is {asked[:20]}. Close ones: {', '.join(near)}."
    if any(p["label"] == "Session" for p in spec["params"]):
        out["replay"] = replay_of(store, str(given.get("day", "")), str(given.get("at", "")))
    if "empty" in out:
        out["next"] = next_step(out["empty"])
    return {"key": key, "title": spec["title"], "about": spec["about"], "source": spec["source"],
            "tiles": [], "tables": [], "notes": [], "widget": None, "how": how(key), **out}


def listing() -> list[dict]:
    when = {key: moment for moment, keys in WHEN.items() for key in keys.split()}
    return [{**{k: v for k, v in c.items() if k != "fn"}, "when": when.get(c["key"], "Research and practice"), "use": f"Use {USE.get(c['key'], '')}"} for c in CARDS.values()]
