"""A synthetic journal gives a known score; marks come only after the horizon and only once (T-296)."""
import pytest

from nifty_analyser.ops import decision_journal as j
from nifty_analyser.ops import journal_grade as g
from nifty_analyser.ops.audit import AuditLog

DAYS = [f"2999-01-{d:02d}" for d in range(1, 11)]      # all after the entries are written


def journal(tmp_path):
    log = AuditLog(tmp_path / "journal_ledger.jsonl")
    for chance in (80, 80, 20, None):
        j.add(log, "did", "expect", 5, chance)
    return log


def test_known_score(tmp_path):
    log = journal(tmp_path)
    for number, came_true in ((1, True), (2, False), (3, False), (4, True)):
        g.mark(log, DAYS, number, came_true)
    s = g.score(g.status(log, DAYS))
    assert s["marked"] == 4 and s["share_true"] == 0.5 and s["with_chance"] == 3 and s["too_few"]
    assert s["brier"] == pytest.approx((0.04 + 0.64 + 0.04) / 3)
    assert [(b["said"], b["n"], b["came_true"]) for b in s["buckets"]] == [("under 40%", 1, 0.0), ("70% and over", 2, 0.5)]
    assert log.verify()[0] and len(j.entries(log)) == 4          # marks are not read as decisions


def test_not_before_the_horizon_and_not_twice(tmp_path):
    log = journal(tmp_path)
    with pytest.raises(ValueError, match="not due"):
        g.mark(log, DAYS[:4], 1, True)
    g.mark(log, DAYS, 1, True)
    with pytest.raises(ValueError, match="already marked"):
        g.mark(log, DAYS, 1, False)
    with pytest.raises(ValueError, match="no entry"):
        g.mark(log, DAYS, 9, True)


def test_command_line(tmp_path, capsys):
    path = journal(tmp_path).path
    assert g.main(["mark", "1", "yes"], path, DAYS) == 0 and g.main(["due"], path, DAYS) == 0 and g.main(["score"], path, DAYS) == 0
    out = capsys.readouterr().out
    assert "came true: 100%" in out and "2. " in out
    assert g.main(["mark", "1", "maybe"], path, DAYS) == 2 and g.main(["mark", "x", "yes"], path, DAYS) == 1
