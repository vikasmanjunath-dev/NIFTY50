"""The forecast is recorded before slow side inputs, and optional steps stop at the deadline (T-247)."""
import subprocess

from tests.refresh_script import load


def _run_with_clock(monkeypatch, tmp_path, hang: dict):
    """A fake clock: each named script takes `hang` seconds; a step past its timeout is cut off there."""
    script, now, ran = load(), [0.0], []

    def fake(cmd, timeout=None, **_):
        name = cmd[1].rsplit("/", 1)[-1]
        ran.append((name, now[0]))
        took = hang.get(name, 1)
        now[0] += min(took, timeout or took)
        if timeout and took > timeout:
            raise subprocess.TimeoutExpired(cmd, timeout)

    monkeypatch.setattr(script.subprocess, "run", fake)
    monkeypatch.setattr(script.time, "time", lambda: now[0])
    monkeypatch.setattr(script.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    monkeypatch.setattr(script, "started_at", 0.0)
    monkeypatch.setattr(script, "newest_day_coverage", lambda: 0.5)
    monkeypatch.setattr(script, "refresh_macro", lambda *a: [])
    monkeypatch.setattr(script, "load_universe_bars", lambda: (_ for _ in ()).throw(RuntimeError("no store in tests")))
    monkeypatch.setattr(script, "DATA_PROCESSED_DIR", tmp_path)
    script.main()
    return script, ran


def test_hanging_prices_still_give_a_forecast_within_twenty_minutes(monkeypatch, tmp_path):
    _, ran = _run_with_clock(monkeypatch, tmp_path, {"backfill_bars.py": 10**6})
    order = [n for n, _ in ran]
    assert dict(ran)["forecast_volatility.py"] <= 20 * 60
    assert order.index("forecast_volatility.py") < order.index("backfill_fii_dii.py")


def test_every_forecast_input_is_refreshed_before_the_forecast(monkeypatch, tmp_path):
    """vol_forecast.load_inputs reads prices, India VIX, meeting dates and filings; a later refresh would give the model stale inputs."""
    _, ran = _run_with_clock(monkeypatch, tmp_path, {})
    order = [n for n, _ in ran]
    for step in ("backfill_bars.py", "backfill_board_meetings.py", "refresh_announcements.py"):
        assert order.index(step) < order.index("forecast_volatility.py"), step


def test_optional_steps_are_skipped_after_the_deadline(monkeypatch, tmp_path):
    script, ran = _run_with_clock(monkeypatch, tmp_path, {"backfill_delivery.py": 10**6, "backfill_fii_dii.py": 10**6,
                                                          "refresh_fundamentals.py": 10**6, "refresh_announcements.py": 10**6,
                                                          "backfill_bhav500.py": 10**6, "build_bars500.py": 10**6, "forecast_500.py": 10**6,
                                                          "backfill_meetings500.py": 10**6, "fetch_corporate_actions.py": 10**6,
                                                          "refresh_filings500.py": 10**6, "build_m500.py": 10**6})
    assert any(f.startswith("skipped after deadline:") for f in script.failed)
    assert all(at <= script.DEADLINE_S for n, at in ran if n != "backup_ledgers.py")
