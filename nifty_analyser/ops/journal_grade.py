"""Mark your own expectations once their time has passed, and see how your stated chances held up (T-296).

You are the judge: the expectation is your own words. A mark is added to the same hash chain as the entry, only
after the entry's horizon, and the first mark stands.

Due:   python3 -m nifty_analyser.ops.journal_grade due
Mark:  python3 -m nifty_analyser.ops.journal_grade mark 3 yes
Score: python3 -m nifty_analyser.ops.journal_grade score"""
from __future__ import annotations

import sys
from pathlib import Path

from nifty_analyser.ops import decision_journal as journal
from nifty_analyser.ops.audit import AuditLog

KIND = "grade"
BUCKETS = ((0.0, 0.4, "under 40%"), (0.4, 0.7, "40% to 69%"), (0.7, 1.01, "70% and over"))
FEW = 20        # below this many marked entries, a share says little


def status(log: AuditLog, days: list[str]) -> list[dict]:
    """Every entry with its number, whether its sessions have passed, and its mark. `days`: sorted session dates."""
    entries = journal.entries(log)          # refuses a changed journal
    marks: dict[int, bool] = {}
    for e in log.read():
        if e["kind"] == KIND:
            marks.setdefault(e["payload"]["entry"], e["payload"]["came_true"])
    return [{**e, "number": n, "due": sum(d > e["written"] for d in days) >= e["sessions"], "came_true": marks.get(n)}
            for n, e in enumerate(entries, 1)]


def mark(log: AuditLog, days: list[str], number: int, came_true: bool) -> None:
    found = next((e for e in status(log, days) if e["number"] == number), None)
    if found is None:
        raise ValueError(f"there is no entry {number}")
    if not found["due"]:
        raise ValueError(f"entry {number} is not due: it needs {found['sessions']} sessions after {found['written']}")
    if found["came_true"] is not None:
        raise ValueError(f"entry {number} is already marked")
    log.append(KIND, {"entry": number, "came_true": bool(came_true)})


def score(rows: list[dict]) -> dict:
    """`rows` from `status`. Brier score: mean squared gap between your chance and what happened; 0 is perfect,
    0.25 is what always saying 50% earns."""
    done = [r for r in rows if r["came_true"] is not None]
    told = [r for r in done if "chance" in r]
    buckets = []
    for low, high, label in BUCKETS:
        inside = [r for r in told if low <= r["chance"] < high]
        if inside:
            buckets.append({"said": label, "n": len(inside), "mean_chance": sum(r["chance"] for r in inside) / len(inside),
                            "came_true": sum(r["came_true"] for r in inside) / len(inside)})
    return {"marked": len(done), "waiting": sum(r["due"] and r["came_true"] is None for r in rows),
            "share_true": sum(r["came_true"] for r in done) / len(done) if done else None,
            "with_chance": len(told), "brier": sum((r["chance"] - r["came_true"]) ** 2 for r in told) / len(told) if told else None,
            "buckets": buckets, "too_few": len(done) < FEW}


def session_days() -> list[str]:
    from nifty_analyser.data.store import load_universe_bars
    return sorted(str(d.date()) for d in load_universe_bars().event_time.unique())


def main(argv: list[str], path: Path = journal.PATH, days: list[str] | None = None) -> int:
    try:
        if argv not in (["due"], ["score"]) and not (argv[:1] == ["mark"] and len(argv) == 3 and argv[2] in ("yes", "no")):
            print(__doc__)
            return 2
        days, log = session_days() if days is None else days, AuditLog(path)
        if argv[0] == "mark":
            mark(log, days, int(argv[1]), argv[2] == "yes")
            print("marked")
        elif argv[0] == "due":
            for r in status(log, days):
                if r["due"] and r["came_true"] is None:
                    print(f"{r['number']}. {r['written']}  expected: {r['expectation']}  (did: {r['decision']})")
        else:
            s = score(status(log, days))
            print(f"marked {s['marked']}, waiting to be marked {s['waiting']}")
            if s["share_true"] is not None:
                print(f"came true: {s['share_true']:.0%}" + (f"  (fewer than {FEW} marked: read with care)" if s["too_few"] else ""))
            if s["brier"] is not None:
                print(f"Brier score {s['brier']:.3f} over {s['with_chance']} with a stated chance (0 is perfect; always 50% gives 0.250)")
            for b in s["buckets"]:
                print(f"  said {b['said']:13s} {b['n']} entries, average {b['mean_chance']:.0%}, came true {b['came_true']:.0%}")
    except ValueError as exc:
        print(exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
