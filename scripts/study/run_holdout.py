"""Open the holdout once for the chosen candidates (T-229). Pass rule: docs/QUANT_RULE.md. Refuses to run a second time."""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "reports" / "holdout.json"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verdicts(loss1: dict, loss5: dict, beta: dict, cov: dict) -> dict:
    """The four pass rules, applied to the holdout numbers."""
    def covers(m):
        lo, hi = m["confirm"]["interval_90"]
        return lo <= 0.05 <= hi

    base1, new1 = loss1["historical_250"], loss1["ewma_student5"]
    return {"loss_1d_student": bool(covers(new1) and new1["confirm"]["pinball_bp"] < base1["confirm"]["pinball_bp"]),
            "loss_5d_baseline": bool(covers(loss5["historical_250"])),
            "beta_shrunk": bool(beta["shrunk"]["confirm"]["rmse"] < beta["ols_250"]["confirm"]["rmse"]),
            "mix_ewma": bool(0.9 <= cov["ewma"]["confirm"]["std_z"] <= 1.1 and cov["ewma"]["confirm"]["qlike"] <= cov["sample_250"]["confirm"]["qlike"])}


def main() -> None:
    if OUT.exists():
        sys.exit("the holdout has been opened; reports/holdout.json is the only run")
    loss, beta, cov = _load("run_var_study"), _load("run_beta_study"), _load("run_cov_study")
    r = loss.load_returns(until=None)
    window = {"development": loss.WINDOWS["development"], "confirm": (loss.HOLDOUT, str(r.index.max().date()))}   # judged as "confirm"
    one, five = (loss.judge(*loss.quantiles(r, h), windows=window) for h in (1, 5))
    b = beta.study(r, beta.load_market(r.index), windows=window)
    vol, sectors = cov.load()
    c = cov.judge(cov.per_date(r, vol, sectors), {"development": cov.WINDOWS["development"], "confirm": window["confirm"]})
    report = {"rule_sha256": hashlib.sha256((ROOT / "docs" / "QUANT_RULE.md").read_bytes()).hexdigest(), "window": window["confirm"],
              "loss_1d": {k: one[k]["confirm"] for k in ("historical_250", "ewma_student5")}, "loss_5d": five["historical_250"]["confirm"],
              "beta": {k: b[k].get("confirm") for k in ("ols_250", "shrunk")}, "mix": {k: c[k]["confirm"] for k in ("sample_250", "ewma")},
              "passes": verdicts(one, five, b, c)}
    OUT.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, separators=(",", ":"), default=float))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
