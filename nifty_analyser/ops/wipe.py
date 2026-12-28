"""Remove what is personal: the decision journal and any trade files, here and in the backup copies (T-298).
Holdings live only in the browser and are cleared there by the same button. Market data and the forecast records
are not personal and are not touched."""
from __future__ import annotations

from pathlib import Path

PERSONAL = ("journal_ledger.jsonl", "trades_ledger.jsonl", "result_notice.json", "result_notice_seen.json",
            "thresholds.json", "thresholds_state.json")
UNFINISHED = "wipe_unfinished"      # left when a copy could not be removed, so that pressing again still looks for it


def backup_folder(processed: Path) -> Path | None:
    setting = Path(processed) / "backup_dir.txt"
    text = setting.read_text().strip() if setting.exists() else ""
    return Path(text).expanduser() if text else None


def personal_files(processed: Path) -> list[Path]:
    """Every existing copy: the live file and each dated backup folder. Only the exact names in PERSONAL."""
    folders = [Path(processed)]
    target = backup_folder(processed)
    if target and target.is_dir():
        # suspect-ledgers-* are copies the backup set aside; they hold the journal too
        folders += sorted(p for pattern in ("nifty-ledgers-*", "suspect-ledgers-*") for p in target.glob(pattern) if p.is_dir())
    found = [folder / name for folder in folders for name in PERSONAL if (folder / name).is_file()]
    # the daily encrypted copies hold these ledgers too and cannot be edited: they go, and the next backup makes a new one
    if not target or not (found or (Path(processed) / UNFINISHED).exists()):
        return found
    # also a copy made by hand (ledger_crypt copy) into the backup folder itself
    return found + sorted((target / "encrypted").glob("nifty-ledgers-*.enc")) + sorted(target.glob("nifty-ledgers-*.enc"))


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
    if failed:
        (Path(processed) / UNFINISHED).touch()
    elif not (target and not target.is_dir()):
        (Path(processed) / UNFINISHED).unlink(missing_ok=True)
    return {"removed": removed, "failed": failed, "backup_unreachable": bool(target and not target.is_dir())}
