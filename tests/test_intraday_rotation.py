"""T-319: 1-minute bars kept 90 days, 5- and 15-minute 3 years. Nothing is deleted unless asked. Temporary folders only."""
import sys
from pathlib import Path

import pandas as pd

from nifty_analyser.data import intraday_storage as s

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_intraday_storage import main

TODAY = "2026-12-20"


def _write(root, interval, *stamps):
    folder = root / f"interval={interval}"
    folder.mkdir(parents=True, exist_ok=True)
    t = pd.DatetimeIndex([pd.Timestamp(x, tz="Asia/Kolkata") for x in stamps])
    path = folder / f"{stamps[0][:7]}.parquet"
    pd.DataFrame({"symbol": "AAA", "event_time": t, "close": 1.0}).to_parquet(path, index=False)
    return path


def _bytes(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_each_interval_has_its_own_retention(tmp_path):
    for interval in ("1m", "5m", "15m"):
        _write(tmp_path, interval, "2026-06-01 09:15")          # half a year old
        _write(tmp_path, interval, "2023-06-01 09:15")          # three and a half years old
    steps = s.plan(tmp_path, TODAY)
    assert sorted((x["interval"], Path(x["file"]).stem) for x in steps) == [("15m", "2023-06"), ("1m", "2023-06"), ("1m", "2026-06"), ("5m", "2023-06")]


def test_a_bar_exactly_at_the_cutoff_is_kept(tmp_path):
    path = _write(tmp_path, "1m", "2026-09-20 23:59", "2026-09-21 00:00")     # 90 days before 20 December is 21 September
    s.apply(s.plan(tmp_path, TODAY), TODAY)
    assert list(pd.read_parquet(path).event_time.dt.day) == [21]


def test_a_date_with_a_time_zone_gives_the_same_result(tmp_path):
    path = _write(tmp_path, "1m", "2026-09-10 09:15", "2026-09-25 09:15")
    today = pd.Timestamp(TODAY, tz="Asia/Kolkata")
    s.apply(s.plan(tmp_path, today), today)
    assert len(pd.read_parquet(path)) == 1 and not list(tmp_path.rglob("*.tmp"))


def test_the_script_changes_nothing_without_apply(tmp_path, capsys):
    root, out = tmp_path / "bars", tmp_path / "report.json"
    _write(root, "1m", "2026-06-01 09:15")
    _write(root, "5m", "2026-12-01 09:15")
    before = _bytes(root)
    assert main([], root=root, out=out, today=TODAY) == 0
    said = capsys.readouterr().out
    assert _bytes(root) == before and "dry run: nothing changed" in said and "1 files would be trimmed or dropped, 1 bars removed" in said
    assert main(["--apply"], root=root, out=out, today=TODAY) == 0
    assert list(_bytes(root)) == ["interval=5m/2026-12.parquet"]


def test_the_daily_refresh_runs_rotation_as_a_report_only():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "scripts" / "daily_refresh.py").read_text()
    assert '("check_intraday_storage.py", [], 300)' in src and "--apply" not in src.replace("so --apply stays", "")
