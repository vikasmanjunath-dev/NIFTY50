"""Forward record of the loss figures, one entry per data date, graded once the sessions have passed (T-231)."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.ops.vol_forecast import is_late

KIND = "quant_values"
HORIZONS = {"var95_1d": 1, "var95_5d": 5}


def record(ledger, values: dict) -> bool:
    """Write the loss figures of `values` (the quant.json content) once for its date. False if that date is recorded."""
    date = values["as_of"]
    payload = {"date": date} | {key: {i: round(s[key]["loss"], 6) for i, s in values["stocks"].items() if key in s} for key in HORIZONS}
    return ledger.append(KIND, payload, unless=lambda entries: any(e["kind"] == KIND and e["payload"]["date"] == date for e in entries)) is not None


def graded(ledger, bars: pd.DataFrame) -> pd.DataFrame:
    """One row per stock and horizon whose sessions have all passed: date, horizon, breach (the loss was larger than stated)."""
    have = bars[bars.close.notna()]
    closes = have.assign(day=have.event_time.dt.strftime("%Y-%m-%d")).pivot_table(index="day", columns="instrument_id", values="close")
    days = list(closes.index)
    rows = []
    for e in ledger.read():
        if e["kind"] != KIND or e["payload"]["date"] not in closes.index or is_late(e["ts"], e["payload"]["date"], days):
            continue
        start = days.index(e["payload"]["date"])
        for key, horizon in HORIZONS.items():
            if start + horizon >= len(days):
                continue
            move = closes.iloc[start + horizon] / closes.iloc[start] - 1
            rows += [(e["payload"]["date"], horizon, float(move[i] < -loss)) for i, loss in e["payload"][key].items() if i in move and pd.notna(move[i])]
    return pd.DataFrame(rows, columns=["date", "horizon", "breach"])
