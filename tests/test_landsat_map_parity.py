import numpy as np
import pandas as pd
import pytest
import rasterio
from pyproj import Transformer
from rasterio.transform import from_origin

from biomass_model.contract import check_features
from biomass_model.frozen_validation import (
    landsat_feature_dict,
    landsat_feature_dicts_for_points,
    raster_stats_parcel,
)
from biomass_model.inference.map import build_cell_features


def _write_landsat(path, size=3):
    profile = dict(driver="GTiff", width=size, height=size, count=7,
                   dtype="float32", crs="EPSG:3857",
                   transform=from_origin(0, size * 30, 30, 30), nodata=np.nan)
    bands = {
        "blue": 0.05, "green": 0.10, "red": 0.08, "nir08": 0.35,
        "swir16": 0.18, "swir22": 0.12, "nobs": 3.0,
    }
    with rasterio.open(path, "w", **profile) as dst:
        for i, (name, base) in enumerate(bands.items(), start=1):
            values = np.full((size, size), base, dtype="float32")
            values += np.arange(size * size, dtype="float32").reshape(size, size) * 0.001
            dst.write(values, i)
            dst.set_band_description(i, name)


def _write_context(tmp_path):
    size = 3
    transform = from_origin(0, size * 30, 30, 30)
    profile = dict(driver="GTiff", width=size, height=size, crs="EPSG:3857",
                   transform=transform, nodata=np.nan)
    annual = tmp_path / "annual_s2.tif"
    with rasterio.open(annual, "w", **{**profile, "count": 6, "dtype": "float32"}) as dst:
        for i, name in enumerate(["blue", "green", "red", "nir", "swir16", "swir22"], start=1):
            dst.write(np.full((size, size), 0.1 * i, dtype="float32"), i)
            dst.set_band_description(i, name)
    dem = tmp_path / "dem.tif"
    with rasterio.open(dem, "w", **{**profile, "count": 1, "dtype": "float32"}) as dst:
        dst.write(np.full((size, size), 100.0, dtype="float32"), 1)
    mb_dir = tmp_path / "mb"
    mb_dir.mkdir()
    for year in (2007, 2008):
        with rasterio.open(mb_dir / f"mapbiomas_col11_{year}.tif", "w",
                           **{**profile, "count": 1, "dtype": "uint8", "nodata": 0}) as dst:
            dst.write(np.full((size, size), 3, dtype="uint8"), 1)
    return annual, dem, mb_dir


def test_map_landsat_extractor_parity_with_training_cell_by_cell(tmp_path):
    landsat = tmp_path / "landsat.tif"
    _write_landsat(landsat)
    to_wgs = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
    lon, lat = to_wgs.transform(45.0, 45.0)

    # caminho de treino (extract_landsat_training.py)
    stats = raster_stats_parcel(
        landsat, geom_wkt=None, lon=lon, lat=lat, point_half_m=15.0,
    )
    expected = landsat_feature_dict(stats)
    # caminho de mapa
    actual = landsat_feature_dicts_for_points(
        landsat, [lon], [lat], point_half_m=15.0,
    ).iloc[0]
    assert set(actual.index) == set(expected.keys())
    for key, value in expected.items():
        if np.isnan(value):
            assert np.isnan(actual[key])
        else:
            assert np.isclose(actual[key], value, rtol=1e-9, atol=1e-9), key


def test_build_cell_features_with_landsat_tif_matches_training_features(tmp_path):
    annual, dem, mb_dir = _write_context(tmp_path)
    landsat = tmp_path / "landsat.tif"
    _write_landsat(landsat)

    cells, meta = build_cell_features(
        annual, dem, None, mb_dir, 2008, block=3, landsat_tif=landsat,
    )
    assert len(cells) == 1
    assert meta["landsat_source"] == str(landsat)
    assert meta["history_window"] == {"start": 2007, "end": 2007}
    lon = float(cells.iloc[0]["lon"])
    lat = float(cells.iloc[0]["lat"])
    stats = raster_stats_parcel(
        landsat, geom_wkt=None, lon=lon, lat=lat, point_half_m=15.0,
    )
    expected = landsat_feature_dict(stats)
    ls_columns = [c for c in cells.columns if c.startswith("ls_")]
    assert len(ls_columns) >= 20
    for key, value in expected.items():
        got = float(cells.iloc[0][key])
        if np.isnan(value):
            assert np.isnan(got), key
        else:
            assert np.isclose(got, value, rtol=1e-9, atol=1e-9), key


def test_without_landsat_tif_map_fails_explicitly_for_ls_features(tmp_path):
    annual, dem, mb_dir = _write_context(tmp_path)
    cells, meta = build_cell_features(
        annual, dem, None, mb_dir, 2008, block=3,
    )
    assert meta["landsat_source"] is None
    assert not [c for c in cells.columns if c.startswith("ls_")]
    with pytest.raises(KeyError, match="ls_blue"):
        check_features(cells, ["ls_blue", "ls_ndvi"], context="predict_map")
