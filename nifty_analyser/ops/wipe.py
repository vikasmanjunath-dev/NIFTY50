"""Remove what is personal: the decision journal and any trade files, here and in the backup copies (T-298).
Holdings live only in the browser and are cleared there by the same button. Market data and the forecast records
are not personal and are not touched."""
from __future__ import annotations

from pathlib import Path

PERSONAL = ("journal_ledger.jsonl", "trades_ledger.jsonl")


def backup_folder(processed: Path) -> Path | None:
    setting = Path(processed) / "backup_dir.txt"
    text = setting.read_text().strip() if setting.exists() else ""
    return Path(text).expanduser() if text else None


def personal_files(processed: Path) -> list[Path]:
    """Every existing copy: the live file and each dated backup folder. Only the exact names in PERSONAL."""
    folders = [Path(processed)]
    target = backup_folder(processed)
    if target and target.is_dir():
        folders += sorted(p for p in target.glob("nifty-ledgers-*") if p.is_dir())
    found = [folder / name for folder in folders for name in PERSONAL if (folder / name).is_file()]
    # the daily encrypted copies hold these ledgers too and cannot be edited: they go, and the next backup makes a new one
    return found + (sorted((target / "encrypted").glob("nifty-ledgers-*.enc")) if found and target else [])


def wipe(processed: Path) -> dict:
    """{removed, failed}. A file that cannot be removed is named, never counted as gone."""
    removed, failed = 0, []
    for path in personal_files(processed):
        try:
            path.unlink()
            removed += 1
        except OSError:
            failed.append(str(path))
    target = backup_folder(processed)
    return {"removed": removed, "failed": failed, "backup_unreachable": bool(target and not target.is_dir())}
