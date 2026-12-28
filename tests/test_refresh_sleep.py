"""The 500-stock forecast is not dropped by a slow or sleeping earlier step, sleep is reported, and the app's button reports and stops a run honestly (S8B-1..3)."""
import sys
import time

import pytest

from nifty_analyser.ops.refresh import Refresher
from nifty_analyser.ops.runlog import append_run, recent_runs
from tests.refresh_script import load
from tests.test_deadline import _run_with_clock


def test_500_forecast_still_runs_when_prices_took_five_hours(monkeypatch, tmp_path):
    """2026-12-28: the Mac slept, backfill_bars spanned 17393 s of wall clock and the deadline skipped forecast_500."""
    script, now, ran = load(), [0.0], []

    def fake(cmd, **_):
        name = cmd[1].rsplit("/", 1)[-1]
        ran.append(name)
        now[0] += 17393 if name == "backfill_bars.py" else 1

    monkeypatch.setattr(script.subprocess, "run", fake)
    monkeypatch.setattr(script.time, "time", lambda: now[0])
    monkeypatch.setattr(script, "started_at", 0.0)
    monkeypatch.setattr(script, "newest_day_coverage", lambda: 1.0)
    monkeypatch.setattr(script, "refresh_macro", lambda *a: [])
    monkeypatch.setattr(script, "load_universe_bars", lambda: (_ for _ in ()).throw(RuntimeError("no store in tests")))
    monkeypatch.setattr(script, "DATA_PROCESSED_DIR", tmp_path)
    script.main()
    chain = ["backfill_bhav500.py", "fetch_index_lists.py", "fetch_corporate_actions.py", "build_bars500.py", "backfill_meetings500.py", "forecast_500.py"]
    assert [n for n in ran if n in chain] == chain
    assert "skipped after deadline: forecast_500.py" not in script.failed
    assert "skipped after deadline: backfill_delivery.py" in script.failed


def test_500_forecast_comes_before_the_side_studies(monkeypatch, tmp_path):
    _, ran = _run_with_clock(monkeypatch, tmp_path, {})
    order = [n for n, _ in ran]
    assert order.index("forecast_volatility.py") < order.index("forecast_500.py") < order.index("backfill_delivery.py")


@pytest.mark.parametrize("slept", [0, 16000])
def test_sleep_is_logged_and_said(monkeypatch, tmp_path, capsys, slept):
    script, told = load(), []
    wall, awake = [1000.0], [0.0]

    def main():
        wall[0] += slept + 60            # wall clock moves through sleep, the monotonic one does not
        awake[0] += 60
        script.failed.append("skipped after deadline: x.py")

    monkeypatch.setattr(script, "DATA_PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(script, "disk_problem", lambda root: None)
    monkeypatch.setattr(script, "keep_awake", lambda pid: None)
    monkeypatch.setattr(script, "forecast_due", lambda *a: False)
    monkeypatch.setattr(script, "notify", told.append)
    monkeypatch.setattr(script, "main", main)
    monkeypatch.setattr(script.time, "time", lambda: wall[0])
    monkeypatch.setattr(script.time, "monotonic", lambda: awake[0])
    monkeypatch.setattr(script.sys, "argv", ["daily_refresh.py"])
    script.cli()
    (run,) = recent_runs(tmp_path / "refresh_runs.jsonl")
    assert run.get("asleep_s") == (slept or None)
    assert ("Mac slept 267 min" in told[0]) == bool(slept)
    assert ("was asleep" in capsys.readouterr().out) == bool(slept)
    script.failed.clear()
    monkeypatch.setattr(script.sys, "argv", ["daily_refresh.py", "--status"])
    with pytest.raises(SystemExit, match="1 failed step"):
        script.cli()


def test_run_log_keeps_sleep_beside_step_times(tmp_path):
    append_run(tmp_path / "r.jsonl", "a", "b", True, [], {"s": 1}, asleep_s=700)
    assert recent_runs(tmp_path / "r.jsonl")[0]["asleep_s"] == 700


def test_a_timed_out_button_refresh_stops_its_running_step(tmp_path):
    mark = tmp_path / "written_by_the_orphan"
    step = f"import time, pathlib; time.sleep(2); pathlib.Path({str(mark)!r}).touch()"
    parent = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {step!r}])"
    refresher = Refresher([sys.executable, "-c", parent], timeout=0.7)
    began = time.time()
    refresher._run()
    assert refresher.state["ok"] is False and time.time() - began < 2
    time.sleep(2.5)
    assert not mark.exists()
