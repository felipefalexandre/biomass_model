from pathlib import Path

import pandas as pd

from biomass_model.feature_prep import _used_year_from_meta, prepare_static_features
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


def test_prepare_static_features_jobs_falls_back_with_custom_fetchers(tmp_path):
    """Com fetchers injetados (closures) nao da para usar ProcessPool; cai no sequencial."""
    store = FeatureStore(tmp_path / "area")
    store.register_observations(_obs())
    calls = {"s2": 0, "dem": 0, "extract": 0}
    s2, dem, ext = _fakes(calls)
    res = prepare_static_features(store, mapbiomas_dir="x", work_dir=tmp_path / "work",
                                  jobs=4, fetch_annual_fn=s2, fetch_dem_fn=dem,
                                  extract_fn=ext)
    assert res["ok"] == 2
    assert calls["extract"] == 2


def test_used_year_prefers_s2_metadata(tmp_path):
    comp = tmp_path / "x_s2.tif"
    comp.write_text("x")
    assert _used_year_from_meta(comp, 2018) == 2018
    (tmp_path / "x_s2.json").write_text('{"year": 2017}', encoding="utf-8")
    assert _used_year_from_meta(comp, 2018) == 2017
    (tmp_path / "x_s2.json").write_text("{invalido", encoding="utf-8")
    assert _used_year_from_meta(comp, 2018) == 2018


def test_process_observation_without_scene_returns_error(tmp_path):
    from biomass_model.feature_prep import _process_observation

    spec = {
        "oid": "x", "year": 2018, "lon": 0.0, "lat": 0.0,
        "row": {"observation_id": "x"},
        "comp": str(tmp_path / "c.tif"), "dem": str(tmp_path / "d.tif"),
        "feat": str(tmp_path / "f.csv"), "mapbiomas_dir": "x",
        "size": 64, "half_m": 15.0, "history_start": 2007, "max_cloud": 40,
        "min_year": 2016, "max_year": 2015,  # nenhum ano valido -> evita rede
    }
    res = _process_observation(spec)
    assert res["ok"] is False
    assert "nenhuma cena" in res["error"]
