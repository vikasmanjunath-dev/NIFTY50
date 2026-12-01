"""B-43: a corporate action left unadjusted by the vendor reads as a market crash and distorts volatility."""
import pandas as pd

from nifty_analyser.data.corrections import correct_breaks


def bars(*prices, start="2025-12-31"):
    days = pd.date_range(start, periods=len(prices), tz="Asia/Kolkata")
    return pd.DataFrame({"event_time": days, "open": prices, "high": prices, "low": prices, "close": prices,
                         "volume": [300] * len(prices)})


def test_break_is_removed_and_volume_rescaled_once():
    out = correct_breaks(bars(4500.0, 3000.0, 3030.0), "NSE:TRENT")
    assert list(out.close.round(6)) == [3000.0, 3000.0, 3030.0] and list(out.volume) == [450, 300, 300]
    pd.testing.assert_frame_equal(correct_breaks(out, "NSE:TRENT"), out, check_dtype=False)


def test_repaired_vendor_data_and_other_stocks_are_left_alone():
    clean = bars(3000.0, 3010.0)
    pd.testing.assert_frame_equal(correct_breaks(clean, "NSE:TRENT"), clean)
    crash = bars(4500.0, 3000.0)
    pd.testing.assert_frame_equal(correct_breaks(crash, "NSE:INFY"), crash)


def test_model_page_shows_the_replay_and_its_honest_baseline():
    from pathlib import Path

    app = (Path(__file__).resolve().parents[1] / "nifty_analyser" / "web" / "app.js").read_text()
    assert "recentTest(d.recent)" in app and "always_same_accuracy" in app and "no strong calls" in app


def test_a_missing_session_is_inserted_on_the_vendor_basis_and_only_once(tmp_path):
    from nifty_analyser.data.corrections import add_missing_sessions

    path = tmp_path / "missing.parquet"
    pd.DataFrame([{"instrument_id": "NSE:X", "day": "2026-01-02", "anchor_day": "2026-01-03", "anchor_close": 200.0,
                   "open": 190.0, "high": 210.0, "low": 180.0, "close": 196.0, "volume": 50.0}]).to_parquet(path)
    frame = bars(100.0, 101.0, 100.0, start="2026-01-01").drop(index=1).reset_index(drop=True)
    out = add_missing_sessions(frame, "NSE:X", path)
    assert list(out.close) == [100.0, 98.0, 100.0] and out.volume[1] == 100.0
    pd.testing.assert_frame_equal(add_missing_sessions(out, "NSE:X", path), out)
    pd.testing.assert_frame_equal(add_missing_sessions(frame, "NSE:Y", path), frame)
