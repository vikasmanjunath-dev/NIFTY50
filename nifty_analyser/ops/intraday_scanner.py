"""Scanner over the latest intraday states (T-190, KR8.3): filters on any column, sort, paging, saved scans, CSV. Read-only, descriptive (R-18).

A scan is a list of conditions [column, op, value] with op in >, >=, <, <=, ==, !=, in. Unknown columns or ops raise ValueError (the API turns that
into a 4xx). Saved scans are small JSON files in a local folder; names are restricted so a name can never leave that folder."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from nifty_analyser.ops.web import _csv

OPS = {">": lambda s, v: s > v, ">=": lambda s, v: s >= v, "<": lambda s, v: s < v, "<=": lambda s, v: s <= v,
       "==": lambda s, v: s == v, "!=": lambda s, v: s != v, "in": lambda s, v: s.isin(v)}
PAGE = 50
NAME = re.compile(r"^[A-Za-z0-9_-]{1,40}$")


def scan(states: pd.DataFrame, conditions: list, sort: str | None = None, desc: bool = True, page: int = 0, size: int = PAGE) -> dict:
    """-> {'rows': [...], 'total': n_matching, 'page': p, 'pages': k}. A missing value never matches a condition."""
    if page < 0 or size < 1 or size > 500:
        raise ValueError("page must be >= 0 and size 1..500")
    mask = pd.Series(True, index=states.index)
    for cond in conditions:
        col, op, val = cond
        if col not in states.columns:
            raise ValueError(f"unknown column {col!r}")
        if op not in OPS:
            raise ValueError(f"unknown operator {op!r}")
        try:
            mask &= OPS[op](states[col], val).fillna(False).astype(bool)
        except (TypeError, ValueError) as exc:      # e.g. a number column compared with text: a bad request, not a server error
            raise ValueError(f"{col} cannot be compared with {val!r} using {op}") from exc
    hit = states[mask]
    if sort:
        if sort not in states.columns:
            raise ValueError(f"unknown column {sort!r}")
        hit = hit.sort_values(sort, ascending=not desc, na_position="last", kind="stable")
    total = len(hit)
    rows = hit.iloc[page * size:(page + 1) * size].astype(object).where(hit.iloc[page * size:(page + 1) * size].notna(), None).to_dict("records")
    return {"rows": rows, "total": total, "page": page, "pages": -(-total // size)}


def to_csv(result_rows: list[dict]) -> str:
    return _csv(result_rows)


def _path(folder: Path, name: str) -> Path:
    if not NAME.match(name):
        raise ValueError("a scan name is 1-40 letters, digits, - or _")
    return Path(folder) / f"{name}.json"


def save(folder: Path, name: str, conditions: list, sort: str | None = None) -> None:
    p = _path(folder, name)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"conditions": conditions, "sort": sort}))


def load(folder: Path, name: str) -> dict:
    p = _path(folder, name)
    if not p.exists():
        raise ValueError("no such saved scan")
    return json.loads(p.read_text())
