"""E1 cost-to-win meter and E2 position sizer: arithmetic on the dated charges table. No view on any price."""
from __future__ import annotations

import numpy as np

from nifty_analyser.desk.bars import view
from nifty_analyser.desk.core import NoData, Store, card, money, number, param, pct, symbol_of, table
from nifty_analyser.features.intraday_costs import breakeven_pct, round_trip, table_for

SIDE = param("side", "Direction of the trade", "long", "select", ["long", "short"])


def outcome(entry: float, exit_: float, qty: int, side: str, slip: float, day: str) -> dict:
    """Gross, charges and net of one round trip, with `slip` (a fraction) lost on each leg."""
    way = 1 if side == "long" else -1
    r = round_trip(entry * (1 + way * slip), exit_ * (1 - way * slip), qty, side, day=day)
    return {"charges": r["total"], "net": r["net"]}


@card("cost", "Cost to win", "Money", "Charges on a trade, the move needed to break even, and the win rate needed.",
      "Dated charge rates in nifty_analyser/features/intraday_costs.py",
      (param("price", "Entry price", "", "number", lo=0.01, hi=10000000.0, required=True), param("qty", "Shares", "", "number", lo=1, hi=10000000.0, required=True), param("good", "Exit if right", "", "number", lo=0.01, hi=10000000.0),
       param("bad", "Exit if wrong", "", "number", lo=0.01, hi=10000000.0), SIDE, param("slip", "Slippage per side, basis points", "0", "number", lo=0, hi=500)))
def cost(store: Store, price="", qty="", good="", bad="", side="long", slip="0") -> dict:
    if not str(price).strip() or not str(qty).strip():
        raise NoData("Enter an entry price and a number of shares.")
    p, q, s = number(price, "Entry price", 0.01, 1e7), int(number(qty, "Shares", 1, 1e7)), number(slip, "Slippage", 0, 500) / 1e4
    day = str(store.now.date())
    try:
        need = breakeven_pct(p, q, side)
    except ValueError as exc:
        raise NoData(str(exc)) from None
    flat = outcome(p, p, q, side, s, day)
    tiles = [["Charges, flat exit", money(flat["charges"]), f"on {money(p * q)} a side"], ["Break-even move", pct(need, 3), f"{money(p * need)} a share, charges only"]]
    rows = []
    if str(good).strip() and str(bad).strip():
        g, b = number(good, "Exit if right", 0.01, 1e7), number(bad, "Exit if wrong", 0.01, 1e7)
        way = 1 if side == "long" else -1
        if (g - p) * way <= 0 or (b - p) * way >= 0:
            raise NoData(f"For a {side} trade the right exit must be {'above' if way > 0 else 'below'} the entry and the wrong exit on the other side.")
        win, loss = outcome(p, g, q, side, s, day), outcome(p, b, q, side, s, day)
        rows = [["If right", money(g), money(win["charges"]), money(win["net"])], ["If wrong", money(b), money(loss["charges"]), money(loss["net"])]]
        if win["net"] <= 0:
            tiles.append(["Win rate needed", "none works", "charges exceed the gain: no win rate breaks even"])
        else:
            tiles.append(["Win rate needed to break even", pct(-loss["net"] / (win["net"] - loss["net"])), "over many such trades"])
    rates = table_for(None, day)
    return {"asof": day, "tiles": tiles, "tables": [table(["Case", "Exit price", "Charges", "After charges"], rows)] if rows else [],
            "notes": [f"Rates read on {rates.get('as_of', rates.get('from', 'an unknown date'))}; check your broker's contract note.",
                      "Slippage is " + (f"{float(slip):g} basis points a side." if s else "not included."),
                      "A wrong exit can fill far from the price typed when the market gaps."]}


def size(risk: float, price: float, stop: float, side: str, day: str) -> int:
    """Most shares whose loss at `stop`, charges included, is no more than `risk`. Charges are not linear, so search."""
    lo, hi = 0, int(risk / abs(price - stop))
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if -round_trip(price, stop, mid, side, day=day)["net"] <= risk:
            lo = mid
        else:
            hi = mid - 1
    return lo


@card("sizer", "Position size from money at risk", "Money", "Shares for a chosen rupee loss, charges included, beside the stock's usual 5-minute range.",
      "Charge rates in features/intraday_costs.py; usual range from stored 5-minute bars",
      (param("risk", "Most you will lose, rupees", "", "number", lo=1, hi=1000000000.0, required=True), param("price", "Entry price", "", "number", lo=0.01, hi=1e7, required=True), param("bad", "Exit if wrong", "", "number", lo=0.01, hi=1e7, required=True),
       SIDE, param("symbol", "Stock (optional)")))
def sizer(store: Store, risk="", price="", bad="", side="long", symbol="") -> dict:
    if not all(str(v).strip() for v in (risk, price, bad)):
        raise NoData("Enter the most you will lose, the entry price and the exit if wrong.")
    r, p, b = number(risk, "Risk", 1, 1e9), number(price, "Entry price", 0.01, 1e7), number(bad, "Exit if wrong", 0.01, 1e7)
    if (b - p) * (1 if side == "long" else -1) >= 0:
        raise NoData(f"For a {side} trade the wrong exit must be {'below' if side == 'long' else 'above'} the entry.")
    day = str(store.now.date())
    q = size(r, p, b, side, day)
    if q < 1:
        raise NoData("That risk is too small for this exit: even one share loses more once charges are added.")
    loss = -round_trip(p, b, q, side, day=day)["net"]
    notes = ["Charges are included. A gap through the exit can lose much more."]
    tiles = [["Shares", f"{q:,}", f"{money(q * p)} position"], ["Loss at the wrong exit", money(loss), f"of {money(r)} allowed"]]
    if str(symbol).strip():
        s = symbol_of(symbol)
        try:
            v = view(store)
            bars = v.range_x.shape[0]
            usual = float(np.nanmedian(v.usual_range[:bars, v.idx(s)])) * p
        except NoData:
            usual = float("nan")
        if np.isfinite(usual):
            tiles.append(["Usual 5-minute range", money(usual) if usual >= 10 else f"₹{usual:.2f}", f"{s}, stored sessions before {v.day}"])
            if abs(p - b) < usual:
                notes.insert(0, "Your wrong exit is closer than one usual 5-minute bar, so ordinary movement can reach it.")
        else:
            notes.append(f"No usual range is stored for {s}.")
    return {"asof": day, "tiles": tiles, "notes": notes}
