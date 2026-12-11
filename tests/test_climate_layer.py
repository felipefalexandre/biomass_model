from pathlib import Path

import pandas as pd
import pytest

from biomass_model.feature_prep import build_climate_layer
from biomass_model.feature_store import FeatureStore
from biomass_model.inference.map import merge_features_for_points


def _make_merge(path: Path) -> Path:
    from netCDF4 import Dataset, date2num

    ds = Dataset(str(path), "w")
    ds.createDimension("time", None)
    ds.createDimension("lat", 1)
    ds.createDimension("lon", 1)
    times = pd.date_range("2000-01-01", "2020-12-31", freq="D")
    tv = ds.createVariable("time", "f8", ("time",))
    tv.units = "days since 1970-01-01 00:00:00"
    tv[:] = date2num(times.to_pydatetime(), tv.units)
    ds.createVariable("lat", "f8", ("lat",))[:] = [0.0]
    ds.createVariable("lon", "f8", ("lon",))[:] = [-50.0]
    prec = ds.createVariable("prec", "f4", ("time", "lat", "lon"),
                             fill_value=-9999.0)
    prec[:] = 5.0  # 5 mm/dia
    ds.close()
    return path


def test_build_climate_layer_aligns_feature_year_and_realigns(tmp_path):
    store = FeatureStore(tmp_path / "area")
    store.register_observations(pd.DataFrame({
        "observation_id": ["a"], "lon": [-50.0], "lat": [0.0],
        "reference_date": ["2020-01-01"], "biome": ["Cerrado"],
    }))
    store.upsert_layer("static", pd.DataFrame({
        "observation_id": ["a"], "feature_year": [2015], "s2_ndvi": [0.5],
    }), version="test")

    nc = _make_merge(tmp_path / "merge.nc")
    cache = tmp_path / "merge_cache.csv"
    res = build_climate_layer(
        store, nc, cache, start_year=2000, end_year=2020, causal_years=5)
    assert res["ok"] == 1
    layer = store.read_layer("climate").set_index("observation_id")
    assert layer.loc["a", "year_used_climate"] == 2015
    assert layer.loc["a", "clim_precip_annual_mm"] == pytest.approx(5.0 * 365)

    # o S2 chegou depois e mudou o feature_year: deve recalcular sozinho
    store.upsert_layer("static", pd.DataFrame({
        "observation_id": ["a"], "feature_year": [2016], "s2_ndvi": [0.4],
    }), version="test")
    res2 = build_climate_layer(
        store, nc, cache, start_year=2000, end_year=2020, causal_years=5)
    assert res2["todo"] == 1
    layer2 = store.read_layer("climate").set_index("observation_id")
    assert layer2.loc["a", "year_used_climate"] == 2016
    assert layer2.loc["a", "clim_precip_annual_mm"] == pytest.approx(5.0 * 366)


def test_merge_features_for_points_matches_training_columns(tmp_path):
    nc = _make_merge(tmp_path / "merge.nc")
    out = merge_features_for_points(
        nc, [ -50.0, -50.04, -49.96], [0.0, 0.0, 0.0], 2015, causal_years=5)
    assert len(out) == 3
    assert "clim_precip_annual_mm" in out.columns
    assert "clim_anom_3y_mm" in out.columns
    assert out["clim_precip_annual_mm"].tolist() == pytest.approx([1825.0] * 3)
