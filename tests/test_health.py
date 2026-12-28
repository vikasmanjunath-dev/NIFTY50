"""Each health check fails on the fault it names (T-253, T-244)."""
import importlib.util
from datetime import date
from pathlib import Path

from nifty_analyser.ops.audit import AuditLog

spec = importlib.util.spec_from_file_location("health", Path(__file__).resolve().parents[1] / "scripts" / "health.py")
health = importlib.util.module_from_spec(spec)
spec.loader.exec_module(health)


def test_data_run_and_jobs():
    assert health.data_check(date(2026, 12, 24), date(2026, 12, 28))[1]
    assert not health.data_check(date(2026, 12, 20), date(2026, 12, 28))[1]
    assert not health.run_check([])[1]
    assert not health.run_check([{"started": "x", "ok": False, "failed": ["a.py"]}])[1]
    assert health.jobs_check("1 0 com.stm.daily-refresh\n- 0 com.stm.preopen")[1]
    assert not health.jobs_check("")[1]


def test_wake_schedule():
    assert health.wake_check("Repeating power events:\n  wakepoweron at 6:55PM weekdays only") is not None
    assert health.wake_check("  wake at 6:55PM weekdays")[1]
    assert not health.wake_check("")[1]


def test_broken_and_missing_ledgers_fail(tmp_path):
    AuditLog(tmp_path / "vol_ledger.jsonl").append("k", {"a": 1})
    text = (tmp_path / "vol_ledger.jsonl").read_text()
    (tmp_path / "range_ledger.jsonl").write_text(text.replace('"a"', '"b"'))
    results = {name: ok for name, ok, _ in health.ledger_checks(tmp_path)}
    assert results == {"chain vol_ledger.jsonl": True, "chain range_ledger.jsonl": False, "chain paper_ledger.jsonl": False}


def test_corporate_actions_file_missing_or_old_fails(tmp_path):
    import os
    from datetime import date

    from scripts.health import actions_check
    f = tmp_path / "corporate_actions.json"
    assert actions_check(f, date.today())[1] is False
    f.write_text("{}")
    assert actions_check(f, date.today())[1] is True
    os.utime(f, (0, 0))
    assert actions_check(f, date.today())[1] is False


def test_low_disk_warns_above_the_floor_and_fails_below_it(tmp_path):
    from nifty_analyser.ops import disk
    from scripts.health import disk_check
    low = disk.warning(tmp_path, free=lambda _: disk.MIN_FREE_GB + 2)
    assert disk_check(None, low)[1] is None and "will not start" in low
    assert disk_check(None, disk.warning(tmp_path, free=lambda _: 100.0))[1] is True
    assert disk_check("3.5 GB free, need 5 GB", low)[1] is False
