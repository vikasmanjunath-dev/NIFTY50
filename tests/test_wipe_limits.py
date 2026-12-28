"""Limits name the stocks the owner cares about, so the wipe removes them too (F-602)."""
from nifty_analyser.ops import wipe as w


def test_limits_and_their_copies_go_holidays_stay(tmp_path):
    processed, copy = tmp_path / "processed", tmp_path / "backups" / "nifty-ledgers-1"
    for folder in (processed, copy):
        folder.mkdir(parents=True)
        for name in ("thresholds.json", "thresholds_state.json", "holidays.txt"):
            (folder / name).write_text("[]")
    (processed / "backup_dir.txt").write_text(str(copy.parent))
    assert w.wipe(processed)["removed"] == 4
    assert not list(tmp_path.rglob("thresholds*")) and len(list(tmp_path.rglob("holidays.txt"))) == 2
