"""Limits the owner sets on risk and trading measures, with a local notification when one is crossed (T-289). Price and return measures are
refused: this is not a price alert. It fires once per crossing and arms again after the value goes back. It reports the number, never what to do.

data/processed/thresholds.json: [{"id": "NSE:TCS", "measure": "vol_20d", "above": 0.35}, {"id": "INFY", "measure": "relative_volume", "below": 0.5}]
Run after the evening refresh: python3 -m nifty_analyser.ops.thresholds"""
from __future__ import annotations

import json
import os
from pathlib import Path

from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.ops.notify import notify

MEASURES = {"vol_20d": "20-day volatility", "vol_66d": "66-day volatility", "vol_percentile": "volatility percentile",
            "relative_volume": "relative volume", "traded_value": "traded value"}


def check_rules(rules) -> list[dict]:
    """The rules, or ValueError naming what is wrong."""
    if not isinstance(rules, list):
        raise ValueError("the thresholds file must hold a list")
    for r in rules:
        if not isinstance(r, dict) or not r.get("id") or r.get("measure") not in MEASURES:
            raise ValueError(f"each limit needs an id and a measure from {sorted(MEASURES)}; price and return alerts are not offered: {r}")
        sides = [k for k in ("above", "below") if k in r]
        if len(sides) != 1 or isinstance(r[sides[0]], bool) or not isinstance(r[sides[0]], (int, float)):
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
    return json.loads(path.read_text()) if path.exists() else default


def run(folder: Path = DATA_PROCESSED_DIR, send=notify) -> list[str]:
    folder = Path(folder)
    rules = _read(folder / "thresholds.json", [])
    if not rules:
        return []
    stocks = _read(folder / "quant500.json", {}).get("stocks", {}) | _read(folder / "quant.json", {}).get("stocks", {})
    messages, state = evaluate(rules, stocks, _read(folder / "thresholds_state.json", {}))
    for text in messages:
        send(text)
    part = folder / "thresholds_state.json.part"
    part.write_text(json.dumps(state))
    os.replace(part, folder / "thresholds_state.json")
    return messages


if __name__ == "__main__":
    print("\n".join(run()) or "no limit newly crossed")
