"""The serving feature store is what system health is judged on, so it must stay current between rebalances without
refitting the model (B-40: the public System page showed RED because the store was only rebuilt at rebalances)."""
import runpy
import subprocess
from pathlib import Path

import pandas as pd
import pytest

import scripts.build_serving_artifacts as build

ROOT = Path(__file__).resolve().parents[1]


def stub_build(monkeypatch, tmp_path, needs):
    frame = pd.DataFrame({"instrument_id": ["NSE:INFY"], "event_time": [1], "available_time": [1], "trend_regime": ["up"],
                          "vol_regime": ["low"], "f": [0.5]})
    store = tmp_path / "serving_features.parquet"
    store.write_bytes(b"old")
    monkeypatch.setattr(build, "SERVING_FEATURES", store)
    monkeypatch.setattr(build, "build_universe_dataset", lambda feats, cols, universe: (frame, ["f"]))
    monkeypatch.setattr(build, "membership_mask", lambda feats: pd.Series([True]))
    monkeypatch.setattr(build, "add_same_day_cross_sectional", lambda feats: feats)
    monkeypatch.setattr(build, "load_model", lambda folder: (None, {"feature_cols": needs}))
    monkeypatch.setattr(build, "fit_ensemble", lambda *a, **k: pytest.fail("features-only must not refit the model"))
    return (frame, ["f"], {}), store


def test_features_only_replaces_the_store_and_keeps_the_model(monkeypatch, tmp_path):
    prebuilt, store = stub_build(monkeypatch, tmp_path, needs=["f"])
    build.run(prebuilt=prebuilt, features_only=True)
    assert list(pd.read_parquet(store)["f"]) == [0.5]


def test_features_only_keeps_the_old_store_if_a_model_input_is_missing(monkeypatch, tmp_path):
    prebuilt, store = stub_build(monkeypatch, tmp_path, needs=["f", "gone"])
    with pytest.raises(SystemExit, match="gone"):
        build.run(prebuilt=prebuilt, features_only=True)
    assert store.read_bytes() == b"old"


@pytest.mark.parametrize("due, args", [(True, []), (False, ["--features-only"])])
def test_daily_refresh_rebuilds_the_store_every_day(tmp_path, monkeypatch, due, args):
    import nifty_analyser.config as config
    import nifty_analyser.data.macro as macro
    import nifty_analyser.data.store as store
    import nifty_analyser.ops.paper as paper

    ran = []
    monkeypatch.setattr(config, "DATA_PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: ran.append((Path(cmd[1]).name, cmd[2:])))
    monkeypatch.setattr(macro, "ingest_macro", lambda name: None)
    monkeypatch.setattr(store, "load_universe_bars", lambda: pd.DataFrame({"event_time": pd.to_datetime(["2026-01-02"])}))
    monkeypatch.setattr(paper, "books", lambda log: [{"seq": 1}])
    monkeypatch.setattr(paper, "is_due", lambda *a: due)
    monkeypatch.setattr("nifty_analyser.ops.refresh.disk_problem", lambda path: None)        # free space is tested on its own
    monkeypatch.setattr("nifty_analyser.data.contracts.hold_aside", lambda *a, **k: [])      # never touch real data files
    for real in ("nifty_analyser.ops.notify.notify", "nifty_analyser.ops.preopen.keep_awake"):   # B-135: a test must not alert the owner
        monkeypatch.setattr(real, lambda *a, **k: None)
    runpy.run_path(str(ROOT / "scripts" / "daily_refresh.py"), run_name="__main__")
    names = [name for name, _ in ran]
    assert ("build_serving_artifacts.py", args) in ran
    assert names.index("build_serving_artifacts.py") < names.index("paper_trade.py")
