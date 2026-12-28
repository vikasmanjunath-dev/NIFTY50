import json
import shutil
import subprocess
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "nifty_analyser" / "web"


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_the_closing_time_note_shows_only_while_the_usual_mixes_regimes():
    ui = (WEB / "ui.js").read_text()
    source = ui[ui.index("const CLOSE_CHANGES"):ui.index("export function download(")].replace("export ", "")
    cases = [["2026-07-31", 60], ["2026-08-10", 20], ["2026-12-04", 60], ["2026-12-07", 20], ["2026-12-28", 20], ["2027-01-29", 20], ["2027-01-29", 60], ["2027-06-01", 60]]
    script = source + f"console.log(JSON.stringify({json.dumps(cases)}.map(([d, n]) => !!regimeNote(d, n))));"
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out == [False, True, False, True, True, False, True, False]


def test_the_scan_export_carries_source_and_as_of_rows():
    js = (WEB / "intraday.js").read_text()
    assert "csvHead(" in js and "scanner(health.as_of)" in js and "/api/i500/scan.csv?${params()}" in js
