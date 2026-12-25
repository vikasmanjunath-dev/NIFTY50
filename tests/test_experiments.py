"""A study counts only if the register names it completely (T-258)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_every_register_row_is_complete():
    rows = [l for l in (ROOT / "docs" / "EXPERIMENTS.md").read_text().splitlines() if l.startswith("| 20")]
    assert rows and all(len([c for c in r.split("|")[1:-1] if c.strip()]) == 7 for r in rows)


def test_every_study_report_is_in_the_register():
    register = (ROOT / "docs" / "EXPERIMENTS.md").read_text()
    reports = [p.stem for p in (ROOT / "reports").glob("*.json") if p.stem in ("var_study", "beta_study", "cov_study", "rule_power")]
    assert reports and not [name for name in reports if name not in register]
