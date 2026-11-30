"""B-42: a server left running must serve the forecasts the daily job writes after it started."""
import json
import os

from nifty_analyser.ops.reload import ReloadingJson


def write(path, value, stamp):
    path.write_text(value if isinstance(value, str) else json.dumps(value))
    os.utime(path, ns=(stamp, stamp))


def test_new_file_is_picked_up_and_a_damaged_one_keeps_the_last_good_copy(tmp_path):
    path = tmp_path / "volatility_latest.json"
    write(path, {"5": {"data_date": "a"}}, 1)
    live = ReloadingJson(path)
    assert live.get("5") == {"data_date": "a"} and live.get("20") is None
    write(path, {"5": {"data_date": "b"}, "20": {}}, 2)
    assert live["5"]["data_date"] == "b" and sorted(live) == ["20", "5"]
    write(path, "{broken", 3)
    assert live["5"]["data_date"] == "b"
    path.unlink()
    assert len(live) == 2
