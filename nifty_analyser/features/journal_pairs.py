"""Trade journal, step 1 (T-192): read a broker trade book and pair fills into intraday round trips. Local only: the file is read from disk or
the browser and never stored or uploaded (R-18, D-014).

Accepted columns (Zerodha-style names, case-insensitive): symbol, trade_date, trade_type (buy|sell), quantity, price, order_execution_time (optional).
Fills are paired first-in-first-out per symbol and day; a sell before a buy opens a short. Quantity left open at the end of the day is reported as
`open_qty`, not guessed. Costs use the dated charge table in `intraday_costs` for the trade date."""
from __future__ import annotations

import io

import pandas as pd

from nifty_analyser.features.intraday_costs import round_trip

NEED = {"symbol", "trade_date", "trade_type", "quantity", "price"}


def parse(csv_text: str) -> pd.DataFrame:
    """CSV text -> fills with columns symbol, day, time, side (+1 buy, -1 sell), qty, price, sorted in execution order. Bad rows raise ValueError."""
    df = pd.read_csv(io.StringIO(csv_text))
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = NEED - set(df.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    kind = df.trade_type.astype(str).str.strip().str.lower()
    if not kind.isin(["buy", "sell"]).all():
        raise ValueError("trade_type must be buy or sell")
    qty, price = pd.to_numeric(df.quantity, errors="coerce"), pd.to_numeric(df.price, errors="coerce")
    if (qty.isna() | price.isna() | (qty <= 0) | (price <= 0)).any():
        raise ValueError("quantity and price must be positive numbers")
    day = pd.to_datetime(df.trade_date).dt.strftime("%Y-%m-%d")
    stamp = pd.to_datetime(df.get("order_execution_time", day), errors="coerce")
    out = pd.DataFrame({"symbol": df.symbol.astype(str).str.strip().str.upper(), "day": day, "time": stamp, "side": kind.map({"buy": 1, "sell": -1}),
                        "qty": qty.astype(int), "price": price.astype(float)})
    return out.sort_values(["day", "symbol", "time"], kind="stable").reset_index(drop=True)


def pair(fills: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """FIFO pairing. Returns (trips, open_positions). trips: symbol, day, side (long|short), qty, entry_time, exit_time, entry, exit, hold_min, gross, charges, net."""
    trips, left = [], []
    for (sym, day), g in fills.groupby(["symbol", "day"], sort=True):
        book: list[list] = []   # open lots [signed qty, price, time]
        for r in g.itertuples():
            q = r.qty * r.side
            while q != 0 and book and book[0][0] * q < 0:   # offsets the oldest open lot
                lot = book[0]
                take = min(abs(lot[0]), abs(q))
                kind = "long" if lot[0] > 0 else "short"
                rt = round_trip(lot[1], r.price, take, kind)
                hold = (r.time - lot[2]).total_seconds() / 60 if pd.notna(r.time) and pd.notna(lot[2]) else float("nan")
                trips.append(dict(symbol=sym, day=day, side=kind, qty=take, entry_time=lot[2], exit_time=r.time, entry=lot[1], exit=r.price,
                                  hold_min=hold, gross=rt["gross"], charges=float(rt["total"]), net=rt["net"]))
                lot[0] += take if lot[0] < 0 else -take
                q += take if q < 0 else -take
                if lot[0] == 0:
                    book.pop(0)
            if q != 0:
                book.append([q, r.price, r.time])
        left += [dict(symbol=sym, day=day, open_qty=sum(b[0] for b in book))] if book else []
    return pd.DataFrame(trips), pd.DataFrame(left, columns=["symbol", "day", "open_qty"])
