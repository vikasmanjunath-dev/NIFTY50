"""Human relevance labels: blind to the model's grade, saved as given, and never reported when there are none (T-290)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def sheet(tmp_path, n=40, human=None):
    path = tmp_path / "label_sheet.csv"
    pd.DataFrame({"query_id": ["0"] * n, "query": ["dividends"] * n, "as_of": ["2026-01-01"] * n, "doc_id": [f"d{i}" for i in range(n)],
                  "company": ["AAA"] * n, "text": ["filing"] * n, "llm_grade": [i % 4 + 0.0 for i in range(n)],
                  "human_grade": [""] * n if human is None else human}).to_csv(path, index=False)
    return path


def run(script, path, answers=""):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "oneoff" / script)], input=answers, capture_output=True, text=True,
                          env={**os.environ, "STM_LABEL_SHEET": str(path)})


def test_no_labels_is_said_plainly_and_nothing_is_written(tmp_path):
    out = run("human_agreement.py", sheet(tmp_path))
    assert out.returncode == 0 and "no human labels yet" in out.stdout
    assert not (tmp_path / "human_agreement.json").exists()


def test_the_labeller_never_sees_the_model_grade_and_stops_cleanly(tmp_path):
    path = sheet(tmp_path, n=3)
    out = run("label_cli.py", path, "2\n")   # one answer, then end of input
    assert out.returncode == 0 and "saved; 1 new labels" in out.stdout and "llm" not in out.stdout
    assert pd.read_csv(path).human_grade.notna().sum() == 1


def test_enough_labels_give_an_agreement_figure(tmp_path):
    path = sheet(tmp_path, human=[str(i % 4) for i in range(40)])
    out = run("human_agreement.py", path)
    assert out.returncode == 0, out.stderr
    report = json.loads((tmp_path / "human_agreement.json").read_text())
    assert report["n_human"] == 40 and report["weighted_kappa_vs_rounded_judges"] == 1.0
