"""Limits the owner sets on risk and trading measures, with a local notification when one is crossed (T-289). Price and return measures are
refused: this is not a price alert. It fires once per crossing and arms again after the value goes back. It reports the number, never what to do.

data/processed/thresholds.json: [{"id": "NSE:TCS", "measure": "vol_20d", "above": 0.35}, {"id": "INFY", "measure": "relative_volume", "below": 0.5}]
Run after the evening refresh: python3 -m nifty_analyser.ops.thresholds"""
from __future__ import annotations

import json
import math
from pathlib import Path

from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.data.timestamps import write_text_atomic
from nifty_analyser.ops.notify import notify

MEASURES = {"vol_20d": "20-day volatility", "vol_66d": "66-day volatility", "vol_percentile": "volatility percentile",
            "relative_volume": "relative volume", "traded_value": "traded value"}


def check_rules(rules) -> list[dict]:
    """The rules, or ValueError naming what is wrong."""
    if not isinstance(rules, list):
        raise ValueError("the thresholds file must hold a list")
    for r in rules:
        if not isinstance(r, dict) or not isinstance(r.get("id"), str) or not r["id"] or r.get("measure") not in MEASURES:
            raise ValueError(f"each limit needs an id and a measure from {sorted(MEASURES)}; price and return alerts are not offered: {r}")
        sides = [k for k in ("above", "below") if k in r]
        if len(sides) != 1 or isinstance(r[sides[0]], bool) or not isinstance(r[sides[0]], (int, float)) or not math.isfinite(r[sides[0]]):
            raise ValueError(f"each limit needs one number, 'above' or 'below': {r}")
    return rules


def evaluate(rules: list[dict], stocks: dict, state: dict) -> tuple[list[str], dict]:
    """(messages for limits newly crossed, new state). A missing value leaves that limit's state as it was."""
    messages, new = [], {}
    for r in check_rules(rules):
        side = "above" if "above" in r else "below"
        key = f"{r['id']}|{r['measure']}|{side}|{float(r[side])}"
        fact = stocks.get(r["id"], {}).get("facts", {}).get(r["measure"], {})
        value = fact.get("value")
        if value is None:
            if key in state:
                new[key] = state[key]
            continue
        crossed = value > r[side] if side == "above" else value < r[side]
        if crossed and not state.get(key):
            messages.append(f"{r['id']}: {MEASURES[r['measure']]} is {value:.4g}, {side} your limit of {r[side]:g} (data of {fact.get('as_of')})")
        new[key] = crossed
    return messages, new


def _read(path: Path, default):
    """The file's object or list, `default` if absent; ValueError naming the file if it is damaged."""
    if not path.exists():
        return default
    try:
        value = json.loads(path.read_text())
    except ValueError as exc:
        raise ValueError(f"{path.name} cannot be read: it is damaged") from exc
    if not isinstance(value, type(default)):
        raise ValueError(f"{path.name} cannot be read: it is damaged")
    return value


def _stocks(folder: Path) -> dict:
    out = {}
    for name in ("quant500.json", "quant.json"):
        stocks = _read(folder / name, {}).get("stocks", {})
        if not isinstance(stocks, dict):
            raise ValueError(f"{name} cannot be read: it is damaged")
        out |= stocks
    return out


def current(rules: list[dict], folder: Path) -> list[dict]:
    """For each rule, in order: today's value, its date and whether it is crossed; all None where there is no data."""
    try:
        stocks = _stocks(folder)
    except (ValueError, OSError):
        stocks = {}
    out = []
    for r in rules:
        fact = stocks.get(r["id"], {}).get("facts", {}).get(r["measure"], {})
        value = fact.get("value")
        crossed = None if value is None else value > r["above"] if "above" in r else value < r["below"]
        out.append({"value": value, "as_of": fact.get("as_of"), "crossed": crossed})
    return out


def load(folder: Path = DATA_PROCESSED_DIR) -> dict:
    """What the editing screen shows. A damaged file is named, never read as "no limits" (saving over it would lose it)."""
    try:
        rules = check_rules(_read(Path(folder) / "thresholds.json", []))
        return {"rules": rules, "now": current(rules, Path(folder)), "measures": MEASURES, "problem": None}
    except (ValueError, OSError) as exc:
        return {"rules": [], "now": [], "measures": MEASURES, "problem": f"thresholds.json cannot be read: {exc}"}


def save(rules, folder: Path = DATA_PROCESSED_DIR) -> list[dict]:
    """Replace the limits. Every id must be one the quant files know, so that a typing error cannot sit there silently never firing."""
    folder = Path(folder)
    rules = [{"id": r["id"].strip().upper(), "measure": r["measure"], **{k: r[k] for k in ("above", "below") if k in r}} for r in check_rules(rules)]
    rules = [r for i, r in enumerate(rules) if r not in rules[:i]]      # the same limit added twice would be listed and notified twice
    known = set(_stocks(folder))
    if unknown := sorted({r["id"] for r in rules} - known) if known else []:
        raise ValueError(f"no measures are held for: {', '.join(unknown)}")
    write_text_atomic(folder / "thresholds.json", json.dumps(rules, indent=1))
    return rules


def run(folder: Path = DATA_PROCESSED_DIR, send=notify) -> list[str]:
    folder = Path(folder)
    rules = _read(folder / "thresholds.json", [])
    if not rules:
        return []
    try:
        state = _read(folder / "thresholds_state.json", {})
    except ValueError:
        state = {}          # only remembers what was already notified: start again rather than never notify
    messages, state = evaluate(rules, _stocks(folder), state)
    for text in messages:
        send(text)
    write_text_atomic(folder / "thresholds_state.json", json.dumps(state))
    return messages


if __name__ == "__main__":
    print("\n".join(run()) or "no limit newly crossed")
