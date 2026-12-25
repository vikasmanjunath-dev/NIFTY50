"""A macOS notification when the evening run needs a person (T-216). Silent elsewhere; never raises."""
import shutil
import subprocess


def message(failed: list[str], forecast_due: bool) -> str | None:
    """What to say, or None when the run is fine."""
    if forecast_due:
        return "No forecast for the last session yet; run scripts/daily_refresh.py before 09:15."
    if failed:
        return f"Refresh finished with {len(failed)} failed step(s): {', '.join(failed[:3])}"
    return None


def notify(text: str, which=shutil.which, run=subprocess.Popen) -> None:
    tool = which("osascript")
    if not tool:
        return
    safe = text.replace("\\", "").replace('"', "'")     # the text goes inside an AppleScript string
    try:
        run([tool, "-e", f'display notification "{safe}" with title "STM"'])
    except OSError:
        pass
