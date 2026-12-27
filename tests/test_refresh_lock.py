"""A refresh that is killed half way must not block the next one (BACKLOG_5 A4)."""
import subprocess
import sys
from pathlib import Path

from nifty_analyser.ops.refresh import single_instance

HOLD = """import sys, time
from nifty_analyser.ops.refresh import single_instance
with single_instance(sys.argv[1]) as mine:
    print(mine, flush=True)
    time.sleep(60)
"""


def test_a_killed_run_leaves_the_lock_free(tmp_path):
    lock = tmp_path / "refresh.lock"
    child = subprocess.Popen([sys.executable, "-c", HOLD, str(lock)], stdout=subprocess.PIPE, text=True,
                             cwd=Path(__file__).resolve().parents[1])
    try:
        assert child.stdout.readline().strip() == "True"
        with single_instance(lock) as mine:
            assert not mine
    finally:
        child.kill()
        child.wait()
    with single_instance(lock) as mine:
        assert mine
