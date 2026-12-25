"""The daily encrypted ledger copy, and the low-space warning."""
import importlib.util
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from nifty_analyser.ops import disk, wipe
from nifty_analyser.ops.ledger_crypt import restore

spec = importlib.util.spec_from_file_location("backup_ledgers", Path(__file__).resolve().parents[1] / "scripts" / "backup_ledgers.py")
bl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bl)
PHRASE = "a long test passphrase"


def test_passphrase_comes_from_env_or_keychain_only():
    ok = lambda *a, **k: SimpleNamespace(returncode=0, stdout="from keychain\n")
    assert bl.stored_passphrase({"STM_LEDGER_PASS": "x"}, run=None) == "x"
    assert bl.stored_passphrase({}, run=ok, platform="darwin") == "from keychain"
    assert bl.stored_passphrase({}, run=lambda *a, **k: SimpleNamespace(returncode=44, stdout=""), platform="darwin") is None
    assert bl.stored_passphrase({}, run=None, platform="linux") is None


@pytest.mark.skipif(not shutil.which("openssl"), reason="needs openssl")
def test_encrypted_copies_restore_are_pruned_and_are_removed_by_wipe(tmp_path):
    source, target = tmp_path / "processed", tmp_path / "backups"
    source.mkdir()
    (source / "journal_ledger.jsonl").write_text("")
    for stamp in ("1", "2", "3"):
        out = bl.encrypt_into(source, target, PHRASE, stamp, keep=2)
    assert len(list((target / "encrypted").iterdir())) == 2
    assert restore(out, tmp_path / "back", PHRASE) == ["journal_ledger.jsonl"]
    bl.backup(source, target, "4", keep=1)   # pruning dated folders must not trip over the encrypted folder
    (source / "backup_dir.txt").write_text(str(target))
    assert wipe.wipe(source)["failed"] == [] and not list((target / "encrypted").iterdir())


def test_low_space_warns_above_the_refusal_level():
    assert disk.warning(".", free=lambda p: 6.5).startswith("Only 6.5 GB free")
    assert disk.warning(".", free=lambda p: 8.0) is None


def test_disk_sizes_skip_symlinks_and_largest_lists_two_levels(tmp_path):
    (tmp_path / "a" / "deep").mkdir(parents=True)
    (tmp_path / "a" / "deep" / "f").write_bytes(b"x" * 10)
    (tmp_path / "a" / "g").write_bytes(b"x")
    (tmp_path / "link").symlink_to(tmp_path / "a")
    assert disk.sizes(tmp_path) == {"a": 11, "link": 0}
    assert disk.sizes(tmp_path / "missing") == {}
    assert disk.largest(tmp_path / "a" / "..", 1)[0] == ("a/deep", 10)
    assert disk.free_gb(tmp_path) > 0


def _review_setup(tmp_path):
    source, target = tmp_path / "p", tmp_path / "t"
    source.mkdir()
    (source / "journal_ledger.jsonl").write_text("")
    (source / "backup_dir.txt").write_text(str(target))
    return source, target


def test_hand_made_encrypted_copy_does_not_break_backup_and_is_wiped(tmp_path):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import backup_ledgers
    from nifty_analyser.ops import wipe
    from nifty_analyser.ops.ledger_crypt import encrypted_copy
    source, target = _review_setup(tmp_path)
    copy = encrypted_copy(source, target, "x" * 12, "20990101-000000")      # sorts after the dated folders
    backup_ledgers.backup(source, target, "20260102-000000", keep=1)
    assert backup_ledgers.add_to_latest(source / "journal_ledger.jsonl", target) == "nifty-ledgers-20260102-000000"
    assert copy.exists()
    wipe.wipe(source)
    assert not copy.exists()


def test_the_disk_warning_names_the_largest_folders(tmp_path):
    for name, size in (("processed/vector_index/a", 3_000_000), ("raw/bars/b", 1_000_000)):
        (tmp_path / "data" / name).parent.mkdir(parents=True)
        (tmp_path / "data" / name).write_bytes(b"0" * size)
    text = disk.warning(tmp_path, free=lambda p: 6.0)
    assert text.index("data/processed/vector_index") < text.index("data/raw/bars")
