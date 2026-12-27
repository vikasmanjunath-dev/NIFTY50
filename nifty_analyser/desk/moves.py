"""B5 busy-soon after a volume spike, D5 heavy trade with little movement."""
from __future__ import annotations

import json

import numpy as np

from nifty_analyser.config import REPORTS_DIR
from nifty_analyser.desk.bars import AT, DAY, View, clock, link, view
from nifty_analyser.desk.core import NoData, Store, card, table, times
from nifty_analyser.features.intraday_spikes import Z


def spikes(v: View, last: int = 12) -> list[tuple[int, int, float]]:
    """(slot, name index, robust z of volume) for spikes in the last `last` completed bars."""
    first = max(v.n - last, 1)          # the 09:15 bar has no volume in this feed
    with np.errstate(invalid="ignore", divide="ignore"):
        z = (np.where(v.volume > 0, v.volume, np.nan) - v.usual_volume) / np.where(v.mad_volume > 0, v.mad_volume, np.nan)
    return [(int(k + first), int(j), float(z[k + first, j])) for k, j in zip(*np.where(z[first:] >= Z))]


def measured_spike() -> str:
    path = REPORTS_DIR / "intraday_spikes.json"
    if not path.exists():
        return ""
    cells = [c for c in json.loads(path.read_text())["grid"]["cells"] if c["group"] == "spike"]
    n = sum(c["n"] for c in cells)
    share = sum(c["n"] * c["share_next_wider_than_slot_median"] for c in cells) / n
    return (f"In the stored spike study, the bar after a volume spike was wider than usual for its time in {share:.0%} of {n:,} cases "
            "(exploratory, one window; reports/intraday_spikes.json).")


@card("spikes", "Volume spikes: a busy next bar is likely", "Replay", "Stocks that traded far above usual volume in the last hour.",
      "Stored 5-minute bars; reports/intraday_spikes.json", (DAY, AT))
def spike_card(store: Store, day: str = "", at: str = "") -> dict:
    v = view(store, day, at)
    newest: dict[int, tuple] = {}
    for k, j, z in spikes(v):
        newest[j] = (k, j, z)            # one row per stock: its latest spike
    found = sorted(newest.values(), key=lambda x: -x[2])[:30]
    if not found:
        raise NoData("No volume spike in the last hour of completed bars.")
    rows = [[link(v, j), clock(k + 1), times(float(v.volume_x[k, j])), times(float(v.range_x[k, j]))] for k, j, _ in found]
    return {"asof": v.asof, "tables": [table(["Stock", "Bar ending", "Volume vs usual", "Range of that bar vs usual"], rows)],
            "notes": [measured_spike(), "It says the next bar tends to be wide, not which way it goes.",
                      "Bars from 15:15 are compared only with sessions under the same closing rules, and left out until there are 20."]}


@card("absorption", "Heavy trade, little movement", "Replay", "A volume spike whose bar stayed no wider than usual.",
      "Stored 5-minute bars", (DAY, AT))
def absorption(store: Store, day: str = "", at: str = "") -> dict:
    v = view(store, day, at)
    found = sorted((x for x in spikes(v) if v.range_x[x[0], x[1]] <= 1), key=lambda x: -x[2])[:40]
    if not found:
        raise NoData("No such bar in the last hour of completed bars.")
    rows = [[link(v, j), clock(k + 1), times(float(v.volume_x[k, j])), times(float(v.range_x[k, j]))] for k, j, _ in found]
    return {"asof": v.asof, "tables": [table(["Stock", "Bar ending", "Volume vs usual", "Range vs usual"], rows)],
            "notes": ["Large volume with a small range can be a large order being met. The bars do not say who traded, or why."]}
