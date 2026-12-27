"""A17 results calendar with size: today's announced results meetings and how wide each company's past results days were."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.desk.core import IST, NoData, Store, card, number, param, stock_link, table, times, stored
from nifty_analyser.ops.routes.common import current_symbol


def announced(store: Store, day: str, seen_by: pd.Timestamp | None = None) -> list[str]:
    """Companies whose results meeting on `day` was published before 09:15 that day, before now, and before `seen_by` (a replayed time)."""
    frames = [f for f in (store.parquet("board_meetings.parquet"), store.parquet("board_meetings500.parquet")) if f is not None]
    if not frames:
        raise NoData("No board-meeting notices are stored.")
    m = pd.concat(frames, ignore_index=True)
    known = min(pd.Timestamp(f"{day} 09:15", tz=IST), store.now, seen_by or store.now)
    start = pd.Timestamp(day, tz=IST)          # compared as times: turning 30,000 dates into text took seconds per card (B-301)
    m = m[m.is_results & (m.meeting_date >= start) & (m.meeting_date < start + pd.Timedelta(days=1)) & (m.available_time < known)]
    return sorted({current_symbol(i) for i in m.instrument_id})


@card("results-calendar", "Results meetings, with usual size", "News", "Who meets on results, and how wide their past results days were.",
      "NSE board-meeting notices (stored); desk/baselines.json; reports/catalogue_tables.json", (param("day", "Day", "", "date"), param("days", "Days shown", "5", "number", lo=1, hi=31)))
def results_calendar(store: Store, day: str = "", days="5") -> dict:
    start = pd.Timestamp(day or store.now.date())
    per = store.base["symbols"]
    rows = []
    for offset in range(int(number(days, "Days shown", 1, 31))):
        d = str((start + pd.Timedelta(days=offset)).date())
        for s in announced(store, d):
            b = per.get(stored(s), {})
            n = b.get("results_n", 0)
            rows.append([d, stock_link(s), times(b.get("results_range_x")) if n >= 4 else "too few past results", str(n)])
    if not rows:
        raise NoData("No results meeting is announced for these days.")
    t = store.tables.get("results_days", {}).get("check", {})
    note = (f"Across 58 large stocks in 2025, a results day ranged a median {t['results']['median']}× usual against {t['other_median']}× on other days "
            f"(n={t['results']['n']})." if t else "No pooled figure is stored.")
    return {"asof": str(start.date()), "tables": [table(["Meeting day", "Stock", "Past results days, range vs usual", "Past results counted"], rows)],
            "notes": [note, "The meeting day is not the filing time: many results come after the close and move the next session.",
                      "Company figures use up to the last 8 results in 2022 to 2025; fewer than 4 are not shown."]}
