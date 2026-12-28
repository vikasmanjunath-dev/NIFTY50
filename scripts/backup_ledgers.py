"""Copy the forward ledgers (they cannot be recreated) to a folder outside the project, verify the copies, keep the last 12.
Run: python3 scripts/backup_ledgers.py <folder>. The daily refresh runs it when data/processed/backup_dir.txt names a folder."""
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.ledger_crypt import ENV, HAND_FILES, encrypted_copy

KEYCHAIN_ITEM = "stm-ledger-pass"


def backup(source: Path, target: Path, stamp: str, keep: int = 12, project: Path = ROOT) -> list[str]:
    target = Path(target).expanduser().resolve()
    if target == project or project in target.parents:
        raise ValueError("choose a folder outside the project: a copy beside the original is not a backup")
    ledgers = sorted(Path(source).glob("*ledger*.jsonl"))
    if not ledgers:
        raise ValueError(f"no ledgers in {source}")
    folder = target / f"nifty-ledgers-{stamp}"
    before = [p for p in _dated(target) if p != folder]
    # A dated name is given only to a complete, checked copy: half a copy must never be the newest one, or count among the 12 (B-216).
    part, suspect = target / f"{folder.name}.part", target / f"suspect-ledgers-{stamp}"
    part.mkdir(parents=True, exist_ok=True)
    broken = []
    try:
        for ledger in ledgers:
            shutil.copy2(ledger, part / ledger.name)
            if not AuditLog(part / ledger.name).verify()[0]:
                broken.append(ledger.name)
        for name in HAND_FILES:
            if (Path(source) / name).is_file():
                shutil.copy2(Path(source) / name, part / name)
    except OSError:
        shutil.rmtree(part, ignore_errors=True)
        raise
    if broken:  # keep older copies: they may be the last good ones
        shutil.move(part, suspect)
        raise ValueError(f"copied, but the hash chain does not verify: {', '.join(broken)}")
    # A ledger cut short still has a valid chain. They only ever grow, so each must begin with the last copy's bytes (B-145).
    cut = [p.name for p in (before[-1].glob("*ledger*.jsonl") if before else ())
           if not (part / p.name).exists() or not (part / p.name).read_bytes().startswith(p.read_bytes())]
    if cut:
        shutil.move(part, suspect)     # kept for inspection, never used as the next run's yardstick
        raise ValueError(f"shorter or changed since the last backup, older copies kept: {', '.join(sorted(cut))}. Restore from {before[-1].name} (docs/OPERATIONS.md)")
    shutil.rmtree(folder, ignore_errors=True)     # the same second run twice
    part.rename(folder)
    for old in _dated(target)[:-keep]:
        shutil.rmtree(old)
    return [ledger.name for ledger in ledgers]


def _dated(target: Path) -> list[Path]:
    """The dated backup folders, oldest first. An encrypted copy kept in the same folder is a file and is not one."""
    return sorted(p for p in target.glob("nifty-ledgers-*") if p.is_dir() and p.suffix != ".part")


def add_to_latest(ledger: Path, target: Path, project: Path = ROOT) -> str | None:
    """Put one ledger written after the day's backup into that backup, verified. No new folder, so the 12 kept copies stay 12 days."""
    target = Path(target).expanduser().resolve()
    if target == project or project in target.parents:
        raise ValueError("choose a folder outside the project: a copy beside the original is not a backup")
    folders = _dated(target)
    if not folders or not Path(ledger).exists():
        return None
    part = folders[-1] / f"{Path(ledger).name}.part"      # the copy already there stays until the new one is checked
    try:
        shutil.copy2(ledger, part)
        if not AuditLog(part).verify()[0]:
            raise ValueError(f"copied, but the hash chain does not verify: {Path(ledger).name}")
        part.replace(folders[-1] / Path(ledger).name)
    finally:
        part.unlink(missing_ok=True)
    return folders[-1].name


def stored_passphrase(env=os.environ, run=subprocess.run, platform=sys.platform) -> str | None:
    """STM_LEDGER_PASS, else the macOS Keychain item the owner made. Never written by this app."""
    if env.get(ENV) or platform != "darwin":
        return env.get(ENV) or None
    try:
        done = run(["security", "find-generic-password", "-s", KEYCHAIN_ITEM, "-w"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.rstrip("\n") or None if done.returncode == 0 else None


def encrypt_into(source: Path, target: Path, passphrase: str, stamp: str, keep: int = 12, project: Path = ROOT) -> Path:
    """The encrypted copy beside the plain ones, in its own folder so that pruning the dated folders never touches it."""
    folder = Path(target).expanduser() / "encrypted"
    out = encrypted_copy(source, folder, passphrase, stamp, project=project)
    for old in sorted(folder.glob("nifty-ledgers-*.enc"))[:-keep]:
        old.unlink()
    return out


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    try:
        names = backup(DATA_PROCESSED_DIR, sys.argv[1], stamp)
    except (ValueError, OSError) as exc:
        sys.exit(f"backup failed: {exc}")
    print(f"backed up and verified: {', '.join(names)}")
    passphrase = stored_passphrase()
    if not passphrase:
        print("no encrypted copy: no passphrase stored (docs/OPERATIONS.md)")
        return
    try:
        print(f"encrypted copy written: {encrypt_into(DATA_PROCESSED_DIR, sys.argv[1], passphrase, stamp).name}")
    except (ValueError, OSError) as exc:
        sys.exit(f"encrypted copy failed: {exc}")


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
