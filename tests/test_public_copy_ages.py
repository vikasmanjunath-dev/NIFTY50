"""The hosted copy is a snapshot: what was current at export must stop being shown as current."""
import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from nifty_analyser.ops import company

SHIM = Path(__file__).resolve().parents[1] / "scripts" / "static_shim.js"


def test_the_shim_uses_the_servers_limits():
    text = SHIM.read_text()
    for limit in (f"age(f.date) <= {company.STALE_FLOW_DAYS}", f"> {company.STALE_QUARTER_DAYS}) body.results_old",
                  f"age(body.delivery.date) > {company.STALE_DELIVERY_DAYS}"):
        assert limit in text


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
@pytest.mark.parametrize("days_ago, kept", [(1, True), (200, False)])
def test_old_figures_drop_out_of_the_snapshot(days_ago, kept):
    day = str((pd.Timestamp.now(tz="Asia/Kolkata") - pd.Timedelta(days=days_ago)).date())
    files = {"overview": {"status": "OK", "data_date": day, "rows": [], "flows": [{"date": day}], "reported": [{"filed": day}]},
             "stock_NSE_TCS": {"status": "NO_DATA", "data_date": day, "results": [{"quarter": day}], "delivery": {"date": day}}}
    script = f"""const files = {json.dumps(files)};
globalThis.window = {{ fetch: async (u) => new Response(JSON.stringify(files[u.slice(6, -5)])) }};
globalThis.location = {{ href: "http://x/" }};
{SHIM.read_text()}
const get = async (p) => (await window.fetch(p)).json();
const o = await get("/api/overview"), s = await get("/api/stock/NSE%3ATCS");
console.log(JSON.stringify([o.flows.length, o.reported.length, s.results_old === true, "delivery" in s]));"""
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == ([1, 1, False, True] if kept else [0, 0, True, False])
