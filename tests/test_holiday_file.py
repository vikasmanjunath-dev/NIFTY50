"""F-408: editing holidays.txt."""
import pytest

from nifty_analyser.ops import holiday_file


def test_add_remove_and_notes_stay(tmp_path):
    path = tmp_path / "holidays.txt"
    assert holiday_file.load(path) == {"dates": []}
    path.write_text("# NSE 2026\n2026-12-25  # Christmas\n2026-10-02\n")
    assert holiday_file.save(["2026-12-25", "2027-01-26"], path) == {"dates": ["2026-12-25", "2027-01-26"]}
    assert path.read_text() == "# NSE 2026\n2026-12-25  # Christmas\n2027-01-26\n"


