"""Health names the two things that made the evening run slow: battery power and a long run (T-244, D-029)."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("health", Path(__file__).resolve().parents[1] / "scripts" / "health.py")
health = importlib.util.module_from_spec(spec)
spec.loader.exec_module(health)


def test_power_source():
    assert health.power_check("Now drawing from 'AC Power'")[1]
    assert not health.power_check("Now drawing from 'Battery Power'")[1]
    assert health.power_check("")[1]          # not a Mac: nothing to say


def test_long_runs_are_flagged():
    run = {"started": "2026-12-24T19:13:00", "finished": "2026-12-25T12:44:00"}
    name, ok, detail = health.duration_check([run])
    assert not ok and "1051 min" in detail and "asleep" in detail
    assert health.duration_check([{"started": "2026-12-23T21:09:00", "finished": "2026-12-23T21:28:00"}])[1]
    assert health.duration_check([])[1]
