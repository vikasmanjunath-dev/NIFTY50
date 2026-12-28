"""Set up the data on a fresh clone (T-328). Checks Python, the libraries and OpenMP, then downloads and builds in order. Safe to rerun: finished
steps are skipped. Each step prints its minutes and the run
prints the total. The timed run by a second person (T-328) is the owner's to arrange. The downloads need the internet and take most of the time.

  python3 scripts/first_run.py            # run
  python3 scripts/first_run.py --check    # only check the machine and list what is left
  python3 scripts/first_run.py --again    # forget finished steps"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "requirements.txt").exists())
sys.path.insert(0, str(ROOT))
from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.ops import pyversion

# (script, arguments, required). The last step is the ordinary evening run: it adds macro series, forecasts and builds what the pages read.
STEPS = [
    ("backfill_bars.py", (), True),
    ("backfill_global.py", (), True),
    ("backfill_board_meetings.py", (), True),
    ("backfill_announcements.py", (), True),
    ("backfill_delivery.py", (), False),
    ("backfill_fii_dii.py", (), False),
    ("backfill_fundamentals.py", (), False),
    ("backfill_bhav500.py", (), False),
    ("fetch_index_lists.py", (), False),
    ("fetch_corporate_actions.py", (), False),
    ("build_bars500.py", (), False),
    ("backfill_meetings500.py", ("--members",), False),
    ("daily_refresh.py", (), True),
]


def problems(root: Path = ROOT, installed=metadata.version) -> list[str]:
    found = [text] if (text := pyversion.problem()) else []
    for line in (root / "requirements.txt").read_text().splitlines():
        if m := re.match(r"\s*([A-Za-z0-9_.\-]+)==([^\s#;]+)", line):
            try:
                have = installed(m[1])
            except metadata.PackageNotFoundError:
                have = None
            if have != m[2]:
                found.append(f"{m[1]} {m[2]} needed, {have or 'not installed'}: run pip install -r requirements.txt")
    return found


def openmp_problem(load=lambda: __import__("lightgbm")) -> str | None:
    try:
        load()
    except OSError:
        return "LightGBM cannot load OpenMP: run brew install libomp"
    except ImportError:
        pass        # reported by the library check
    return None


def script_path(name: str, root: Path = ROOT) -> Path:
    """Found by name, so it still works when scripts/ is arranged into folders."""
    found = sorted((root / "scripts").rglob(name))
    if len(found) != 1:
        raise FileNotFoundError(f"expected one scripts/**/{name}, found {len(found)}")
    return found[0]


def setup(state_file: Path, steps=STEPS, run=subprocess.run, root: Path = ROOT) -> list[str]:
    """Run what is left. Returns the failed scripts; a required failure stops the run."""
    done = set(json.loads(state_file.read_text())) if state_file.exists() else set()
    failed = []
    for script, args, required in steps:
        if script in done:
            continue
        print(f"== {script}", flush=True)
        started = time.time()
        code = run([sys.executable, str(script_path(script, root)), *args], cwd=root).returncode
        print(f"== {script}: {'ok' if code == 0 else f'failed ({code})'} in {(time.time() - started) / 60:.1f} min", flush=True)
        if code == 0:
            done.add(script)
            part = state_file.with_name(state_file.name + ".tmp")     # by hand: pandas may not be installed yet
            part.write_text(json.dumps(sorted(done)))
            part.replace(state_file)
        else:
            failed.append(script)
            if required:
                break
    return failed


def main():
    state_file = DATA_PROCESSED_DIR / "first_run.json"
    found = problems() + ([p] if (p := openmp_problem()) else [])
    if found:
        sys.exit("fix these first:\n  " + "\n  ".join(found))
    if "--again" in sys.argv:
        state_file.unlink(missing_ok=True)
    if "--check" in sys.argv:
        done = json.loads(state_file.read_text()) if state_file.exists() else []
        print("machine ok; steps left:", ", ".join(s for s, _, _ in STEPS if s not in done) or "none")
        return
    started = time.time()
    failed = setup(state_file)
    print(f"total {(time.time() - started) / 60:.1f} min")
    if failed:
        sys.exit(f"failed: {', '.join(failed)}. Run again to retry.")
    print("ready: open 'Nifty Analyser.command'")


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
