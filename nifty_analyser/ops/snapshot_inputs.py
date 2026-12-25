"""Keep the exact inputs of each forecast date so it can be replayed (T-259).

A table is split by calendar month and each part is stored once under its content hash, so a day adds only the parts that
changed. The row order is kept beside it, because a model fit can depend on it."""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

TIME_COLUMNS = ("event_time", "available_time")


def _put(folder: Path, data: bytes) -> str:
    name = hashlib.sha256(data).hexdigest()[:24]
    path = folder / "parts" / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
    return name


def _parquet(frame: pd.DataFrame) -> bytes:
    out = io.BytesIO()
    frame.to_parquet(out, index=False, compression="zstd")
    return out.getvalue()


def _table(folder: Path, df: pd.DataFrame) -> dict:
    column = next((c for c in TIME_COLUMNS if c in df.columns), None)
    month = (df[column].dt.year * 100 + df[column].dt.month).fillna(0).to_numpy() if column else np.zeros(len(df))
    parts, order = [], []
    for m in np.unique(month) if len(df) else [0]:       # an empty table keeps one empty part, so its columns survive
        positions = np.flatnonzero(month == m)
        parts.append(_put(folder, _parquet(df.iloc[positions])))
        order.append(positions)
    raw = io.BytesIO()
    where = np.concatenate(order) if order else np.array([], int)
    np.savez_compressed(raw, step=np.diff(where, prepend=0).astype(np.int32))
    return {"parts": parts, "order": _put(folder, raw.getvalue())}


def save(folder: Path, date: str, tables: dict[str, pd.DataFrame | None], extras: dict) -> Path:
    """Write the manifest for `date`. The first save of a date stays: it is what the recorded forecast saw."""
    path = Path(folder) / f"{date}.json"
    if path.exists():
        return path
    manifest = {"date": date, "tables": {k: None if v is None else _table(Path(folder), v) for k, v in tables.items()}, "extras": extras}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(manifest))
    os.replace(tmp, path)
    return path


def load(folder: Path, date: str) -> tuple[dict[str, pd.DataFrame | None], dict]:
    folder = Path(folder)
    manifest = json.loads((folder / f"{date}.json").read_text())

    def read(name: str) -> bytes:
        data = (folder / "parts" / name).read_bytes()
        if hashlib.sha256(data).hexdigest()[:24] != name:
            raise ValueError(f"snapshot part {name} has changed on disk")
        return data

    tables = {}
    for key, entry in manifest["tables"].items():
        if entry is None:
            tables[key] = None
            continue
        frame = pd.concat([pd.read_parquet(io.BytesIO(read(p))) for p in entry["parts"]], ignore_index=True)
        where = np.cumsum(np.load(io.BytesIO(read(entry["order"])))["step"])
        tables[key] = frame.iloc[np.argsort(where, kind="stable")].reset_index(drop=True)
    return tables, manifest["extras"]
