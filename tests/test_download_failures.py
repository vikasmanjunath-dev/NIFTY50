"""The price and macro downloads feed the frozen model: every failure must keep the file already on disk."""
import sys
import types

import pandas as pd
import pytest

from nifty_analyser.data import ingest, macro


def vendor(monkeypatch, *replies):
    """Stand in for yfinance: each call takes the next reply; an exception reply is raised. Waits are skipped."""
    queue = list(replies)

    def download(*a, **k):
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(download=download))
    monkeypatch.setattr("time.sleep", lambda s: None)
    return queue


def bars(days, ticker="X"):
    index = pd.bdate_range("2026-01-05", periods=days)
    frame = pd.DataFrame({"Open": 10.0, "High": 11.0, "Low": 9.0, "Close": 10.5, "Volume": 100}, index=index)
    frame.columns = pd.MultiIndex.from_product([frame.columns, [ticker]])       # the shape the vendor really returns
    return frame


def test_a_failed_download_is_retried_then_succeeds(monkeypatch):
    left = vendor(monkeypatch, ConnectionError("offline"), pd.DataFrame(), bars(3))
    assert list(ingest.fetch_ohlcv("X.NS", "2026-01-01").columns) == ["open", "high", "low", "close", "volume"] and not left


def test_three_failures_raise_and_name_the_ticker(monkeypatch):
    vendor(monkeypatch, *[pd.DataFrame()] * 3)
    with pytest.raises(RuntimeError, match="X.NS"):
        ingest.fetch_ohlcv("X.NS", "2026-01-01")


def test_impossible_bars_are_kept_but_marked_fail():
    raw = pd.DataFrame({"open": [10.0, 10.0, -1.0, 5.0, None], "high": [11.0, 9.0, 11.0, 5.0, 11.0], "low": [9.0, 9.5, 9.0, 5.0, 9.0],
                        "close": [10.0, 10.0, 10.0, 5.0, 10.0], "volume": [1, 1, 1, 0, 1]}, index=pd.bdate_range("2026-01-05", periods=5))
    out = ingest.validate_and_tag(raw, "NSE:X")
    assert list(out.quality_flag) == ["PASS", "FAIL", "FAIL", "FAIL", "FAIL"]
    assert list(out.missing_reason[1:]) == ["inconsistent OHLC", "non-positive price", "flat OHLC with zero volume (placeholder bar)", "missing price"]


def test_a_shorter_macro_history_never_replaces_the_fuller_file(monkeypatch, tmp_path):
    monkeypatch.setattr(macro, "DATA_RAW_DIR", tmp_path)
    full = pd.DataFrame({"Close": 15.0}, index=pd.bdate_range("2026-01-05", periods=100))
    vendor(monkeypatch, full)
    macro.ingest_macro("india_vix")
    kept = (tmp_path / "macro_india_vix.parquet").read_bytes()
    vendor(monkeypatch, *[full.iloc[:10]] * 3)
    with pytest.raises(RuntimeError, match="india_vix"):
        macro.ingest_macro("india_vix")
    assert (tmp_path / "macro_india_vix.parquet").read_bytes() == kept
    assert len(macro.load_cached_macro("india_vix")) == 100


def test_a_missing_or_zero_macro_close_is_marked_and_us_series_wait_for_the_morning():
    raw = pd.DataFrame({"close": [80.0, 0.0, None]}, index=pd.bdate_range("2026-01-05", periods=3))
    out = macro.validate_and_tag_macro(raw, "brent_crude")
    assert list(out.quality_flag) == ["PASS", "FAIL", "FAIL"]
    assert str(out.available_time.iloc[0]) == "2026-01-06 09:00:00+05:30"


def test_a_new_copy_without_prices_says_what_to_run(monkeypatch, tmp_path):
    """B-139: a fresh clone answered every entry point with "No objects to concatenate"."""
    from nifty_analyser.data import store

    monkeypatch.setattr(ingest, "DATA_RAW_DIR", tmp_path)
    with pytest.raises(FileNotFoundError, match="first_run.py"):
        store.load_universe_bars()


def test_empty_intraday_store_names_what_to_run(tmp_path):
    from nifty_analyser.data.intraday_bars import load_stored

    with pytest.raises(FileNotFoundError, match="fetch_intraday_yahoo.py --interval 5m"):
        load_stored(tmp_path)


def test_tick_with_too_little_history_says_so(monkeypatch, tmp_path):
    import sys
    from pathlib import Path

    import pandas as pd

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import intraday_shakedown as sh
    from nifty_analyser.ops.audit import AuditLog

    today = pd.DataFrame({"symbol": ["TCS"], "event_time": [pd.Timestamp("2026-12-24 10:25", tz="Asia/Kolkata")], "open": [1.0], "high": [1.0],
                          "low": [1.0], "close": [1.0], "volume": [1.0]})
    said = sh.tick("10:30", AuditLog(tmp_path / "l.jsonl"), fetch=lambda: None, load=lambda: today, now="2026-12-24T10:35+05:30",
                   actions=pd.DataFrame(columns=["symbol", "ex_date", "factor"]))
    assert said.endswith("nothing recorded") and "history" in said


def test_setup_state_survives_a_write_cut_short(monkeypatch, tmp_path):
    from pathlib import Path
    from types import SimpleNamespace

    from scripts import first_run

    state = tmp_path / "state.json"
    steps = [("a.py", [], True), ("b.py", [], True)]
    monkeypatch.setattr(first_run, "script_path", lambda name, root=None: name)
    real = Path.write_text

    def full_disk(self, text, *a, **k):
        if "b.py" in text:
            real(self, text[:3])
            raise OSError(28, "No space left on device")
        return real(self, text, *a, **k)

    monkeypatch.setattr(Path, "write_text", full_disk)
    ok = lambda cmd, **k: SimpleNamespace(returncode=0)
    with pytest.raises(OSError):
        first_run.setup(state, steps, run=ok)
    monkeypatch.setattr(Path, "write_text", real)
    assert first_run.setup(state, steps, run=ok) == []       # resumes; a half-written file used to stop every later run


def test_filings_backfill_never_writes_its_files_in_place():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "scripts" / "backfill_announcements.py").read_text()
    assert ".to_parquet(" not in source and source.count("write_parquet_atomic(") == 2
