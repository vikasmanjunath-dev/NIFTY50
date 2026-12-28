"""Decision journal over the app (F-007): only the app may write, the chain verifies, a damaged past blocks new entries."""
import pandas as pd

from test_web import site  # noqa: F401  (fixture)

APP = {"X-Requested-With": "nifty-web"}
BODY = {"decision": "Trimmed IT", "expectation": "Mix swings less", "sessions": 2, "chance": 70}


def test_write_grade_and_refuse(site, tmp_path):  # noqa: F811
    _, client = site
    pd.DataFrame({"event_time": pd.to_datetime(["2000-01-03 15:30+05:30"])}).to_parquet(tmp_path / "NSE_NIFTY50_INDEX.parquet")
    assert client.get("/api/journal").json()["entries"] == []
    assert client.post("/api/journal", json=BODY).status_code == 403
    assert client.post("/api/journal", json=BODY, headers={**APP, "Origin": "http://evil.example"}).status_code == 403
    assert client.post("/api/journal", json={**BODY, "sessions": 0}, headers=APP).status_code == 422
    row = client.post("/api/journal", json=BODY, headers=APP).json()["entries"][0]
    assert (row["number"], row["due"], row["came_true"], row["chance"]) == (1, False, None, 0.7)
    assert client.post("/api/journal/mark", json={"number": 1, "came_true": True}, headers=APP).status_code == 422    # not due yet
    days = pd.date_range("2100-01-04", periods=3, freq="B", tz="Asia/Kolkata")
    pd.DataFrame({"event_time": days}).to_parquet(tmp_path / "NSE_NIFTY50_INDEX.parquet")
    out = client.post("/api/journal/mark", json={"number": 1, "came_true": True}, headers=APP).json()
    assert out["entries"][0]["came_true"] is True and out["score"]["marked"] == 1
    path = tmp_path / "journal_ledger.jsonl"
    path.write_text(path.read_text().replace("Trimmed IT", "Bought IT"))
    assert client.get("/api/journal").json()["problem"] and client.post("/api/journal", json=BODY, headers=APP).status_code == 422


def test_the_csv_lists_entries_oldest_first_with_percent():
    import json
    import shutil
    import subprocess

    from nifty_analyser.ops.web import WEB_DIR

    if not shutil.which("node"):
        pytest.skip("node not installed")
    page = (WEB_DIR / "local.js").read_text()
    a = page.index("const journalRows")
    rows = [{"number": 2, "written": "d", "decision": "b", "expectation": "e", "sessions": 5, "came_true": None, "due": True},
            {"number": 1, "written": "c", "decision": "a", "expectation": "e", "sessions": 5, "chance": 0.7, "came_true": False, "due": True}]
    code = page[a:page.index("export async function journal")] + f"console.log(JSON.stringify(journalRows({json.dumps(rows)}).slice(1)));"
    out = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
    assert out == [[1, "c", "a", "e", 5, 70, "did not come true"], [2, "d", "b", "e", 5, "", "ready to mark"]]
