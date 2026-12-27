import sys
import time
from pathlib import Path

import pytest

from nifty_analyser.data import contracts
from nifty_analyser.ops import refresh

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from backup_ledgers import backup

import nifty_analyser.ops.notify as alerts
import nifty_analyser.ops.preopen as preopen
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.runlog import append_run, missed_days, recent_runs, step_p95

NIFTY_500_STEPS = {"check_thresholds.py", "snapshot_states.py", "backfill_bhav500.py", "fetch_index_lists.py", "fetch_corporate_actions.py", "build_bars500.py", "backfill_meetings500.py", "build_m500.py", "forecast_500.py", "refresh_filings500.py", "fetch_intraday_yahoo.py"}


@pytest.fixture(autouse=True)
def _no_real_waits(monkeypatch):
    """Tests here run scripts/daily_refresh.py, whose retry waits 15 minutes and which holds the Mac awake (T-246)."""
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    monkeypatch.setattr(preopen, "keep_awake", lambda pid: None)
    monkeypatch.setattr(alerts, "notify", lambda text: None)       # no real notification from a test
    monkeypatch.setattr(refresh, "disk_problem", lambda path: None)  # this machine's free space is not under test (test_disk_guard.py)
    monkeypatch.setattr(contracts, "hold_aside", lambda *a, **k: [])    # nor a check that could move real data files


def test_run_log_keeps_newest_first_and_survives_a_torn_line(tmp_path):
    path = tmp_path / "r.jsonl"
    assert recent_runs(path) == []
    for i in range(9):
        append_run(path, f"s{i}", f"f{i}", i != 8, [] if i != 8 else ["backfill_bars.py"])
    path.open("a").write('{"tor')
    runs = recent_runs(path)
    assert len(runs) == 7 and runs[0]["failed"] == ["backfill_bars.py"] and runs[1]["ok"]


def test_missed_days_start_at_the_first_record_and_skip_the_latest():
    days = ["2026-01-01", "2026-01-02", "2026-01-05", "2026-01-06", "2026-01-07"]
    assert missed_days(days, {"2026-01-02", "2026-01-06"}) == ["2026-01-05"] and missed_days(days, set()) == []


def test_backup_copies_verifies_prunes_and_refuses_unsafe_targets(tmp_path):
    source, target, project = tmp_path / "proj" / "data", tmp_path / "safe", tmp_path / "proj"
    source.mkdir(parents=True)
    with pytest.raises(ValueError, match="no ledgers"):
        backup(source, target, "0", project=project)
    AuditLog(source / "vol_ledger.jsonl").append("x", {})
    with pytest.raises(ValueError, match="outside the project"):
        backup(source, project / "copy", "0", project=project)
    for i in range(14):
        assert backup(source, target, f"{i:02d}", project=project) == ["vol_ledger.jsonl"]
    kept = sorted(p.name for p in target.iterdir())
    assert len(kept) == 12 and kept[-1] == "nifty-ledgers-13"
    assert AuditLog(target / kept[-1] / "vol_ledger.jsonl").verify() == (True, None)
    (source / "vol_ledger.jsonl").open("a").write("junk\n")
    with pytest.raises(ValueError, match="does not verify"):
        backup(source, target, "99", project=project)
    assert len(list(target.iterdir())) == 13  # nothing pruned when the chain is broken


def test_daily_refresh_logs_the_run_and_failed_steps_without_touching_real_data(tmp_path, monkeypatch):
    import runpy
    import subprocess
    import time

    import pandas as pd

    import nifty_analyser.config as config
    import nifty_analyser.data.macro as macro
    import nifty_analyser.data.store as store
    import nifty_analyser.ops.paper as paper
    import nifty_analyser.ops.preopen as preopen

    ran = []

    def fake_run(cmd, **kw):
        ran.append(Path(cmd[1]).name)
        if cmd[1].endswith("refresh_announcements.py"):
            raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(config, "DATA_PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(macro, "ingest_macro", lambda name: None)
    monkeypatch.setattr(store, "load_universe_bars", lambda: pd.DataFrame({"event_time": pd.to_datetime(["2026-01-02"])}))
    monkeypatch.setattr(paper, "books", lambda log: ["book"])
    monkeypatch.setattr(paper, "is_due", lambda *a: False)
    (tmp_path / "backup_dir.txt").write_text("/somewhere\n")
    waits = []
    monkeypatch.setattr(time, "sleep", waits.append)          # the retry waits 15 minutes; a test must not
    monkeypatch.setattr(preopen, "keep_awake", lambda pid: None)   # nor hold the real Mac awake
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "daily_refresh.py"), run_name="__main__")
    ran = [r for r in ran if r not in NIFTY_500_STEPS]   # the 500-stock track follows the Nifty 50 steps and their backup
    forecast = ran.index("forecast_volatility.py")
    assert ran[0] == "backfill_bars.py" and ran.index("refresh_announcements.py") < forecast
    assert ran[forecast + 1] == "backup_ledgers.py" and ran.index("paper_trade.py") < len(ran) - 1 - ran[::-1].index("backup_ledgers.py")
    assert waits == [15 * 60] and ran.count("refresh_announcements.py") == 2   # one retry, after the wait
    (run,) = recent_runs(tmp_path / "refresh_runs.jsonl")
    assert run["ok"] is False and run["failed"] == ["refresh_announcements.py"]


def test_price_backfill_exits_nonzero_when_any_instrument_fails(monkeypatch):
    import runpy

    import pandas as pd

    import nifty_analyser.data.ingest as ingest

    def fake(inst, start):
        if inst.instrument_id == "NSE:INFY":
            raise RuntimeError("download shorter than the file")
        return pd.DataFrame({"event_time": pd.to_datetime(["2026-01-02"]), "quality_flag": ["PASS"]})

    script = str(Path(__file__).resolve().parents[1] / "scripts" / "backfill_bars.py")
    monkeypatch.setattr(ingest, "ingest_instrument", fake)
    waits = []
    monkeypatch.setattr("time.sleep", waits.append)
    with pytest.raises(SystemExit) as stop:
        runpy.run_path(script, run_name="__main__")
    assert "NSE:INFY" in str(stop.value) and waits == [60]

    refused = []

    def once(inst, start):  # refuses INFY on the first try only
        if inst.instrument_id == "NSE:INFY" and not refused:
            refused.append(1)
            raise RuntimeError("no price data found")
        return pd.DataFrame({"event_time": pd.to_datetime(["2026-01-02"]), "quality_flag": ["PASS"]})

    monkeypatch.setattr(ingest, "ingest_instrument", once)
    runpy.run_path(script, run_name="__main__")  # no SystemExit: the retry got it


@pytest.mark.parametrize("broken", ["paper_trade.py", "build_serving_artifacts.py", "paper_ledger", "macro"])
def test_side_steps_failing_never_cost_the_days_forecast(tmp_path, monkeypatch, broken):
    """The forecast ledger cannot be back-filled, so only it may decide whether a day is recorded."""
    import runpy
    import subprocess

    import pandas as pd

    import nifty_analyser.config as config
    import nifty_analyser.data.macro as macro
    import nifty_analyser.data.store as store
    import nifty_analyser.ops.paper as paper

    ran = []

    def fake_run(cmd, **kw):
        ran.append(Path(cmd[1]).name)
        if cmd[1].endswith(broken):
            raise subprocess.CalledProcessError(1, cmd)

    def books(log):
        if broken == "paper_ledger":
            raise KeyError("damaged paper ledger")
        return []

    def ingest(name):
        if broken == "macro":
            raise RuntimeError("vendor down")

    monkeypatch.setattr(config, "DATA_PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(macro, "ingest_macro", ingest)
    monkeypatch.setattr(time, "sleep", lambda s: None)          # the download retries wait a minute
    monkeypatch.setattr(store, "load_universe_bars", lambda: pd.DataFrame({"event_time": pd.to_datetime(["2026-01-02"])}))
    monkeypatch.setattr(paper, "books", books)
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "daily_refresh.py"), run_name="__main__")
    assert "forecast_volatility.py" in ran
    (run,) = recent_runs(tmp_path / "refresh_runs.jsonl")
    assert run["ok"] is False and run["failed"]


def test_a_failing_forecast_step_still_backs_up_the_ledgers(tmp_path, monkeypatch):
    """The range step runs after the volatility ledger is written and exits non-zero on error: backup must follow."""
    import runpy
    import subprocess

    import pandas as pd

    import nifty_analyser.config as config
    import nifty_analyser.data.macro as macro
    import nifty_analyser.data.store as store
    import nifty_analyser.ops.paper as paper

    ran = []

    def fake_run(cmd, **kw):
        ran.append(Path(cmd[1]).name)
        if cmd[1].endswith("forecast_volatility.py"):
            raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(config, "DATA_PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(macro, "ingest_macro", lambda n: None)
    monkeypatch.setattr(store, "load_universe_bars", lambda: pd.DataFrame({"event_time": pd.to_datetime(["2026-01-02"])}))
    monkeypatch.setattr(paper, "books", lambda log: ["b"])
    monkeypatch.setattr(paper, "is_due", lambda *a: False)
    (tmp_path / "backup_dir.txt").write_text("/somewhere")
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "daily_refresh.py"), run_name="__main__")
    (timed_run,) = recent_runs(tmp_path / "refresh_runs.jsonl")
    assert {"backfill_bars", "macro", "forecast_volatility", "fetch_intraday_yahoo 5m"} <= set(timed_run["seconds"])   # a failing step is timed too
    ran = [r for r in ran if r not in NIFTY_500_STEPS]
    assert ran[-1] == "backup_ledgers.py" and recent_runs(tmp_path / "refresh_runs.jsonl")[0]["failed"] == ["forecast_volatility.py"]


def test_late_prices_are_retried_and_a_hung_step_is_cut_off(tmp_path, monkeypatch):
    import runpy
    import subprocess
    import time

    import pandas as pd

    import nifty_analyser.config as config
    import nifty_analyser.data.index_membership as membership
    import nifty_analyser.data.macro as macro
    import nifty_analyser.data.store as store
    import nifty_analyser.ops.paper as paper

    ran, naps = [], []

    def fake_run(cmd, **kw):
        ran.append(Path(cmd[1]).name)
        if cmd[1].endswith("refresh_announcements.py"):
            assert kw["timeout"] == 900
            raise subprocess.TimeoutExpired(cmd, kw["timeout"])

    def bars(drop_fail=True):
        # until the third download every bar for the newest day is empty (rejected), and the day before is complete
        late = ran.count("backfill_bars.py") < 3
        rows = pd.DataFrame([{"instrument_id": f"NSE:{i}", "event_time": pd.Timestamp(day, tz="Asia/Kolkata"),
                              "quality_flag": "FAIL" if late and day == "2026-01-02" else "PASS"}
                             for day in ("2026-01-01", "2026-01-02") for i in range(5)])
        return rows[rows.quality_flag != "FAIL"] if drop_fail else rows

    monkeypatch.setattr(config, "DATA_PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(time, "sleep", naps.append)
    monkeypatch.setattr(macro, "ingest_macro", lambda n: None)
    monkeypatch.setattr(store, "load_universe_bars", bars)
    monkeypatch.setattr(membership, "instrument_ids_as_of", lambda d: {f"NSE:{i}" for i in range(5)})
    monkeypatch.setattr(paper, "books", lambda log: ["b"])
    monkeypatch.setattr(paper, "is_due", lambda *a: False)
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "daily_refresh.py"), run_name="__main__")
    assert ran.count("backfill_bars.py") == 3 and naps == [300, 300, 15 * 60]
    assert "forecast_volatility.py" in ran and recent_runs(tmp_path / "refresh_runs.jsonl")[0]["failed"] == ["refresh_announcements.py"]


def test_a_late_ledger_joins_the_latest_backup_without_a_new_folder(tmp_path):
    import importlib.util
    from pathlib import Path
    from nifty_analyser.ops.audit import AuditLog
    spec = importlib.util.spec_from_file_location("backup_ledgers", Path(__file__).resolve().parents[1] / "scripts" / "backup_ledgers.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    late = AuditLog(tmp_path / "src" / "vol_ledger500.jsonl")
    late.append("k", {"a": 1})
    target = tmp_path / "out"
    (target / "nifty-ledgers-20260101-000000").mkdir(parents=True)
    (target / "nifty-ledgers-20260102-000000").mkdir()
    assert module.add_to_latest(late.path if hasattr(late, "path") else tmp_path / "src" / "vol_ledger500.jsonl", target, project=tmp_path / "proj") == "nifty-ledgers-20260102-000000"
    assert (target / "nifty-ledgers-20260102-000000" / "vol_ledger500.jsonl").exists() and len(list(target.glob("nifty-ledgers-*"))) == 2
    assert module.add_to_latest(tmp_path / "src" / "missing.jsonl", target, project=tmp_path / "proj") is None


def test_the_intraday_state_table_is_rebuilt_after_the_five_minute_bars_are_fetched():
    src = (Path(__file__).resolve().parents[1] / "scripts" / "daily_refresh.py").read_text()
    assert 0 < src.index('"--interval", "5m"') < src.index('("snapshot_states.py"')


def test_step_p95_uses_the_latest_timed_runs_only(tmp_path):
    path = tmp_path / "r.jsonl"
    append_run(path, "s", "f", True, [])                                     # a run from before timing existed
    for i in range(12):
        append_run(path, f"s{i}", f"f{i}", True, [], {"slow": 1000.0 if i < 2 else 100.0, "quick": float(i)})
    p = step_p95(path)
    assert list(p) == ["slow", "quick"] and p["slow"] == 100.0 and p["quick"] == pytest.approx(10.55, abs=0.06)        # runs 2 to 11; the two slow early ones are out
    assert step_p95(tmp_path / "none.jsonl") == {}


def test_a_torn_line_costs_only_itself(tmp_path):
    from nifty_analyser.ops import runlog
    log = tmp_path / "r.jsonl"
    log.write_text('null\n[1]\n{"started": "2026-01-05T1')     # cut off mid-write, no newline
    runlog.append_run(log, "2026-01-06T19:00:00", "2026-01-06T19:10:00", True, [], {"a.py": 5})
    assert [r["started"] for r in runlog.recent_runs(log)] == ["2026-01-06T19:00:00"]
    assert runlog.step_p95(log) == {"a.py": 5.0} and runlog.budget_report(log)["runs"] == 1


def test_a_ledger_cut_short_never_pushes_out_the_good_copies(tmp_path):
    """B-145: a truncated ledger keeps a valid hash chain, so twelve backups of it would have deleted every whole copy."""
    import pytest

    from nifty_analyser.ops.audit import AuditLog

    source, target = tmp_path / "processed", tmp_path / "away"
    source.mkdir()
    ledger = AuditLog(source / "vol_ledger.jsonl")
    for n in range(3):
        ledger.append("forecast", {"n": n})
    backup(source, target, "1", keep=1, project=tmp_path / "project")
    ledger.append("forecast", {"n": 3})
    backup(source, target, "2", keep=1, project=tmp_path / "project")              # growing is normal and prunes as before
    whole = (target / "nifty-ledgers-2" / "vol_ledger.jsonl").read_bytes()
    (source / "vol_ledger.jsonl").write_bytes(b"".join(whole.splitlines(keepends=True)[:1]))
    assert AuditLog(source / "vol_ledger.jsonl").verify()[0]                                       # the chain alone cannot tell
    for stamp in ("3", "4"):
        with pytest.raises(ValueError, match="shorter or changed"):
            backup(source, target, stamp, keep=1, project=tmp_path / "project")
    assert (target / "nifty-ledgers-2" / "vol_ledger.jsonl").read_bytes() == whole
    assert sorted(p.name for p in target.glob("nifty-ledgers-*")) == ["nifty-ledgers-2"]
    (source / "vol_ledger.jsonl").unlink()
    AuditLog(source / "other_ledger.jsonl").append("x", {})
    with pytest.raises(ValueError, match="vol_ledger.jsonl"):                                      # a ledger that vanished counts too
        backup(source, target, "5", keep=1, project=tmp_path / "project")
