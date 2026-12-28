"""F-408: editing holidays.txt."""
import pytest

from nifty_analyser.ops import holiday_file


def test_add_remove_and_notes_stay(tmp_path):
    path = tmp_path / "holidays.txt"
    assert holiday_file.load(path) == {"dates": []}
