"""Edit holidays.txt from the System page (F-408). Notes the owner wrote in the file stay; a removed date takes its own line with it."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from nifty_analyser.data.timestamps import write_text_atomic
from nifty_analyser.features.calendar import stored_holidays


def load(path: Path) -> dict:
    return {"dates": sorted(stored_holidays(path))}


def save(dates: list, path: Path) -> dict:
    """Replace the dates, or ValueError naming the first one that is not a real YYYY-MM-DD date."""
    wanted = set()
    for d in dates:
        try:
            if not isinstance(d, str) or date.fromisoformat(d).isoformat() != d:
                raise ValueError
        except ValueError:
            raise ValueError(f"not a date (YYYY-MM-DD): {str(d)[:40]}") from None
        wanted.add(d)
    if len(wanted) > 500:
        raise ValueError("at most 500 dates")
    try:
        old = path.read_text().splitlines()
    except FileNotFoundError:
        old = []
    except UnicodeDecodeError:
        raise ValueError(f"{path.name} is damaged: correct or delete it first") from None
    kept = [line for line in old if not (day := line.split("#")[0].strip()) or day in wanted]
    present = {line.split("#")[0].strip() for line in kept}
    write_text_atomic(path, "".join(f"{line}\n" for line in kept + sorted(wanted - present)))
    return load(path)
