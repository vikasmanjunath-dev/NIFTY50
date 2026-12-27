"""Private stock notes (F-008): the restored file is untrusted, wipe removes notes, the note is set as a value and never as markup."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB, app_source


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_restored_notes_keep_only_well_formed_text():
    source = app_source()
    start = source.index("function readSaved")
    fn = source[start:source.index("\n}\n", start) + 3]
    out = subprocess.run(["node", "-e", fn + """console.log(JSON.stringify(readSaved(JSON.stringify(
        {notes:{"NSE:TCS":"x".repeat(600),"<img>":"a","NSE:INFY":5,"NSE:IOC":"  "}})).notes));"""], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == {"NSE:TCS": "x" * 500}


def test_wipe_removes_notes_and_they_are_shown_as_text():
    assert 'localStorage.removeItem("notes")' in (WEB / "system.js").read_text()
    stock = (WEB / "stock.js").read_text()
    assert "box.value = readNotes()[id]" in stock and "innerHTML" not in stock
