"""Quant Lens routes (T-232): one stock's values, and the risk of holdings sent in the request body (never in a URL)."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException

from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.changes import changes
from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.data.index_membership import instrument_ids_as_of
from nifty_analyser.data.instrument_master import get_instrument
from nifty_analyser.features.quant.charges import yearly
from nifty_analyser.features.quant.mix_view import mix_risk
from nifty_analyser.features.quant.registry import MEASURES
from nifty_analyser.features.quant.whatif import compare

MAX_HOLDINGS = 100

COLUMNS = (("var95_1d", "1-day loss, 1 in 20", "FORECAST", lambda s: s.get("var95_1d", {}).get("loss")),
           ("var95_5d", "5-day loss, 1 in 20", "FORECAST", lambda s: s.get("var95_5d", {}).get("loss")),
           ("beta", "Beta", "ESTIMATE", lambda s: s.get("beta", {}).get("value")),
           ("vol_66d", "Volatility, 3 months", "FACT", lambda s: s.get("facts", {}).get("vol_66d", {}).get("value")),
           ("return_12m", "Return, 12 months", "FACT", lambda s: s.get("facts", {}).get("return_12m", {}).get("value")),
           ("from_high", "From 1-year high", "FACT", lambda s: s.get("facts", {}).get("from_high", {}).get("value")),
           ("pe", "P/E", "FACT", lambda s: s.get("company", {}).get("pe")),
           ("dividend_yield", "Dividend yield", "FACT", lambda s: s.get("company", {}).get("dividend_yield")))


def screen_table(values: dict) -> dict:
    """Every current name side by side, in name order: no order here says which to pick."""
    rows = [{"id": iid, "symbol": _symbol(iid), "values": [get(s) for *_, get in COLUMNS]}
            for iid, s in values["stocks"].items() if iid in instrument_ids_as_of(values["as_of"])]
    return {"as_of": values["as_of"], "columns": [{"key": k, "label": label, "kind": kind} for k, label, kind, _ in COLUMNS],
            "rows": sorted(rows, key=lambda r: r["symbol"])}


def _symbol(iid: str) -> str:
    try:
        return get_instrument(iid).symbol
    except KeyError:
        return iid.split(":")[-1]


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise HTTPException(503, "quant values are not built yet: run scripts/build_quant.py") from exc


def attach_quant(app: FastAPI, processed: Path = DATA_PROCESSED_DIR) -> FastAPI:
    def measures() -> dict:
        return {"measures": [asdict(m) for m in MEASURES]}

    def stock(iid: str) -> dict:
        values = _read(processed / "quant.json")
        entry = values["stocks"].get(iid)
        if entry is None:
            raise HTTPException(404, "no quant values for that stock")
        return {"instrument_id": iid, "as_of": values["as_of"], **entry}

    def _check(holdings: dict) -> None:
        if not 0 < len(holdings) <= MAX_HOLDINGS or any(not 0 < v < 1e13 for v in holdings.values()):
            raise HTTPException(400, f"send 1 to {MAX_HOLDINGS} holdings with positive rupee amounts")

    def mix(holdings: dict[str, float] = Body(..., embed=True)) -> dict:
        _check(holdings)
        latest = _read(processed / "volatility_latest.json")
        return mix_risk(holdings, _read(processed / "quant.json"), latest.get("5", {}))

    def screen() -> dict:
        return screen_table(_read(processed / "quant.json"))

    def charges(amount: float, round_trips: float = 1) -> dict:
        try:
            return yearly(amount, round_trips)
        except (ValueError, ArithmeticError) as exc:
            raise HTTPException(400, str(exc)) from exc

    app.get("/api/quant/charges")(charges)
    app.get("/api/quant/screen")(screen)
    def whatif(holdings: dict[str, float] = Body(...), changes: dict[str, float] = Body(...)) -> dict:
        _check(holdings)
        if not 0 < len(changes) <= MAX_HOLDINGS or any(not -1e13 < v < 1e13 for v in changes.values()):
            raise HTTPException(400, "send the rupees to add or take out for at least one stock")
        latest = _read(processed / "volatility_latest.json")
        return compare(holdings, changes, _read(processed / "quant.json"), latest.get("5", {}))

    def changed(holdings: dict[str, float] = Body(..., embed=True)) -> dict:
        _check(holdings)
        return changes(holdings, _read(processed / "quant.json"), AuditLog(processed / "vol_ledger.jsonl").read())

    app.post("/api/quant/changes")(changed)
    app.post("/api/quant/whatif")(whatif)
    app.get("/api/quant/measures")(measures)
    app.get("/api/quant/stock/{iid}")(stock)
    app.post("/api/quant/mix")(mix)
    return app
