"""How many times the app was opened each day, for the usage target (T-281). A date and a number, nothing about what was
looked at. The file stays in data/processed; delete it at any time."""
from __future__ import annotations

import json
import os
from pathlib import Path

KEEP_DAYS = 400


def read(path: Path) -> dict[str, int]:
    try:
        data = json.loads(Path(path).read_text())
        return {str(k): int(v) for k, v in data.items()}
    except (OSError, ValueError, AttributeError):
        return {}


def count(path: Path, day: str) -> None:
    data = read(path)
    data[day] = data.get(day, 0) + 1
    tmp = Path(path).with_suffix(".tmp")
    tmp.write_text(json.dumps({k: data[k] for k in sorted(data)[-KEEP_DAYS:]}))
    os.replace(tmp, path)
