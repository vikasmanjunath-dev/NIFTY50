import pytest

from nifty_analyser.ops import ledger_crypt as lc
from nifty_analyser.ops.audit import AuditLog

PASS = "correct horse battery"


def make(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    AuditLog(src / "vol_ledger.jsonl").append("forecast", {"secret": "NSE:TCS"})
    return src


def test_restore_from_the_encrypted_copy_verifies(tmp_path):
    src = make(tmp_path)
    out = lc.encrypted_copy(src, tmp_path / "off", PASS, "x", project=src)
    assert b"NSE:TCS" not in out.read_bytes() and list(out.parent.iterdir()) == [out]      # no key or plain file beside it
    assert lc.restore(out, tmp_path / "back", PASS) == ["vol_ledger.jsonl"]
    assert (tmp_path / "back" / "vol_ledger.jsonl").read_bytes() == (src / "vol_ledger.jsonl").read_bytes()


def test_wrong_passphrase_damage_and_bad_targets_are_refused(tmp_path):
    src = make(tmp_path)
    out = lc.encrypted_copy(src, tmp_path / "off", PASS, "x", project=src)
    with pytest.raises(ValueError):
        lc.restore(out, tmp_path / "a", "another passphrase")
    body = bytearray(out.read_bytes())
    body[len(body) // 2] ^= 1
    out.write_bytes(body)
    with pytest.raises(ValueError):
        lc.restore(out, tmp_path / "b", PASS)
    assert not (tmp_path / "a").exists() and not (tmp_path / "b").exists()
    for target, word in ((src / "in", PASS), (tmp_path / "off", "short")):
        with pytest.raises(ValueError):
            lc.encrypted_copy(src, target, word, "y", project=src)
    with pytest.raises(ValueError):
        lc.restore(out, src, PASS)
