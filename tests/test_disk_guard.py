"""A refresh does not start on a nearly full disk (T-243)."""
import json
from collections import namedtuple

import pytest

from nifty_analyser.ops.refresh import disk_problem
from tests.refresh_script import load

Usage = namedtuple("Usage", "total used free")


def test_low_space_is_named_and_enough_space_passes():
    assert disk_problem(".", usage=lambda p: Usage(1, 1, int(4e9))) == "disk: 4.0 GB free, need 5 GB"
    assert disk_problem(".", usage=lambda p: Usage(1, 1, int(6e9))) is None


def test_low_space_exits_with_a_run_log_line(tmp_path, monkeypatch):
    script = load()
    monkeypatch.setattr(script, "DATA_PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(script, "disk_problem", lambda p: "disk: 1.0 GB free, need 5 GB")
    monkeypatch.setattr(script, "main", lambda: pytest.fail("must not run"))
    with pytest.raises(SystemExit) as stop:
        script.cli()
    assert stop.value.code
    line = json.loads((tmp_path / "refresh_runs.jsonl").read_text())
    assert line["ok"] is False and line["failed"] == ["disk: 1.0 GB free, need 5 GB"]
