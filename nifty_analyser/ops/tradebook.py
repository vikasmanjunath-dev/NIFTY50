"""Trade book import (T-297): turnover, what the charges took, and how long positions were held. Local only, like the journal it builds on.

Same-day round trips are paired and charged by `journal_pairs`. What is left open at the end of a day is delivery: it is matched first-in-first-out
across days and charged at the dated delivery table. A sale with no earlier purchase in the file counts in turnover and charges, not in hold time."""
from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from nifty_analyser.data.adjust import factor, factors
from nifty_analyser.features import journal_pairs as jp
from nifty_analyser.features.intraday_costs import _d, _r
from nifty_analyser.features.quant.charges import DELIVERY


MAX_BYTES = 2_000_000          # one file
MAX_FILES = 20
MAX_TOTAL_BYTES = 10_000_000


def delivery_charges(value: float, side: int, first_sale: bool, table: dict = DELIVERY) -> float:
    """Charges of one delivery leg. side +1 buy, -1 sell; the depository fee applies once per stock per selling day."""
    v = _d(value)
    brokerage, exchange = _r(v * _d(table["brokerage_pct"])), _r(v * _d(table["exchange_pct"]))
    sebi = _r(v * _d(table["sebi_per_crore"]) / _d("10000000"))
    total = brokerage + exchange + sebi + _r(v * _d(table["stt_pct"])) + _r((brokerage + exchange + sebi) * _d(table["gst_pct"]))
    if side > 0:
        total += _r(v * _d(table["stamp_buy_pct"]))
    elif first_sale:
        total += _d(table["dp_per_sale"])
    return float(total)


def _leftover_value(fills: pd.DataFrame, symbol: str, day: str, open_qty: int) -> float:
    """Value of the unmatched shares: under first-in-first-out they are the latest fills on the excess side."""
    side, need, value = 1 if open_qty > 0 else -1, abs(open_qty), 0.0
    for r in fills[(fills.symbol == symbol) & (fills.day == day) & (fills.side == side)].iloc[::-1].itertuples():
        take = min(need, r.qty)
        value, need = value + take * r.price, need - take
        if not need:
            break
    return value


def _share_events(actions: list, renames: dict) -> dict[str, list]:
    """{symbol: [(ex-date, shares per share from a split, bonus shares per share held)]}, under today's symbol."""
    now = lambda symbol, day: renames[symbol][0] if symbol in renames and day < renames[symbol][1] else symbol
    priced = factors(actions)
    bonus = factors([{**a, "subject": m[0]} for a in actions
                     if (m := re.search(r"bonus\D*?\d+\s*:\s*\d+", a.get("subject") or "", re.I)) and factor(a["subject"]) is not None
                     and not re.search("debenture|preference|ncrps", a["subject"], re.I)])
    bonus = {(r.symbol, r.ex_date): r.factor for r in bonus.itertuples()}
    out: dict[str, list] = {}
    for r in priced.sort_values("ex_date").itertuples():
        day, b = str(r.ex_date.date()), bonus.get((r.symbol, r.ex_date), 1.0)
        out.setdefault(now(r.symbol, day), []).append((day, b / r.factor, 1.0 / b - 1.0))
    return out


def _restate(book: list, events: list, day: str) -> None:
    """Carry open lots [shares, price, bought, restated to] across the splits and bonuses up to `day`. A split keeps each
    lot's date and cost; bonus shares are a new lot, bought on the ex-date at nil cost. Fractions are paid in cash, not shares."""
    for ex, split, bonus in events:
        held = [lot for lot in book if lot[3] < ex <= day]
        if not held:
            continue
        for lot in held:
            if split != 1.0:
                shares = max(int(lot[0] * split + 1e-9), 1)
                lot[0], lot[1] = shares, lot[0] * lot[1] / shares
            lot[3] = ex
        extra = int(sum(lot[0] for lot in held) * bonus + 1e-9)
        if extra:
            book.append([extra, 0.0, ex, ex])


def twelve_months_after(day: date) -> date:
    """The same date a year on (28 February for 29 February). A holding is over 12 months only after it."""
    return day.replace(year=day.year + 1, day=28) if (day.month, day.day) == (2, 29) else day.replace(year=day.year + 1)


def financial_year(day: str) -> str:
    """April to March: 2026-03-31 is in "2025-26"."""
    start = int(day[:4]) - (int(day[5:7]) < 4)
    return f"{start}-{(start + 1) % 100:02d}"


def report(csv_text: str | list[str], actions: list | None = None, renames: dict | None = None, today: str | None = None) -> dict:
    """`csv_text`: one trade book, or a list of them read as one.
    `actions`: NSE's corporate-action records; None means they could not be read, and the answer says so.
    `renames`: {old symbol: [current symbol, date]}; trades dated before the change count under the current one."""
    texts = [csv_text] if isinstance(csv_text, str) else csv_text
    fills, overlap_unchecked = jp.parse_files(texts)
    renames = renames or {}
    fills["symbol"] = [renames[s][0] if s in renames and d < renames[s][1] else s for s, d in zip(fills.symbol, fills.day)]
    fills = fills.sort_values(["day", "symbol", "time"], kind="stable").reset_index(drop=True)
    events = _share_events(actions or [], renames)
    today = today or str(date.today())
    trips, left = jp.pair(fills)
    turnover = float((fills.qty * fills.price).sum())
    charges, gross = float(trips.charges.sum()), float(trips.gross.sum())
    lots: dict[str, list] = {}       # open delivery purchases [qty, price, day]
    held: list[tuple[int, int]] = []  # (shares, calendar days)
    unmatched = 0
    years: dict[str, dict] = {}       # financial year -> realised rupees by how long the shares were held
    sold_unbought: list[dict] = []
    def year(day):
        return years.setdefault(financial_year(day), {"same_day": 0.0, "upto_12_months": 0.0, "over_12_months": 0.0, "charges": 0.0})
    month_charges: dict[str, float] = {}
    for t in trips.itertuples():
        month_charges[t.day[:7]] = month_charges.get(t.day[:7], 0.0) + t.charges
        year(t.day)["same_day"] += t.gross
    for r in left.sort_values(["day", "symbol"]).itertuples():
        qty, value = abs(r.open_qty), _leftover_value(fills, r.symbol, r.day, r.open_qty)
        side, price = 1 if r.open_qty > 0 else -1, value / abs(r.open_qty)
        fee = delivery_charges(value, side, first_sale=True)
        charges += fee
        month_charges[r.day[:7]] = month_charges.get(r.day[:7], 0.0) + fee
        year(r.day)["charges"] += fee
        book = lots.setdefault(r.symbol, [])
        _restate(book, events.get(r.symbol, []), r.day)
        if side > 0:
            book.append([qty, price, r.day, r.day])
            continue
        while qty and book:
            lot = book[0]
            take = min(qty, lot[0])
            gross += take * (price - lot[1])
            held.append((take, (date.fromisoformat(r.day) - date.fromisoformat(lot[2])).days))
            long = date.fromisoformat(r.day) > twelve_months_after(date.fromisoformat(lot[2]))
            year(r.day)["over_12_months" if long else "upto_12_months"] += take * (price - lot[1])
            lot[0], qty = lot[0] - take, qty - take
            if not lot[0]:
                book.pop(0)
        unmatched += qty
        if qty:
            sold_unbought.append({"symbol": r.symbol, "date": r.day, "qty": int(qty)})
    for symbol, book in lots.items():
        _restate(book, events.get(symbol, []), max(today, max(fills.day)))
    for t in trips.itertuples():
        year(t.day)["charges"] += t.charges
    open_lots = [{"symbol": s, "bought": lot[2], "qty": int(lot[0]), "price": round(float(lot[1]), 2),
                  "over_12_months_from": str(twelve_months_after(date.fromisoformat(lot[2])) + timedelta(days=1))}
                 for s, book in sorted(lots.items()) for lot in book]
    shares = sum(q for q, _ in held)
    minutes = trips.dropna(subset=["hold_min"])
    month_turnover = (fills.qty * fills.price).groupby(fills.day.astype(str).str[:7]).sum()
    months = [{"month": m, "turnover": round(float(v), 2), "charges": round(month_charges.get(m, 0.0), 2)} for m, v in month_turnover.sort_index().items()]
    return {"actions_missing": actions is None, "files": len(texts), "overlap_unchecked": overlap_unchecked, "years": [{"year": y, **{k: round(float(v), 2) for k, v in years[y].items()}} for y in sorted(years)],
            "open_lots": open_lots, "unmatched_sales": sold_unbought, "months": months, "fills": len(fills), "first_day": min(fills.day, default=None), "last_day": max(fills.day, default=None),
            "turnover": round(turnover, 2), "charges": round(charges, 2), "gross_realised": round(gross, 2), "net_realised": round(gross - charges, 2),
            "charges_share_of_turnover": charges / turnover if turnover else None,
            "intraday": {"round_trips": len(trips), "avg_hold_min": float((minutes.hold_min * minutes.qty).sum() / minutes.qty.sum()) if len(minutes) else None},
            "delivery": {"shares_closed": shares, "avg_hold_days": sum(q * d for q, d in held) / shares if shares else None,
                         "shares_still_held": sum(lot[0] for book in lots.values() for lot in book), "shares_sold_without_purchase": unmatched},
            "rates_as_of": DELIVERY["as_of"], "rates_assumed": bool(trips.rates_assumed.any()) or any(d < DELIVERY["as_of"] for d in left.day)}


def main():
    import json
    import sys
    from pathlib import Path
    if len(sys.argv) != 2:
        sys.exit("Run: python3 -m nifty_analyser.ops.tradebook <tradebook.csv>")
    try:
        from nifty_analyser.config import DATA_RAW_DIR
        from nifty_analyser.ops.renames import renames
        try:
            actions = json.loads((DATA_RAW_DIR / "corporate_actions.json").read_text())
        except (OSError, ValueError):
            actions = None
        if isinstance(actions, dict):
            actions = next((v for v in actions.values() if isinstance(v, list)), [])
        print(json.dumps(report(Path(sys.argv[1]).read_text(encoding="utf-8-sig"), actions, renames(DATA_RAW_DIR)), indent=2))
    except (ValueError, OSError) as exc:
        sys.exit(f"could not read the trade book: {exc}")


if __name__ == "__main__":
    main()


def latest_closes(bars: Path, symbols: set[str]) -> dict[str, float]:
    """Last stored close of each held symbol; a symbol with none is left out, and so is everything if the file cannot be read."""
    try:
        d = pd.read_parquet(bars, columns=["symbol", "event_time", "close"], filters=[("symbol", "in", sorted(symbols))]) if symbols else None
        return {} if d is None else {s: float(c) for s, c in d.sort_values("event_time").groupby("symbol").close.last().items() if c > 0}
    except (OSError, ValueError, KeyError):
        return {}
