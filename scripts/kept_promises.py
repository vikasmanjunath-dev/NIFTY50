"""Scoreboard of the app's claims on forward records (T-256). Writes data/processed/kept_promises.json (a daily file must not dirty the repository).
Run: python3 scripts/kept_promises.py"""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.eval.promises import judge, rate, volatility_claims
from nifty_analyser.ops import mix_ledger, quant_ledger
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.vol_forecast import graded_rows
from nifty_analyser.data.timestamps import write_text_atomic


def main() -> None:
    bars = load_universe_bars()
    claims = volatility_claims(graded_rows(AuditLog(DATA_PROCESSED_DIR / "vol_ledger.jsonl"), bars))
    loss = quant_ledger.graded(AuditLog(DATA_PROCESSED_DIR / "quant_ledger.jsonl"), bars)
    claims += [judge(f"{h}-day 95% loss figure", loss[loss.horizon == h].groupby("date").breach.mean(), 0.05, h) for h in (1, 5)]
    ledger = AuditLog(DATA_PROCESSED_DIR / "mix_ledger.jsonl")
    for kind, label in ((mix_ledger.KIND, "mix"), (mix_ledger.SHADOW_KIND, "10-name mix")):
        mixes = mix_ledger.graded(ledger, bars, kind)
        claims += [judge(f"{label} swing size (mean squared, 1 is right)", mixes.set_index("date").z2, 1.0, 5),
                   judge(f"{label} 5-day 95% loss figure", mixes.set_index("date").breach, 0.05, 5)]
    report = {"as_of": str(date.today()), "claims": claims, "kept_rate": rate(claims)}
    write_text_atomic(DATA_PROCESSED_DIR / "kept_promises.json", json.dumps(report, indent=1) + "\n")
    for c in claims:
        print(f"{c['state']:8s} {c['claim']:44s} dates {c['n_dates']}/{c['dates_needed']}" + ("" if c["observed"] is None else f"  observed {c['observed']} [{c['low']}, {c['high']}]"))
    print("kept rate:", report["kept_rate"] if report["kept_rate"] is not None else "nothing can be judged yet")


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
