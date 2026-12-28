"""What each daily refresh did (data/processed/refresh_runs.jsonl) and which trading days the forward record is missing."""
import json
from datetime import datetime
from pathlib import Path

import numpy as np

RUNS_NEEDED = 10           # weekday runs before a p95 is called established (KR6.2)
BUDGET_MIN = 45            # KR10.3


def append_run(path, started: str, finished: str, ok: bool, failed: list[str], seconds: dict | None = None, asleep_s: int | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    torn = path.exists() and path.stat().st_size and not path.read_bytes().endswith(b"\n")
    with path.open("a") as f:
        if torn:
            f.write("\n")          # a run cut off mid-write must not take this one with it
        run = {"started": started, "finished": finished, "ok": ok, "failed": failed}
        if seconds is not None:
            run["seconds"] = seconds
        if asleep_s is not None:
            run["asleep_s"] = asleep_s
        f.write(json.dumps(run) + "\n")


def recent_runs(path, n: int = 7) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    runs = []
    for line in path.read_text(errors="replace").splitlines():
        try:
            run = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(run, dict):
            runs.append(run)
    return runs[-n:][::-1]


def missed_days(trading_days: list[str], recorded: set[str]) -> list[str]:
    """Trading days after the first record with no forecast saved. The latest day is not yet due."""
    if not recorded:
        return []
    return [d for d in sorted(trading_days)[:-1] if d >= min(recorded) and d not in recorded]


def step_p95(path, runs: int = 10) -> dict[str, float]:
    """95th percentile of each step's seconds over the last `runs` runs that recorded them, slowest first (T-215)."""
    seen: dict[str, list[float]] = {}
    for run in [r for r in recent_runs(path, 10_000) if r.get("seconds")][:runs]:     # recent_runs is newest first
        for step, s in run["seconds"].items():
            seen.setdefault(step, []).append(float(s))
    return dict(sorted(((k, round(float(np.percentile(v, 95)), 1)) for k, v in seen.items()), key=lambda kv: -kv[1]))


def weekday_runs(path, runs: int = RUNS_NEEDED) -> list[dict]:
    """The newest `runs` weekdays that have a timed run, one run each: the longest of that day, so that a quick re-run from a
    warm cache cannot stand in for the full one. Weekend runs and runs refused before any step ran are left out."""
    by_day: dict[str, dict] = {}
    for run in recent_runs(path, 10_000):
        if not run.get("seconds"):
            continue
        day = datetime.fromisoformat(run["started"]).date()
        if day.weekday() < 5 and (str(day) not in by_day or _minutes(run) > _minutes(by_day[str(day)])):
            by_day[str(day)] = run
    return [by_day[d] for d in sorted(by_day, reverse=True)[:runs]]


def _minutes(run: dict) -> float:
    """Wall-clock time of the whole run, time asleep included."""
    return (datetime.fromisoformat(run["finished"]) - datetime.fromisoformat(run["started"])).total_seconds() / 60


def budget_report(path, runs: int = RUNS_NEEDED) -> dict:
    """p95 of the whole run and of each step over `runs` weekday runs (T-248, T-307). With fewer runs than that nothing is judged:
    `established` is False and `within_budget` is None. A step a run did not reach has no time for that run."""
    timed = weekday_runs(path, runs)
    seen: dict[str, list[float]] = {}
    for run in timed:
        for step, s in run["seconds"].items():
            seen.setdefault(step, []).append(float(s))
    steps = dict(sorted(((k, round(float(np.percentile(v, 95)), 1)) for k, v in seen.items()), key=lambda kv: -kv[1]))
    total = round(float(np.percentile([_minutes(r) for r in timed], 95)), 1) if timed else None
    done = len(timed) >= runs
    return {"runs": len(timed), "needed": runs, "established": done, "total_p95_min": total, "budget_min": BUDGET_MIN,
            "within_budget": total <= BUDGET_MIN if done else None, "steps_p95": steps, "slowest": list(steps)[:2]}


def budget_text(report: dict) -> str:
    if not report["runs"]:
        return "run time: no timed weekday run yet, p95 not established"
    head = (f"run time p95 {report['total_p95_min']:.0f} min over {report['runs']} weekday runs (limit {report['budget_min']})"
            if report["established"] else f"run time: p95 not established, {report['runs']} of {report['needed']} timed weekday runs")
    steps = ", ".join(f"{k} {v:.0f}" for k, v in list(report["steps_p95"].items())[:5])
    return f"{head}; slowest steps, p95 seconds{'' if report['established'] else ' so far'}: {steps}"


if __name__ == "__main__":
    from nifty_analyser.config import DATA_PROCESSED_DIR

    result = budget_report(DATA_PROCESSED_DIR / "refresh_runs.jsonl")
    print(budget_text(result))
    print(json.dumps(result, indent=1))
