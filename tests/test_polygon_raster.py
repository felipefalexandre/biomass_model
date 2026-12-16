import json

import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from biomass_model.aggregation.polygon import polygon_raster_stats
from biomass_model.contract import build_contract
from biomass_model.vegetation_mask import canonical_domain_classes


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
    assert result["fitofisionomia_source"] == "ibge_raster"
    assert result["by_fitofisionomia_status"] == "ok"
    assert result["fitofisionomia_substitute"] is None
    labels = {c["label"] for c in result["by_fitofisionomia"]}
    assert labels == {"Savana Arborizada", "Pecuária (pastagens)"}
    filtered = polygon_raster_stats(
        raster, vector, class_raster=class_raster, fitofisionomia_raster=fit_raster,
        fitofisionomia_codes=codes, fitofisionomia_groups=("savanna",), n_boot=20,
    )
    assert np.isclose(filtered["area_analyzed_ha"], 0.54)
    assert {c["label"] for c in filtered["by_fitofisionomia"]} == {"Savana Arborizada"}


def _domain_raster(path):
    profile = dict(driver="GTiff", width=3, height=3, count=2, dtype="float32",
                   crs="EPSG:3857", transform=from_origin(0, 90, 30, 30), nodata=np.nan)
    agbd = np.full((3, 3), 10.0, dtype="float32")
    klass = np.array([
        [3, 4, 15],
        [33, np.nan, 4],
        [15, 3, 4],
    ], dtype="float32")
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(agbd, 1)
        dst.write(klass, 2)
        dst.set_band_description(1, "agbd_mg_ha")
        dst.set_band_description(2, "mapbiomas_class")


def test_polygon_canonical_domain_distinguishes_outside_nodata_and_support(tmp_path):
    raster = tmp_path / "map.tif"
    _domain_raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))

    canonical = polygon_raster_stats(raster, vector, class_band=2, n_boot=20)
    assert canonical["domain_classes"] == list(canonical_domain_classes())
    assert canonical["domain_kind"] == "canonical"
    assert canonical["domain_enforced"] is True
    assert canonical["diagnostic_only"] is False
    assert canonical["product_status"] == "nominal_contract"
    reasons = canonical["excluded_by_reason_ha"]
    assert np.isclose(reasons["outside_domain_class"], 0.09)   # classe 33
    assert np.isclose(reasons["nodata_or_cloud"], 0.09)        # classe ausente
    assert np.isclose(reasons["unsupported_class"], 0.0)
    assert np.isclose(canonical["area_analyzed_ha"], 0.63)
    assert np.isclose(canonical["total_mg"], 6.3)
    assert {int(c["code"]) for c in canonical["by_class"]} == {3, 4, 15}

    supported = polygon_raster_stats(
        raster, vector, class_band=2, supported_classes=(3, 4), n_boot=20,
    )
    reasons = supported["excluded_by_reason_ha"]
    assert np.isclose(reasons["outside_domain_class"], 0.09)
    assert np.isclose(reasons["unsupported_class"], 0.18)      # classe 15
    assert np.isclose(reasons["nodata_or_cloud"], 0.09)        # classe ausente
    assert np.isclose(supported["area_analyzed_ha"], 0.45)
    assert np.isclose(supported["area_excluded_ha"], 0.36)
    assert np.isclose(supported["polygon_area_ha"], 0.81)
    assert np.isclose(supported["raster_inside_area_ha"], 0.81)
    assert np.isclose(supported["analyzed_fraction"], 0.45 / 0.81)
    assert np.isclose(supported["total_mg"], 4.5)              # não trata 15 como AGB 0
    assert np.isclose(supported["mean_agbd_mg_ha"], 10.0)
    assert supported["n_cells"] == 5
    assert np.isclose(
        reasons["outside_domain_class"] + reasons["unsupported_class"]
        + reasons["nodata_or_cloud"],
        0.36,
    )
    assert {int(c["code"]) for c in supported["by_class"]} == {3, 4}
    assert supported["supported_classes"] == [3, 4]
    assert supported["diagnostic_only"] is False
    assert supported["product_status"] == "nominal_contract"

    reduced = polygon_raster_stats(
        raster, vector, class_band=2, domain_classes=(3, 4),
        supported_classes=(3, 4), n_boot=20,
    )
    assert reduced["domain_kind"] == "reduced"
    reasons = reduced["excluded_by_reason_ha"]
    assert np.isclose(reasons["outside_domain_class"], 0.27)   # classes 15 e 33
    assert np.isclose(reasons["unsupported_class"], 0.0)
    assert np.isclose(reasons["nodata_or_cloud"], 0.09)
    assert np.isclose(reduced["area_analyzed_ha"], 0.45)


def test_polygon_contract_strict_and_legacy_diagnostic(tmp_path):
    raster = tmp_path / "map.tif"
    _raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))

    canonical_contract = build_contract(["agbd_mg_ha"])
    canonical = polygon_raster_stats(
        raster, vector, class_band=2, contract=canonical_contract, n_boot=20,
    )
    assert canonical["domain_kind"] == "canonical"
    assert canonical["diagnostic_only"] is False
    assert canonical["product_status"] == "nominal_contract"
    assert np.isclose(canonical["area_analyzed_ha"], 0.81)
    reduced_contract = build_contract(["agbd_mg_ha"], domain_classes=(3,))
    reduced = polygon_raster_stats(
        raster, vector, class_band=2, contract=reduced_contract, n_boot=20,
    )
    assert reduced["domain_kind"] == "reduced"
    assert reduced["diagnostic_only"] is False
    assert reduced["product_status"] == "nominal_contract"
    assert np.isclose(reduced["area_analyzed_ha"], 0.54)

    # suporte vindo do contrato: classe 4 (domínio canônico) sem suporte amostral
    supported_contract = build_contract(
        ["agbd_mg_ha"], supported_classes=(3,),
    )
    supported = polygon_raster_stats(
        raster, vector, class_band=2, contract=supported_contract, n_boot=20,
    )
    assert supported["domain_kind"] == "canonical"
    assert supported["supported_classes"] == [3]
    assert np.isclose(supported["area_analyzed_ha"], 0.54)
    assert np.isclose(supported["total_mg"], 5.4)
    assert np.isclose(
        supported["excluded_by_reason_ha"]["unsupported_class"], 0.27,
    )
    assert np.isclose(supported["area_excluded_ha"], 0.27)
    assert {int(c["code"]) for c in supported["by_class"]} == {3}

    legacy = {"version": 1, "domain_classes": None}
    with pytest.raises(ValueError, match="fail-closed"):
        polygon_raster_stats(raster, vector, class_band=2, contract=legacy)
    diagnostic = polygon_raster_stats(
        raster, vector, class_band=2, contract=legacy,
        allow_legacy_contract=True, n_boot=20,
    )
    assert diagnostic["legacy_contract"] is True
    assert diagnostic["domain_kind"] == "legacy_missing"
    assert diagnostic["domain_classes"] is None
    assert diagnostic["domain_enforced"] is False
    assert diagnostic["diagnostic_only"] is True
    assert diagnostic["product_status"] == "diagnostic_legacy_contract"
    assert "não é produto oficial validado" in diagnostic["warning"]
    assert "diagnóstico" in diagnostic["limitations"][0].lower()
    assert np.isclose(diagnostic["area_analyzed_ha"], 0.81)

    with pytest.raises(ValueError, match="não ambos"):
        polygon_raster_stats(
            raster, vector, domain_classes=(3,), contract=canonical_contract,
        )


def test_polygon_allow_empty_domain_is_explicit_diagnostic(tmp_path):
    raster = tmp_path / "map.tif"
    _domain_raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))
    result = polygon_raster_stats(
        raster, vector, class_band=2, allow_empty_domain=True, n_boot=20,
    )
    assert result["domain_classes"] is None
    assert result["domain_kind"] == "empty_override"
    assert result["domain_enforced"] is False
    assert result["diagnostic_only"] is True
    assert result["product_status"] == "diagnostic_empty_domain"
    assert "não é produto oficial validado" in result["warning"]
    assert np.isclose(result["area_analyzed_ha"], 0.81)
    assert np.isclose(result["excluded_by_reason_ha"]["nodata_or_cloud"], 0.0)
    with pytest.raises(ValueError):
        polygon_raster_stats(raster, vector, domain_classes=())


def test_polygon_all_unsupported_classes_fail_loudly_not_zero_agb(tmp_path):
    raster = tmp_path / "map_only_unsupported.tif"
    profile = dict(driver="GTiff", width=1, height=1, count=2, dtype="float32",
                   crs="EPSG:3857", transform=from_origin(0, 30, 30, 30), nodata=np.nan)
    with rasterio.open(raster, "w", **profile) as dst:
        dst.write(np.array([[10.0]], dtype="float32"), 1)
        dst.write(np.array([[15.0]], dtype="float32"), 2)
        dst.set_band_description(1, "agbd_mg_ha")
        dst.set_band_description(2, "mapbiomas_class")
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 30, 30))
    with pytest.raises(ValueError, match="nenhuma célula válida"):
        polygon_raster_stats(
            raster, vector, class_band=2, supported_classes=(3, 4), n_boot=20,
        )


def _polygon_without_crs(path, geometry):
    import geopandas as gpd

    # Shapefile sem .prj: o CRS fica realmente ausente (GeoJSON assume 4326 por spec).
    gpd.GeoDataFrame({"id": [1]}, geometry=[geometry]).to_file(path)
    prj = path.with_suffix(".prj")
    if prj.exists():
        prj.unlink()


def test_polygon_rejects_polygon_without_crs(tmp_path):
    raster = tmp_path / "map.tif"
    _raster(raster)
    vector = tmp_path / "poly_sem_crs.shp"
    _polygon_without_crs(vector, box(0, 0, 90, 90))
    with pytest.raises(ValueError, match="sem CRS"):
        polygon_raster_stats(raster, vector, class_band=2, n_boot=20)


def test_polygon_reports_zero_and_outside_raster(tmp_path):
    raster = tmp_path / "map.tif"
    profile = dict(driver="GTiff", width=2, height=1, count=2, dtype="float32",
                   crs="EPSG:3857", transform=from_origin(0, 30, 30, 30), nodata=np.nan)
    with rasterio.open(raster, "w", **profile) as dst:
        dst.write(np.array([[0.0, 10.0]], dtype="float32"), 1)
        dst.write(np.array([[3.0, 3.0]], dtype="float32"), 2)
        dst.set_band_description(1, "agbd_mg_ha")
        dst.set_band_description(2, "mapbiomas_class")
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 30))

    result = polygon_raster_stats(raster, vector, class_band=2, n_boot=20)

    assert result["schema_version"] == "polygon_raster_stats_v2"
    assert np.isclose(result["polygon_area_ha"], 0.27)
    assert np.isclose(result["raster_inside_area_ha"], 0.18)
    assert np.isclose(result["outside_raster_ha"], 0.09)
    assert np.isclose(result["area_analyzed_ha"], 0.18)
    assert np.isclose(result["area_excluded_ha"], 0.09)
    assert result["zero_agb_cells"] == 1
    assert np.isclose(result["zero_agb_area_ha"], 0.09)
    assert np.isclose(result["zero_agb_fraction"], 0.5)
    assert np.isclose(result["total_mg"], 0.9)
    assert np.isclose(result["mean_agbd_mg_ha"], 5.0)
    assert np.isclose(result["excluded_by_reason_ha"]["nodata_or_cloud"], 0.0)
    assert np.isclose(result["nodata_area_ha"], 0.0)


def test_polygon_partial_cell_with_center_outside_uses_intersection(tmp_path):
    raster = tmp_path / "map.tif"
    _raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 10, 10))

    result = polygon_raster_stats(raster, vector, n_boot=20)

    assert np.isclose(result["polygon_area_ha"], 0.01)
    assert np.isclose(result["area_analyzed_ha"], 0.01)
    assert np.isclose(result["total_mg"], 0.1)
    assert result["n_cells"] == 1


def test_polygon_uses_reissued_contract_supported_classes(tmp_path):
    from biomass_model.model_registry.reissue import reissue_contract

    raster = tmp_path / "map.tif"
    _raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))
    legacy = build_contract(
        ["agbd_mg_ha"], domain_classes=None, allow_empty_domain=True,
    )
    reissued = reissue_contract(
        legacy,
        supported_classes=(3, 6),
        original_bundle_sha256="a" * 64,
        source_csv="train.csv",
        source_csv_sha256="b" * 64,
    )
    result = polygon_raster_stats(
        raster, vector, class_band=2, contract=reissued, n_boot=20,
    )
    assert result["domain_kind"] == "canonical"
    assert result["domain_classes"] == list(canonical_domain_classes())
    assert result["supported_classes"] == [3, 6]
    assert np.isclose(result["area_analyzed_ha"], 0.54)
    assert np.isclose(
        result["excluded_by_reason_ha"]["unsupported_class"], 0.27,
    )
    assert {int(c["code"]) for c in result["by_class"]} == {3}


def test_polygon_preserves_hole_area(tmp_path):
    from shapely.geometry import Polygon

    raster = tmp_path / "map.tif"
    _raster(raster)
    vector = tmp_path / "poly.geojson"
    shell = [(0, 0), (90, 0), (90, 90), (0, 90)]
    hole = [(30, 30), (60, 30), (60, 60), (30, 60)]
    _polygon(vector, Polygon(shell, [hole]))
    result = polygon_raster_stats(raster, vector, n_boot=20)
    assert np.isclose(result["polygon_area_ha"], 0.72)
    assert np.isclose(result["area_analyzed_ha"], 0.72)
    assert np.isclose(result["total_mg"], 7.2)
    assert result["n_cells"] == 8


def test_polygon_multipolygon_sums_real_area(tmp_path):
    from shapely.geometry import MultiPolygon

    raster = tmp_path / "map.tif"
    _raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, MultiPolygon([box(0, 0, 30, 30), box(60, 60, 90, 90)]))
    result = polygon_raster_stats(raster, vector, n_boot=20)
    assert np.isclose(result["polygon_area_ha"], 0.18)
    assert np.isclose(result["area_analyzed_ha"], 0.18)
    assert np.isclose(result["total_mg"], 1.8)
    assert result["n_cells"] == 2


def test_polygon_reprojects_from_other_crs(tmp_path):
    import geopandas as gpd

    raster = tmp_path / "map.tif"
    _raster(raster)
    vector = tmp_path / "poly_wgs84.geojson"
    # ~90 m no equador, suficiente para conferir a reprojecao WGS84->3857.
    side = 90.0 / 111320.0
    gpd.GeoDataFrame(
        {"id": [1]}, geometry=[box(0, 0, side, side)], crs="EPSG:4326",
    ).to_file(vector)
    result = polygon_raster_stats(raster, vector, n_boot=20)
    assert result["polygon_crs"] == "EPSG:4326"
    assert result["raster_crs"] == "EPSG:3857"
    assert np.isclose(result["area_analyzed_ha"], 0.81, rtol=0.05)
    assert np.isclose(result["total_mg"], 10.0 * result["area_analyzed_ha"])


def test_polygon_lists_unsupported_classes_as_sem_calculo(tmp_path):
    raster = tmp_path / "map.tif"
    _domain_raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))

    result = polygon_raster_stats(
        raster, vector, class_band=2, supported_classes=(3, 4), n_boot=20,
    )
    assert result["supported_classes_status"] == "declared"
    detail = {int(item["code"]): item for item in result["unsupported_classes"]}
    domain = set(int(c) for c in canonical_domain_classes())
    assert set(detail) == domain - {3, 4}
    assert detail[15]["status"] == "sem_calculo"
    assert detail[15]["calculation"] is False
    assert np.isclose(detail[15]["area_ha"], 0.18)
    assert "sem cálculo" in detail[15]["reason"]
    assert detail[6]["status"] == "sem_calculo"
    assert np.isclose(detail[6]["area_ha"], 0.0)

    unknown = polygon_raster_stats(
        raster, vector, class_band=2, n_boot=20,
    )
    assert unknown["supported_classes_status"] == "unknown"
    assert unknown["unsupported_classes"] == []


def test_polygon_fitofisionomia_requires_explicit_ibge_raster(tmp_path):
    raster = tmp_path / "map.tif"
    _domain_raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))

    result = polygon_raster_stats(raster, vector, class_band=2, n_boot=20)
    assert result["by_fitofisionomia"] == []
    assert result["by_fitofisionomia_status"] == "not_provided"
    assert result["fitofisionomia_source"] is None
    assert any("fitofisionomia" in item and "IBGE" in item
               for item in result["limitations"])


def _uncertainty_raster(path):
    profile = dict(driver="GTiff", width=3, height=3, count=3, dtype="float32",
                   crs="EPSG:3857", transform=from_origin(0, 90, 30, 30),
                   nodata=np.nan)
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(np.full((3, 3), 10.0, dtype="float32"), 1)
        dst.write(np.full((3, 3), 3.0, dtype="float32"), 2)
        dst.write(np.full((3, 3), 2.0, dtype="float32"), 3)
        dst.set_band_description(1, "agbd_mg_ha")
        dst.set_band_description(2, "mapbiomas_class")
        dst.set_band_description(3, "agbd_uncertainty_mg_ha")


def test_polygon_uncertainty_decomposition_propagates_components(tmp_path):
    raster = tmp_path / "map_unc.tif"
    _uncertainty_raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))

    result = polygon_raster_stats(
        raster, vector, class_band=2, uncertainty_band=3,
        sampling_uncertainty_mg_ha=1.5, block_size_m=30.0, n_boot=50, seed=7,
    )
    unc = result["uncertainty"]
    assert unc["seed"] == 7
    comps = unc["components"]
    assert comps["target_equations"]["status"] == "available"
    assert np.isclose(comps["target_equations"]["sd_total_mg"], 0.54)
    assert comps["sampling_disaggregation"]["status"] == "available"
    assert np.isclose(comps["sampling_disaggregation"]["sd_total_mg"], 1.215)
    assert comps["spatial_block_bootstrap"]["status"] == "available"
    assert comps["spatial_block_bootstrap"]["method"] == "block_bootstrap"
    assert comps["model"]["status"] == "not_available"
    assert comps["model"]["sd_total_mg"] is None
    assert "model" in unc["not_covered_components"]
    assert "target_equations" in unc["covered_components"]
    assert "sampling_disaggregation" in unc["covered_components"]
    expected_total = np.sqrt(sum(
        comps[name]["sd_total_mg"] ** 2 for name in unc["covered_components"]
    ))
    assert np.isclose(unc["combined"]["sd_total_mg"], expected_total)
    expected_mean = np.sqrt(sum(
        comps[name]["sd_mean_mg_ha"] ** 2 for name in unc["covered_components"]
    ))
    assert np.isclose(unc["combined"]["sd_mean_mg_ha"], expected_mean)
    assert unc["combined"]["method"] == "quadratura_componentes_independentes"
    assert unc["combined"]["seed"] == 7
    assert unc["combined"]["ci90_total_mg"][0] < result["total_mg"]


def test_polygon_uncertainty_missing_components_are_not_available_not_zero(tmp_path):
    raster = tmp_path / "map.tif"
    _raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))

    result = polygon_raster_stats(raster, vector, n_boot=50, block_size_m=30.0)
    unc = result["uncertainty"]
    for name in ("target_equations", "model", "sampling_disaggregation"):
        comp = unc["components"][name]
        assert comp["status"] == "not_available"
        assert comp["sd_total_mg"] is None
        assert comp["sd_mean_mg_ha"] is None
        assert comp["reason"]
    assert unc["components"]["spatial_block_bootstrap"]["status"] == "available"
    assert unc["combined"]["status"] == "available"
    assert unc["combined"]["components_used"] == ["spatial_block_bootstrap"]

    single_block = polygon_raster_stats(raster, vector, n_boot=10)
    assert single_block["uncertainty"]["components"]["spatial_block_bootstrap"]["status"] == "not_available"
    assert single_block["uncertainty"]["combined"]["status"] == "not_available"
    assert single_block["uncertainty"]["combined"]["sd_total_mg"] is None


def test_polygon_fitofisionomia_substitute_is_named_and_not_ibge(tmp_path):
    raster = tmp_path / "map.tif"
    _domain_raster(raster)
    vector = tmp_path / "poly.geojson"
    _polygon(vector, box(0, 0, 90, 90))

    result = polygon_raster_stats(
        raster, vector, class_band=2,
        fitofisionomia_substitute="mapbiomas_groups_temporary", n_boot=20,
    )
    assert result["by_fitofisionomia"] == []
    assert result["by_fitofisionomia_status"] == "not_provided"
    assert result["fitofisionomia_substitute"] == "mapbiomas_groups_temporary"
    assert result["fitofisionomia_substitute_version"] == "mapbiomas_groups_temporary_v1"
    assert result["fitofisionomia_substitute_is_ibge"] is False
    assert "NAO e fitofisionomia IBGE" in result["fitofisionomia_substitute_source"]
    labels = {item["label"] for item in result["by_fitofisionomia_substitute"]}
    assert labels
    assert any("substituto temporario nomeado" in item
               for item in result["limitations"])
    with pytest.raises(ValueError, match="mapbiomas_groups_temporary"):
        polygon_raster_stats(
            raster, vector, class_band=2,
            fitofisionomia_substitute="ibge_fake", n_boot=20,
        )
