"""Debug pass: a later good price attempt clears the earlier failure; a crash and a full disk are reported; a half-written ledger line is taken back."""
import os
import subprocess

import pytest

from nifty_analyser.ops import audit
from tests.refresh_script import load


def test_bars_attempt_that_later_works_is_not_left_failed(monkeypatch):
    script, calls = load(), []

    def fake(cmd, **_):
        calls.append(cmd[1])
        if len(calls) == 1:
            raise subprocess.CalledProcessError(1, cmd)

    class Stop(Exception):
        pass

    def stop():
        raise Stop

    monkeypatch.setattr(script.subprocess, "run", fake)
    monkeypatch.setattr(script.time, "sleep", lambda s: None)
    coverage = iter([0.5, 1.0])
    monkeypatch.setattr(script, "newest_day_coverage", lambda: next(coverage))
    monkeypatch.setattr(script, "refresh_macro", lambda *a: stop())
    with pytest.raises(Stop):
        script.main()
    assert len(calls) == 2 and script.failed == [] and script.failed_calls == {}


@pytest.mark.parametrize("log_fails", [False, True])
def test_crash_is_named_in_log_and_notification(monkeypatch, tmp_path, log_fails):
    script, told, logged = load(), [], []

    def boom():
        raise KeyError("col")

    def append(*a):
        if log_fails:
            raise OSError(28, "No space left on device")
        logged.append(a[4])

    monkeypatch.setattr(script, "DATA_PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(script, "disk_problem", lambda root: None)
    monkeypatch.setattr(script, "keep_awake", lambda pid: None)
    monkeypatch.setattr(script, "forecast_due", lambda *a: False)
    monkeypatch.setattr(script, "append_run", append)
    monkeypatch.setattr(script, "budget_report", lambda p: {"runs": 0})
    monkeypatch.setattr(script, "notify", told.append)
    monkeypatch.setattr(script, "main", boom)
    with pytest.raises(KeyError):
        script.cli()
    assert "refresh crashed: KeyError" in told[0]
    assert log_fails or "refresh crashed: KeyError" in logged[0][0]


def test_ledger_write_cut_short_leaves_the_chain_whole(monkeypatch, tmp_path):
    log = audit.AuditLog(tmp_path / "l.jsonl")
    log.append("k", {"a": 1})
    before = log.path.read_bytes()
    real, calls = os.write, []

    def full_disk(fd, data):
        calls.append(1)
        if len(calls) == 1:
            return real(fd, data[:20])
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(audit.os, "write", full_disk)
    with pytest.raises(OSError):
        log.append("k", {"a": 2})
    monkeypatch.setattr(audit.os, "write", real)
    assert log.path.read_bytes() == before
    assert log.append("k", {"a": 3})["seq"] == 2 and log.verify() == (True, None)
