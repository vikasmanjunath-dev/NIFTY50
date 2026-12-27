import importlib.util
from datetime import date, datetime
from pathlib import Path

import numpy as np

from nifty_analyser.documents import nli

spec = importlib.util.spec_from_file_location("daily_refresh", Path(__file__).resolve().parents[1] / "scripts" / "daily_refresh.py")
daily = importlib.util.module_from_spec(spec)
spec.loader.exec_module(daily)


def test_a_listed_holiday_stops_the_false_no_forecast_notice(tmp_path):
    friday_morning = datetime(2026, 12, 26, 8)          # Friday the 25th was a holiday; the last forecast is Thursday's
    assert daily.forecast_due(friday_morning, "2026-12-24")
    (tmp_path / "holidays.txt").write_text("2026-12-25  # Christmas\nnot a date\n")
    closed = daily.holidays(tmp_path / "holidays.txt")
    assert closed == {date(2026, 12, 25)} and not daily.forecast_due(friday_morning, "2026-12-24", closed)
    assert daily.holidays(tmp_path / "absent.txt") == frozenset()


def test_a_long_premise_is_read_in_pieces_and_each_claim_takes_its_own_piece():
    premise = "On 2026-12-01: Profit rose. On 2026-12-02: A dividend was declared. On 2026-12-03: A director resigned."
    pieces = nli.parts(premise, lambda t: len(t.split()), 8)
    assert len(pieces) == 3 and " ".join(pieces) == premise
    runs = np.array([[[0.9, 0.1, 0.0], [0.0, 1.0, 0.0]], [[0.0, 1.0, 0.0], [0.0, 0.2, 0.8]]])
    assert nli.most_relevant(runs).tolist() == [[0.9, 0.1, 0.0], [0.0, 0.2, 0.8]]


def test_a_missing_data_file_is_named_without_a_traceback(capsys):
    from nifty_analyser.cli import explain_missing

    explain_missing(FileNotFoundError, FileNotFoundError(2, "No such file", "data/x.parquet"), None)
    said = capsys.readouterr().err
    assert "Missing file: data/x.parquet" in said and "Traceback" not in said
