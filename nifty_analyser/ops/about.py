"""What the System page says about this computer: disk use, which data files are there, and which version is running
(F-213 to F-215). Names, sizes and ages only; no file is opened for its contents."""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

from nifty_analyser.ops import disk

# (what it is, which folder, path, the command that makes it)
EXPECTED = (("Nifty 50 forecasts", "processed", "volatility_latest.json", "python3 scripts/forecast_volatility.py"),
            ("Nifty 500 daily bars", "processed", "bars500.parquet", "python3 scripts/build_bars500.py"),
            ("Nifty 500 pages", "processed", "m500_days.parquet", "python3 scripts/build_m500.py"),
            ("Nifty 500 forecasts", "processed", "m500_forecast.json", "python3 scripts/forecast_500.py"),
            ("Numbers on a mix", "processed", "quant.json", "python3 scripts/build_quant.py"),
            ("Company announcements", "raw", "announcements_nifty50.parquet", "python3 scripts/refresh_announcements.py"),
            ("Corporate actions", "raw", "corporate_actions.json", "python3 scripts/fetch_corporate_actions.py"),
            ("Symbol changes", "raw", "symbol_changes.csv", "python3 scripts/fetch_corporate_actions.py"),
            ("Listed companies", "raw", "equity_list.csv", "python3 scripts/fetch_index_lists.py"),
            ("Exchange-traded funds", "raw", "etf_list.csv", "python3 scripts/fetch_index_lists.py"))


def data_check(raw: Path, processed: Path, now: datetime | None = None) -> dict:
    now = now or datetime.now()
    rows = []
    for name, folder, file, command in EXPECTED:
        path = (raw if folder == "raw" else processed) / file
        present = path.exists()
        rows.append({"name": name, "file": f"data/{folder}/{file}", "present": present, "command": command,
                     "age_days": max(0, (now - datetime.fromtimestamp(path.stat().st_mtime)).days) if present else None})
    return {"files": rows}


def disk_use(data: Path) -> dict:
    """GB under each folder of the data directory, and what is free on that disk."""
    folders = [(child.name, sum(disk.sizes(child).values())) for child in (sorted(data.iterdir()) if data.exists() else []) if child.is_dir()]
    return {"free_gb": round(disk.free_gb(data if data.exists() else data.parent), 1), "min_gb": disk.MIN_FREE_GB, "warn_gb": disk.WARN_FREE_GB,
            "folders": [[name, round(size / 1e9, 2)] for name, size in folders]}


def version(web: Path, processed: Path) -> dict:
    """Code, cached-page and data versions, for a bug report. Anything that cannot be read is "unknown"."""
    try:
        code = subprocess.run(["git", "-C", str(web), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        code = ""
    try:
        cache = re.search(r'CACHE = "([^"]+)"', (web / "sw.js").read_text())[1]
    except (OSError, TypeError):
        cache = ""
    try:
        data = max(block["data_date"] for block in json.loads((processed / "volatility_latest.json").read_text()).values())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        data = ""
    return {"code": code or "unknown", "pages": cache or "unknown", "data_date": data or "unknown"}
