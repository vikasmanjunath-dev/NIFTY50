import pandas as pd

from nifty_analyser.data import intraday_storage as s


def _write(root, interval, month, days):
    folder = root / f"interval={interval}"
    folder.mkdir(parents=True, exist_ok=True)
    t = pd.DatetimeIndex([pd.Timestamp(f"{month}-{d:02d} 09:15", tz="Asia/Kolkata") for d in days])
    pd.DataFrame({"symbol": "AAA", "event_time": t, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1}).to_parquet(folder / f"{month}.parquet", index=False)


def test_plan_lists_but_never_changes_files(tmp_path):
    _write(tmp_path, "1m", "2026-08", [3, 4]); _write(tmp_path, "1m", "2026-10", [1, 2])
    before = sorted(p.name for p in tmp_path.rglob("*.parquet"))
    steps = s.plan(tmp_path, "2026-12-20")
    assert [(x["action"], x["rows_expired"]) for x in steps] == [("drop", 2)]          # August is past 90 days, October is not
    assert sorted(p.name for p in tmp_path.rglob("*.parquet")) == before


def test_a_month_straddling_the_cutoff_is_trimmed_not_dropped(tmp_path):
    _write(tmp_path, "1m", "2026-09", [10, 25])          # cutoff for 2026-12-20 minus 90 days is 2026-09-21
    steps = s.plan(tmp_path, "2026-12-20")
    assert [(x["action"], x["rows_expired"], x["rows"]) for x in steps] == [("trim", 1, 2)]
    s.apply(steps, "2026-12-20")
    kept = pd.read_parquet(tmp_path / "interval=1m" / "2026-09.parquet")
    assert len(kept) == 1 and kept.event_time.iloc[0].day == 25


def test_a_fully_expired_month_is_removed_on_apply(tmp_path):
    _write(tmp_path, "1m", "2026-06", [1, 2])
    s.apply(s.plan(tmp_path, "2026-12-20"), "2026-12-20")
    assert not list(tmp_path.rglob("*.parquet"))


def test_size_report_projects_full_retention(tmp_path):
    _write(tmp_path, "5m", "2026-12", [1, 2])
    r = s.size_report(tmp_path, keep={"5m": 1095})
    one = r["5m"]
    assert one["sessions"] == 2 and one["bytes_per_session"] == round(one["bytes"] / 2)
    assert one["projected_bytes"] == round(one["bytes"] / 2 * 1095 * 250 / 365)
    assert r["within_budget"] is True
