"""Stop early with a clear message on a Python the pinned libraries were not tested with (T-254)."""
import sys

WANTED = (3, 12)


def problem(version=sys.version_info) -> str | None:
    if tuple(version[:2]) == WANTED:
        return None
    return f"this project needs Python {WANTED[0]}.{WANTED[1]}; found {version[0]}.{version[1]}"


def require() -> None:
    if text := problem():
        sys.exit(text)
