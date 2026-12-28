"""Quant Lens routes (T-232): one stock's values, and the risk of holdings sent in the request body (never in a URL)."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import pandas as pd
from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import PlainTextResponse

from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.changes import changes
from nifty_analyser.ops.web import _csv, withheld
from nifty_analyser.ops.routes.common import current_symbol
from nifty_analyser.config import DATA_PROCESSED_DIR, PROJECT_ROOT
from nifty_analyser.data.index_membership import instrument_ids_as_of
from nifty_analyser.data.instrument_master import get_instrument
from nifty_analyser.features.quant import mix500
from nifty_analyser.features.quant.charges import yearly
from nifty_analyser.features.quant.mix_view import mix_risk
from nifty_analyser.features.quant.registry import MEASURES
from nifty_analyser.features.quant.whatif import compare

MAX_HOLDINGS = 100
MIX500_REPORT = PROJECT_ROOT / "reports" / "mix500_study.json"
PAGE_500 = 50
COLUMNS_500 = ("var95_1d", "var95_5d", "vol_66d", "return_12m", "from_high")       # the price-only columns of COLUMNS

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


def table500(values: dict, segment: str = "", sort: str = "symbol", down: bool = False) -> dict:
    """Every Nifty 500 name with its figures. Name order unless asked; a missing value stays at the bottom either way."""
    columns = [c for c in COLUMNS if c[0] in COLUMNS_500]
    keys = [c[0] for c in columns]
    if sort != "symbol" and sort not in keys or segment not in ("", "large", "mid", "small"):
        raise HTTPException(400, "unknown sort column or size")
    rows = [{"symbol": symbol, "segment": s["segment"], "values": [get(s) for *_, get in columns], "flags": s.get("limits", {}).get("flags", [])}
            for symbol, s in sorted(values["stocks"].items(), reverse=down and sort == "symbol") if segment in ("", s["segment"])]
    if sort != "symbol":
        at = keys.index(sort)
        have = [r for r in rows if r["values"][at] is not None]
        rows = sorted(have, key=lambda r: r["values"][at], reverse=down) + [r for r in rows if r["values"][at] is None]
    return {"as_of": values["as_of"], "basis": values["basis"], "columns": [{"key": k, "label": label, "kind": kind} for k, label, kind, _ in columns], "rows": rows}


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


LOSS = ("var95_1d", "var95_5d")        # the stored values that are forecasts; the rest describe the past


def attach_quant(app: FastAPI, processed: Path = DATA_PROCESSED_DIR, ctx=None) -> FastAPI:
    """With a serving context, forecast figures are withheld while the kill switch is on or their data is out of date."""
    def held(data_date: str | None) -> bool:
        return ctx is not None and withheld(ctx, data_date) is not None

    def quant_values(name: str) -> dict:
        values = _read(processed / name)
        if not isinstance(values, dict) or not isinstance(values.get("stocks"), dict):
            raise HTTPException(503, f"{name} is damaged: build it again with scripts/build_quant.py")
        if held(values.get("as_of")):
            values["stocks"] = {k: {x: v for x, v in s.items() if x not in LOSS} for k, s in values["stocks"].items()}
        return values

    def forecasts() -> dict:
        block = _read(processed / "volatility_latest.json").get("5", {})
        return {} if held(block.get("data_date")) else block

    def measures() -> dict:
        return {"measures": [asdict(m) for m in MEASURES]}

    def stock(iid: str) -> dict:
        values = quant_values("quant.json")
        entry = values["stocks"].get(iid)
        if entry is None:
            raise HTTPException(404, "no quant values for that stock")
        return {"instrument_id": iid, "as_of": values["as_of"], **entry}

    def _check(holdings: dict) -> None:
        if not 0 < len(holdings) <= MAX_HOLDINGS or any(not 0 < v < 1e13 for v in holdings.values()):
            raise HTTPException(400, f"send 1 to {MAX_HOLDINGS} holdings with positive rupee amounts")

    def mix(holdings: dict[str, float] = Body(..., embed=True)) -> dict:
        _check(holdings)
        return mix_risk(holdings, quant_values("quant.json"), forecasts())

    def mix_500(holdings: dict[str, float] = Body(..., embed=True)) -> dict:
        """The whole mix from price returns, for holdings outside the Nifty 50 (F-604). Only the method the study passed."""
        _check(holdings)
        report, path = _read(MIX500_REPORT) if MIX500_REPORT.exists() else {}, processed / "bars500.parquet"
        if not report.get("show") or not path.exists():
            raise HTTPException(404, "no tested mix figure for these stocks")
        since = pd.Timestamp.now(tz="Asia/Kolkata").normalize() - pd.Timedelta(days=500)
        bars = pd.read_parquet(path, columns=["symbol", "event_time", "close", "suspect"], filters=[("event_time", ">=", since)])
        if bars.empty:
            raise HTTPException(404, "no recent prices")
        by_symbol: dict[str, float] = {}
        for iid, rupees in holdings.items():
            symbol = current_symbol(iid)
            by_symbol[symbol] = by_symbol.get(symbol, 0.0) + rupees
        as_of = str(bars.event_time.max().date())
        if held(as_of):
            raise HTTPException(404, "figures are withheld: the data is out of date or the kill switch is on")
        return {"as_of": as_of, "breach_rate": report["groups"]["all"]["breach_rate"],
                **mix500.mix_figures(by_symbol, mix500.returns(bars), report["groups"]["all"]["multiplier"])}

    def screen() -> dict:
        return screen_table(quant_values("quant.json"))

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
        return compare(holdings, changes, quant_values("quant.json"), forecasts())

    def changed(holdings: dict[str, float] = Body(..., embed=True)) -> dict:
        _check(holdings)
        values = _read(processed / "quant.json")
        out = changes(holdings, values, AuditLog(processed / "vol_ledger.jsonl").read())
        if held(values["as_of"]):
            out["items"] = [x for x in out["items"] if x["kind"] != "forecast"]      # what happened stays; what is expected does not
        return out

    app.post("/api/quant/changes")(changed)
    def screen500(segment: str = "", sort: str = "symbol", down: bool = False, page: int = 0) -> dict:
        out = table500(quant_values("quant500.json"), segment, sort, down)
        page = max(0, page)
        return out | {"total": len(out["rows"]), "page": page, "page_size": PAGE_500, "rows": out["rows"][page * PAGE_500:(page + 1) * PAGE_500]}

    def csv500(segment: str = "", sort: str = "symbol", down: bool = False) -> PlainTextResponse:
        out = table500(quant_values("quant500.json"), segment, sort, down)
        keys = [c["key"] for c in out["columns"]]
        return PlainTextResponse(_csv([{"stock": r["symbol"], "size": r["segment"], **dict(zip(keys, r["values"])),
                                        "flags": "; ".join(r["flags"]), "as_of": out["as_of"]} for r in out["rows"]]), media_type="text/csv")

    def stock500(symbol: str) -> dict:
        values = quant_values("quant500.json")
        entry = values["stocks"].get(symbol.upper())
        if entry is None:
            raise HTTPException(404, "no figures for that stock")
        return {"symbol": symbol.upper(), "as_of": values["as_of"], "basis": values["basis"], **entry}

    app.get("/api/quant/500")(screen500)
    app.get("/api/quant/500.csv")(csv500)
    app.get("/api/quant/500/{symbol}")(stock500)
    app.post("/api/quant/whatif")(whatif)
    app.get("/api/quant/measures")(measures)
    app.get("/api/quant/stock/{iid}")(stock)
    app.post("/api/quant/mix")(mix)
    app.post("/api/quant/mix500")(mix_500)
    return app
