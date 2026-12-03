from pathlib import Path

import pandas as pd

from biomass_model.feature_prep import prepare_static_features
from biomass_model.feature_store import FeatureStore


def _obs():
    return pd.DataFrame({
        "observation_id": ["a", "b"],
        "lon": [-47.5, -47.6], "lat": [-3.3, -3.4],
        "reference_date": ["2018-01-01", "2019-01-01"],
        "biome": ["Amazônia", "Amazônia"],
    })


def _fakes(calls):
    def fake_s2(lon, lat, year, out, **kw):
        Path(out).write_text("x"); calls["s2"] += 1

    def fake_dem(lon, lat, out, **kw):
        Path(out).write_text("x"); calls["dem"] += 1

    def fake_extract(frame, out, **kw):
        calls["extract"] += 1
        pd.DataFrame({"observation_id": frame["observation_id"].values,
                      "s2_ndvi": [0.5] * len(frame)}).to_csv(out, index=False)

    return fake_s2, fake_dem, fake_extract


def test_prepare_static_features_incremental(tmp_path):
    store = FeatureStore(tmp_path / "area")
    store.register_observations(_obs())
    calls = {"s2": 0, "dem": 0, "extract": 0}
    s2, dem, ext = _fakes(calls)

    res = prepare_static_features(store, mapbiomas_dir="x", work_dir=tmp_path / "work",
                                  fetch_annual_fn=s2, fetch_dem_fn=dem, extract_fn=ext)
    assert res["ok"] == 2
    assert store.missing("static") == []
    assert calls == {"s2": 2, "dem": 2, "extract": 2}

    # segunda execucao: nada a fazer (idempotente)
    res2 = prepare_static_features(store, mapbiomas_dir="x", work_dir=tmp_path / "work",
                                   fetch_annual_fn=s2, fetch_dem_fn=dem, extract_fn=ext)
    assert res2["ok"] == 0
    assert calls["extract"] == 2


def test_prepare_static_features_dry_run(tmp_path):
    store = FeatureStore(tmp_path / "area")
    store.register_observations(_obs())
    res = prepare_static_features(store, mapbiomas_dir="x", dry_run=True,
                                  work_dir=tmp_path / "work")
    assert res["todo"] == 2
    assert "preview" in res
    assert store.missing("static") == ["a", "b"]
