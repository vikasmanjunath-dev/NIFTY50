"""Loads scripts/daily_refresh.py as a module, without running it."""
import importlib.util
from pathlib import Path


def load():
    path = Path(__file__).resolve().parents[1] / "scripts" / "daily_refresh.py"
    spec = importlib.util.spec_from_file_location("daily_refresh_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
