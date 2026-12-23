"""Scheduled runs hold off idle sleep for as long as they run (T-211)."""
import ast
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import intraday_shakedown as sd  # noqa: E402


def test_the_shakedown_holds_off_sleep_for_a_tick_but_not_for_status(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(sd, "keep_awake", calls.append)
    monkeypatch.setattr(sd, "tick", lambda *a, **k: "ok")
    monkeypatch.setattr(sd, "refresh_states", lambda: None)
    monkeypatch.setattr(sd.cli, "LEDGER", tmp_path / "l.jsonl")
    monkeypatch.setattr(sd.resource, "setrlimit", lambda *a: None)
    sd.main(["tick", "10:30"])
    assert calls == [os.getpid()]
    monkeypatch.setattr(sd.cli, "bars", lambda: pd.DataFrame())          # status reads the stored bars; none are needed here
    monkeypatch.setattr(sd, "_days", lambda bars: pd.Series(dtype=str))
    monkeypatch.setattr(sd, "status", lambda *a, **k: {})
    sd.main(["status"])
    assert calls == [os.getpid()]


def test_the_daily_refresh_holds_off_sleep():
    # The script runs on import, so its source is checked rather than executed.
    tree = ast.parse((ROOT / "scripts" / "daily_refresh.py").read_text())
    called = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "keep_awake"]
    assert len(called) == 1
