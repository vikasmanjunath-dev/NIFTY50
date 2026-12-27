"""Tap-a-term (F-009): every label used with term() has one definition in the guide, and no term is defined twice."""
import re

from appsource import WEB


def test_each_used_term_is_defined_once():
    guide = (WEB / "guide.js").read_text()
    block = guide[guide.index("export const TERMS"):guide.index("];", guide.index("export const TERMS"))]
    names = re.findall(r'^  \["([^"]+)",', block, re.M)
    assert len(names) == len(set(names)) >= 10
    used = [m.group(2) or m.group(1) for f in WEB.glob("*.js") for m in re.finditer(r'\bterm\("([^"]+)"(?:, "([^"]+)")?\)', f.read_text())]
    assert used and set(used) <= set(names)
