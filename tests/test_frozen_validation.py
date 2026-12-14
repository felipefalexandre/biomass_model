import numpy as np
import rasterio
from rasterio.transform import from_origin

from biomass_model.frozen_validation import (
    landsat_feature_dict,
    raster_stats_parcel,
)


def _write_landsat(path):
    res = 0.0003
    transform = from_origin(-50.0, -9.9, res, res)
    bands = {
        "blue": 0.05, "green": 0.10, "red": 0.12, "nir08": 0.45,
        "swir16": 0.20, "swir22": 0.15, "nobs": 3.0,
    }
    profile = dict(
        driver="GTiff", width=10, height=10, count=len(bands),
        dtype="float32", crs="EPSG:4326", transform=transform, nodata=np.nan,
    )
    with rasterio.open(path, "w", **profile) as dst:
        for i, (name, value) in enumerate(bands.items(), start=1):
            arr = np.full((10, 10), value, dtype="float32")
            dst.write(arr, i)
            dst.set_band_description(i, name)
    return transform, res


def test_raster_stats_polygon_mask_uses_area(tmp_path):
    path = tmp_path / "ls.tif"
    transform, res = _write_landsat(path)
    xmin = transform.c + 2 * res
    xmax = transform.c + 5 * res
    ymax = transform.f - 2 * res
    ymin = transform.f - 5 * res
    geom = f"POLYGON (({xmin} {ymin}, {xmax} {ymin}, {xmax} {ymax}, {xmin} {ymax}, {xmin} {ymin}))"
    stats = raster_stats_parcel(path, geom_wkt=geom, lon=-49.98, lat=-9.88)
    assert stats["support_type"] == "polygon_mask"
    assert stats["pixel_count"] == 9
    assert stats["valid_fraction"] == 1.0
    assert np.isclose(stats["means"]["nir08"], 0.45)
    assert stats["support_area_ha"] > 0

    features = landsat_feature_dict(stats)
    expected_ndvi = (0.45 - 0.12) / (0.45 + 0.12)
    assert np.isclose(features["ls_ndvi"], expected_ndvi)
    assert features["ls_nobs"] == 3.0


def test_raster_stats_point_window_3x3(tmp_path):
    path = tmp_path / "ls.tif"
    transform, res = _write_landsat(path)
    lon = transform.c + 5.5 * res
    lat = transform.f - 5.5 * res
    stats = raster_stats_parcel(path, geom_wkt=None, lon=lon, lat=lat,
                                point_half_m=15.0)
    assert stats["support_type"] == "point_window_3x3"
    assert stats["pixel_count"] == 9
    assert np.isclose(stats["means"]["red"], 0.12)
