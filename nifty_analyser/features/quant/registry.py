"""One entry per shown measure: its class, the least history it needs, and what it does and does not say (T-221)."""
from __future__ import annotations

from dataclasses import dataclass

CLASSES = ("FACT", "ESTIMATE", "FORECAST")


@dataclass(frozen=True)
class Measure:
    key: str
    panel: str
    label: str
    kind: str
    min_n: int
    says: str
    does_not_say: str


def _m(*args) -> Measure:
    return Measure(*args)


MEASURES = (
    _m("vol_20d", "move", "Volatility, 20 days", "FACT", 250, "How widely daily returns moved over the last 20 sessions, per year.", "It is not a forecast of the next 20 sessions."),
    _m("vol_66d", "move", "Volatility, 3 months", "FACT", 250, "How widely daily returns moved over the last 66 sessions, per year.", "It does not say which way prices went."),
    _m("vol_percentile", "move", "Volatility against its own history", "FACT", 250, "The share of the past 5 years that was calmer than now.", "A high share does not mean a fall is due."),
    _m("drawdown", "loss", "Fall from the 1-year peak", "FACT", 250, "How far the last close is below the highest close of the past year.", "It does not say the price will recover."),
    _m("max_drawdown", "loss", "Deepest fall in a year", "FACT", 250, "The largest peak-to-low fall within the past year.", "Larger falls have happened and can happen again."),
    _m("worst_day", "loss", "Worst single day on record", "FACT", 250, "The largest one-day fall in the stored history, with its date.", "It is not a limit on future falls."),
    _m("worst_20d", "loss", "Worst 20 days on record", "FACT", 250, "The largest fall across any 20 sessions in the stored history.", "It is not a limit on future falls."),
    _m("return_1m", "trend", "Return, 1 month", "FACT", 22, "The price change over 21 sessions.", "Past change does not predict the next."),
    _m("return_3m", "trend", "Return, 3 months", "FACT", 64, "The price change over 63 sessions.", "Past change does not predict the next."),
    _m("return_6m", "trend", "Return, 6 months", "FACT", 127, "The price change over 126 sessions.", "Past change does not predict the next."),
    _m("return_12m", "trend", "Return, 12 months", "FACT", 253, "The price change over 252 sessions.", "Past change does not predict the next."),
    _m("from_high", "trend", "Distance from the 1-year high", "FACT", 250, "The last close against the highest close of the past year.", "A price near its high is not thereby expensive."),
    _m("from_low", "trend", "Distance from the 1-year low", "FACT", 250, "The last close against the lowest close of the past year.", "A price near its low is not thereby cheap."),
    _m("vs_50d", "trend", "Against the 50-day average", "FACT", 50, "The last close against the average of the last 50 closes.", "Crossing an average has shown no tested edge here."),
    _m("vs_200d", "trend", "Against the 200-day average", "FACT", 200, "The last close against the average of the last 200 closes.", "Crossing an average has shown no tested edge here."),
    _m("traded_value", "activity", "Median value traded", "FACT", 250, "The middle daily rupee value traded over 20 sessions.", "It does not promise that an order will fill."),
    _m("relative_volume", "activity", "Volume against usual", "FACT", 250, "The 20-day median volume against the 250-day median.", "It does not say who traded or why."),
)
BY_KEY = {m.key: m for m in MEASURES}
