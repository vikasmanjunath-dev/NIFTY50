"""C1 plain-English scanner: a fixed grammar, no guessing. A line is clauses joined by "and"; an unknown clause is refused, never skipped."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from nifty_analyser.desk.bars import AT, DAY, View, link, mean, view
from nifty_analyser.desk.core import NoData, Store, card, param, signed, table, times
from nifty_analyser.desk.inplay import news_today

NUM = r"(\d+(?:\.\d+)?)"
CLAUSES = [
    ("up", rf"up (?:at least |over |more than )?{NUM} ?%"), ("down", rf"down (?:at least |over |more than )?{NUM} ?%"),
    ("gapup", rf"gap up (?:at least |over )?{NUM} ?%"), ("gapdown", rf"gap down (?:at least |over )?{NUM} ?%"),
    ("volume", rf"(?:on )?(?:volume )?(?:over |above )?{NUM} ?x(?: volume)?"), ("range", rf"range (?:over |above )?{NUM} ?x"),
    ("priceover", rf"price (?:over|above) {NUM}"), ("priceunder", rf"price (?:under|below) {NUM}"),
    ("nofiling", r"(?:with )?no (?:news|filing)"), ("filing", r"(?:with )?(?:a )?(?:news|filing)"),
    ("high", r"near (?:the )?day'?s? high"), ("low", r"near (?:the )?day'?s? low"),
    ("segment", r"(large|mid|small)(?: caps?)?"), ("sector", r"(?:in )?sector ([a-z &]+)"),
]
HELP = ("up 2%, down 2%, gap up 1%, gap down 1%, volume 3x, range 2x, price over 100, price under 500, no filing, filing, "
        "near day high, near day low, large, mid, small, sector <name>")
EXAMPLE = "large and up 1% and volume 3x and no filing"


def parse(text: str) -> list[tuple[str, str]]:
    out = []
    for part in (p.strip() for p in re.split(r"\band\b|,", str(text).lower())):
        if not part:
            continue
        for name, pattern in CLAUSES:
            m = re.fullmatch(pattern, part)
            if m:
                out.append((name, m.group(1) if m.groups() else ""))
                break
        else:
            raise NoData(f"“{part[:40]}” is not understood. The scanner knows: {HELP}. Join them with “and”.")
    if not out:
        raise NoData(f"Write conditions, for example: {EXAMPLE}.")
    return out


def facts(store: Store, v: View) -> pd.DataFrame:
    """One row per stock as the session stood: every figure a clause can ask about."""
    with np.errstate(invalid="ignore", divide="ignore"):
        traded = np.nansum(np.where(np.isfinite(v.usual_volume), v.volume, np.nan), axis=0)
        usual = np.nansum(np.where(np.isfinite(v.volume), v.usual_volume, np.nan), axis=0)
        high = pd.DataFrame(v.high).max().to_numpy("float32")
        low = pd.DataFrame(v.low).min().to_numpy("float32")
        out = pd.DataFrame({"last": v.last, "move": v.last / v.prev_close - 1, "gap": v.day_open / v.prev_close - 1,
                            "volume": np.where(usual > 0, traded / usual, np.nan), "range": mean(v.range_x[1:]) if v.n > 1 else np.nan,
                            "to_high": 1 - v.last / high, "to_low": v.last / low - 1}, index=v.names)
    out["filing"] = out.index.isin(list(news_today(store, v)))
    path = store.processed / "m500_days.parquet"
    out["segment"], out["sector"] = None, None
    if path.exists():
        m = pd.read_parquet(path, columns=["symbol", "segment", "sector", "event_time"])
        m = m[m.event_time.dt.strftime("%Y-%m-%d") <= v.day].drop_duplicates("symbol", keep="last").set_index("symbol")
        out["segment"], out["sector"] = m.segment.reindex(out.index), m.sector.reindex(out.index)
    return out


def apply(f: pd.DataFrame, clauses: list[tuple[str, str]]) -> pd.Series:
    keep = f["last"].notna()
    for name, arg in clauses:
        if name in ("segment", "sector"):
            if f[name].isna().all():
                raise NoData(f"No {name} list is stored on this computer.")
            keep &= f[name].fillna("").str.lower().str.contains(arg.strip(), regex=False)
            continue
        x = float(arg) if arg else 0.0
        keep &= {"up": lambda: f.move >= x / 100, "down": lambda: f.move <= -x / 100, "gapup": lambda: f.gap >= x / 100,
                 "gapdown": lambda: f.gap <= -x / 100, "volume": lambda: f.volume >= x, "range": lambda: f["range"] >= x,
                 "priceover": lambda: f["last"] >= x, "priceunder": lambda: f["last"] <= x, "nofiling": lambda: ~f.filing,
                 "filing": lambda: f.filing, "high": lambda: f.to_high <= 0.005, "low": lambda: f.to_low <= 0.005}[name]()
    return keep


@card("scan", "Plain-English scanner", "Where the action is", "Type conditions such as “up 1% and volume 3x and no filing”; the grammar is fixed.",
      "Stored 5-minute bars, stored filings and the Nifty 500 list", (param("scan", "Conditions", EXAMPLE), DAY, AT))
def scan(store: Store, scan: str = EXAMPLE, day: str = "", at: str = "") -> dict:
    clauses = parse(scan)
    v = view(store, day, at)
    f = facts(store, v)
    hit = f[apply(f, clauses)].sort_values("volume", ascending=False)
    rows = [[link(v, v.names.index(s)), signed(float(r.move)), times(float(r.volume)), times(float(r["range"])), f"{r['last']:,.2f}",
             "yes" if r.filing else "none stored"] for s, r in hit.head(60).iterrows()]
    return {"asof": v.asof, "tiles": [["Matches", str(len(hit)), f"of {int(f['last'].notna().sum())} names"]],
            "tables": [table(["Stock", "Since previous close", "Volume vs usual", "Range vs usual", "Last stored price", "Filing since last close"], rows)],
            "notes": [f"Understood as: {', '.join(f'{n} {a}'.strip() for n, a in clauses)}.",
                      "A match is a description of the stored session, not a reason to trade. “No filing” means none is stored here, not that there is no news.",
                      f"Words the scanner knows: {HELP}."]}
