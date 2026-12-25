"""Opens are counted per day in one local file that can be deleted, and it is never published (T-281)."""
from pathlib import Path

from nifty_analyser.ops.usage import KEEP_DAYS, count, read

ROOT = Path(__file__).resolve().parents[1]


def test_counts_per_day_survives_damage_and_deletion(tmp_path):
    path = tmp_path / "usage.json"
    for day in ("2030-01-01", "2030-01-01", "2030-01-02"):
        count(path, day)
    assert read(path) == {"2030-01-01": 2, "2030-01-02": 1}
    path.write_text("torn{")
    count(path, "2030-01-03")
    assert read(path) == {"2030-01-03": 1}
    path.unlink()
    assert read(path) == {}


def test_old_days_are_dropped(tmp_path):
    path = tmp_path / "usage.json"
    for i in range(KEEP_DAYS + 5):
        count(path, f"{2000 + i // 300}-{i % 300:04d}")
    assert len(read(path)) == KEEP_DAYS


def test_the_published_copy_never_reads_the_count():
    assert "usage.json" not in (ROOT / "scripts" / "export_static.py").read_text()
