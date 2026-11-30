import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "live_check.sh"
pytestmark = pytest.mark.skipif(not shutil.which("zsh"), reason="zsh not installed")


def run(tmp_path, dates):
    """Run the check with a stand-in curl that serves the given dates, one per call."""
    (tmp_path / "dates").write_text("".join(f"{d}\n" for d in dates))
    curl = tmp_path / "curl"
    curl.write_text(f'#!/bin/sh\nf="{tmp_path}/dates"\nd=$(head -1 "$f"); [ "$(wc -l < "$f")" -gt 1 ] && sed -i.bak 1d "$f"\n'
                    'printf \'{"data_date":"%s"}\' "$d"\n')
    curl.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}", "LIVE_TRIES": "3", "LIVE_WAIT": "0", "ZDOTDIR": str(tmp_path)}
    return subprocess.run(["zsh", "-f", str(SCRIPT), '"data_date":"2026-11-30"'], env=env, capture_output=True, text=True)


def test_waits_for_a_new_deploy_to_appear(tmp_path):
    out = run(tmp_path, ["2026-11-27", "2026-11-27", "2026-11-30"])
    assert out.returncode == 0 and "live check ok" in out.stdout


def test_fails_when_the_old_data_stays(tmp_path):
    out = run(tmp_path, ["2026-11-27"])
    assert out.returncode == 1 and "live check failed" in out.stdout
