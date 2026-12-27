"""Scanner over the latest intraday states (T-190, KR8.3): filters on any column, sort, paging, saved scans, CSV. Read-only, descriptive (R-18).

A scan is a list of conditions [column, op, value] with op in >, >=, <, <=, ==, !=, in (which takes a list). A missing value matches no operator,
!= included. Anything malformed raises ValueError (the API turns that into a 4xx). Saved scans are small JSON files in a local folder; names are restricted so a name can never leave that folder."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pandas as pd

from nifty_analyser.ops.web import _csv

OPS = {">": lambda s, v: s > v, ">=": lambda s, v: s >= v, "<": lambda s, v: s < v, "<=": lambda s, v: s <= v,
       "==": lambda s, v: s == v, "!=": lambda s, v: s != v, "in": lambda s, v: s.isin(v)}
PAGE = 50
NAME = re.compile(r"^[A-Za-z0-9_-]{1,40}\Z")


def _condition(states: pd.DataFrame, cond) -> pd.Series:
    if not isinstance(cond, (list, tuple)) or len(cond) != 3:
        raise ValueError("a condition is [column, operator, value]")
    col, op, val = cond
    if not isinstance(col, str) or col not in states.columns:
        raise ValueError(f"unknown column {col!r}")
    if not isinstance(op, str) or op not in OPS:
        raise ValueError(f"unknown operator {op!r}")
    if op == "in" and not isinstance(val, (list, tuple, set)):
        raise ValueError("'in' takes a list of values")
    if op != "in" and (val is None or isinstance(val, (list, tuple, set, dict))):
        raise ValueError(f"{op} takes one value")
    try:
        return OPS[op](states[col], val).fillna(False).astype(bool) & states[col].notna()
    except (TypeError, ValueError) as exc:      # e.g. a number column compared with text: a bad request, not a server error
        raise ValueError(f"{col} cannot be compared with {val!r} using {op}") from exc


def scan(states: pd.DataFrame, conditions: list, sort: str | None = None, desc: bool = True, page: int = 0, size: int = PAGE) -> dict:
    """-> {'rows': [...], 'total': n_matching, 'page': p, 'pages': k}. A missing value never matches a condition."""
    if not all(isinstance(n, int) for n in (page, size)) or page < 0 or size < 1 or size > 500:
        raise ValueError("page must be >= 0 and size 1..500")
    if not isinstance(conditions, (list, tuple)):
        raise ValueError("conditions must be a list")
    mask = pd.Series(True, index=states.index)
    for cond in conditions:
        mask &= _condition(states, cond)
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
    if not isinstance(conditions, list) or not all(isinstance(c, (list, tuple)) and len(c) == 3 for c in conditions):
        raise ValueError("conditions must be a list of [column, operator, value]")
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps({"conditions": conditions, "sort": sort}, allow_nan=False))
    os.replace(tmp, p)


def load(folder: Path, name: str) -> dict:
    p = _path(folder, name)
    if not p.exists():
        raise ValueError("no such saved scan")
    try:
        spec = json.loads(p.read_text())
    except (OSError, ValueError) as exc:
        raise ValueError(f"saved scan {name} cannot be read") from exc
    if not isinstance(spec, dict) or not isinstance(spec.get("conditions"), list):
        raise ValueError(f"saved scan {name} has no list of conditions")
    return spec
