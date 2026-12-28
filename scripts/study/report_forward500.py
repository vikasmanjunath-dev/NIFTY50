"""T-306: per-segment forward grading of the 500 track and the K-5 recheck. The rule is docs/FORWARD500_RULE.md, written before the first run.
Run: python3 scripts/study/report_forward500.py  (writes docs/reports/forward500.md)"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nifty_analyser.config import DATA_PROCESSED_DIR, PROJECT_ROOT
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.vol_forecast import LEDGER_KIND, graded_rows

SEGMENTS = ("large", "mid", "small")
SHOW_AUC, JUDGE = 20, 60   # matured in-time data dates
BLOCK, DRAWS = 20, 2000


class SegmentView:
    """The ledger with only the stocks of one segment, so the one grading rule can be reused."""

    def __init__(self, entries, names):
        self.entries = [{**e, "payload": {**e["payload"], "forecasts": [f for f in e["payload"]["forecasts"] if f["instrument_id"] in names]}}
                        for e in entries if e["kind"] == LEDGER_KIND]

    def read(self):
        return self.entries


def auc_interval(rows: pd.DataFrame) -> tuple[float, float]:
    by_date = [(g.y.to_numpy(), g.prob.to_numpy()) for _, g in rows.sort_values("date").groupby("date")]
    rng = np.random.default_rng(0)
    n, values = len(by_date), []
    for _ in range(DRAWS):
        starts = rng.integers(0, n, -(-n // BLOCK))
        idx = ((starts[:, None] + np.arange(BLOCK)) % n).ravel()[:n]
        y = np.concatenate([by_date[i][0] for i in idx])
        if 0 < y.sum() < len(y):
            values.append(roc_auc_score(y, np.concatenate([by_date[i][1] for i in idx])))
    low, high = np.quantile(values, [0.025, 0.975])
    return float(low), float(high)


def verdict(auc: float, low: float) -> str:
    if auc < 0.55 or low < 0.55:
        return "K-5: no forecast for this segment"
    return "keep (KR7.1 met)" if auc >= 0.65 else "keep, labelled weaker"


def assess(rows: pd.DataFrame) -> dict:
    """`rows` are graded, in-time forecasts of one segment."""
    dates = sorted(rows.date.unique())
    out = {"dates": len(dates), "n": len(rows), "first": dates[0] if dates else None, "last": dates[-1] if dates else None,
           "auc": None, "ci95": None, "verdict": "not yet"}
    if len(dates) >= SHOW_AUC and rows.y.nunique() == 2:
        out["auc"], out["ci95"] = float(roc_auc_score(rows.y, rows.prob)), auc_interval(rows)
        out["verdict"] = verdict(out["auc"], out["ci95"][0]) if len(dates) >= JUDGE else "not judged"
    return out


def render(ledger, bars: pd.DataFrame, unseen: dict) -> str:
    entries = [e for e in ledger.read() if e["kind"] == LEDGER_KIND]
    segment = bars.dropna(subset=["segment"]).sort_values("event_time").groupby("instrument_id").segment.last()
    named = {f["instrument_id"] for e in entries for f in e["payload"]["forecasts"]}
    bars_named = bars[bars.instrument_id.isin(named)]
    everything = graded_rows(ledger, bars_named)
    in_time = everything[~everything.late]
    recorded = sorted(e["payload"]["date"] for e in entries)
    matured, late = sorted(in_time.date.unique()), sorted(everything[everything.late].date.unique())
    lines = ["# 500-track forward record and K-5 recheck (T-306)", "",
             "Rule: [FORWARD500_RULE.md](../FORWARD500_RULE.md), committed before this report was first produced.",
             f"Made by `python3 scripts/study/report_forward500.py` from prices up to {bars.event_time.max().date()}. Hash chain intact: "
             f"{'yes' if ledger.verify()[0] else 'NO'}.", "",
             "## Record", "",
             f"- Data dates recorded: {len(recorded)}" + (f" ({recorded[0]} to {recorded[-1]})" if recorded else ""),
             f"- Matured and saved in time: {len(matured)} ({', '.join(matured) or 'none'})",
             f"- Matured but saved after the next session opened, excluded (D-015): {len(late)} ({', '.join(late) or 'none'})",
             f"- Not yet matured (or with no usable price): {len(set(recorded) - set(matured) - set(late))}", "",
             "## Per segment (5-day, forward only)", "",
             "| Segment | Data dates | Graded forecasts | From | To | AUC | 95% interval | Verdict |", "|---|---|---|---|---|---|---|---|"]
    for s in SEGMENTS:
        view = SegmentView(entries, set(segment[segment == s].index))
        rows = graded_rows(view, bars_named)
        a = assess(rows[~rows.late])
        auc = "-" if a["auc"] is None else f"{a['auc']:.3f}"
        ci = "-" if a["ci95"] is None else f"{a['ci95'][0]:.3f} to {a['ci95'][1]:.3f}"
        lines.append(f"| {s} | {a['dates']} | {a['n']} | {a['first'] or '-'} | {a['last'] or '-'} | {auc} | {ci} | {a['verdict']} |")
    lines += ["", f"An AUC is shown from {SHOW_AUC} matured data dates and judged from {JUDGE}. Forecasts on nearby dates share outcome days, "
              "so many stocks on few dates are not much evidence.",
              "", "## K-5", ""]
    if len(matured) < JUDGE:
        lines.append(f"**Not judged on forward data: {len(matured)} matured in-time data date(s), {JUDGE} needed.** "
                     "The last verdict stands (history, `reports/vol_unseen.json`, T-137 and T-154): no segment removed.")
    else:
        lines.append("The forward verdicts are in the table above.")
    lines += ["", "| Segment | History AUC on unseen stocks, 2022 to 2025 | 95% interval |", "|---|---|---|"]
    for s in SEGMENTS:
        e = unseen["segments"][s]
        low, high = e["ci95"] if "ci95" in e else e["auc_ci95"]
        lines.append(f"| {s} | {e['auc']:.3f} | {low:.3f} to {high:.3f} |")
    return "\n".join(lines) + "\n"


def main(out: Path | None = None) -> int:
    bars = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "event_time", "close", "segment"])
    bars["instrument_id"] = "NSE:" + bars.symbol
    unseen = json.loads((PROJECT_ROOT / "reports" / "vol_unseen.json").read_text())
    text = render(AuditLog(DATA_PROCESSED_DIR / "vol_ledger500.jsonl"), bars, unseen)
    out = out or PROJECT_ROOT / "docs" / "reports" / "forward500.md"
    out.write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
