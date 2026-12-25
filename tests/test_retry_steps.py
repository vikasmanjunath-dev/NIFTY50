"""A failed step is tried once more, and the run ends clean if it then works (T-246)."""
import subprocess

from tests.refresh_script import load


def _script(monkeypatch, failures: int):
    script, calls = load(), []

    def fake(cmd, **_):
        calls.append(cmd[1].rsplit("/", 1)[-1])
        if len(calls) <= failures:
            raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(script.subprocess, "run", fake)
    monkeypatch.setattr(script.time, "sleep", lambda s: None)
    return script, calls


def _fail_once(script):
    try:
        script.run("build_m500.py", timeout=10, optional=True)
    except subprocess.CalledProcessError:
        pass


def test_failing_once_ends_ok(monkeypatch):
    script, calls = _script(monkeypatch, 1)
    _fail_once(script)
    script.retry_failed()
    assert script.failed == [] and calls == ["build_m500.py"] * 2


def test_failing_twice_is_listed_once(monkeypatch):
    script, calls = _script(monkeypatch, 2)
    _fail_once(script)
    script.retry_failed()
    assert script.failed == ["build_m500.py"] and len(calls) == 2
