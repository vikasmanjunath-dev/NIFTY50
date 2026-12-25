"""Entries are appended, incomplete ones refused, and a changed past entry is detected (T-295)."""
import fnmatch

import pytest

from nifty_analyser.ops import decision_journal as j
from nifty_analyser.ops.audit import AuditLog


def test_write_and_read_back(tmp_path, capsys):
    path = tmp_path / "journal_ledger.jsonl"
    assert j.main(["add", "Trimmed IT", "Smaller swings", "20"], path) == 0 and j.main(["list"], path) == 0
    assert "expected: Smaller swings" in capsys.readouterr().out
    assert j.entries(AuditLog(path))[0]["sessions"] == 20
    assert fnmatch.fnmatch(j.PATH.name, "*ledger*.jsonl")


def test_incomplete_entries_are_refused(tmp_path):
    log = AuditLog(tmp_path / "journal_ledger.jsonl")
    for bad in (("", "x", 5), ("x", " ", 5), ("x", "y", 0), ("x", "y", 9999)):
        with pytest.raises(ValueError):
            j.add(log, *bad)
    assert log.read() == []
    assert j.main(["add", "x", "y", "soon"], log.path) == 1 and j.main([], log.path) == 2


def test_an_edited_past_entry_is_detected(tmp_path):
    path = tmp_path / "journal_ledger.jsonl"
    j.add(AuditLog(path), "Bought more", "It will be calmer", 5)
    path.write_text(path.read_text().replace("calmer", "busier"))
    with pytest.raises(ValueError, match="changed or damaged"):
        j.entries(AuditLog(path))
