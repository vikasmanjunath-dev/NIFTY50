"""What each daily refresh did (data/processed/refresh_runs.jsonl) and which trading days the forward record is missing."""
import json
from pathlib import Path

import numpy as np


def append_run(path, started: str, finished: str, ok: bool, failed: list[str], seconds: dict | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        run = {"started": started, "finished": finished, "ok": ok, "failed": failed}
        f.write(json.dumps(run if seconds is None else {**run, "seconds": seconds}) + "\n")


def recent_runs(path, n: int = 7) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    runs = []
    for line in path.read_text(errors="replace").splitlines():
        try:
            runs.append(json.loads(line))
        except json.JSONDecodeError:
            pass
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
