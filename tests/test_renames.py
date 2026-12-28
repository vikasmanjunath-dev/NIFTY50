"""F-202: an old symbol leads to the current one; a missing list changes nothing."""
import json
import shutil
import subprocess

import pytest

from appsource import app_source
from nifty_analyser.ops.renames import renames

CSV = """NAME OF THE COMPANY,OLD SYMBOL,NEW SYMBOL,EFFECTIVE DATE
 ETERNAL LIMITED,ZOMATO,ETERNAL,09-APR-2025
A,AAA,BBB,01-JAN-2020
A,BBB,CCC,01-JAN-2022
B,XXX,YYY,01-JAN-2020
B,YYY,XXX,01-JAN-2021
C,SAME,SAME,01-JAN-2021
"""


def test_chains_are_followed_and_a_missing_file_is_empty(tmp_path):
    assert renames(tmp_path) == {}
    (tmp_path / "symbol_changes.csv").write_text(CSV)
    got = renames(tmp_path)
    assert got["ZOMATO"] == ["ETERNAL", "2025-04-09"] and got["AAA"] == ["CCC", "2022-01-01"]
    assert got["XXX"] == ["YYY", "2020-01-01"] and "SAME" not in got      # handed back: the chain stops instead of looping


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_jump_box_and_page_name_the_old_symbol():
    source = app_source()
    def piece(start):
        a = source.index(start)
        return source[a:source.index("\n}\n", a) + 3]
    script = "const oldName = (id) => id.split(':').pop();\n" + piece("function renamed(") + piece("function jumpMatches(") + """
const rows = [{symbol: "ETERNAL", id: "NSE:ZOMATO"}], list = {ZOMATO: ["ETERNAL", "2025-04-09"], OLDCO: ["NEWCO", "2024-01-02"]};
console.log(JSON.stringify([renamed("zomato", list, rows, []), renamed("OLDCO", list, rows, ["NEWCO"]), renamed("ETERNAL", list, rows, []).to,
  renamed("NOPE", list, rows, []), jumpMatches("oldc", rows, ["NEWCO"], [], list), jumpMatches("zom", [{...rows[0], aliases: ["zomato"]}], [], [], list).length]));"""
    a, b, c, d, jump, n = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert a == {"to": "#/stock/NSE%3AZOMATO", "symbol": "ETERNAL", "line": "renamed from ZOMATO on 2025-04-09"}
    assert b["to"] == "#/m500/NEWCO" and c == "#/stock/NSE%3AZOMATO" and d is None
    assert jump == [["NEWCO (renamed from OLDCO on 2024-01-02)", "#/m500/NEWCO"]] and n == 1
