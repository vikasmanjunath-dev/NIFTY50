"""Shared by the scripts that do not use argparse."""
import sys


def help_only(doc: str | None) -> None:
    """Print the script's description and stop when -h or --help is given, before any work (B-131)."""
    if {"-h", "--help"} & set(sys.argv[1:]):
        print((doc or "No description. Read the top of the script.").strip())
        raise SystemExit(0)
