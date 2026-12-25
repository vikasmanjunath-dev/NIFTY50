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


def test_a_session_the_vendor_drops_later_is_kept_on_the_new_basis(tmp_path):
    from nifty_analyser.data.corrections import keep_dropped_sessions

    path = tmp_path / "x.parquet"
    saved = bars(100.0, 102.0, 104.0, start="2026-01-01").assign(quality_flag="PASS")
    saved.to_parquet(path)
    new = bars(50.0, 51.0, 52.0, 53.0, start="2026-01-01").assign(quality_flag="PASS").drop(index=[2])  # halved basis, day 3 gone
    out = keep_dropped_sessions(new.reset_index(drop=True), path)
    assert list(out.close) == [50.0, 51.0, 52.0, 53.0] and str(out.event_time.dtype).startswith("datetime64")
    blank = bars(50.0, 51.0, 52.0, 53.0, start="2026-01-01").assign(quality_flag="PASS")
    blank.loc[2, ["open", "high", "low", "close"]], blank.loc[2, "quality_flag"] = float("nan"), "FAIL"
    out = keep_dropped_sessions(blank, path)
    assert list(out.close) == [50.0, 51.0, 52.0, 53.0] and list(out.quality_flag) == ["PASS"] * 4
    old_only = bars(*[1.0] * 3, start="2026-03-01").assign(quality_flag="PASS")
    assert len(keep_dropped_sessions(old_only, path)) == 3          # saved bars far older than the window are not revived


def _placeholder_case(tmp_path):
    path = tmp_path / "missing.parquet"
    pd.DataFrame([{"instrument_id": "NSE:X", "day": "2026-01-02", "anchor_day": "2026-01-03", "anchor_close": 200.0,
                   "open": 190.0, "high": 210.0, "low": 180.0, "close": 196.0, "volume": 50.0}]).to_parquet(path)
    frame = bars(100.0, 100.0, 100.0, start="2026-01-01").assign(quality_flag="PASS")
    frame.loc[1, ["volume", "quality_flag"]] = [0, "FAIL"]          # flat and untraded
    return frame, path


def test_a_placeholder_bar_is_replaced_by_the_exchange_bar_once(tmp_path):
    from nifty_analyser.data.corrections import add_missing_sessions

    frame, path = _placeholder_case(tmp_path)
    out = add_missing_sessions(frame, "NSE:X", path)
    assert list(out.close) == [100.0, 98.0, 100.0] and list(out.quality_flag) == ["PASS"] * 3 and out.volume[1] == 100.0
    pd.testing.assert_frame_equal(add_missing_sessions(out, "NSE:X", path), out)


def test_a_traded_bar_is_not_replaced_and_a_placeholder_is_no_anchor(tmp_path):
    from nifty_analyser.data.corrections import add_missing_sessions

    frame, path = _placeholder_case(tmp_path)
    traded = frame.copy()
    traded.loc[1, "volume"] = 10          # flat all day but traded, as at a price limit
    pd.testing.assert_frame_equal(add_missing_sessions(traded, "NSE:X", path), traded)
    frame.loc[2, "volume"] = 0            # the anchor day is a placeholder too: no basis to scale by
    pd.testing.assert_frame_equal(add_missing_sessions(frame, "NSE:X", path), frame)


def test_a_demerger_scales_the_inserted_price_but_not_its_volume(tmp_path):
    from nifty_analyser.data.corrections import add_missing_sessions

    path = tmp_path / "missing.parquet"
    pd.DataFrame([{"instrument_id": "NSE:TATAMOTORS", "day": "2025-03-18", "anchor_day": "2025-03-19", "anchor_close": 200.0,
                   "open": 200.0, "high": 200.0, "low": 190.0, "close": 196.0, "volume": 50.0}]).to_parquet(path)
    frame = bars(121.0, 121.0, start="2025-03-18").assign(quality_flag="PASS")       # vendor basis 0.605 after the demerger
    frame.loc[0, ["volume", "quality_flag"]] = [0, "FAIL"]
    out = add_missing_sessions(frame, "NSE:TATAMOTORS", path)
    assert round(out.close[0], 2) == 118.58 and out.volume[0] == 50.0


def test_an_old_exchange_file_finds_a_renamed_stock(monkeypatch):
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import backfill_missing_session as script

    text = "SYMBOL, SERIES, DATE1, OPEN_PRICE, HIGH_PRICE, LOW_PRICE, CLOSE_PRICE, TTL_TRD_QNTY\nZOMATO, EQ, 18-Mar-2025, 1, 2, 1, 2, 10\n"
    monkeypatch.setattr(script, "fetch_bhavcopy_csv", lambda day: text)
    assert list(script.rows("2025-03-18").instrument_id) == ["NSE:ETERNAL"]
