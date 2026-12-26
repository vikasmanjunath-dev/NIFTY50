"""B-131: asking a script for help must never do its work (daily_refresh.py --help ran a whole refresh)."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = sorted(p for p in (ROOT / "scripts").rglob("*.py") if p.name != "__init__.py")


@pytest.mark.parametrize("path", SCRIPTS, ids=lambda p: str(p.relative_to(ROOT)))
def test_every_script_guards_help(path):
    source = path.read_text()
    assert "argparse" in source or "help_only(__doc__)" in source


def test_help_only_prints_and_stops(capsys, monkeypatch):
    from nifty_analyser.cli import help_only

    monkeypatch.setattr(sys, "argv", ["x.py", "--help"])
    with pytest.raises(SystemExit) as stop:
        help_only("What it does.\n")
    assert stop.value.code == 0 and capsys.readouterr().out == "What it does.\n"
    monkeypatch.setattr(sys, "argv", ["x.py", "--apply"])
    assert help_only("What it does.") is None


@pytest.mark.parametrize("name", ["daily_refresh.py", "disk_report.py", "study/spike_surveillance.py"])
def test_help_runs_from_outside_the_project(name, tmp_path):
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / name), "--help"], cwd=tmp_path, capture_output=True, text=True,
                          timeout=120, env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.strip()
