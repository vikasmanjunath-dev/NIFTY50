"""Old NSE symbols and what each is called now, from the exchange's symbol-change list (F-202)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def renames(raw: Path) -> dict[str, list[str]]:
    """{old symbol: [current symbol, date of the latest change]}; empty when the list is missing or unreadable."""
    try:
        t = pd.read_csv(raw / "symbol_changes.csv", skipinitialspace=True).rename(columns=str.strip)
        t = pd.DataFrame({"old": t["OLD SYMBOL"].str.strip(), "new": t["NEW SYMBOL"].str.strip(),
                          "on": pd.to_datetime(t["EFFECTIVE DATE"].str.strip(), format="%d-%b-%Y", errors="coerce")}).dropna()
    except (OSError, KeyError, ValueError):
        return {}
    step = {r.old: (r.new, r.on) for r in t.sort_values("on").itertuples(index=False, name="Change")}
    out = {}
    for old in step:
        at, on, seen = old, None, {old}
        # Follow a chain of renames forward in time; a symbol handed back or reused stops it.
        while at in step and step[at][0] not in seen and (on is None or step[at][1] >= on):
            at, on = step[at]
            seen.add(at)
        if on is not None:          # a row that renames a symbol to itself says nothing
            out[old] = [at, str(on.date())]
    return out
