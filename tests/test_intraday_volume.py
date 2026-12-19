import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import slots
from nifty_analyser.features import intraday_volume as v


def _session(symbol, day, volumes=None, drop=()):
    s = slots("5m")
    t = pd.DatetimeIndex([pd.Timestamp(f"{day} {x}", tz="Asia/Kolkata") for x in s])
    vol = np.array(volumes if volumes is not None else [100] * len(s), float)
    df = pd.DataFrame({"symbol": symbol, "event_time": t, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": vol})
    return df.drop(index=list(drop)).reset_index(drop=True)


def _days(symbol, n, start="2026-10-01", **kw):
    days = pd.bdate_range(start, periods=n).strftime("%Y-%m-%d")
    return pd.concat([_session(symbol, d, **kw) for d in days], ignore_index=True), days


def test_flat_volume_gives_equal_shares_and_zero_spread():
    bars, days = _days("AAA", 25)
    p = v.profile(bars, "2027-01-01").set_index(["symbol", "slot"])
    row = p.loc[("AAA", "09:15")]
    assert row.median_volume == 100 and row.mad_volume == 0 and row.days == 25
    assert np.isclose(row.median_share, 1 / 72) and row.mad_share == 0


def test_profile_uses_only_earlier_days():
    bars, days = _days("AAA", 25)
    later = bars[bars.event_time >= pd.Timestamp(days[20], tz="Asia/Kolkata")].copy()
    bars_changed = bars.copy()
    bars_changed.loc[later.index, "volume"] = 999_999                      # the target day and everything after: must not matter
    a = v.profile(bars, days[20]); b = v.profile(bars_changed, days[20])
    pd.testing.assert_frame_equal(a, b)
    assert a.days.max() == 20                                               # exactly the 20 sessions before days[20]


def test_hand_calculated_median_and_mad_for_one_slot():
    days = list(pd.bdate_range("2026-10-01", periods=5).strftime("%Y-%m-%d"))
    parts = []
    for d, first in zip(days, [10, 20, 30, 40, 100]):
        vols = [100] * 75; vols[0] = first
        parts.append(_session("AAA", d, volumes=vols))
    p = v.profile(pd.concat(parts, ignore_index=True), "2027-01-01", min_days=3).set_index(["symbol", "slot"]).loc[("AAA", "09:15")]
    assert p.median_volume == 30                                            # sorted 10 20 30 40 100
    assert np.isclose(p.mad_volume, 10 * v.MAD_SCALE)                       # |x-30| = 20 10 0 10 70, median 10


def test_a_session_with_a_hole_in_the_body_is_left_out_of_the_shares_but_not_the_volume():
    full, days = _days("AAA", 22)
    holey = _session("AAA", "2026-12-15", drop=[10])
    p = v.profile(pd.concat([full, holey], ignore_index=True), "2027-01-01").set_index(["symbol", "slot"])
    assert p.loc[("AAA", "09:15")].days == 22 and p.loc[("AAA", "09:15")].volume_days == 23
    assert p.loc[("AAA", "10:05")].volume_days == 22                        # the slot that is missing that day has one session fewer


def test_too_few_sessions_give_nan():
    bars, _ = _days("AAA", 5)
    p = v.profile(bars, "2027-01-01")
    assert p.median_volume.isna().all() and p.median_share.isna().all()


def test_window_keeps_only_the_latest_sessions():
    bars, days = _days("AAA", 30)
    assert v.profile(bars, "2027-01-01", window=25).days.max() == 25


def test_a_slot_the_feed_leaves_empty_is_marked_unusable():
    days = list(pd.bdate_range("2026-10-01", periods=25).strftime("%Y-%m-%d"))
    parts = []
    for d in days:
        vols = [100] * 75; vols[0] = 0                                      # the opening bar always arrives with no volume
        parts.append(_session("AAA", d, volumes=vols))
    p = v.profile(pd.concat(parts, ignore_index=True), "2027-01-01").set_index("slot")
    assert not p.loc["09:15", "usable"] and p.loc["09:15", "zero_share"] == 1.0
    assert p.loc["09:20", "usable"] and p.loc["09:20", "zero_share"] == 0.0
