"""B-302: a date with no stored bars is refused with a sentence, and the stored replay report is left alone."""
import pandas as pd
import pytest

from scripts import replay_day


@pytest.mark.parametrize("day", ["2026-13-45", "2026-12-27", "yesterday"])
def test_date_without_bars_writes_nothing(day, monkeypatch, tmp_path, capsys):
    bars = pd.DataFrame({"event_time": pd.to_datetime(["2026-12-18 09:15+05:30"])})
    monkeypatch.setattr(replay_day, "load_stored", lambda _: bars)
    monkeypatch.setattr(replay_day, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["replay_day.py", day])
    assert replay_day.main() == 2
    assert "2026-12-18" in capsys.readouterr().out and not list(tmp_path.iterdir())
