"""B-41: the hosted status was frozen at export time, so it stayed GREEN if publishing stopped."""
import json
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from nifty_analyser.ops.kill_switch import Thresholds

SHIM = Path(__file__).resolve().parents[1] / "scripts" / "static_shim.js"


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
@pytest.mark.parametrize("days, state", [(0, "GREEN"), (Thresholds().stale_amber_days, "AMBER"), (Thresholds().stale_red_days, "RED")])
def test_status_ages_after_export(days, state):
    system = {"health": {"state": "GREEN", "reasons": [], "data_age_days": 0.1}, "sources": [],
              "exported_at": (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()}
    script = f"""
      globalThis.location = {{ href: "https://x.test/" }};
      globalThis.window = {{ fetch: async () => new Response({json.dumps(json.dumps(system))}) }};
      require({json.dumps(str(SHIM))});
      window.fetch("/api/system").then((r) => r.json()).then((b) => console.log(JSON.stringify(b.health)));
    """
    health = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert health["state"] == state and bool(health["reasons"]) == (state != "GREEN")
