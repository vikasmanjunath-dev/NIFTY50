"""Data faults the forward ledger must not be misled by (T-203): a name whose feed stops short of the cut, and a truncated past session."""
import pandas as pd
from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.ops import intraday_ledger as il
from tests.test_intraday_ledger import DAY, world


def stamp(b):
    t = pd.to_datetime(b.event_time).dt.tz_convert(IST)
    return t.dt.strftime("%Y-%m-%d"), t.dt.strftime("%H:%M")


def cut_at(b, day, hhmm):
    d, s = stamp(b)
    return b[(d < day) | ((d == day) & (s <= hhmm))]


def test_a_name_without_the_last_bar_before_the_cut_is_not_projected():
    b = cut_at(world(), DAY, "10:25")
    d, s = stamp(b)
    b = b[~((d == DAY) & (b.symbol == "S0") & (s >= "10:15"))]
    p = il.projections(b, DAY, "10:30")
    assert "S0" not in set(p.symbol) and len(p) == 29


def test_a_truncated_past_session_is_left_out_of_the_history():
    b = cut_at(world(), DAY, "10:25")
    d, s = stamp(b)
    prev = sorted(d.unique())[-2]
    half = b[~((d == prev) & (b.symbol == "S1") & (s > "11:00"))]
    gone = b[~((d == prev) & (b.symbol == "S1"))]
    a, c = il.projections(half, DAY, "10:30"), il.projections(gone, DAY, "10:30")
    pd.testing.assert_frame_equal(a.reset_index(drop=True), c.reset_index(drop=True))
