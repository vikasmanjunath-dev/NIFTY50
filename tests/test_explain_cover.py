"""Every registered measure, and every other figure the panels show, has a stated record (T-292)."""
import re
from pathlib import Path

from nifty_analyser.features.quant.registry import MEASURES

WEB = Path(__file__).resolve().parents[1] / "nifty_analyser/web"
LISTED = set(re.findall(r"^  (\w+):", (WEB / "explain.js").read_text(), re.M))


def test_every_registry_id_is_covered():
    assert {m.key for m in MEASURES} <= LISTED


def test_every_figure_the_panels_name_is_covered():
    source = (WEB / "quant.js").read_text()
    company = re.search(r"const COMPANY = (.*?)\];\n", source, re.S)[1]
    named = set(re.findall(r'value\("(\w+)"', source)) | {"var95_1d", "var95_5d"} | set(re.findall(r'\["(\w+)", "', company))
    assert {"pe", "beta", "shock"} <= named
    assert named <= LISTED, named - LISTED
    assert "trackRecord(key)" in source
