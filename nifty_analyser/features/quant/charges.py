"""What delivery buying and selling costs, from a dated table (T-275). Charges only: no spread, price impact or tax on gains.

Source: the broker's published copy of the exchange and government schedules, which shows no effective date, so the rates
are labelled with the day they were read. Other brokers charge differently."""
from __future__ import annotations

from decimal import Decimal

from nifty_analyser.features.intraday_costs import _d, _r

DELIVERY = {"as_of": "2026-12-25", "source": "https://zerodha.com/charges/ (NSE equity delivery), read 2026-12-25; no effective date shown",
            "brokerage_pct": "0", "stt_pct": "0.001", "exchange_pct": "0.0000307", "sebi_per_crore": "10", "stamp_buy_pct": "0.00015",
            "gst_pct": "0.18", "dp_per_sale": "15.34"}


def round_trip(value, table: dict = DELIVERY) -> dict:
    """Rupees to buy `value` of one stock and later sell the same value."""
    v = _d(value)
    if not v.is_finite() or v <= 0 or v > Decimal("1e12"):
        raise ValueError("the amount must be a positive number of rupees")
    both = v * 2
    brokerage = _r(both * _d(table["brokerage_pct"]))
    exchange = _r(both * _d(table["exchange_pct"]))
    sebi = _r(both * _d(table["sebi_per_crore"]) / _d("10000000"))
    lines = {"brokerage": brokerage, "securities transaction tax": _r(v * _d(table["stt_pct"])) * 2, "exchange charge": exchange, "SEBI fee": sebi,
             "GST": _r((brokerage + exchange + sebi) * _d(table["gst_pct"])), "stamp duty": _r(v * _d(table["stamp_buy_pct"])),
             "depository charge on the sale": _d(table["dp_per_sale"])}
    return {"lines": {k: float(x) for k, x in lines.items()}, "total": float(sum(lines.values()))}


def yearly(value, round_trips: float, table: dict = DELIVERY) -> dict:
    """The same, for doing it `round_trips` times a year."""
    if not 0 <= round_trips <= 10_000:
        raise ValueError("round trips a year must be between 0 and 10000")
    one = round_trip(value, table)
    total = one["total"] * round_trips
    return one | {"round_trips": round_trips, "per_year": round(total, 2), "share_of_amount": total / float(value),
                  "as_of": table["as_of"], "source": table["source"]}
