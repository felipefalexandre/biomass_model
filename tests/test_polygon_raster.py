import json

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from biomass_model.aggregation.polygon import polygon_raster_stats


def _raster(path):
    profile = dict(
        driver="GTiff", width=3, height=3, count=2, dtype="float32",
        crs="EPSG:3857", transform=from_origin(0, 90, 30, 30), nodata=np.nan,
    )
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(np.full((3, 3), 10.0, dtype="float32"), 1)
        dst.write(np.array([
            [3, 3, 4],
            [3, 3, 4],
            [3, 3, 4],
        ], dtype="float32"), 2)
        dst.set_band_description(1, "agbd_mg_ha")
        dst.set_band_description(2, "mapbiomas_class")


def _polygon(path, geometry):
    import geopandas as gpd

    gpd.GeoDataFrame({"id": [1]}, geometry=[geometry], crs="EPSG:3857").to_file(path)


def test_polygon_full_raster_area_and_total(tmp_path):
    raster = tmp_path / "map.tif"
    _raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))
    result = polygon_raster_stats(raster, vector, class_band=2, n_boot=50)
    assert np.isclose(result["polygon_area_ha"], 0.81)
    assert np.isclose(result["area_analyzed_ha"], 0.81)
    assert np.isclose(result["mean_agbd_mg_ha"], 10.0)
    assert np.isclose(result["median_agbd_mg_ha"], 10.0)
    assert np.isclose(result["total_mg"], 8.1)
    assert result["n_cells"] == 9


def test_polygon_partial_cell_uses_real_intersection(tmp_path):
    raster = tmp_path / "map.tif"
    _raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 15, 15))
    result = polygon_raster_stats(raster, vector, n_boot=20)
    assert np.isclose(result["polygon_area_ha"], 0.0225)
    assert np.isclose(result["area_analyzed_ha"], 0.0225)
    assert np.isclose(result["total_mg"], 0.225)
    assert result["n_cells"] == 1


def test_polygon_domain_filter_and_by_class(tmp_path):
    raster = tmp_path / "map.tif"
    _raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))
    result = polygon_raster_stats(
        raster, vector, class_band=2, domain_classes=(3,), n_boot=20,
    )
    assert np.isclose(result["area_analyzed_ha"], 0.54)
    assert np.isclose(result["total_mg"], 5.4)
    classes = {int(c["code"]): c for c in result["by_class"]}
    assert int(classes[3]["n_cells"]) == 6


def test_polygon_excluded_by_reason_including_degraded(tmp_path):
    raster = tmp_path / "map.tif"
    profile = dict(driver="GTiff", width=3, height=3, count=3, dtype="float32",
                   crs="EPSG:3857", transform=from_origin(0, 90, 30, 30), nodata=np.nan)
    agbd = np.array([[10, 10, 10], [10, np.nan, 10], [10, 10, np.nan]], dtype="float32")
    klass = np.array([[3, 3, 3], [3, 3, 15], [3, 3, 3]], dtype="float32")
    deg = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 0]], dtype="float32")
    with rasterio.open(raster, "w", **profile) as dst:
        dst.write(agbd, 1)
        dst.write(klass, 2)
        dst.write(deg, 3)
        dst.set_band_description(1, "agbd_mg_ha")
        dst.set_band_description(2, "mapbiomas_class")
        dst.set_band_description(3, "degraded_mask")
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))
    result = polygon_raster_stats(raster, vector, class_band=2, degraded_band=3,
                                  domain_classes=(3,), n_boot=20)
    reasons = result["excluded_by_reason_ha"]
    assert np.isclose(result["raster_inside_area_ha"], 0.81)
    assert np.isclose(reasons["outside_domain_class"], 0.09)
    assert np.isclose(reasons["degraded_ndfi"], 0.09)
    assert np.isclose(reasons["nodata_or_cloud"], 0.09)
    assert np.isclose(reasons["outside_aoa"], 0.0)
    assert np.isclose(result["degraded_area_ha"], 0.09)
    assert np.isclose(result["degraded_fraction"], 0.09 / 0.81)
    assert np.isclose(result["analyzed_fraction"], 0.54 / 0.81)


def test_add_intervals_preserves_existing_bands(tmp_path):
    from biomass_model.inference.map import add_intervals

    raster = tmp_path / "map.tif"
    profile = dict(driver="GTiff", width=2, height=2, count=5, dtype="float32",
                   crs="EPSG:3857", transform=from_origin(0, 60, 30, 30), nodata=np.nan)
    names = ["agbd_mg_ha", "domain_mask", "s2_valid_fraction", "ndfi", "degraded_mask"]
    with rasterio.open(raster, "w", **profile) as dst:
        for i, name in enumerate(names, start=1):
            dst.write(np.full((2, 2), float(i), dtype="float32"), i)
            dst.set_band_description(i, name)
    resid = tmp_path / "res.csv"
    pd.DataFrame({"agbd": [10.0, 12.0], "pred": [9.0, 13.0]}).to_csv(resid, index=False)
    out = tmp_path / "out.tif"
    add_intervals(raster, resid, out)
    with rasterio.open(out) as ds:
        assert ds.count == 7
        assert list(ds.descriptions)[:5] == names
        assert list(ds.descriptions)[5:] == ["agbd_lo90", "agbd_hi90"]


def test_polygon_with_separate_class_and_fitofisionomia_rasters(tmp_path):
    raster = tmp_path / "map.tif"
    _raster(raster)
    class_raster = tmp_path / "class.tif"
    fit_raster = tmp_path / "fit.tif"
    profile = dict(driver="GTiff", width=3, height=3, count=1, dtype="float32",
                   crs="EPSG:3857", transform=from_origin(0, 90, 30, 30), nodata=0)
    with rasterio.open(class_raster, "w", **profile) as dst:
        dst.write(np.array([[3, 3, 4], [3, 3, 4], [3, 3, 4]], dtype="float32"), 1)
    with rasterio.open(fit_raster, "w", **profile) as dst:
        dst.write(np.array([[1, 1, 2], [1, 1, 2], [1, 1, 2]], dtype="float32"), 1)
    codes = tmp_path / "fit.json"
    codes.write_text(json.dumps({"codes": [
        {"code": 1, "label": "Savana Arborizada", "group": "savanna"},
        {"code": 2, "label": "Pecuária (pastagens)", "group": "unknown"},
    ]}), encoding="utf-8")
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))
    result = polygon_raster_stats(
        raster, vector, class_raster=class_raster, fitofisionomia_raster=fit_raster,
        fitofisionomia_codes=codes, n_boot=20,
    )
    assert np.isclose(result["area_analyzed_ha"], 0.81)
    assert {int(c["code"]) for c in result["by_class"]} == {3, 4}
    labels = {c["label"] for c in result["by_fitofisionomia"]}
    assert labels == {"Savana Arborizada", "Pecuária (pastagens)"}
    filtered = polygon_raster_stats(
        raster, vector, class_raster=class_raster, fitofisionomia_raster=fit_raster,
        fitofisionomia_codes=codes, fitofisionomia_groups=("savanna",), n_boot=20,
    )
    assert np.isclose(filtered["area_analyzed_ha"], 0.54)
    assert {c["label"] for c in filtered["by_fitofisionomia"]} == {"Savana Arborizada"}
