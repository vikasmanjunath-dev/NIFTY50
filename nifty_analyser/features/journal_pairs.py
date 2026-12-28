"""Trade journal, step 1 (T-192): read a broker trade book and pair fills into intraday round trips. Local only: the file is read from disk or
the browser and never stored or uploaded (R-18, D-014).

Accepted columns (Zerodha-style names, case-insensitive): symbol, trade_date, trade_type (buy|sell), quantity, price; optional
order_execution_time, order_id, trade_id. Dates are yyyy-mm-dd or, the Indian way, dd-mm-yyyy. Times are India time unless they carry an offset.
Fills are paired first-in-first-out per symbol and day; a sell before a buy (or selling more than is open) opens a short. Quantity left open at
the end of the day is reported as `open_qty`, not guessed. Without times, the file's own order is the fill order, so export oldest first.

Charges come from the table in `intraday_costs` for the trade date; brokerage is capped once per order (order_id, else each fill is an order).
`rates_assumed` is True on trades older than the day the rates were read: nothing shows those rates applied then."""
from __future__ import annotations

import io
import re

import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.features.intraday_costs import rates_assumed, round_trip

NEED = {"symbol", "trade_date", "trade_type", "quantity", "price"}
SERIES = re.compile(r"-(EQ|BE|BZ)$")          # NSE series suffixes; BAJAJ-AUTO keeps its hyphen
LARGEST = 1e9                                  # shares in one fill, or rupees for one share
TRIP_COLS = ["symbol", "day", "side", "qty", "entry_time", "exit_time", "entry", "exit", "hold_min", "gross", "charges", "net", "rates_assumed"]


def _day(value) -> str:
    s = str(value).strip()
    ts = pd.to_datetime(s, errors="coerce", dayfirst=not re.match(r"^\d{4}-", s))
    if pd.isna(ts):
        raise ValueError(f"trade_date {s!r} is not a date")
    return ts.strftime("%Y-%m-%d")


def _time(value, day: str):
    """India time without an offset, or NaT. A bare clock time belongs to the trade date, not to today."""
    s = "" if pd.isna(value) else str(value).strip()
    if not s:
        return pd.NaT
    if re.match(r"^\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?$", s):
        s = f"{day} {s}"
    ts = pd.to_datetime(s, errors="coerce", dayfirst=not re.match(r"^\d{4}-", s))
    if pd.isna(ts):
        raise ValueError(f"order_execution_time {s!r} is not a time")
    return ts if ts.tzinfo is None else ts.tz_convert(IST).tz_localize(None)


def _number(col: pd.Series) -> pd.Series:
    return pd.to_numeric(col.astype(str).str.replace(",", "", regex=False).str.strip(), errors="coerce")


def parse(csv_text: str) -> pd.DataFrame:
    """CSV text -> fills with columns symbol, day, time, side (+1 buy, -1 sell), qty, price, order, sorted in execution order. Bad rows raise ValueError."""
    text = csv_text.lstrip("\ufeff")
    header = text.lstrip().split("\n", 1)[0]          # a CSV file, cells pasted from a spreadsheet, or a spreadsheet's semicolon CSV
    delimiter = max((",", "\t", ";"), key=header.count)
    # Spreadsheets leave trailing delimiters and rows of nothing but delimiters; pandas would read the first as a shifted row.
    text = "\n".join(line.rstrip(delimiter + " \r") for line in text.split("\n"))
    df = pd.read_csv(io.StringIO(text), dtype=str, skipinitialspace=True, sep=delimiter)
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = NEED - set(df.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    if "trade_id" in df.columns:             # the same file exported twice and joined must not count a fill twice
        df = df[df.trade_id.isna() | ~df.duplicated(["trade_id", "symbol", "trade_date", "trade_type"])].reset_index(drop=True)
    kind = df.trade_type.astype(str).str.strip().str.lower()
    if not kind.isin(["buy", "sell"]).all():
        raise ValueError("trade_type must be buy or sell")
    qty, price = _number(df.quantity), _number(df.price)
    if not (np.isfinite(qty) & np.isfinite(price) & (qty > 0) & (price > 0)).all():
        raise ValueError("quantity and price must be positive numbers")
    if (qty > LARGEST).any() or (price > LARGEST).any():     # a slip of the sheet; sums of such figures overflow to infinity
        raise ValueError("quantity or price is too large to be a share trade")
    if (qty % 1 != 0).any():
        raise ValueError("quantity must be a whole number of shares")
    symbol = df.symbol.fillna("").astype(str).str.strip().str.upper().str.replace(SERIES, "", regex=True)
    if (symbol == "").any():
        raise ValueError("symbol must not be blank")
    day = [_day(v) for v in df.trade_date]
    stamp = df.order_execution_time if "order_execution_time" in df.columns else [None] * len(df)
    out = pd.DataFrame({"symbol": symbol, "day": day, "time": pd.to_datetime(pd.Series([_time(t, d) for t, d in zip(stamp, day)], dtype=object)),
                        "side": kind.map({"buy": 1, "sell": -1}), "qty": qty.astype(int), "price": price.astype(float)})
    out["trade_id"] = df.trade_id.str.strip().to_numpy() if "trade_id" in df.columns else None
    own = pd.Series([f"fill{i}" for i in range(len(df))], index=df.index)
    out["order"] = df.order_id.str.strip().fillna(own) if "order_id" in df.columns else own
    return out.sort_values(["day", "symbol", "time"], kind="stable").reset_index(drop=True)


def parse_files(texts: list[str]) -> tuple[pd.DataFrame, bool]:
    """Several trade books as one. A trade_id already read from an earlier file is not counted again. The flag is True
    when files cover common dates and lack trade ids, so a fill held by two of them may have been counted twice."""
    frames: list[pd.DataFrame] = []
    seen: set = set()
    spans: list[tuple[str, str, bool]] = []      # (first day, last day, every fill has an id)
    for n, text in enumerate(texts):
        try:
            f = parse(text)
        except ValueError as exc:
            raise ValueError(f"file {n + 1}: {exc}" if len(texts) > 1 else str(exc)) from exc
        own = f.order.str.fullmatch(r"fill\d+")
        f.loc[own, "order"] = f"{n}:" + f.order[own]      # stand-in order numbers must not join fills of two files
        keys = [(i, s, d, side) if isinstance(i, str) and i else None for i, s, d, side in zip(f.trade_id, f.symbol, f.day, f.side)]
        if len(f):
            spans.append((f.day.min(), f.day.max(), all(keys)))
        frames.append(f.loc[np.array([k is None or k not in seen for k in keys], dtype=bool)])   # a plain empty list would drop every column
        seen.update(k for k in keys if k)
    unsure = any(a[0] <= b[1] and b[0] <= a[1] and not (a[2] and b[2]) for i, a in enumerate(spans) for b in spans[i + 1:])
    fills = pd.concat(frames, ignore_index=True)
    return fills.sort_values(["day", "symbol", "time"], kind="stable").reset_index(drop=True), unsure


def pair(fills: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """FIFO pairing. Returns (trips, open_positions). trips: TRIP_COLS (also when empty)."""
    trips, left = [], []
    value = fills.assign(v=fills.qty * fills.price).groupby(["day", "symbol", "side", "order"]).v.sum().to_dict()
    for (sym, day), g in fills.groupby(["symbol", "day"], sort=True):
        book: list[list] = []   # open lots [signed qty, price, time, order value]
        for r in g.itertuples():
            q = r.qty * r.side
            whole = value[(day, sym, r.side, r.order)]
            while q != 0 and book and book[0][0] * q < 0:   # offsets the oldest open lot
                lot = book[0]
                take = min(abs(lot[0]), abs(q))
                kind = "long" if lot[0] > 0 else "short"
                rt = round_trip(lot[1], r.price, take, kind, day=day, entry_order_value=lot[3], exit_order_value=whole)
                hold = (r.time - lot[2]).total_seconds() / 60 if pd.notna(r.time) and pd.notna(lot[2]) else float("nan")
                trips.append(dict(symbol=sym, day=day, side=kind, qty=take, entry_time=lot[2], exit_time=r.time, entry=lot[1], exit=r.price,
                                  hold_min=hold, gross=rt["gross"], charges=float(rt["total"]), net=rt["net"], rates_assumed=rates_assumed(day)))
                lot[0] += take if lot[0] < 0 else -take
                q += take if q < 0 else -take
                if lot[0] == 0:
                    book.pop(0)
            if q != 0:
                book.append([q, r.price, r.time, whole])
        left += [dict(symbol=sym, day=day, open_qty=sum(b[0] for b in book))] if book else []
    return pd.DataFrame(trips, columns=TRIP_COLS), pd.DataFrame(left, columns=["symbol", "day", "open_qty"])
