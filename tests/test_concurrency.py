"""Debug pass: two server threads at once. Saving the same file twice keeps both writers alive; an expired health value is computed once."""
import os
import threading
import time
from pathlib import Path

from nifty_analyser.ops import thresholds
from nifty_analyser.ops.kill_switch import KillSwitch
from nifty_analyser.ops.service import TTLCached


def _together(call, n=2):
    errors = []

    def run():
        try:
            call()
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=run) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return errors


def _hold_replace(monkeypatch):
    """Both writers finish their scratch file before either moves it into place."""
    barrier = threading.Barrier(2, timeout=5)

    def held(real):
        def wrapper(*a, **k):
            barrier.wait()
            return real(*a, **k)
        return wrapper

    monkeypatch.setattr(os, "replace", held(os.replace))
    monkeypatch.setattr(Path, "replace", held(Path.replace))


def test_two_saves_of_limits(monkeypatch, tmp_path):
    _hold_replace(monkeypatch)
    assert _together(lambda: thresholds.save([], tmp_path)) == []
    assert (tmp_path / "thresholds.json").read_text() == "[]" and not list(tmp_path.glob("*.tmp"))


def test_two_trips_of_the_kill_switch(monkeypatch, tmp_path):
    switch = KillSwitch(tmp_path / "k.json")
    _hold_replace(monkeypatch)
    assert _together(lambda: switch.trip("r", "x")) == []
    assert switch.manual()["tripped"]


def test_health_is_computed_once_for_requests_that_arrive_together():
    calls = []

    def slow():
        calls.append(1)
        time.sleep(0.05)
        return "h"

    cached = TTLCached(slow, 300)
    assert _together(cached, 5) == [] and len(calls) == 1 and cached() == "h"


def test_two_fetches_saving_the_same_month_keep_both(monkeypatch, tmp_path):
    import pandas as pd
    from scripts import fetch_intraday_yahoo as fy

    def bars(symbol):
        return pd.DataFrame({"symbol": [symbol], "event_time": [pd.Timestamp("2026-12-24 09:15", tz="Asia/Kolkata")], "open": [1.0], "high": [1.0],
                             "low": [1.0], "close": [1.0], "volume": [1]})

    fy.save(bars("A"), "5m", tmp_path)
    real = pd.read_parquet

    def slow_read(*a, **k):
        got = real(*a, **k)
        time.sleep(0.1)          # the other writer has time to read the same old file, unless it has to wait
        return got

    monkeypatch.setattr(fy.pd, "read_parquet", slow_read)
    waiting = iter(["B", "C"])
    assert _together(lambda: fy.save(bars(next(waiting)), "5m", tmp_path)) == []
    assert sorted(real(tmp_path / "interval=5m" / "2026-12.parquet").symbol) == ["A", "B", "C"]
