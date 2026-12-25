"""Your own decisions and what you expected, written once and compared later (T-295). Kept on this computer only.

Entries are hash-chained like the forecast ledgers, so a past entry cannot be changed without it showing. The file name
contains "ledger", so the daily backup copies it.

Add:  python3 -m nifty_analyser.ops.decision_journal add "Trimmed IT" "Mix swings less than the Nifty" 20 70
      (the last number, your chance in percent that it comes true, is optional; grading is in ops.journal_grade)
List: python3 -m nifty_analyser.ops.decision_journal list"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.ops.audit import AuditLog

KIND = "decision"
IST = timezone(timedelta(hours=5, minutes=30))
PATH = DATA_PROCESSED_DIR / "journal_ledger.jsonl"


def add(log: AuditLog, decision: str, expectation: str, sessions: int, chance: int | None = None) -> dict:
    """An entry needs what was decided, what you expect, and after how many sessions to look."""
    decision, expectation = decision.strip(), expectation.strip()
    if not decision or not expectation:
        raise ValueError("write both the decision and what you expect")
    if not 1 <= int(sessions) <= 750:
        raise ValueError("the horizon must be 1 to 750 sessions")
    entry = {"decision": decision[:500], "expectation": expectation[:500], "sessions": int(sessions)}
    if chance is not None:
        if not 0 <= int(chance) <= 100:
            raise ValueError("the chance must be 0 to 100 percent")
        entry["chance"] = int(chance) / 100
    return log.append(KIND, entry)


def entries(log: AuditLog) -> list[dict]:
    """Oldest first. Refuses to show a journal whose past has been changed."""
    ok, bad = log.verify()
    if not ok:
        raise ValueError(f"the journal was changed or damaged at entry {bad}")
    return [{"written": str(datetime.fromisoformat(e["ts"]).astimezone(IST).date()), **e["payload"]} for e in log.read() if e["kind"] == KIND]


def main(argv: list[str], path: Path = PATH) -> int:
    try:
        if argv[:1] == ["add"] and len(argv) in (4, 5):
            add(AuditLog(path), argv[1], argv[2], int(argv[3]), int(argv[4]) if len(argv) == 5 else None)
            print("written")
        elif argv[:1] == ["list"]:
            for e in entries(AuditLog(path)):
                print(f"{e['written']}  look after {e['sessions']} sessions\n  did: {e['decision']}\n  expected: {e['expectation']}")
        else:
            print(__doc__)
            return 2
    except ValueError as exc:
        print(exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
