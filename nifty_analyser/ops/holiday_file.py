"""Edit holidays.txt from the System page (F-408). Notes the owner wrote in the file stay; a removed date takes its own line with it."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from nifty_analyser.data.timestamps import write_text_atomic
from nifty_analyser.features.calendar import stored_holidays


def load(path: Path) -> dict:
    return {"dates": sorted(stored_holidays(path))}
