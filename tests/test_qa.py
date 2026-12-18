import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin

from biomass_model.qa import qa_predictions, qa_raster_map


def test_qa_predictions_flags_known_anomalies_with_reason():
    rows = []
    for year, value in ((2018, 100.0), (2019, 20.0), (2020, 90.0)):
        rows.append({
            "pixel_row": 0, "pixel_col": 0, "year": year,
            "pred": value, "source": "IFN", "mapbiomas_class": 3,
            "crs": "EPSG:4326",
        })
    rows.append({
        "pixel_row": 0, "pixel_col": 0, "year": 2020, "pred": 90.0,
        "source": "IFN", "mapbiomas_class": 3, "crs": "EPSG:4326",
    })  # duplicata espacial/temporal
    rows.append({
        "pixel_row": 1, "pixel_col": 1, "year": 2020, "pred": 0.0,
        "source": "IFN", "mapbiomas_class": 3, "nodata_flag": True,
        "crs": "EPSG:4326",
    })  # zero e NoData
    rows.append({
        "pixel_row": 2, "pixel_col": 2, "year": 2020, "pred": 900.0,
        "source": "MARACA", "mapbiomas_class": 33, "crs": "",
    })  # acima da faixa, fora do domínio, CRS ausente
    rows.append({
        "pixel_row": 3, "pixel_col": 3, "year": 2020, "pred": np.nan,
        "source": "MARACA", "mapbiomas_class": 3, "crs": "EPSG:4326",
    })  # não finito
    df = pd.DataFrame(rows)

    report = qa_predictions(df, version="v_test", year=2020)
    assert report["schema_version"] == "qa_predictions_v1"
    assert report["status"] in {"warn", "fail"}
    checks = {c["check"]: c for c in report["checks"]}
    assert checks["valores_finitos"]["status"] == "fail"
    assert checks["duplicatas_espaciais_temporais"]["status"] == "fail"
    assert checks["consistencia_temporal_declive"]["count"] >= 1
    assert checks["zero_nodata_fora_dominio"]["count"] >= 1
    assert "zero=1" in checks["zero_nodata_fora_dominio"]["detail"]
    assert "fora_dominio=1" in checks["zero_nodata_fora_dominio"]["detail"]
    flags = {a["flag"] for a in report["anomalies"]}
    assert {"valor_nao_finito", "duplicata_espacial_temporal",
            "declive_temporal_abrupto", "zero_e_nodata", "fora_dominio",
            "crs_ausente", "acima_faixa"} <= flags
    assert all(a["reason"] for a in report["anomalies"])
    assert report["by_source"]["IFN"] >= 1
    assert "33" in report["by_class"]
    assert report["anomalies_by_source"]["IFN"] >= 1


def _raster(path, *, crs="EPSG:3857", values=None, class_values=None):
    values = values if values is not None else np.array([[10.0, 0.0], [np.nan, 900.0]])
    count = 2 if class_values is not None else 1
    profile = dict(driver="GTiff", width=2, height=2, count=count,
                   dtype="float32", crs=crs, transform=from_origin(0, 60, 30, 30),
                   nodata=np.nan)
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(values.astype("float32"), 1)
        if class_values is not None:
            dst.write(class_values.astype("float32"), 2)


def test_qa_raster_map_flags_zero_nodata_range_crs_and_alignment(tmp_path):
    raster = tmp_path / "map.tif"
    _raster(raster, class_values=np.array([[3.0, 3.0], [3.0, 33.0]]))
    report = qa_raster_map(raster, year=2020, class_band=2)
    checks = {c["check"]: c for c in report["checks"]}
    assert checks["crs"]["status"] == "pass"
    assert checks["faixa_agbd"]["count"] == 1
    assert checks["fora_dominio"]["count"] == 1
    flags = {a["flag"] for a in report["anomalies"]}
    assert {"zero_agb", "acima_faixa", "fora_dominio"} <= flags
    assert all(a["reason"] for a in report["anomalies"])

    bad_class = tmp_path / "class_bad.tif"
    _raster(bad_class, crs="EPSG:4326",
            class_values=np.ones((2, 2), dtype="float32"))
    aligned_report = qa_raster_map(raster, class_raster=bad_class)
    checks = {c["check"]: c for c in aligned_report["checks"]}
    assert checks["alinhamento_class_raster"]["status"] == "fail"
    assert any(a["flag"] == "class_raster_desalinhado"
               for a in aligned_report["anomalies"])

    no_crs = tmp_path / "no_crs.tif"
    _raster(no_crs, crs=None)
    no_crs_report = qa_raster_map(no_crs)
    assert any(a["flag"] == "raster_sem_crs" for a in no_crs_report["anomalies"])


def test_mrv_check_includes_qa_section(tmp_path):
    from biomass_model.mrv import check_predictions

    csv = tmp_path / "p.csv"
    pd.DataFrame({
        "pixel_row": [0, 0], "pixel_col": [0, 1], "year": [2020, 2020],
        "pred": [10.0, 20.0], "agbd": [11.0, 19.0],
        "lo": [5.0, 10.0], "hi": [20.0, 25.0],
        "mapbiomas_class": [3, 4], "aoa_inside": [True, True],
    }).to_csv(csv, index=False)
    res = check_predictions(csv)
    assert "qa" in res
    assert res["qa"]["schema_version"] == "qa_predictions_v1"

def test_qa_raster_sweep_aggregates_status_and_flags_without_modifying(tmp_path):
    import hashlib
    from biomass_model.qa import qa_raster_sweep

    good = tmp_path / "good.tif"
    bad = tmp_path / "bad.tif"
    _raster(good, values=np.array([[10.0, 20.0], [30.0, 40.0]]))
    _raster(bad, crs=None,
            values=np.array([[0.0, 900.0], [np.nan, 10.0]]))
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (good, bad)}
    unreadable = tmp_path / "broken.tif"
    unreadable.write_text("nao e raster", encoding="utf-8")
    report = qa_raster_sweep([good, bad, unreadable])
    assert report["schema_version"] == "qa_raster_sweep_v1"
    assert report["n_rasters"] == 3
    assert report["by_status"]["pass"] >= 1
    assert report["by_status"]["fail"] >= 2
    assert report["by_flag"]["zero_agb"] >= 1
    assert report["by_flag"]["acima_faixa"] >= 1
    assert report["by_flag"]["raster_sem_crs"] == 1
    assert report["by_flag"]["raster_unreadable"] == 1
    by_path = {item["path"]: item for item in report["items"]}
    assert len(by_path[good.as_posix()]["sha256"]) == 64
    assert by_path[good.as_posix()]["status"] == "pass"
    assert any(a["flag"] == "acima_faixa" and a["reason"]
               for a in by_path[bad.as_posix()]["anomalies"])
    assert by_path[unreadable.as_posix()]["status"] == "fail"
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (good, bad)}
    assert before == after
