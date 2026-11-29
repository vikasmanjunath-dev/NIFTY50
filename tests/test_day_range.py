import numpy as np
import pandas as pd

from nifty_analyser.features.day_range import FEATURES, range_frame


def bars(n=400, seed=0):
    rng = np.random.default_rng(seed)
    t = pd.date_range("2022-01-03", periods=n, freq="B", tz="Asia/Kolkata")
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    open_ = close * np.exp(rng.normal(0, 0.003, n))
    return pd.DataFrame({"instrument_id": "NSE:AAA", "event_time": t, "open": open_, "close": close,
                         "high": np.maximum(open_, close) * (1 + rng.uniform(0, 0.01, n)), "low": np.minimum(open_, close) * (1 - rng.uniform(0, 0.01, n))})


def test_target_is_the_next_session_and_inputs_do_not_look_ahead():
    b = bars()
    full = range_frame(b)
    assert full.next_range.iloc[100] == np.log(b.high.iloc[101] / b.low.iloc[101])
    known = ["base_prev", "base_atr", "base_ewma", *FEATURES]
    part = range_frame(b.iloc[:300])
    pd.testing.assert_frame_equal(full.iloc[:300][known].reset_index(drop=True), part[known].reset_index(drop=True))
    assert np.isnan(part.next_range.iloc[-1])


def test_live_bands_train_only_on_the_past_and_are_recorded_and_graded_once(tmp_path, monkeypatch):
    from nifty_analyser.models import day_range as m
    from nifty_analyser.ops.audit import AuditLog

    full = pd.concat([bars(420, 1), bars(420, 2).assign(instrument_id="NSE:BBB")], ignore_index=True).assign(volume=1000.0)
    full["available_time"] = full.event_time + pd.Timedelta("15:30:00")
    meetings = pd.DataFrame({"instrument_id": ["NSE:AAA"], "meeting_date": [full.event_time.iloc[300]],
                             "available_time": [full.available_time.iloc[290]], "is_results": [True]})
    monkeypatch.setattr(m, "instrument_ids_as_of", lambda d: {"NSE:AAA", "NSE:BBB"})
    monkeypatch.setattr(m, "membership_mask", lambda df: pd.Series(True, index=df.index))
    days = np.sort(full.event_time.unique())
    cut = pd.Timestamp(days[-2])
    early = m.latest_ranges(full[full.event_time <= cut], None, None, meetings, latest_date=cut)
    later_known = m.latest_ranges(full, None, None, meetings, latest_date=pd.Timestamp(days[-1]))
    assert len(early) == 2 and (early.low >= 0).all() and (early.low <= early.high).all() and len(later_known) == 2
    ledger = AuditLog(tmp_path / "range_ledger.jsonl")
    assert m.record_ranges(ledger, early) and not m.record_ranges(ledger, early)
    assert m.grade_ranges(ledger, full[full.event_time <= cut]) == {"n": 0, "sessions": 0}
    graded = m.grade_ranges(ledger, full)
    assert graded["n"] == 2 and graded["sessions"] == 1 and 0 <= graded["coverage_80"] <= 1
    assert m.grade_ranges(ledger, full[full.event_time != cut]) == {"n": 0, "sessions": 0}  # never shifted to another day


def test_public_snapshot_has_no_next_day_range():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from export_static import public_stock

    assert public_stock({"id": "x", "next_range": {"low": 1}, "time_of_day": {"days": 1}}) == {"id": "x", "next_range": None, "time_of_day": None}
