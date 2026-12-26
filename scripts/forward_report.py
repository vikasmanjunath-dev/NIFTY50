"""Write a plain-text report of the forward record (data/processed/forward_report.md): what has been forecast, what has matured,
and how it scored. Run: python3 scripts/forward_report.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.vol_forecast import late_dates, score
from nifty_analyser.data.timestamps import write_text_atomic


def score_lines(scores: dict) -> list[str]:
    lines = []
    for horizon, s in sorted(scores.items(), key=lambda kv: int(kv[0])):
        auc = "-" if s["auc"] is None else f"{s['auc']:.3f}"
        cover = f", price range held {s['coverage_90']:.0%}" if "coverage_90" in s else ""
        ci = f" (95% interval {s['auc_ci95'][0]:.2f}-{s['auc_ci95'][1]:.2f})" if "auc_ci95" in s else " (too few dates for an interval)"
        lines.append(f"- {horizon}-day: {s['n']} graded, accuracy {s['accuracy']:.1%}, AUC {auc}{ci}{cover}")
    return lines


def render(ledger, scores: dict, everything: dict | None = None, late: list[str] = ()) -> str:
    entries = [e["payload"] for e in ledger.read() if e["kind"] == "vol_forecast"]
    lines = ["# Forward record", "", f"Hash chain intact: {'yes' if ledger.verify()[0] else 'NO'}", "",
             "| Data date | Horizon | Stocks | Model |", "|---|---|---|---|"]
    lines += [f"| {p['date']} | {p['horizon_days']}-day | {len(p['forecasts'])} | {p.get('model', '-')} |" for p in entries]
    lines += ["", "## Scores (matured forecasts only)", ""]
    if not scores:
        lines.append("Nothing has matured yet.")
    lines += score_lines(scores)
    if late:
        lines += ["", f"Saved after the next session had opened, so not counted above (D-015): {', '.join(late)}.", "", "All records, late ones included:", ""]
        lines += score_lines(everything or {})
    dates = len({p["date"] for p in entries} - set(late))
    lines += ["", f"Only {dates} data date(s) recorded in time. Forecasts made on nearby dates overlap, so judge the model after months, not days."]
    return "\n".join(lines) + "\n"


def main():
    ledger = AuditLog(DATA_PROCESSED_DIR / "vol_ledger.jsonl")
    bars = load_universe_bars()
    text = render(ledger, score(ledger, bars), score(ledger, bars, include_late=True), late_dates(ledger, bars))
    write_text_atomic(DATA_PROCESSED_DIR / "forward_report.md", text)
    print(text)


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
