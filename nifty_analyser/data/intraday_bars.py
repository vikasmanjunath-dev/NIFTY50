"""Session calendar and bar schema for intraday equity bars (T-161, KR8.1, R-21).

NSE cash session 09:15-15:30 IST = 375 minutes. A bar is stamped at its start, so the last 1m bar is 15:29, the last 5m bar 15:25.
Special sessions (Muhurat, half days) are passed in as {date: (open, close)} so nothing here guesses a holiday; days with no bars are
simply not sessions. 3m bars do not exist at Yahoo: build them from 1m with `resample`."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import pandas as pd

from nifty_analyser.data import adjust

IST = "Asia/Kolkata"
OPEN, CLOSE = "09:15", "15:30"
INTERVALS = {"1m": 1, "3m": 3, "5m": 5, "15m": 15}
COLS = ["symbol", "event_time", "open", "high", "low", "close", "volume"]


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def slots(interval: str, open_: str = OPEN, close: str = CLOSE) -> list[str]:
    """Bar start times 'HH:MM' of one session, in order."""
    step = INTERVALS[interval]
    return [f"{t // 60:02d}:{t % 60:02d}" for t in range(_minutes(open_), _minutes(close), step)]


def expected_bars(interval: str, open_: str = OPEN, close: str = CLOSE) -> int:
    return len(slots(interval, open_, close))


def session_hours(day, special: dict | None = None) -> tuple[str, str]:
    """(open, close) of a session; `special` maps 'YYYY-MM-DD' to (open, close) for Muhurat or half days."""
    return (special or {}).get(str(pd.Timestamp(day).date()), (OPEN, CLOSE))


def day_slot(event_time: pd.Series) -> tuple[pd.Series, pd.Series]:
    """IST session date ("YYYY-MM-DD") and bar start ("HH:MM") of each timestamp. A store repeats each timestamp once per name, so
    only the distinct ones are formatted: formatting every row took most of a projection's run time."""
    codes, uniq = pd.factorize(event_time)
    t = pd.DatetimeIndex(uniq).tz_convert(IST)
    take = lambda fmt: pd.Series(t.strftime(fmt).to_numpy()[codes], index=event_time.index)
    return take("%Y-%m-%d"), take("%H:%M")


def slot_of(event_time: pd.Series) -> pd.Series:
    """'HH:MM' of each bar start in IST."""
    t = pd.to_datetime(event_time)
    t = t.dt.tz_localize(IST) if t.dt.tz is None else t.dt.tz_convert(IST)
    return t.dt.strftime("%H:%M")


def load_stored(raw: Path, interval: str = "5m") -> pd.DataFrame:
    """Every stored month of `interval` bars under `raw`; an empty store is said in words, with what to run."""
    folder = Path(raw) / "intraday_bars" / f"interval={interval}"
    files = sorted(folder.glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"no {interval} bars in {folder}. Run: python3 scripts/fetch_intraday_yahoo.py --interval {interval} --period 60d")
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)


def resample(bars: pd.DataFrame, interval: str) -> pd.DataFrame:
    """Aggregate 1m bars to `interval` aligned to 09:15 (3m: 09:15, 09:18 ...). Per symbol; a bucket needs every minute that traded
    inside it, so a bucket with no 1m bar at all is dropped, never invented."""
    step = INTERVALS[interval]
    x = bars.copy()
    t = pd.to_datetime(x.event_time).dt.tz_convert(IST)
    mins = t.dt.hour * 60 + t.dt.minute - _minutes(OPEN)
    x["event_time"] = t.dt.floor("D") + pd.to_timedelta(_minutes(OPEN) + (mins // step) * step, unit="min")
    g = x.sort_values("event_time").groupby(["symbol", "event_time"], sort=True)
    out = g.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), volume=("volume", "sum"))
    return out.reset_index()[COLS]


def completeness(bars: pd.DataFrame, interval: str, special: dict | None = None) -> pd.DataFrame:
    """Share of expected bars present per (symbol, day) -> columns symbol, day, bars, expected, share."""
    t = pd.to_datetime(bars.event_time).dt.tz_convert(IST)
    d = bars.assign(day=t.dt.strftime("%Y-%m-%d")).groupby(["symbol", "day"]).size().rename("bars").reset_index()
    d["expected"] = [expected_bars(interval, *session_hours(day, special)) for day in d.day]
    d["share"] = (d.bars / d.expected).clip(upper=1.0)
    return d


def slot_presence(bars: pd.DataFrame) -> pd.Series:
    """Per start slot: share of (symbol, day) pairs that have a bar there. The closing slots show where a source runs thin (T-205)."""
    t = pd.to_datetime(bars.event_time).dt.tz_convert(IST)
    key = bars.symbol + "|" + t.dt.strftime("%Y-%m-%d")
    pairs = key.nunique()
    return (bars.assign(slot=slot_of(bars.event_time), key=key).groupby("slot").key.nunique() / pairs).sort_index()


CLOSING = ("15:15", "15:20", "15:25")


def closing_complete(bars5: pd.DataFrame) -> pd.DataFrame:
    """T-205: per (symbol, day) whether all three closing 5m slots exist. Closing-phase features must carry this flag: 1m bars cannot
    refill older days (Yahoo keeps 7 sessions), so a day with a gap stays source-limited for good."""
    t = pd.to_datetime(bars5.event_time).dt.tz_convert(IST)
    x = bars5.assign(day=t.dt.strftime("%Y-%m-%d"), slot=t.dt.strftime("%H:%M"))
    x = x[x.slot.isin(CLOSING)].groupby(["symbol", "day"]).slot.nunique()
    out = (x == len(CLOSING)).rename("closing_complete").reset_index()
    every = bars5.assign(day=t.dt.strftime("%Y-%m-%d"))[["symbol", "day"]].drop_duplicates()
    return every.merge(out, how="left", on=["symbol", "day"]).fillna({"closing_complete": False}).astype({"closing_complete": bool})


def complete_only(bars: pd.DataFrame, interval: str, now) -> pd.DataFrame:
    """Drop bars still open at `now` (T-162, R-25): a bar stamped at its start is complete only once start + length <= now.
    `now` must be timezone-aware. Nothing downstream may see a half-formed bar, so every live reader goes through this."""
    end = pd.to_datetime(bars.event_time).dt.tz_convert(IST) + pd.Timedelta(minutes=INTERVALS[interval])
    return bars[end <= pd.Timestamp(now).tz_convert(IST)].reset_index(drop=True)


def adjust_for_actions(bars: pd.DataFrame, table: pd.DataFrame) -> pd.DataFrame:
    """Express history in today's share terms using the M10 factor table (symbol, ex_date, factor; `adjust.factors`).
    A bar dated before an ex-date has its prices multiplied by that action's factor and its volume divided by it, so the
    traded value stays the same. Several actions after a bar multiply. The bar on the ex-date itself is already post-action."""
    out = bars.copy()
    day = pd.to_datetime(out.event_time).dt.tz_convert(IST).dt.tz_localize(None).dt.normalize()
    mult = pd.Series(1.0, index=out.index)
    for symbol, rows in table.groupby("symbol"):
        mine = out.symbol == symbol
        if not mine.any():
            continue
        for ex_date, value in zip(pd.to_datetime(rows.ex_date), rows.factor):
            mult[mine & (day < ex_date)] *= value
    for col in ("open", "high", "low", "close"):
        out[col] = out[col] * mult
    out["volume"] = out["volume"] / mult
    return out


def aggregate(bars1m: pd.DataFrame, interval: str, now=None, table: pd.DataFrame | None = None) -> pd.DataFrame:
    """1m -> `interval` (T-162): adjust first when a factor table is given, then resample, then keep only completed bars when
    `now` is given. Adjusting the 1m bars first means every interval sees the same corrected prices."""
    x = adjust_for_actions(bars1m, table) if table is not None and len(table) else bars1m
    out = resample(x, interval) if interval != "1m" else x[COLS].copy()
    return complete_only(out, interval, now) if now is not None else out


UNVERIFIED_RET, ADV_WINDOW_DAYS = 0.30, 30


def blank_unverified(states: pd.DataFrame, day: str, table: pd.DataFrame, since: str | None = None) -> pd.DataFrame:
    """Blank figures that compare across a price or share basis we cannot vouch for (B-81 on the intraday table). `table` is `adjust.factors`.
    Ex-date today, or a move of 30% or more: no previous close and no return. Ex-date in the last 30 days: no relative or projected volume, because
    the stored intraday history may still be on the old share basis. `since` is the previous session, so an ex-date on a holiday in between counts.
    Rows of `table` with no factor (demerger, rights) change the price only, not the share count."""
    out = states.copy()
    today, sym = pd.Timestamp(day), out.symbol
    ex = pd.to_datetime(table.ex_date) if len(table) else pd.Series(dtype="datetime64[ns]")
    after = pd.Timestamp(since) if since else today - pd.Timedelta(days=1)
    now_ex = sym.isin(table.symbol[(ex > after) & (ex <= today)]) if len(table) else sym.isin([])
    recent = sym.isin(share_basis_changed(table, day))
    large = out.ret.abs() >= UNVERIFIED_RET
    out["withheld"] = None                              # the reason, in words the page can show
    out.loc[recent, "withheld"] = "Relative volume is not shown: a split or bonus in the last 30 days means earlier volumes are on a different share count."
    out.loc[large, "withheld"] = "The move since the previous close is not shown: it is 30% or more and has not been verified against a corporate action."
    out.loc[now_ex, "withheld"] = "The move since the previous close is not shown: a corporate action takes effect today, so the two prices are not comparable."
    out.loc[now_ex & recent, "withheld"] = "The move since the previous close and relative volume are not shown: a split or bonus takes effect around today."
    out.loc[now_ex | large, ["prev_close", "ret"]] = float("nan")
    out.loc[recent, ["rvol", "proj_volume"]] = float("nan")
    return out


def share_basis_changed(table: pd.DataFrame, day: str) -> list[str]:
    """Names with a split or bonus in the last 30 days: their stored volume history may be on another share count."""
    if not len(table):
        return []
    ex, today = pd.to_datetime(table.ex_date), pd.Timestamp(day)
    return sorted(set(table.symbol[table.factor.notna() & (ex <= today) & (ex > today - pd.Timedelta(days=ADV_WINDOW_DAYS))]))


def action_factors(path: Path) -> pd.DataFrame:
    """The factor table from the stored NSE actions; empty when the file is missing.

    Kept until the file changes: parsing its dates one by one took most of half a minute per desk card (B-301)."""
    path = Path(path)
    if not path.exists():
        return pd.DataFrame(columns=["symbol", "ex_date", "factor"])
    stat = path.stat()
    return _factor_table(str(path), stat.st_mtime_ns, stat.st_size).copy()


@lru_cache(maxsize=4)
def _factor_table(path: str, mtime_ns: int, size: int) -> pd.DataFrame:
    actions = json.loads(Path(path).read_text())
    priced = adjust.factors(actions)
    unpriced = pd.DataFrame([(s, d, float("nan")) for s, d in sorted(adjust.events(actions))], columns=priced.columns)
    return pd.concat([x for x in (priced, unpriced) if len(x)] or [priced], ignore_index=True)
