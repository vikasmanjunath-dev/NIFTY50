"""Compute the Quant Lens values shown per stock and for mixes (T-230). Writes data/processed/quant.json in one move,
so a failed run leaves the previous file. Methods are the ones that passed reports/holdout.json."""
import importlib.util
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR
from nifty_analyser.data.index_membership import instrument_ids_as_of
from nifty_analyser.data.instrument_master import NIFTY50
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.eval.mix_risk import correlation, past_multiplier
from nifty_analyser.features.quant.mix_view import episode_moves
from nifty_analyser.data.index_membership import build_membership_change_log
from nifty_analyser.features.event_moves import event_moves
from nifty_analyser.features.quant.attribution import stock_parts
from nifty_analyser.features.quant.company import Actions, company_facts
from nifty_analyser.features.quant.facts import stock_facts
from nifty_analyser.features.quant.limits import limit_flags
from nifty_analyser.features.quant.shocks import sector_slopes
from nifty_analyser.features.quant.stress_corr import split_matrices
from nifty_analyser.features.quant.unusual import unusual
from nifty_analyser.ops import mix_ledger
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.quant_ledger import record

OUT = DATA_PROCESSED_DIR / "quant.json"
HORIZON = 5
LEDGER = DATA_PROCESSED_DIR / "quant_ledger.jsonl"
MIX_LEDGER = DATA_PROCESSED_DIR / "mix_ledger.jsonl"


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def loss_next(quantiles, r: pd.DataFrame) -> dict[str, dict]:
    """The 95% loss for the next 1 and 5 sessions. A blank row after the last date stands for the next session,
    so each method sees exactly the returns up to today."""
    ahead = pd.concat([r, pd.DataFrame(np.nan, index=[r.index[-1] + pd.offsets.BDay()], columns=r.columns)])
    out = {}
    for horizon, method in ((1, "ewma_student5"), (5, "historical_250")):
        q = quantiles(ahead, horizon)[1][method].iloc[-1]
        out[f"var95_{horizon}d"] = {i: {"loss": float(-np.expm1(v)), "method": method} for i, v in q.items() if pd.notna(v)}
    return out


def shrunk_betas(estimates, r: pd.DataFrame, market: pd.Series) -> dict[str, float]:
    past, m = r.tail(250), market.tail(250)
    if m.tail(5).isna().all():                       # the index file is behind the prices: show nothing rather than old betas
        return {}
    ok = (past.notna() & m.notna().to_numpy()[:, None]).sum() >= 200
    return {i: float(v) for i, v in estimates(past.loc[:, ok], m)["shrunk"].items() if np.isfinite(v)}


def current_only(values: dict, stocks: dict, as_of: str) -> dict:
    """Keep values only for names with a price on `as_of`: a figure computed past a name's last bar is about another day."""
    return {i: v for i, v in values.items() if stocks.get(i, {}).get("facts", {}).get("return_1m", {}).get("as_of") == as_of}


def complete(stocks: dict, members, as_of: str, share: float = 0.95) -> bool:
    """The record is written once per date, so only when the day's prices are in, as for the forecast."""
    return len(current_only(dict.fromkeys(members), stocks, as_of)) >= share * len(members)


def past_events(iid: str, symbols: tuple, meetings: pd.DataFrame, actions: Actions, changes: pd.DataFrame, as_of) -> dict[str, list]:
    """Dates of each kind of event up to `as_of`."""
    today = pd.Timestamp(as_of).tz_localize(None).normalize()
    m = meetings[meetings.instrument_id == iid]
    day = m.meeting_date.dt.tz_localize(None)
    mine = lambda t: t[t.symbol.isin(symbols) & (t.ex_date <= today)].ex_date.tolist()
    c = changes[(changes.instrument_id == iid)]
    out = {"results meetings": day[m.is_results.astype(bool) & (day <= today)].tolist(),
           "other board meetings": day[~m.is_results.astype(bool) & (day <= today)].tolist(),
           "ex-dividend days": mine(actions.dividends), "bonus or split days": mine(actions.factors),
           "index changes": [d for d in c.event_time.dt.tz_localize(None) if d <= today]}
    return out


def day_parts(bars: pd.DataFrame, stocks: dict, market_today: float, as_of: str) -> dict:
    """Split of the newest session's move, for names with a price on both of the last two sessions and a beta."""
    moves = {}
    close = bars[bars.close.notna()].assign(day=bars.event_time.dt.strftime("%Y-%m-%d")).pivot_table(index="day", columns="instrument_id", values="close")
    if len(close) >= 2 and close.index[-1] == as_of:
        moves = {i: float(v) for i, v in (close.iloc[-1] / close.iloc[-2] - 1).items() if pd.notna(v) and abs(v) < 0.4}
    betas = {i: s["beta"]["value"] for i, s in stocks.items() if "beta" in s}
    return stock_parts(moves, betas, {i: s["sector"] for i, s in stocks.items()}, market_today) if np.isfinite(market_today) else {}


def mix_inputs(r: pd.DataFrame, multiplier: float) -> dict:
    """EWMA correlation of names with enough recent days, and the level correction for mix volatility."""
    window = r.tail(250)
    names = list(window.columns[window.notna().sum() >= 200])
    corr = correlation(window[names].fillna(0).to_numpy(), "ewma", np.array(names))
    return {"names": names, "correlation": np.round(corr, 4).tolist(), "level_multiplier": round(float(multiplier), 4), "horizon_days": HORIZON,
            "loss_k": 1.561}      # reports/mixvar_study.json


def level_multiplier(cov, r: pd.DataFrame) -> float:
    vol, sectors = cov.load(HORIZON)
    days = cov.per_date(r, vol, sectors, mixes=200)
    z2 = pd.Series({d: float(np.mean((m / s["ewma"]) ** 2)) for d, (m, s) in days.items()}).sort_index()
    return float(past_multiplier(pd.concat([z2, pd.Series(np.nan, index=[z2.index[-1] + pd.offsets.BDay(i) for i in range(1, HORIZON + 1)])]), HORIZON).iloc[-1])


OUT500 = DATA_PROCESSED_DIR / "quant500.json"
BASIS500 = "price return: splits and bonuses adjusted, dividends not added back"
NEEDED500 = 475                                  # KR13.1


def loss500(bars: pd.DataFrame, report: dict, study) -> dict[str, dict]:
    """{symbol: {var95_1d, var95_5d}} only for segment-horizon cells the study passed (T-302); the rest get no figure."""
    out: dict[str, dict] = {}
    for segment, cells in report.get("segments", {}).items():
        shown = {h: c for h, c in cells.items() if c["show"]}
        if not shown:
            continue
        r = study.returns_500(bars[bars.segment == segment])
        ahead = pd.concat([r, pd.DataFrame(np.nan, index=[r.index[-1] + pd.offsets.BDay()], columns=r.columns)])
        for h, cell in shown.items():
            q = study.quantiles(ahead, int(h))[1][cell["method"]].iloc[-1]
            for symbol, v in q.items():
                if pd.notna(v):
                    out.setdefault(symbol, {})[f"var95_{h}d"] = {"loss": float(-np.expm1(v)), "method": cell["method"],
                                                                  "past_breach_rate": cell["holdout"]["breach_rate"]}
    return out


def facts500(bars: pd.DataFrame) -> dict:
    """Facts for today's index members from the price-return store (T-301). Loss figures are added by `loss500`.
    History before a quarantined day is dropped, so no figure spans a bad price."""
    as_of = bars.event_time.max()
    stocks = {}
    for symbol, g in bars[bars.segment.notna() & bars.close.notna()].groupby("symbol"):
        g = g.sort_values("event_time")
        if g.event_time.iloc[-1] != as_of:
            continue
        bad = g.event_time[g.suspect.fillna(False).astype(bool)]
        if len(bad):
            g = g[g.event_time > bad.max()]
        if g.empty:
            continue
        stocks[symbol] = {"segment": g.segment.iloc[-1], "sector": g.sector.iloc[-1], "facts": stock_facts(g)}
        if {"limit_day", "turnover_lacs"} <= set(g.columns):
            stocks[symbol]["limits"] = limit_flags(g)
        if len(bad):
            stocks[symbol]["history_from"] = str(g.event_time.iloc[0].date())
    if "ret" in bars.columns:
        for row in unusual(bars).to_dict("records"):
            if row["symbol"] in stocks:
                stocks[row["symbol"]]["unusual"] = {k: None if pd.isna(row[k]) else row[k] for k in ("move", "move_pct", "volume_pct", "n", "move_rank")}
    return {"as_of": str(as_of.date()), "basis": BASIS500, "stocks": stocks}


def main500() -> None:
    columns = ["symbol", "segment", "sector", "event_time", "close", "ret", "volume", "suspect", "limit_day", "turnover_lacs"]
    bars = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=columns)
    out = facts500(bars)
    study = _script("run_var_study")
    if study.REPORT_500.exists():
        members = bars[bars.segment.notna()]
        for symbol, figures in loss500(members, json.loads(study.REPORT_500.read_text()), study).items():
            if symbol in out["stocks"]:              # priced on the last day
                out["stocks"][symbol].update(figures)
    if len(out["stocks"]) < NEEDED500:           # keep the last good file
        sys.exit(f"facts for only {len(out['stocks'])} names, {NEEDED500} needed")
    tmp = OUT500.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, separators=(",", ":"), allow_nan=False))
    os.replace(tmp, OUT500)
    print(f"500 facts for {len(out['stocks'])} stocks as of {out['as_of']}")


def main() -> None:
    loss, beta, cov = _script("run_var_study"), _script("run_beta_study"), _script("run_cov_study")
    bars = load_universe_bars()
    bars = bars[bars.instrument_id.isin(NIFTY50)]
    as_of = bars.event_time.max()
    r = loss.load_returns(until=None)
    r = r[[c for c in r.columns if c in NIFTY50]]
    raw = json.loads((DATA_RAW_DIR / "corporate_actions.json").read_text())
    actions = Actions(raw if isinstance(raw, list) else next(v for v in raw.values() if isinstance(v, list)))
    quarters = pd.concat([pd.read_parquet(DATA_RAW_DIR / f"{n}.parquet") for n in ("fundamentals_nifty50", "insurance_fundamentals_nifty50")])

    stocks = {}
    meetings = pd.read_parquet(DATA_RAW_DIR / "board_meetings.parquet")
    changes = build_membership_change_log()
    for iid, g in bars[bars.close.notna()].groupby("instrument_id"):
        g = g.sort_values("event_time")
        info = NIFTY50[iid]
        values, reasons = company_facts(quarters[quarters.instrument_id == iid], actions, (info.symbol, *info.aliases), float(g.close.iloc[-1]), as_of)
        stocks[iid] = {"sector": info.sector, "facts": stock_facts(g), "company": values, "company_missing": reasons}
        close = pd.Series(g.close.to_numpy(float), index=pd.DatetimeIndex(g.event_time.dt.tz_localize(None).dt.normalize()))
        stocks[iid]["events"] = event_moves(close, past_events(iid, (info.symbol, *info.aliases), meetings, actions, changes, as_of))
    for key, per_stock in loss_next(loss.quantiles, r).items():
        for iid, value in current_only(per_stock, stocks, str(as_of.date())).items():
            stocks.get(iid, {})[key] = value
    for iid, value in current_only(shrunk_betas(beta.estimates, r, beta.load_market(r.index)), stocks, str(as_of.date())).items():
        stocks.get(iid, {})["beta"] = {"value": value, "method": "shrunk"}
    market = beta.load_market(r.index)
    for iid, parts in day_parts(bars, stocks, float(np.expm1(market.iloc[-1])), str(as_of.date())).items():
        stocks[iid]["today"] = parts
    sector_of = {i: x.sector for i, x in NIFTY50.items()}
    out = {"stress": split_matrices(r, market), "sector_slopes": sector_slopes(r, sector_of), "as_of": str(as_of.date()), "stocks": stocks, "episodes": episode_moves(r, list(stocks)), "mix": mix_inputs(r, level_multiplier(cov, r))}
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, separators=(",", ":"), allow_nan=False))
    os.replace(tmp, OUT)
    if not complete(stocks, instrument_ids_as_of(as_of), out["as_of"]):
        print("loss figures not recorded: prices for", out["as_of"], "are incomplete")
    elif record(AuditLog(LEDGER), out):
        print("loss figures recorded for", out["as_of"])
    latest = DATA_PROCESSED_DIR / "volatility_latest.json"
    if latest.exists() and complete(stocks, instrument_ids_as_of(as_of), out["as_of"]):
        five_day = json.loads(latest.read_text()).get("5", {})
        for kind, label in ((mix_ledger.KIND, "reference"), (mix_ledger.SHADOW_KIND, "shadow")):
            if mix_ledger.record(AuditLog(MIX_LEDGER), out, five_day, kind):
                print(label, "mixes recorded for", out["as_of"])
    print(f"quant values for {len(stocks)} stocks as of {out['as_of']}, mix multiplier {out['mix']['level_multiplier']}")


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main500() if "--500" in sys.argv[1:] else main()
