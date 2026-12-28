"""Read a broker's holdings file into rupees per stock (T-269). Nothing is stored: the text comes in, amounts go back.

Columns are found by name, so both the layout with trading symbols (Instrument, Qty., LTP, Cur. val) and the layout with
ISINs (Stock Name, ISIN, Quantity, Closing price, Closing value) are read, whatever lines precede the header."""
from __future__ import annotations

import csv
import io
import math
import re
from pathlib import Path

SYMBOL = ("instrument", "symbol", "tradingsymbol", "trading symbol", "scrip")
ISIN = ("isin",)
VALUE = ("cur. val", "current value", "closing value", "market value")
QUANTITY = ("qty.", "qty", "quantity", "quantity available")
PRICE = ("ltp", "closing price", "previous closing price", "last price")
MAX_BYTES = 200_000


def _find(header: list[str], names: tuple) -> int | None:
    return next((header.index(n) for n in names if n in header), None)


def _number(text: str) -> float | None:
    try:
        x = float(text.replace(",", "").replace("₹", "").strip())
    except ValueError:
        return None
    return x if _amount(x) else None


def _amount(x: float) -> bool:
    return math.isfinite(x) and 0 < x < 1e13


def parse(text: str, by_symbol: dict[str, str], by_isin: dict[str, str], etfs: frozenset[str] = frozenset()) -> dict:
    """`by_symbol` and `by_isin` map to instrument ids. Returns {holdings: {id: rupees}, unread: [{line, text, why}]}."""
    # old Mac exports end lines with a bare carriage return, which the reader rejects
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    for delimiter in (",", "\t", ";"):          # a CSV file, cells pasted from a spreadsheet, or a spreadsheet's semicolon CSV
        try:
            rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
        except csv.Error:
            return {"holdings": {}, "unread": [{"line": 1, "text": "", "why": "this is not a readable CSV file"}]}
        for start, row in enumerate(rows):
            header = [re.sub(r"\s*\((₹|rs\.?|inr)\)$", "", c.strip().lower()) for c in row]     # "Current Value (₹)"
            name, isin = _find(header, SYMBOL), _find(header, ISIN)
            value, qty, price = _find(header, VALUE), _find(header, QUANTITY), _find(header, PRICE)
            if (name is not None or isin is not None) and (value is not None or (qty is not None and price is not None)):
                break
        else:
            continue
        break
    else:
        return {"holdings": {}, "unread": [{"line": 1, "text": "", "why": "no header with a symbol or ISIN and a value or quantity and price"}]}
    holdings: dict[str, float] = {}
    unread = []
    for number, row in enumerate(rows[start + 1:], start + 2):
        if not any(c.strip() for c in row):
            continue
        cell = lambda i: row[i].strip() if i is not None and i < len(row) else ""
        symbol = cell(name).upper().removeprefix("NSE:").removesuffix(".NS")
        iid = by_isin.get(cell(isin).upper()) or by_symbol.get(symbol) or by_symbol.get(symbol.rsplit("-", 1)[0] if symbol.endswith(("-EQ", "-BE")) else symbol)
        rupees = _number(cell(value))
        if rupees is None and qty is not None and price is not None:
            q, p = _number(cell(qty)), _number(cell(price))
            rupees = q * p if q and p and _amount(q * p) else None       # the product obeys the same limit as a stated value
        if iid is None or rupees is None:
            why = "no amount" if iid is not None else "ETF: not covered" if {symbol, symbol.rsplit("-", 1)[0], cell(isin).upper()} & etfs else "not a stock this app covers"
            unread.append({"line": number, "text": ",".join(row)[:80], "why": why})
        else:
            holdings[iid] = holdings.get(iid, 0.0) + round(rupees, 2)
    return {"holdings": holdings, "unread": unread}


def etf_codes(path: Path) -> frozenset[str]:
    """Symbols and ISINs on the exchange's ETF list; empty when the list is missing, so rows keep the general reason."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            return frozenset(v.strip().upper() for row in csv.DictReader(f, skipinitialspace=True)
                             for k, v in row.items() if k and k.strip() in ("Symbol", "ISINNumber") and v and v.strip())
    except (OSError, UnicodeDecodeError, csv.Error):
        return frozenset()


def lookup_tables(instruments: dict, actions: list[dict]) -> tuple[dict[str, str], dict[str, str]]:
    """Symbol and ISIN maps from the instrument list and NSE's corporate-action records, which carry both."""
    by_symbol = {s: iid for iid, i in instruments.items() for s in (i.symbol, *i.aliases)}
    by_isin = {a["isin"].strip(): by_symbol[a["symbol"].strip()] for a in actions
               if a.get("isin") and (a.get("symbol") or "").strip() in by_symbol}
    return by_symbol, by_isin
