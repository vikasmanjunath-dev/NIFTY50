import sys

import pandas as pd

sys.path.insert(0, "scripts")
import fetch_intraday_yahoo as f  # noqa: E402

IST = "Asia/Kolkata"


def bars(rows):
    return pd.DataFrame(rows, columns=["symbol", "event_time", "open", "high", "low", "close", "volume"]).assign(
        event_time=lambda d: pd.to_datetime(d.event_time).dt.tz_localize(IST))


RAW = bars([("AAA", "2026-12-01 09:15", 10, 11, 9, 10.5, 100), ("AAA", "2026-12-01 09:20", 10.5, 12, 10, 11, 90),
            ("AAA", "2026-12-01 09:25", 11, 10, 9, 10, 80),      # high below open: impossible
            ("BBB", "2026-12-01 09:15", 20, 21, 19, 20, 0), ("BBB", "2026-12-02 09:15", 20, 22, 19, 21, 5)])


def test_complete_only_drops_the_forming_bar():
    now = pd.Timestamp("2026-12-01 09:22", tz=IST)
    kept = f.complete_only(RAW, "5m", now)
    assert set(kept.event_time.dt.strftime("%H:%M")) == {"09:15"} and len(kept) == 2   # 09:20 bar ends 09:25, still forming


def test_clean_drops_impossible_bars_and_keeps_zero_volume():
    out = f.clean(RAW)
    assert len(out) == 4 and ((out.symbol == "BBB") & (out.volume == 0)).any()


def test_save_merges_by_month_and_rerun_changes_nothing(tmp_path):
    clean = f.clean(RAW)
    first = f.save(clean, "5m", tmp_path)
    second = f.save(clean, "5m", tmp_path)
    assert first == second == {"2026-12": 4}
    back = pd.read_parquet(tmp_path / "interval=5m" / "2026-12.parquet")
    assert len(back) == 4 and not back.duplicated(["symbol", "event_time"]).any()


def test_main_end_to_end_with_a_fake_downloader(tmp_path, monkeypatch):
    monkeypatch.setattr(f, "symbols_500", lambda: ["AAA", "BBB", "CCC"])
    out = f.main(["--interval", "5m", "--out", str(tmp_path)], fetch=lambda s, i, p: RAW, now=pd.Timestamp("2026-12-03 10:00", tz=IST))
    assert out["symbols_asked"] == 3 and out["symbols_got"] == 2 and out["rows_dropped"] == 1


def test_an_empty_reply_is_handled_and_the_command_line_run_reports_it(tmp_path, monkeypatch):
    """B-97: a holiday or no network returned a table without a date type, which crashed the completeness filter."""
    import sys
    import types

    import fetch_intraday_yahoo as f

    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(download=lambda *a, **k: {}))
    raw = f.download(["SBIN"], "5m", "1d", pause=0)
    assert raw.empty and str(raw.event_time.dtype) == "datetime64[ns, Asia/Kolkata]"
    monkeypatch.setattr(f, "symbols_500", lambda: ["SBIN"])      # the member list is local data, absent on a fresh clone
    out = f.main(["--interval", "5m", "--period", "1d", "--out", str(tmp_path)], fetch=lambda s, i, p: raw)
    assert out["symbols_got"] == 0 and out["months"] == {} and not list(tmp_path.rglob("*.parquet"))
