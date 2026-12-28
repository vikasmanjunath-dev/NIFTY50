"""Runs scripts/daily_refresh.py for the web app's refresh button: one run at a time, in a separate process."""
import fcntl
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "daily_refresh.py"


@contextmanager
def single_instance(path, wait: bool = False):
    """Yields True if this process holds the lock, False if another run already does (button versus daily task)."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True


MIN_FREE_GB = 5.0


def disk_problem(path, minimum_gb: float = MIN_FREE_GB, usage=shutil.disk_usage) -> str | None:
    """Why a refresh must not start: too little free space to write its stores (T-243). None if there is enough."""
    free = usage(path).free / 1e9
    return None if free >= minimum_gb else f"disk: {free:.1f} GB free, need {minimum_gb:g} GB"


class Refresher:
    def __init__(self, command=None, timeout: float = 6 * 3600):     # beyond any run: each step has its own limit, and the run its deadline
        self.command, self.timeout = command or [sys.executable, str(SCRIPT), "--status"], timeout
        self._lock = threading.Lock()
        self.state = {"running": False, "ok": None, "message": ""}

    def start(self) -> bool:
        """False if a run is already in progress."""
        with self._lock:
            if self.state["running"]:
                return False
            self.state = {"running": True, "ok": None, "message": ""}
        threading.Thread(target=self._run, daemon=True).start()
        return True

    def _run(self):
        try:
            # its own process group, so that a time-out also stops the step it is running: an orphan would write on with the lock released
            with subprocess.Popen(self.command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=SCRIPT.parents[1],
                                  start_new_session=True) as child:
                try:
                    out, err = child.communicate(timeout=self.timeout)
                except BaseException:
                    os.killpg(child.pid, signal.SIGKILL)
                    raise
            lines = (out + err).strip().splitlines()
            ok, message = child.returncode == 0, lines[-1][:300] if lines else ""
        except Exception as exc:  # noqa: BLE001
            ok, message = False, str(exc)[:300]
        self.state = {"running": False, "ok": ok, "message": message}


def refresh_macro(names, ingest, sleep=None) -> list[str]:
    """Download each macro series; those that fail are tried twice more, a minute apart (India VIX failed in 11 of 30 runs, T-214). The waits are shared, so
    an outage costs two minutes however many series there are. Returns the names that still failed; their cached values stay in use."""
    sleep = sleep or time.sleep
    pending = list(names)
    for attempt in range(3):
        if attempt:
            sleep(60)
        errors = {}
        for name in pending:
            try:
                ingest(name)
            except RuntimeError as exc:
                errors[name] = exc
        pending = list(errors)
        if not pending:
            break
    for exc in (errors.values() if pending else []):
        print(f"macro refresh failed, keeping cache: {exc}")
    return pending
