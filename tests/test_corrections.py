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
