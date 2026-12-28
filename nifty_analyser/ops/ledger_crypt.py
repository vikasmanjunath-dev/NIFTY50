"""An encrypted copy of the forward ledgers, safe to keep off this machine (T-330). Encryption is OpenSSL's (AES-256, key from your passphrase by
PBKDF2); nothing here is home-made. The passphrase is typed, or read from STM_LEDGER_PASS, and is never written anywhere: lose it and the copy
cannot be read. OpenSSL's `enc` does not authenticate, so restore checks each file's SHA-256 (held inside the encryption) and each hash chain.

  python3 -m nifty_analyser.ops.ledger_crypt copy <folder outside the project>
  python3 -m nifty_analyser.ops.ledger_crypt restore <file.tar.gz.enc> <new empty folder>"""
from __future__ import annotations

import getpass
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
from datetime import datetime
from pathlib import Path

from nifty_analyser.config import DATA_PROCESSED_DIR, PROJECT_ROOT
from nifty_analyser.ops.audit import AuditLog

ENV = "STM_LEDGER_PASS"
MANIFEST = "SHA256.json"
HAND_FILES = ("thresholds.json", "holidays.txt")  # typed by the owner: backed up when present, no hash chain


def _openssl(data: bytes, passphrase: str, *flags: str) -> bytes:
    done = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "600000", "-md", "sha256", "-salt", *flags, "-pass", f"env:{ENV}"],
                          input=data, capture_output=True, env=os.environ | {ENV: passphrase})
    if done.returncode:
        raise ValueError("openssl failed: wrong passphrase or a damaged file")
    return done.stdout


def encrypted_copy(source: Path, target: Path, passphrase: str, stamp: str, project: Path = PROJECT_ROOT) -> Path:
    target = Path(target).expanduser().resolve()
    if target == project or project in target.parents:
        raise ValueError("choose a folder outside the project: a copy beside the original is not a backup")
    if len(passphrase) < 12:
        raise ValueError("use a passphrase of at least 12 characters")
    ledgers = sorted(Path(source).glob("*ledger*.jsonl"))
    if not ledgers:
        raise ValueError(f"no ledgers in {source}")
    files = {p.name: p.read_bytes() for p in ledgers + [Path(source) / n for n in HAND_FILES] if p.is_file()}
    files[MANIFEST] = json.dumps({n: hashlib.sha256(b).hexdigest() for n, b in files.items()}).encode()
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz") as tar:
        for name, body in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
    target.mkdir(parents=True, exist_ok=True)
    out = target / f"nifty-ledgers-{stamp}.tar.gz.enc"
    part = out.with_suffix(".part")
    part.write_bytes(_openssl(packed.getvalue(), passphrase))
    os.replace(part, out)
    return out


def restore(copy: Path, folder: Path, passphrase: str) -> list[str]:
    """Decrypt into `folder` (new or empty) and verify. Nothing is written unless every checksum matches."""
    folder = Path(folder)
    if folder.exists() and any(folder.iterdir()):
        raise ValueError("restore into a new or empty folder, so nothing is overwritten")
    plain = _openssl(Path(copy).read_bytes(), passphrase, "-d")
    try:
        with tarfile.open(fileobj=io.BytesIO(plain), mode="r:gz") as tar:
            files = {m.name: tar.extractfile(m).read() for m in tar.getmembers() if m.isfile() and Path(m.name).name == m.name}
        sums = json.loads(files.pop(MANIFEST))
    except (tarfile.TarError, KeyError, OSError, EOFError, json.JSONDecodeError) as exc:
        raise ValueError("wrong passphrase or a damaged file") from exc
    if sums != {n: hashlib.sha256(b).hexdigest() for n, b in files.items()}:
        raise ValueError("a file does not match its checksum")
    folder.mkdir(parents=True, exist_ok=True)
    for name, body in files.items():
        (folder / name).write_bytes(body)
    broken = [n for n in sorted(files) if n not in HAND_FILES and not AuditLog(folder / n).verify()[0]]
    if broken:
        raise ValueError(f"restored, but the hash chain does not verify: {', '.join(broken)}")
    return sorted(files)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] not in (["copy"], ["restore"]) or len(argv) != {"copy": 2, "restore": 3}[argv[0]]:
        sys.exit(__doc__)
    passphrase = os.environ.get(ENV) or getpass.getpass("passphrase: ")
    try:
        if argv[0] == "copy":
            if not os.environ.get(ENV) and getpass.getpass("again: ") != passphrase:
                sys.exit("the two entries differ")
            out = encrypted_copy(DATA_PROCESSED_DIR, argv[1], passphrase, datetime.now().strftime("%Y%m%d-%H%M%S"))
            print(f"encrypted copy written: {out}")
        else:
            print(f"restored and verified: {', '.join(restore(argv[1], argv[2], passphrase))}")
    except (ValueError, OSError) as exc:
        sys.exit(f"failed: {exc}")


if __name__ == "__main__":
    main()
