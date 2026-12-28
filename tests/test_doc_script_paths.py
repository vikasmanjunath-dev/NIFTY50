"""F-330: a script path written in the docs points at a file."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# named in the history of what was planned or done; the files were never kept
GONE = {"scripts/backfill_bars_intraday.py", "scripts/run_challengers.py", "scripts/run_mix_calibration.py", "scripts/run_phase1_baseline.py"}


def test_every_script_path_in_the_docs_exists():
    docs = [p for p in ROOT.rglob("*.md") if not {".claude", "data", "node_modules"} & set(p.relative_to(ROOT).parts)]
    missing = {f"{doc.relative_to(ROOT)}: {path}" for doc in docs
               for path in re.findall(r"(?<![\w/.-])scripts/(?:[\w-]+/)*[\w-]+\.py", doc.read_text(errors="replace"))
               if path not in GONE and not (ROOT / path).exists()}
    assert not missing, sorted(missing)
