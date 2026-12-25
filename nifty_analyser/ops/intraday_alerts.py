"""Local alerts on descriptive triggers (T-191, R-18): no order links, no advice wording, desktop notification text only.

A trigger is (name, predicate over a state row). `Alerts.check(bar_time, states)` returns the messages that fire for this bar: each (trigger, symbol)
fires at most once per bar, and again only after a bar on which that stock was seen with the condition off; a stock missing from a bar (halted, late
feed) keeps its state. `Alerts.seed` records what is already on without firing, for a restart. A missing value never fires. State is kept in memory;
nothing is sent anywhere.

`volume_pace` and the two VWAP triggers read columns of the live state table; `volume_spike` and `range_expanded` need `spike` and `range_ratio`,
which that table does not carry, so they only fire for a caller that adds them. No server or job calls this module yet."""
from __future__ import annotations

import pandas as pd


def _value(row: dict, key: str) -> float:
    """The row's number, or 0.0 when it is absent or missing (None, NaN, NA)."""
    v = row.get(key)
    return 0.0 if v is None or pd.isna(v) else float(v)


TRIGGERS = {
    "volume_pace": lambda r: _value(r, "rvol") >= 2.0,
    "volume_spike": lambda r: _value(r, "spike") != 0.0,
    "range_expanded": lambda r: _value(r, "range_ratio") >= 2.0,
    "above_vwap_band": lambda r: _value(r, "vwap_z") >= 2.0,
    "below_vwap_band": lambda r: _value(r, "vwap_z") <= -2.0,
}
TEXT = {"volume_pace": "volume so far at least twice its usual pace", "volume_spike": "volume far above its usual for this time",
        "range_expanded": "bar range at least twice the previous bar", "above_vwap_band": "price 2 or more deviations above VWAP",
        "below_vwap_band": "price 2 or more deviations below VWAP"}


class Alerts:
    def __init__(self, triggers: dict | None = None):
        self.triggers, self.on, self.last_bar = triggers or TRIGGERS, set(), None

    def check(self, bar_time: pd.Timestamp, states: list[dict]) -> list[str]:
        """states: dicts with at least 'symbol'. Returns 'SYMBOL: text' for triggers that turned on at this bar."""
        if self.last_bar is not None and bar_time <= self.last_bar:
            return []   # the same or an older bar is never processed twice
        self.last_bar, fired, now, present = bar_time, [], set(), set()
        for r in states:
            present.add(r["symbol"])
            for name, pred in self.triggers.items():
                if pred(r):
                    key = (name, r["symbol"])
                    if key not in self.on and key not in now:
                        fired.append(f"{r['symbol']}: {TEXT.get(name, name)}")
                    now.add(key)
        self.on = now | {k for k in self.on if k[1] not in present}
        return fired

    def seed(self, bar_time: pd.Timestamp, states: list[dict]) -> None:
        """Remember what is on at `bar_time` without reporting it."""
        self.check(bar_time, states)
