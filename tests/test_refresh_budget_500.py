"""T-307: the 500-stock quant step is timed under its own name, so it shows in the refresh budget."""
import runpy
import subprocess
import time
from pathlib import Path

import pandas as pd

import nifty_analyser.config as config
import nifty_analyser.data.contracts as contracts
import nifty_analyser.data.macro as macro
import nifty_analyser.data.store as store
import nifty_analyser.ops.notify as alerts
import nifty_analyser.ops.paper as paper
import nifty_analyser.ops.preopen as preopen
import nifty_analyser.ops.refresh as refresh
from nifty_analyser.ops.runlog import budget_report, recent_runs


def test_the_500_quant_step_is_timed_apart_from_the_nifty_50_one(tmp_path, monkeypatch):
    clock = [0.0]

    def fake_run(cmd, **kw):
        clock[0] += 40 if "--500" in cmd else 7          # seconds each step takes

    monkeypatch.setattr(config, "DATA_PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(time, "time", lambda: clock[0])
    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setattr(macro, "ingest_macro", lambda name: None)
    monkeypatch.setattr(store, "load_universe_bars", lambda: pd.DataFrame({"event_time": pd.to_datetime(["2026-01-02"])}))
    monkeypatch.setattr(paper, "books", lambda log: ["book"])
    monkeypatch.setattr(paper, "is_due", lambda *a: False)
    monkeypatch.setattr(preopen, "keep_awake", lambda pid: None)
    monkeypatch.setattr(alerts, "notify", lambda text: None)
    monkeypatch.setattr(refresh, "disk_problem", lambda path: None)
    monkeypatch.setattr(contracts, "hold_aside", lambda *a, **k: [])
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "daily_refresh.py"), run_name="__main__")
    (run,) = recent_runs(tmp_path / "refresh_runs.jsonl")
    assert run["seconds"]["build_quant --500"] == 40 and run["seconds"]["build_quant"] == 7
    if pd.Timestamp(run["started"]).weekday() < 5:          # the budget counts weekday runs only
        assert budget_report(tmp_path / "refresh_runs.jsonl")["steps_p95"]["build_quant --500"] == 40
