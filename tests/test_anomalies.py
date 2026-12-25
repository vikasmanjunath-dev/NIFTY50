"""One fixture of each kind is found, clean bars give nothing, and the page shows the count (T-251)."""
from pathlib import Path

import numpy as np
import pandas as pd

from nifty_analyser.ops.anomalies import find
from appsource import app_source

MEMBERS = lambda day: {"A", "B", "C"}
DAYS = pd.bdate_range("2030-01-07", periods=4, tz="Asia/Kolkata")


def clean():
    return pd.DataFrame([{"instrument_id": s, "event_time": d, "close": 100.0, "volume": 10.0} for d in DAYS for s in "ABC"])


def test_each_kind():
    assert find(clean(), members=MEMBERS) == []
    bars = clean()
    bars.loc[(bars.instrument_id == "A") & (bars.event_time == DAYS[2]), "close"] = 130.0
    bars.loc[(bars.instrument_id == "B") & (bars.event_time == DAYS[1]), "volume"] = 0.0
    bars.loc[(bars.instrument_id == "C") & (bars.event_time == DAYS[3]), "close"] = np.nan
    bars = pd.concat([bars, bars.iloc[[1]]])
    found = {(a["kind"], a["stock"]) for a in find(bars, members=MEMBERS)}
    assert found == {("large move", "A"), ("no volume", "B"), ("no price", "C"), ("duplicate bar", "B")}


def test_the_system_page_shows_the_count():
    root = Path(__file__).resolve().parents[1] / "nifty_analyser"
    assert '"anomalies"' in (root / "ops/web.py").read_text() and "d.anomalies" in app_source()
