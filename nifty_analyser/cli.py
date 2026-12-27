"""Shared by the scripts that do not use argparse."""
import sys


def help_only(doc: str | None) -> None:
    """Print the script's description and stop when -h or --help is given, before any work (B-131)."""
    if {"-h", "--help"} & set(sys.argv[1:]):
        print((doc or "No description. Read the top of the script.").strip())
        raise SystemExit(0)
    sys.excepthook = explain_missing


def explain_missing(kind, error, trace) -> None:
    """A data file that is not there gets a sentence naming it; every other error keeps its traceback."""
    if issubclass(kind, FileNotFoundError) and error.filename:
        print(f"Missing file: {error.filename}\nOn a new copy, run scripts/daily_refresh.py first.", file=sys.stderr)
    else:
        sys.__excepthook__(kind, error, trace)
