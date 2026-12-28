"""B-305: in late December the corporate-action fetch also asks for next year's announced ex-dates."""
import pandas as pd

from scripts import fetch_corporate_actions as fca


def _fetch(monkeypatch, tmp_path, answer):
    asked = []

    class Opener:
