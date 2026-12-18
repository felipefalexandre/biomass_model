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

def _write_gtiff(path, values, *, crs="EPSG:3857"):
    from rasterio.transform import from_origin
    arr = np.asarray(values, dtype="float32")
    profile = dict(driver="GTiff", width=arr.shape[1], height=arr.shape[0],
                   count=1, dtype="float32", crs=crs,
                   transform=from_origin(0, arr.shape[0] * 30, 30, 30),
                   nodata=np.nan)
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(arr, 1)


def test_triage_raster_sweep_classifies_expected_and_anomalies_without_modifying(tmp_path):
    import hashlib
    from biomass_model.qa import qa_raster_sweep, triage_raster_sweep

    clip = tmp_path / "clip.tif"
    isolated = tmp_path / "isolated.tif"
    above = tmp_path / "above.tif"
    noc_rs = tmp_path / "nocrs.tif"
    _write_gtiff(clip, np.array([
        [np.nan, 10, 20, 30], [np.nan, 11, 21, 31],
        [np.nan, 12, 22, 32], [np.nan, 13, 23, 33],
    ]))
    vals = np.full((4, 4), 20.0)
    vals[1, 1] = np.nan
    _write_gtiff(isolated, vals)
    _write_gtiff(above, np.array([
        [10, 20, 30, 40], [11, 21, 31, 41],
        [12, 22, 32, 42], [13, 23, 33, 900],
    ]))
    _write_gtiff(noc_rs, np.full((4, 4), 20.0), crs=None)
    rasters = [clip, isolated, above, noc_rs]
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in rasters}
    sweep = qa_raster_sweep(rasters)
    report = triage_raster_sweep(
        sweep, derived_from={"path": "sweep.json", "sha256": "abc"},
        border_strip_cells=1, structural_nodata_fraction=0.10,
    )
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in rasters}
    assert before == after
    assert report["schema_version"] == "g6_raster_warn_triage_v1"
    assert report["g6_status"] == "parcial"
    assert report["all_warn_classified"] is True
    assert report["n_pass_sweep"] == 0
    assert report["n_warn_or_fail"] == 4
    by_path = {i["path"]: i for i in report["items"]}
    assert by_path[clip.as_posix()]["classification"] == "expected_domain_or_clip_nodata"
    assert by_path[clip.as_posix()]["expected"] is True
    assert by_path[clip.as_posix()]["ticket"] is None
    assert by_path[clip.as_posix()]["nodata_pattern"]["pattern"] == "faixa_externa_recorte"
    assert by_path[isolated.as_posix()]["classification"] == "anomaly"
    assert by_path[isolated.as_posix()]["ticket"] == "G6-RASTER-isolated"
    assert by_path[isolated.as_posix()]["owner"]
    assert by_path[above.as_posix()]["classification"] == "anomaly"
    assert by_path[noc_rs.as_posix()]["classification"] == "anomaly"
    assert by_path[noc_rs.as_posix()]["ticket"] == "G6-RASTER-nocrs"
    assert report["n_expected"] >= 1
    assert report["n_anomalies"] >= 3
    assert report["by_classification"]["expected_domain_or_clip_nodata"] >= 1
    assert report["by_classification"]["anomaly"] >= 3
    assert "valores_finitos" in report["by_check"]
    assert report["by_check"]["valores_finitos"]["expected"] >= 1
    assert {a["ticket"] for a in report["anomalies"]} >= {
        "G6-RASTER-isolated", "G6-RASTER-above", "G6-RASTER-nocrs"
    }
    assert all(a["owner"] and a["next_command"] for a in report["anomalies"])


def test_qa_table_sweep_aggregates_and_flags_without_modifying(tmp_path):
    import hashlib
    from biomass_model.qa import qa_table_sweep

    good = tmp_path / "good.csv"
    pd.DataFrame({
        "observation_id": ["a", "b", "c"],
        "source": ["IFN", "IFN", "IFN"],
        "year": [2019, 2019, 2020],
        "lon": [-50.0, -50.5, -51.0],
        "lat": [-15.0, -15.5, -16.0],
        "agb_mg_ha": [10.0, 20.0, 30.0],
        "mapbiomas_class": [3, 4, 3],
        "crs": ["EPSG:4326"] * 3,
    }).to_csv(good, index=False)
    bad = tmp_path / "bad.csv"
    pd.DataFrame({
        "observation_id": ["x", "x", "y", "z", "w"],
        "source": ["IFN", "IFN", "IFN", "IFN", "IFN"],
        "year": [2019, 2019, 2020, 2020, 2020],
        "lon": [-50.0, -50.5, -51.0, -51.5, -52.0],
        "lat": [-15.0, -15.5, -16.0, -16.5, -17.0],
        "agb_mg_ha": [np.nan, 900.0, 0.0, 25.0, 30.0],
        "mapbiomas_class": [3, 3, 3, 33, 3],
        "nodata_flag": [False, False, True, False, False],
        "crs": ["EPSG:4326"] * 5,
    }).to_csv(bad, index=False)
    unreadable = tmp_path / "broken.csv"
    unreadable.write_text("nao e csv \x00", encoding="utf-8")
    warn_table = tmp_path / "warn.csv"
    pd.DataFrame({
        "observation_id": ["p", "q"],
        "source": ["IFN", "IFN"],
        "year": [2019, 2020],
        "lon": [-50.0, -50.5],
        "lat": [-15.0, -15.5],
        "agb_mg_ha": [10.0, 900.0],
        "mapbiomas_class": [3, 3],
        "crs": ["EPSG:4326"] * 2,
    }).to_csv(warn_table, index=False)
    qa_kwargs = dict(
        value_col="agb_mg_ha", class_col="mapbiomas_class",
        lo_col=None, hi_col=None, spatial_cols=("lon", "lat"),
        check_borders=False, duplicate_cols=("observation_id",),
    )
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (good, bad, warn_table)}
    report = qa_table_sweep([
        {"path": good, "qa": qa_kwargs},
        {"path": bad, "qa": qa_kwargs},
        {"path": warn_table, "qa": qa_kwargs},
    ])
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in (good, bad, warn_table)}
    assert before == after
    assert report["schema_version"] == "qa_table_sweep_v1"
    assert report["n_tables"] == 3
    assert report["by_status"]["pass"] == 1
    assert report["by_status"]["warn"] == 1
    assert report["by_status"]["fail"] == 1
    assert report["by_table"][good.as_posix()] == "pass"
    assert report["by_table"][warn_table.as_posix()] == "warn"
    by_path = {i["path"]: i for i in report["items"]}
    assert by_path[good.as_posix()]["n"] == 3
    assert by_path[good.as_posix()]["checks_by_name"]["bordas"]["status"] == "not_available"
    assert len(by_path[good.as_posix()]["sha256"]) == 64
    bad_item = by_path[bad.as_posix()]
    assert bad_item["n_anomalies"] >= 4
    assert {"valor_nao_finito", "acima_faixa", "duplicata_espacial_temporal",
            "fora_dominio", "zero_e_nodata"} <= set(bad_item["by_flag"])
    assert report["by_flag"]["acima_faixa"] == 2
    assert report["by_flag"]["valor_nao_finito"] == 1
    failed = qa_table_sweep([{"path": unreadable, "qa": qa_kwargs}])
    assert failed["status"] == "fail"
    assert failed["by_flag"]["table_unreadable"] == 1

def test_qa_table_finding_rows_flags_above_range_and_outside_domain_without_modifying(tmp_path):
    import hashlib
    from biomass_model.qa import qa_table_finding_rows

    path = tmp_path / "ready_legacy.csv"
    pd.DataFrame({
        "observation_id": ["ok", "big", "c25", "c29", "c33"],
        "source": ["IFN_SFB"] * 5,
        "year": [2018, 2023, 2018, 2017, 2018],
        "ua": ["AM_1", "RO_168", "AM_1679", "MT_2175", "AC_330"],
        "mapbiomas_class": [3, np.nan, 25, 29, 33],
        "agb_mg_ha": [100.0, 1944.75, 5.0, 4.62, 319.01],
        "allometric_equation": ["AGB_Chave"] * 5,
        "biomass_definition": ["aboveground woody"] * 5,
    }).to_csv(path, index=False)
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    frame = pd.read_csv(path)
    detail = qa_table_finding_rows(frame, value_col="agb_mg_ha")
    after = hashlib.sha256(path.read_bytes()).hexdigest()
    assert before == after
    assert detail["schema_version"] == "qa_table_finding_rows_v1"
    assert detail["n"] == 4
    assert detail["by_flag"] == {"acima_faixa": 1, "fora_dominio": 3}
    by_id = {r["id"]: r for r in detail["rows"]}
    assert set(by_id) == {"big", "c25", "c29", "c33"}
    big = by_id["big"]
    assert big["flags"] == ["acima_faixa"]
    assert "acima_faixa" in big["reason"]
    assert big["unit"] == "Mg ha-1"
    assert big["ua"] == "RO_168" and big["year"] == 2023
    assert big["allometric_equation"] == "AGB_Chave"
    assert big["biomass_definition"] == "aboveground woody"
    for pid, cls in (("c25", 25), ("c29", 29), ("c33", 33)):
        row = by_id[pid]
        assert row["flags"] == ["fora_dominio"]
        assert row["class"] == cls
        assert "fora_dominio" in row["reason"]
        assert str(cls) in row["reason"]
