"""After labelling: agreement of the human grades with the local LLM judges (and with the third LLM rater's grades where both exist).
Only the `human_grade` column counts as human; model grades are never read into it. With no or too few labels it says so and writes nothing.
Run: python3 scripts/oneoff/human_agreement.py"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nifty_analyser.documents.judge import load_human_labels, weighted_kappa

REPORTS = Path(__file__).resolve().parents[2] / "reports"
MINIMUM = 30


def main() -> int:
    sheet = Path(os.environ.get("STM_LABEL_SHEET") or REPORTS / "label_sheet.csv")
    labels = load_human_labels(sheet)
    table = pd.read_csv(sheet, dtype={"query_id": str, "doc_id": str})
    total = len(table)
    table["human"] = [labels.get(q, {}).get(d, np.nan) for q, d in zip(table.query_id, table.doc_id)]
    table = table.dropna(subset=["human"])
    if len(table) < MINIMUM:
        have = "no human labels yet" if table.empty else f"only {len(table)} human labels"
        print(f"{have} ({total} pairs on the sheet); {MINIMUM} are needed for an agreement estimate. Nothing is reported.\n"
              "A person labels them with: python3 scripts/oneoff/label_cli.py")
        return 0
    rounded = np.rint(table.llm_grade).astype(int)
    out = {"n_human": len(table), "spearman_vs_local_judges": round(float(spearmanr(table.human, table.llm_grade)[0]), 3),
           "weighted_kappa_vs_rounded_judges": round(weighted_kappa(table.human.astype(int), rounded), 3),
           "within1": round(float((np.abs(table.human - rounded) <= 1).mean()), 3),
           "human_mean": round(float(table.human.mean()), 3), "judge_mean": round(float(table.llm_grade.mean()), 3)}
    third = sheet.with_name("rater3_sample.csv")
    if third.exists():
        both = pd.read_csv(third, dtype={"query_id": str, "doc_id": str})[["query_id", "doc_id", "rater3_grade"]].merge(table, on=["query_id", "doc_id"])
        if len(both) >= 20:
            out["n_overlap_with_rater3"] = len(both)
            out["spearman_human_vs_rater3"] = round(float(spearmanr(both.human, both.rater3_grade)[0]), 3)
    print(json.dumps(out, indent=1))
    sheet.with_name("human_agreement.json").write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
