"""Local alerts on descriptive triggers (T-191, R-18): no order links, no advice wording, desktop notification text only.

A trigger is (name, predicate over a state row). `Alerts.check(bar_time, states)` returns the messages that fire for this bar: each (trigger, symbol)
fires at most once per bar, and again only when it has turned off and on. State is kept in memory; nothing is sent anywhere."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.ops.wording import banned

TRIGGERS = {
    "volume_spike": lambda r: bool(r.get("spike")),
    "range_expanded": lambda r: (r.get("range_ratio") or 0) >= 2.0,
    "above_vwap_band": lambda r: (r.get("vwap_z") or 0) >= 2.0,
    "below_vwap_band": lambda r: (r.get("vwap_z") or 0) <= -2.0,
}
TEXT = {"volume_spike": "volume far above its usual for this time", "range_expanded": "bar range at least twice the previous bar",
        "above_vwap_band": "price 2 or more deviations above VWAP", "below_vwap_band": "price 2 or more deviations below VWAP"}
assert not any(banned(t) for t in TEXT.values())


class Alerts:
    def __init__(self, triggers: dict | None = None):
        self.triggers, self.on, self.last_bar = triggers or TRIGGERS, set(), None

    def check(self, bar_time: pd.Timestamp, states: list[dict]) -> list[str]:
        """states: dicts with at least 'symbol'. Returns 'SYMBOL: text' for triggers that turned on at this bar."""
        if self.last_bar is not None and bar_time <= self.last_bar:
            return []   # the same or an older bar is never processed twice
        self.last_bar, fired, now = bar_time, [], set()
        for r in states:
            for name, pred in self.triggers.items():
                if pred(r):
                    key = (name, r["symbol"])
                    now.add(key)
                    if key not in self.on:
                        fired.append(f"{r['symbol']}: {TEXT.get(name, name)}")
        self.on = now
        return fired
