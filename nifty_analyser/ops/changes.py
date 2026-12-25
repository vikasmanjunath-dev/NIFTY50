"""What changed in your holdings since the last saved forecast (T-280). Only changes above the stated thresholds are
listed, so a quiet day says so. It reports what happened and what the forecast now says, never why or what to do."""
from __future__ import annotations

import math

from nifty_analyser.ops.vol_forecast import LEDGER_KIND

MOVE_TIMES = 2.0        # a day's move against the stock's usual daily move over the last 20 sessions
FORECAST_SHIFT = 0.20   # relative change in the 5-day forecast between two saved dates
MIX_MOVE = 0.02         # the whole mix in one day
HORIZON = 5


def saved_forecasts(entries: list[dict], as_of: str) -> tuple[str | None, dict, dict]:
    """(earlier date, its forecast volatility by id, `as_of`'s). Empty when either day was not saved."""
    days = {e["payload"]["date"]: {f["instrument_id"]: f["forecast_vol"] for f in e["payload"]["forecasts"]}
            for e in entries if e["kind"] == LEDGER_KIND and e["payload"]["horizon_days"] == HORIZON}
    before = max((d for d in days if d < as_of), default=None)
    if before is None or as_of not in days:
        return None, {}, {}
    return before, days[before], days[as_of]


def changes(holdings: dict[str, float], values: dict, entries: list[dict]) -> dict:
    """`holdings`: rupees by instrument. `values`: quant.json. `entries`: the forecast ledger."""
    as_of, stocks = values["as_of"], values["stocks"]
    before, old, new = saved_forecasts(entries, as_of)
    items, money, moved = [], 0.0, 0.0
    for iid, rupees in sorted(holdings.items()):
        s = stocks.get(iid, {})
        total = s.get("today", {}).get("total")
        yearly = s.get("facts", {}).get("vol_20d", {}).get("value")
        if total is not None:
            money, moved = money + rupees, moved + rupees * total
            if yearly and abs(total) >= MOVE_TIMES * yearly / math.sqrt(252):
                items.append({"id": iid, "kind": "move", "move": total, "usual": yearly / math.sqrt(252), "rupees": total * rupees})
        if old.get(iid) and new.get(iid) and abs(new[iid] / old[iid] - 1) >= FORECAST_SHIFT:
            items.append({"id": iid, "kind": "forecast", "before": old[iid], "after": new[iid]})
    mix = moved / money if money else None
    if mix is not None and abs(mix) >= MIX_MOVE:
        items.insert(0, {"id": None, "kind": "mix", "move": mix, "rupees": moved})
    total_money = sum(holdings.values())
    return {"as_of": as_of, "compared_with": before, "items": items, "covers": money / total_money if total_money else 0.0,
            "thresholds": {"move_times_usual": MOVE_TIMES, "forecast_shift": FORECAST_SHIFT, "mix_move": MIX_MOVE}}
