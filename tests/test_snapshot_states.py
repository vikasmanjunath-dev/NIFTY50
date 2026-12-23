"""Choice of session and as-of time for the stored state table (scripts/snapshot_states.py)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from nifty_analyser.data.intraday_bars import IST, blank_unverified
from snapshot_states import pick_session


def bars(day, names, last="15:25"):
    times = pd.date_range(f"{day} 09:15", f"{day} {last}", freq="5min", tz=IST)
    return pd.DataFrame([(s, t) for s in names for t in times], columns=["symbol", "event_time"])


ALL = [f"S{i}" for i in range(10)]


def test_as_of_is_the_end_of_the_newest_bar_not_the_close():
    day, end = pick_session(pd.concat([bars("2026-12-22", ALL), bars("2026-12-23", ALL, "14:15")]))
    assert (day, end) == ("2026-12-23", pd.Timestamp("2026-12-23 14:20", tz=IST))


def test_a_partial_download_keeps_the_last_full_session():
    day, end = pick_session(pd.concat([bars("2026-12-22", ALL), bars("2026-12-23", ALL[:3])]))
    assert (day, end) == ("2026-12-22", pd.Timestamp("2026-12-22 15:30", tz=IST))


def test_a_single_session_and_a_late_auction_bar_still_work():
    day, end = pick_session(bars("2026-12-23", ALL, "15:35"))
    assert (day, end) == ("2026-12-23", pd.Timestamp("2026-12-23 15:30", tz=IST))


def test_figures_across_an_unverified_price_basis_are_blanked():
    s = pd.DataFrame({"symbol": ["EXDAY", "CRASH", "RECENT", "OK"], "prev_close": [100.0] * 4, "ret": [-0.73, -0.4, 0.01, 0.02], "rvol": [110.0, 3.0, 4.0, 1.1],
                      "proj_volume": [1.0] * 4, "last_close": [27.0, 60.0, 101.0, 102.0]})
    f = pd.DataFrame({"symbol": ["EXDAY", "RECENT", "OK"], "ex_date": pd.to_datetime(["2026-12-23", "2026-12-10", "2026-08-04"]), "factor": [0.05, 0.5, 0.5]})
    out = blank_unverified(s, "2026-12-23", f).set_index("symbol")
    assert out.loc[["EXDAY", "CRASH"], ["ret", "prev_close"]].isna().all().all() and out.loc[["RECENT", "OK"], "ret"].notna().all()
    assert out.loc[["EXDAY", "RECENT"], ["rvol", "proj_volume"]].isna().all().all() and out.loc["OK", "rvol"] == 1.1
    assert out.last_close.notna().all() and s.ret.notna().all()                     # prices stay; the input is not changed
    assert blank_unverified(s, "2026-12-23", f.iloc[0:0]).rvol.notna().all()
