"""Quant Lens routes (T-232): one stock's values, and the risk of holdings sent in the request body (never in a URL)."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException

from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.features.quant.mix_view import mix_risk
from nifty_analyser.features.quant.registry import MEASURES

MAX_HOLDINGS = 100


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

    def mix(holdings: dict[str, float] = Body(..., embed=True)) -> dict:
        if not 0 < len(holdings) <= MAX_HOLDINGS or any(not 0 < v < 1e13 for v in holdings.values()):
            raise HTTPException(400, f"send 1 to {MAX_HOLDINGS} holdings with positive rupee amounts")
        latest = _read(processed / "volatility_latest.json")
        return mix_risk(holdings, _read(processed / "quant.json"), latest.get("5", {}))

    app.get("/api/quant/measures")(measures)
    app.get("/api/quant/stock/{iid}")(stock)
    app.post("/api/quant/mix")(mix)
    return app
