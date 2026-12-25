"""The disk report names free space and the largest paths, and removes nothing (T-241)."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("disk_report", Path(__file__).resolve().parents[1] / "scripts" / "disk_report.py")
disk_report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disk_report)


def test_prints_free_space_and_largest_first_without_touching_files(tmp_path):
    (tmp_path / "data" / "big").mkdir(parents=True)
    (tmp_path / "data" / "big" / "a.bin").write_bytes(b"x" * 3000)
    (tmp_path / "data" / "small.bin").write_bytes(b"x")
    text = disk_report.report(tmp_path, top=2)
    lines = text.splitlines()
    assert lines[0].startswith("free: ") and "data/big/" in lines[2] and len(lines) == 4
    assert (tmp_path / "data" / "small.bin").exists()
