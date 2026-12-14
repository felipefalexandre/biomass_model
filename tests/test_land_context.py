import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin

from biomass_model.feature_prep import build_class_qc_layer, build_mb_traj_layer
from biomass_model.feature_store import FeatureStore
from biomass_model.inference.map import _mb_history
from biomass_model.land_context import (
    history_trajectory_features,
    mapbiomas_buffer_composition,
    mapbiomas_history_trajectory,
)


def _write_mapbiomas(path, classes):
    classes = np.asarray(classes, dtype="uint8")
    if classes.ndim == 2:
        classes = classes[None, :, :]
    profile = dict(
        driver="GTiff", width=classes.shape[2], height=classes.shape[1],
        count=1, dtype="uint8", crs="EPSG:4326",
        transform=from_origin(-50.0, -9.9, 0.01, 0.01), nodata=0,
    )
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(classes)


def _mapbiomas_dir(tmp_path, series_by_year):
    mb = tmp_path / "mapbiomas"
    mb.mkdir()
    for year, classes in series_by_year.items():
        _write_mapbiomas(mb / f"mapbiomas_col11_{year}.tif", classes)
    return mb


def test_history_trajectory_features_is_causal_and_fractions():
    series = np.array([
        [3, 3],   # 2007
        [3, 3],   # 2008
        [3, 3],   # 2009
        [3, 3],   # 2010
        [15, 15],  # 2011
        [15, 15],  # 2012
    ])
    years = list(range(2007, 2013))
    out = history_trajectory_features(series, years, current_year=2013)
    assert out["mb_forest_frac"][0] == 4 / 6
    assert out["mb_pasture_frac"][0] == 2 / 6
    assert out["mb_vegetation_frac"][0] == 1.0
    assert out["mb_natural_frac"][0] == 4 / 6
    assert out["mb_domain_frac"][0] == 4 / 6
    assert out["mb_class_tm1"][0] == 15
    assert out["mb_class_tm2"][0] == 15
    assert out["mb_class_tm3"][0] == 3
    assert out["mb_class_tm5"][0] == 3


def test_history_trajectory_handles_empty_and_missing_recent():
    out = history_trajectory_features(np.zeros((0, 2)), [], 2014)
    assert np.isnan(out["mb_forest_frac"]).all()
    series = np.array([[3, 3], [3, 4]])
    out = history_trajectory_features(series, [2007, 2008], current_year=2009)
    assert out["mb_forest_frac"].tolist() == [1.0, 0.5]
    assert np.isnan(out["mb_class_tm3"]).all()


def test_mapbiomas_history_trajectory_reads_causal_window(tmp_path):
    series = {}
    for year in range(2007, 2013):
        value = 15 if year >= 2011 else 3
        series[year] = np.full((5, 5), value, dtype="uint8")
    mb = _mapbiomas_dir(tmp_path, series)
    out = mapbiomas_history_trajectory(mb, [-49.975], [-9.925], year=2013)
    assert out["mb_class_tm1"][0] == 15
    assert out["mb_class_tm3"][0] == 3
    assert out["mb_forest_frac"][0] == 4 / 6


def test_mapbiomas_buffer_composition(tmp_path):
    grid = np.full((5, 5), 3, dtype="uint8")
    grid[1:4, 1:4] = 3
    grid[1, 1] = 4
    grid[1, 2] = 4
    grid[2, 1] = 4
    grid[2, 2] = 15
    mb = _mapbiomas_dir(tmp_path, {2013: grid})
    out = mapbiomas_buffer_composition(mb, 2013, [-49.975], [-9.925], half_m=500)
    row = out.iloc[0]
    assert row["buf_n_valid"] == 9
    assert row["buf_majority_class"] == 3
    assert row["buf_majority_frac"] == 5 / 9
    assert row["buf_forest_frac"] == 5 / 9
    assert row["buf_savanna_frac"] == 3 / 9
    assert row["buf_pasture_frac"] == 1 / 9
    assert row["buf_natural_frac"] == 8 / 9
    assert row["buf_vegetation_frac"] == 1.0


def test_build_mb_traj_layer_uses_parcel_year_and_is_idempotent(tmp_path):
    series = {year: np.full((5, 5), 3, dtype="uint8") for year in range(2007, 2013)}
    series[2012] = np.full((5, 5), 15, dtype="uint8")
    mb = _mapbiomas_dir(tmp_path, series)
    store = FeatureStore(tmp_path / "area")
    store.register_observations(pd.DataFrame({
        "observation_id": ["a"], "lon": [-49.975], "lat": [-9.925],
        "reference_date": ["2013-05-01"], "year": [2013],
    }))
    # feature_year maior (S2 futuro) nao pode entrar na historia mapbiomas
    store.upsert_layer("static", pd.DataFrame({
        "observation_id": ["a"], "feature_year": [2015], "s2_ndvi": [0.5],
    }), version="test")

    res = build_mb_traj_layer(store, mb, start_year=2007)
    assert res["ok"] == 1
    layer = store.read_layer("mb_traj").set_index("observation_id")
    assert layer.loc["a", "mb_class_tm1"] == 15
    assert layer.loc["a", "mb_class_tm2"] == 3
    assert layer.loc["a", "mb_forest_frac"] == 5 / 6
    assert layer.loc["a", "mb_pasture_frac"] == 1 / 6

    res2 = build_mb_traj_layer(store, mb, start_year=2007)
    assert res2["todo"] == 0


def test_build_class_qc_layer_flags_and_is_idempotent(tmp_path):
    grid = np.full((5, 5), 15, dtype="uint8")
    grid[2, 2] = 3
    mb = _mapbiomas_dir(tmp_path, {2013: grid})
    store = FeatureStore(tmp_path / "area")
    store.register_observations(pd.DataFrame({
        "observation_id": ["a"], "lon": [-49.975], "lat": [-9.925],
        "reference_date": ["2013-05-01"], "year": [2013],
    }))
    store.upsert_layer("static", pd.DataFrame({
        "observation_id": ["a"], "s2_ndvi": [0.5],
    }), version="test")

    res = build_class_qc_layer(store, mb, half_m=500, only_with_layer="static")
    assert res["ok"] == 1
    layer = store.read_layer("class_qc").set_index("observation_id")
    assert layer.loc["a", "qc_point_class"] == 3
    assert layer.loc["a", "qc_majority_class"] == 15
    assert bool(layer.loc["a", "qc_low_confidence"]) is True
    assert layer.loc["a", "qc_pasture_frac"] == 8 / 9

    res2 = build_class_qc_layer(store, mb, half_m=500, only_with_layer="static")
    assert res2["todo"] == 0


def test_map_mb_history_matches_land_context(tmp_path):
    series = {}
    grid = np.full((5, 5), 3, dtype="uint8")
    grid[2, 2] = 4
    for year in range(2007, 2013):
        series[year] = grid
    mb = _mapbiomas_dir(tmp_path, series)
    lon, lat = np.array([-49.975]), np.array([-9.925])
    map_features = _mb_history(mb, lon, lat, start=2007, end=2012, current_year=2013)
    direct = mapbiomas_history_trajectory(mb, lon, lat, year=2013, start_year=2007)
    for key, values in direct.items():
        assert np.allclose(map_features[key], values, equal_nan=True)
    assert map_features["mb_domain_years"][0] == 6
