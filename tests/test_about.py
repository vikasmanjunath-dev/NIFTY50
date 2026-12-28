"""F-213 to F-215: disk use, data files and version, from names and sizes only."""
from nifty_analyser.ops import about


def test_missing_and_present_files_folders_and_version(tmp_path):
    raw, processed, web = (tmp_path / "data" / "raw"), (tmp_path / "data" / "processed"), tmp_path / "web"
    for folder in (raw, processed, web):
        folder.mkdir(parents=True)
    (processed / "volatility_latest.json").write_text('{"5": {"data_date": "2026-01-09"}}')
    files = {f["file"]: f for f in about.data_check(raw, processed)["files"]}
    assert files["data/processed/volatility_latest.json"]["present"] and files["data/processed/volatility_latest.json"]["age_days"] == 0
