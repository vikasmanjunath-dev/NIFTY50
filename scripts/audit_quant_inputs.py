"""Which stock-measure pairs cannot be shown, and why (T-222). Writes reports/quant_inputs.json."""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd

from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.instrument_master import NIFTY50
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.features.quant.company import Actions, company_facts
from nifty_analyser.features.quant.facts import stock_facts

INDEX_FILES = ("nifty", "sp500", "india_vix")


def main() -> None:
    raw = json.loads((DATA_RAW_DIR / "corporate_actions.json").read_text())
    actions = Actions(raw if isinstance(raw, list) else next(v for v in raw.values() if isinstance(v, list)))
    quarters = pd.concat([pd.read_parquet(DATA_RAW_DIR / f"{n}.parquet") for n in ("fundamentals_nifty50", "insurance_fundamentals_nifty50")])
    bars = load_universe_bars()
    as_of = bars.event_time.max()
    unusable, restated, stocks = [], [], 0
    for iid, stock in NIFTY50.items():
        own = bars[(bars.instrument_id == iid) & bars.close.notna()].sort_values("event_time")
        if own.empty:
            unusable.append({"stock": iid, "measure": "all", "reason": "no price bars"})
            continue
        stocks += 1
        symbols = (stock.symbol, *stock.aliases)
        unusable += [{"stock": iid, "measure": k, "reason": f"only {v['n']} sessions of prices"} for k, v in stock_facts(own).items() if v["value"] is None]
        _, reasons = company_facts(quarters[quarters.instrument_id == iid], actions, symbols, float(own.close.iloc[-1]), as_of)
        unusable += [{"stock": iid, "measure": k, "reason": v} for k, v in reasons.items()]
        recent = actions.factors[actions.factors.symbol.isin(symbols) & (actions.factors.ex_date > as_of.tz_localize(None) - pd.DateOffset(years=1))]
        restated += [{"stock": iid, "ex_date": str(r.ex_date.date()), "factor": round(float(r.factor), 4)} for r in recent.itertuples()]
    indexes = {n: str(pd.to_datetime(pd.read_parquet(DATA_RAW_DIR / "global" / f"{n}.parquet").available_time.max()).date())
               for n in INDEX_FILES if (DATA_RAW_DIR / "global" / f"{n}.parquet").exists()}
    sectors = Counter(s.sector for s in NIFTY50.values())
    report = {"as_of": str(as_of.date()), "stocks_with_prices": stocks, "unusable": unusable, "eps_restated_for": restated,
              "index_last_dates": indexes, "sector_sizes": dict(sectors.most_common()),
              "sectors_too_small_to_compare": sorted(s for s, n in sectors.items() if n < 5)}
    (ROOT / "reports" / "quant_inputs.json").write_text(json.dumps(report, indent=1) + "\n")
    print(f"{stocks} stocks, {len(unusable)} unusable pairs:", dict(Counter(u["reason"][:40] for u in unusable).most_common(8)))
    print("restated:", restated, "\nindexes:", indexes)


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
