import json

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from biomass_model.contract import build_contract
from biomass_model.produto_c import run_produto_c_product


def _fixture(tmp_path):
    raster = tmp_path / "map.tif"
    profile = dict(
        driver="GTiff", width=3, height=3, count=3, dtype="float32",
        crs="EPSG:3857", transform=from_origin(0, 90, 30, 30), nodata=np.nan,
    )
    values = np.array([[10, 0, 10], [10, np.nan, 10], [10, 10, 10]], dtype="float32")
    classes = np.array([[3, 3, 4], [3, 3, 4], [15, 4, 4]], dtype="float32")
    with rasterio.open(raster, "w", **profile) as dst:
        dst.write(values, 1)
        dst.write(classes, 2)
        dst.write(np.ones((3, 3), dtype="float32"), 3)
    poly = tmp_path / "poly.geojson"
    gpd.GeoDataFrame(
        {"id": [1]}, geometry=[box(0, 0, 90, 90)], crs="EPSG:3857",
    ).to_file(poly)
    contract = build_contract(
        ["agbd_mg_ha"], domain_classes=None, allow_empty_domain=True,
    )
    # contrato canonico com suporte (3,4) para exercitar sem_calculo (15)
    contract = build_contract(["agbd_mg_ha"], supported_classes=(3, 4))
    contract_path = tmp_path / "contract.json"
    contract_path.write_text(json.dumps(contract), encoding="utf-8")
    return raster, poly, contract_path


def test_produto_c_fixture_full_flow(tmp_path):
    raster, poly, contract_path = _fixture(tmp_path)
    out = tmp_path / "produto_c_fixture_v1.json"
    result = run_produto_c_product(
        raster, poly, contract_path, out,
        version="produto_c_fixture_v1", year=2020,
        value_band=1, class_band=2, degraded_band=None, aoa_band=None,
        block_size_m=30.0, n_boot=20, seed=7,
        fitofisionomia_substitute="mapbiomas_groups_temporary",
    )
    assert result["product_meta"]["experimental"] is True
    assert result["product_meta"]["champion"] is False
    assert result["stock_sum_check"]["matches"] is True
    assert np.isclose(result["total_mg"], result["mean_agbd_mg_ha"] * result["area_analyzed_ha"])
    assert result["domain_kind"] == "canonical"
    assert result["supported_classes"] == [3, 4]
    detail = {d["code"]: d for d in result["unsupported_classes"]}
    assert detail[15]["status"] == "sem_calculo"
    assert np.isclose(detail[15]["area_ha"], 0.09)
    assert result["zero_agb_cells"] == 1
    assert np.isclose(result["zero_agb_area_ha"], 0.09)
    assert np.isclose(result["excluded_by_reason_ha"]["nodata_or_cloud"], 0.09)
    assert np.isclose(result["excluded_by_reason_ha"]["unsupported_class"], 0.09)
    assert result["by_class"]
    assert result["by_fitofisionomia"] == []
    assert result["by_fitofisionomia_status"] == "not_provided"
    assert result["fitofisionomia_substitute"] == "mapbiomas_groups_temporary"
    assert result["fitofisionomia_substitute_is_ibge"] is False
    assert result["by_fitofisionomia_substitute"]
    unc = result["uncertainty"]
    assert unc["components"]["target_equations"]["status"] == "not_available"
    assert unc["components"]["model"]["status"] == "not_available"
    assert unc["components"]["spatial_block_bootstrap"]["status"] == "available"
    assert result["qa"]["schema_version"] == "qa_raster_v1"
    assert result["qa"]["status"] in {"pass", "warn", "fail"}
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["product_meta"]["version"] == "produto_c_fixture_v1"
    assert result["product_meta"]["json_sha256"]
