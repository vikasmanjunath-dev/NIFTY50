"""Stars outside the Nifty 50 on My summary, shared links and calendar text (F-901..F-903)."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB, app_source

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")

# A page element is [tag, children...]; a route that is not in `routes` fails like a missing one.
STUBS = """
const h = (tag, attrs, ...kids) => ({ tag, attrs, kids: kids.flat(Infinity) });
const card = (...k) => h("card", {}, ...k), header = (t) => [h("h1", {}, t)], notice = () => "", settingsCard = () => "";
const pct = (v) => (v == null ? "-" : `${(v * 100).toFixed(1)}%`), range = () => "range";
const holdings = new Map(), asked = [];
