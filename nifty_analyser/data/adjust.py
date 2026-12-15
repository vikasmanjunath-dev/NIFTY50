"""Split, bonus and consolidation factors from NSE's corporate-action list (T-129, R-12).

NSE does not restate ``PREV_CLOSE`` on an ex-date (A-08 was false), so the list is the source. Prices before an ex-date
are multiplied by the factor. Dividends are not adjusted: these are price returns. Anything the list cannot price
(demergers, rights) shows up as a large unexplained move and is quarantined rather than guessed."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

PRICES = ["open", "high", "low", "close", "prev_close", "vwap"]
JUMP = 0.25
_BONUS = re.compile(r"bonus\D*?(\d+)\s*:\s*(\d+)", re.I)
_SPLIT = re.compile(r"(?:split|sub-?division|consolidation).*?from\D*?(\d+(?:\.\d+)?).*?to\D*?(\d+(?:\.\d+)?)", re.I)


def factor(subject: str) -> float | None:
    """Price multiplier for history before the ex-date; None when the subject is not a priceable action.
    One subject can carry both a bonus and a split, so the parts multiply."""
    out, found = 1.0, False
    bonus = _BONUS.search(subject)
    if bonus and "debenture" not in subject.lower() and not re.search(r"preference|ncrps", subject, re.I):
        new, held = int(bonus[1]), int(bonus[2])
        out, found = out * held / (new + held), True
    split = _SPLIT.search(subject)
    if split and float(split[1]) > 0:
        out, found = out * float(split[2]) / float(split[1]), True
    return out if found else None


def factors(actions: list[dict]) -> pd.DataFrame:
    """symbol, ex_date, factor from the raw NSE records; separate actions on one day multiply."""
    rows = []
    for a in {(a["symbol"].strip(), a.get("exDate"), " ".join((a.get("subject") or "").split()).lower()): a for a in actions}.values():
        value = factor(a.get("subject") or "")
        date = pd.to_datetime(a.get("exDate"), format="%d-%b-%Y", errors="coerce")
        if value and value != 1 and pd.notna(date):
            rows.append((a["symbol"].strip(), date, value))
    table = pd.DataFrame(rows, columns=["symbol", "ex_date", "factor"])
    return table.groupby(["symbol", "ex_date"], as_index=False).factor.prod()


def rename(bars: pd.DataFrame, changes: dict[str, str]) -> pd.DataFrame:
    """Old symbols take their current name, so a renamed company keeps one history. Chains are followed."""
    def current(symbol: str) -> str:
        seen = set()
        while symbol in changes and symbol not in seen:
            seen.add(symbol)
            symbol = changes[symbol]
        return symbol
    return bars.assign(symbol=bars.symbol.map({s: current(s) for s in bars.symbol.unique()}))


def adjust(bars: pd.DataFrame, table: pd.DataFrame) -> pd.DataFrame:
    """Back-adjusted copy with ``ret`` (close to previous close) and ``suspect`` (unexplained move above 25%)."""
    out = bars.sort_values(["symbol", "event_time"]).reset_index(drop=True)
    day = out.event_time.dt.tz_localize(None).dt.normalize()
    mult, volume = np.ones(len(out)), np.ones(len(out))
    rows, dates = out.groupby("symbol").indices, day.to_numpy()
    for symbol, ex_date, value in table.itertuples(index=False):
        held = rows.get(symbol)
        if held is not None:
            before = held[dates[held] < np.datetime64(ex_date)]
            mult[before] *= value
            volume[before] /= value
    for column in PRICES:
        out[column] = out[column] * mult
    for column in ("volume", "delivery_qty"):
        out[column] = out[column] * volume
    previous = out.groupby("symbol").close.shift(1)
    # prev_close stays raw on an ex-date, so it is replaced by the adjusted previous close
    out["prev_close"] = previous.fillna(out.prev_close)
    out["ret"] = out.close / previous - 1
    out["suspect"] = out.ret.abs() > JUMP
    return out
