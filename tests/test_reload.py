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


def test_a_replaced_file_is_loaded_once_and_a_failed_load_is_retried(tmp_path):
    from nifty_analyser.ops.reload import Changed

    path = tmp_path / "store"
    write(path, "a", 1)
    changed, loads = Changed([path]), []
    assert not changed.apply(lambda: loads.append("x"))
    write(path, "b", 2)

    def broken():
        raise ValueError("half written")

    assert not changed.apply(broken)
    assert changed.apply(lambda: loads.append("ok")) and not changed.apply(lambda: loads.append("again")) and loads == ["ok"]
