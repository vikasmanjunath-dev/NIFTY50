"""Intraday equity cost model (T-168, A-14, R-23). Statutory charges are exact decimals from a dated table; spread and impact are estimates.

Source of the table: Zerodha published charges page, https://zerodha.com/charges/ (NSE equity intraday column), read 2026-12-20. That is a
broker's copy of the exchange and government schedules, not the schedules themselves, and the page shows no effective date: rates are
therefore labelled `as_of` the day they were read, and a study that needs an older day must pass its own table (A-14 stays open until
the official circulars are cited; the table is one place to change)."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import numpy as np

CHARGES = [{
    "as_of": "2026-12-20", "source": "https://zerodha.com/charges/ (NSE equity intraday), read 2026-12-20; no effective date shown",
    "brokerage_pct": "0.0003", "brokerage_cap": "20",   # 0.03% or Rs 20 per executed order, whichever is lower: an input, brokers differ
    "stt_sell_pct": "0.00025",                           # 0.025% on the sell side
    "exchange_pct": "0.0000307",                         # NSE equity cash 0.00307% of turnover
    "sebi_per_crore": "10",                              # Rs 10 per crore of turnover
    "stamp_buy_pct": "0.00003",                          # 0.003% on the buy side
    "gst_pct": "0.18",                                   # on brokerage + SEBI fee + exchange charge
}]
PAISA = Decimal("0.01")


def _d(x) -> Decimal:
    return Decimal(str(x))


def _r(x: Decimal) -> Decimal:
    return x.quantize(PAISA, rounding=ROUND_HALF_UP)


def table_for(table: list[dict] | None = None, day: str | None = None) -> dict:
    """The entry in force on `day` (YYYY-MM-DD): the latest whose `from` is on or before it; an entry without `from` covers every day.
    With no `day`, the newest. A day earlier than every `from` gets the earliest entry."""
    t = table or CHARGES
    if day is None:
        return t[-1]
    live = [e for e in t if e.get("from", "") <= day]
    return max(live, key=lambda e: e.get("from", "")) if live else min(t, key=lambda e: e.get("from", ""))


def rates_assumed(day: str, table: list[dict] | None = None) -> bool:
    """True when nothing shows the rates applied on `day`: it is before the entry's `from`, or, for an entry without one, before the day it was read."""
    e = table_for(table, day)
    return day < e.get("from", e.get("as_of", ""))


def charges(buy_value, sell_value, orders: int = 2, table: list[dict] | None = None, day: str | None = None,
            buy_order_value=None, sell_order_value=None) -> dict:
    """Rupee charges of one round trip: `buy_value` and `sell_value` are price x quantity of each leg. Every line is rounded to the paisa
    before it is added, as a contract note does. Brokerage is per leg, capped per executed order: when a leg is only part of a larger order,
    pass the whole order's value in `buy_order_value` / `sell_order_value` and the leg takes its share of that order's brokerage."""
    t, buy, sell = table_for(table, day), _d(buy_value), _d(sell_value)
    if not (buy.is_finite() and sell.is_finite()) or buy < 0 or sell < 0:
        raise ValueError("leg values must be finite and not negative")
    cap, pct = _d(t["brokerage_cap"]), _d(t["brokerage_pct"])

    def leg(value: Decimal, order_value) -> Decimal:
        whole = value if order_value is None else _d(order_value)
        return _r(min(pct * whole, cap) * value / whole) if whole > 0 else Decimal("0.00")

    brokerage = leg(buy, buy_order_value) + leg(sell, sell_order_value)
    turnover = buy + sell
    out = {"brokerage": brokerage, "stt": _r(_d(t["stt_sell_pct"]) * sell), "exchange": _r(_d(t["exchange_pct"]) * turnover),
           "sebi": _r(_d(t["sebi_per_crore"]) / Decimal(10_000_000) * turnover), "stamp": _r(_d(t["stamp_buy_pct"]) * buy)}
    out["gst"] = _r(_d(t["gst_pct"]) * (out["brokerage"] + out["sebi"] + out["exchange"]))
    out["total"] = sum(out.values(), Decimal(0))
    return {k: float(v) for k, v in out.items()}


def round_trip(entry: float, exit_: float, qty: int, side: str = "long", table: list[dict] | None = None, day: str | None = None,
               entry_order_value=None, exit_order_value=None) -> dict:
    """Charges and gross/net P&L of one round trip. A short sells first (STT on that leg) and buys back (stamp on that leg)."""
    if side not in ("long", "short"):
        raise ValueError("side must be long or short")
    if not (np.isfinite(entry) and np.isfinite(exit_) and entry > 0 and exit_ > 0 and qty > 0):
        raise ValueError("prices and quantity must be positive numbers")
    buy, sell = (entry, exit_) if side == "long" else (exit_, entry)
    order = (entry_order_value, exit_order_value) if side == "long" else (exit_order_value, entry_order_value)
    c = charges(_d(buy) * qty, _d(sell) * qty, table=table, day=day, buy_order_value=order[0], sell_order_value=order[1])
    gross = (exit_ - entry) * qty * (1 if side == "long" else -1)
    return {**c, "gross": round(gross, 2), "net": round(gross - c["total"], 2)}


def breakeven_pct(price: float, qty: int, side: str = "long", table: list[dict] | None = None) -> float:
    """Smallest favourable move, as a fraction of the entry price, at which the round trip stops losing money to charges alone."""
    lo, hi = 0.0, 0.05
    if round_trip(price, price * (1 + hi if side == "long" else 1 - hi), qty, side, table)["net"] < 0:
        raise ValueError("charges exceed a 5% move: check the rate table")
    for _ in range(60):
        mid = (lo + hi) / 2
        exit_ = price * (1 + mid) if side == "long" else price * (1 - mid)
        lo, hi = (mid, hi) if round_trip(price, exit_, qty, side, table)["net"] < 0 else (lo, mid)
    return hi


def corwin_schultz(high, low) -> float:
    """Corwin-Schultz (2012) spread estimate as a fraction of price, from consecutive bars' highs and lows (two or more bars).
    Negative two-bar estimates are set to zero, the usual convention, then averaged."""
    h, l = np.asarray(high, float), np.asarray(low, float)
    if h.size < 2 or h.size != l.size:
        return float("nan")
    if (l <= 0).any() or (h < l).any():
        raise ValueError("every bar needs 0 < low <= high")
    beta = (np.log(h[:-1] / l[:-1]) ** 2 + np.log(h[1:] / l[1:]) ** 2)
    gamma = np.log(np.maximum(h[:-1], h[1:]) / np.minimum(l[:-1], l[1:])) ** 2
    k = 3 - 2 * np.sqrt(2)
    alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
    s = 2 * (np.exp(alpha) - 1) / (1 + np.exp(alpha))
    return float(np.mean(np.clip(s, 0, None)))


def impact_bps(sigma: float, order_value: float, adv_value: float, coef: float = 0.5) -> float:
    """Square-root impact, the same form as `eval/costs.py`: coef x daily volatility x sqrt(order / average daily value), in basis points."""
    if not adv_value > 0:
        raise ValueError("average daily value must be positive")
    return float(coef * sigma * np.sqrt(max(order_value, 0.0) / adv_value) * 1e4)
