import json

import geopandas as gpd
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

import biomass_model.cli as cli
import biomass_model.inference.map as map_module
import biomass_model.training.field as field_module
import biomass_model.training.inference as inference_module
from biomass_model.contract import build_contract
from biomass_model.vegetation_mask import canonical_domain_classes


def test_cli_domain_parsers_and_helpers():
    parser = cli.build_parser()
    args = parser.parse_args(["train-field", "--csv", "x.csv", "--out-dir", "out"])
    assert args.domain_classes is None
    args = parser.parse_args(["polygon", "--input", "p", "--raster", "r"])
    assert args.domain_classes is None
    assert args.contract is None
    assert args.supported_classes is None
    assert args.allow_legacy_contract is False
    args = parser.parse_args(["mrv-check", "--csv", "x.csv"])
    assert args.domain_classes is None
    assert args.contract is None
    assert args.allow_legacy_contract is False
    args = parser.parse_args(["predict-field", "--model", "m", "--csv", "x.csv"])
    assert args.allow_legacy_contract is False
    args = parser.parse_args([
        "annual-map", "--model", "m", "--s2", "s.tif", "--dem", "d.tif",
        "--mapbiomas-dir", "mb", "--year", "2020", "--out", "o.tif",
    ])
    assert args.allow_legacy_contract is False

    assert cli._parse_domain_classes(None, context="teste") == canonical_domain_classes()
    assert cli._parse_domain_classes("3,4", context="teste") == (3, 4)
    with pytest.raises(ValueError, match="vazio"):
        cli._parse_domain_classes("", context="teste")
    with pytest.raises(ValueError, match="excluída"):
        cli._parse_domain_classes("33", context="teste")
    with pytest.raises(ValueError, match="inválido"):
        cli._parse_domain_classes("abc", context="teste")
    assert cli._parse_supported_classes(None, context="teste") is None
    assert cli._parse_supported_classes("3,4", context="teste") == (3, 4)
    assert cli._parse_supported_classes("", context="teste") == ()

    # allow_empty_domain permanece restrito à API diagnóstica, não exposto na CLI
    with pytest.raises(SystemExit):
        parser.parse_args([
            "train-field", "--csv", "x.csv", "--out-dir", "out",
            "--allow-empty-domain",
        ])
    with pytest.raises(SystemExit):
        parser.parse_args([
            "polygon", "--input", "p", "--raster", "r", "--allow-empty-domain",
        ])


def test_cli_train_field_and_predict_field_domain_wiring(tmp_path, monkeypatch, capsys):
    calls = []

    def fake_train(csv, out_dir, **kwargs):
        calls.append({"csv": csv, "out_dir": out_dir, **kwargs})
        return {"n": 1}

    monkeypatch.setattr(field_module, "train_field_model", fake_train)
    assert cli.main([
        "train-field", "--csv", str(tmp_path / "f.csv"),
        "--out-dir", str(tmp_path / "model"),
    ]) == 0
    assert calls[-1]["domain_classes"] == canonical_domain_classes()
    capsys.readouterr()
    assert cli.main([
        "train-field", "--csv", str(tmp_path / "f.csv"),
        "--out-dir", str(tmp_path / "model"), "--domain-classes", "3,4",
    ]) == 0
    assert calls[-1]["domain_classes"] == (3, 4)
    capsys.readouterr()

    inf_calls = []

    def fake_predict(model, csv, out=None, **kwargs):
        inf_calls.append({"model": model, "csv": csv, "out": out, **kwargs})
        return {"n": 1}

    monkeypatch.setattr(inference_module, "predict_field_model", fake_predict)
    assert cli.main([
        "predict-field", "--model", "m.joblib", "--csv", str(tmp_path / "f.csv"),
    ]) == 0
    assert inf_calls[-1]["allow_legacy_contract"] is False
    capsys.readouterr()
    assert cli.main([
        "predict-field", "--model", "m.joblib", "--csv", str(tmp_path / "f.csv"),
        "--allow-legacy-contract",
    ]) == 0
    assert inf_calls[-1]["allow_legacy_contract"] is True
    capsys.readouterr()


def test_cli_annual_map_forwards_legacy_flag(tmp_path, monkeypatch, capsys):
    map_calls = []
    map30_calls = []

    def fake_map(*args, **kwargs):
        map_calls.append(kwargs)
        diagnostic = bool(kwargs.get("allow_legacy_contract"))
        return {
            "resolution": "1km", "diagnostic_only": diagnostic,
            "product_status": ("diagnostic_legacy_contract" if diagnostic
                               else "nominal_contract"),
        }

    def fake_map30(*args, **kwargs):
        map30_calls.append(kwargs)
        diagnostic = bool(kwargs.get("allow_legacy_contract"))
        return {
            "resolution": "30m", "diagnostic_only": diagnostic,
            "product_status": ("diagnostic_legacy_contract" if diagnostic
                               else "nominal_contract"),
        }

    monkeypatch.setattr(map_module, "predict_map", fake_map)
    monkeypatch.setattr(map_module, "predict_map_30m", fake_map30)
    base = [
        "annual-map", "--model", "m.joblib", "--s2", "s.tif", "--dem", "d.tif",
        "--mapbiomas-dir", "mb", "--year", "2020", "--out", str(tmp_path / "o.tif"),
    ]
    assert cli.main(base + ["--resolution", "1000"]) == 0
    assert map_calls[-1]["allow_legacy_contract"] is False
    captured = capsys.readouterr()
    assert "AVISO" not in captured.err
    assert json.loads(captured.out)["product_status"] == "nominal_contract"
    assert cli.main(base + ["--resolution", "1000", "--allow-legacy-contract"]) == 0
    assert map_calls[-1]["allow_legacy_contract"] is True
    captured = capsys.readouterr()
    assert "AVISO" in captured.err
    assert json.loads(captured.out)["diagnostic_only"] is True
    assert cli.main(base) == 0  # default 30 m
    assert map30_calls[-1]["allow_legacy_contract"] is False
    captured = capsys.readouterr()
    assert "AVISO" not in captured.err
    assert cli.main(base + ["--allow-legacy-contract"]) == 0  # 30 m diagnóstico
    assert map30_calls[-1]["allow_legacy_contract"] is True
    captured = capsys.readouterr()
    assert "AVISO" in captured.err


def test_cli_mrv_check_canonical_override_and_legacy(tmp_path, capsys):
    import pandas as pd

    csv = tmp_path / "preds.csv"
    pd.DataFrame({
        "pred": [10.0, 12.0],
        "mapbiomas_class": [3, 33],
        "aoa_inside": [True, True],
    }).to_csv(csv, index=False)
    assert cli.main(["mrv-check", "--csv", str(csv)]) == 0
    canon = json.loads(capsys.readouterr().out)
    assert canon["domain_classes"] == list(canonical_domain_classes())
    assert canon["domain_kind"] == "canonical"

    assert cli.main(["mrv-check", "--csv", str(csv), "--domain-classes", "3,4"]) == 0
    reduced = json.loads(capsys.readouterr().out)
    assert reduced["domain_classes"] == [3, 4]
    assert reduced["domain_kind"] == "reduced"

    legacy = tmp_path / "legacy.json"
    legacy.write_text(json.dumps({"version": 1, "domain_classes": None}),
                      encoding="utf-8")
    with pytest.raises(ValueError, match="fail-closed"):
        cli.main(["mrv-check", "--csv", str(csv), "--contract", str(legacy)])
    assert cli.main([
        "mrv-check", "--csv", str(csv), "--contract", str(legacy),
        "--allow-legacy-contract",
    ]) == 0
    diag = json.loads(capsys.readouterr().out)
    assert diag["legacy_contract"] is True
    assert diag["domain_kind"] == "legacy_missing"


def _polygon_fixture(tmp_path):
    raster = tmp_path / "map.tif"
    profile = dict(
        driver="GTiff", width=2, height=1, count=2, dtype="float32",
        crs="EPSG:3857", transform=from_origin(0, 30, 30, 30), nodata=np.nan,
    )
    with rasterio.open(raster, "w", **profile) as dst:
        dst.write(np.array([[10.0, 10.0]], dtype="float32"), 1)
        dst.write(np.array([[3.0, 15.0]], dtype="float32"), 2)
        dst.set_band_description(1, "agbd_mg_ha")
        dst.set_band_description(2, "mapbiomas_class")
    vector = tmp_path / "poly.geojson"
    gpd.GeoDataFrame({"id": [1]}, geometry=[box(0, 0, 60, 30)],
                     crs="EPSG:3857").to_file(vector)
    return raster, vector


def test_cli_polygon_canonical_override_and_legacy(tmp_path, capsys):
    raster, vector = _polygon_fixture(tmp_path)
    base = ["polygon", "--input", str(vector), "--raster", str(raster),
            "--class-band", "2", "--n-boot", "20"]
    assert cli.main(base) == 0
    captured = capsys.readouterr()
    assert "AVISO" not in captured.err
    canon = json.loads(captured.out)
    assert canon["domain_kind"] == "canonical"
    assert canon["domain_classes"] == list(canonical_domain_classes())
    assert canon["diagnostic_only"] is False
    assert canon["product_status"] == "nominal_contract"
    assert np.isclose(canon["area_analyzed_ha"], 0.18)

    assert cli.main(base + ["--domain-classes", "3,4"]) == 0
    reduced = json.loads(capsys.readouterr().out)
    assert reduced["domain_kind"] == "reduced"
    assert np.isclose(reduced["area_analyzed_ha"], 0.09)
    assert np.isclose(reduced["excluded_by_reason_ha"]["outside_domain_class"], 0.09)

    supported = tmp_path / "supported.json"
    supported.write_text(json.dumps(build_contract([], supported_classes=(3,))),
                         encoding="utf-8")
    assert cli.main(base + ["--contract", str(supported)]) == 0
    sup = json.loads(capsys.readouterr().out)
    assert sup["supported_classes"] == [3]
    assert np.isclose(sup["excluded_by_reason_ha"]["unsupported_class"], 0.09)

    legacy = tmp_path / "legacy.json"
    legacy.write_text(json.dumps({"version": 1, "domain_classes": None}),
                      encoding="utf-8")
    with pytest.raises(ValueError, match="fail-closed"):
        cli.main(base + ["--contract", str(legacy)])
    assert cli.main(base + ["--contract", str(legacy),
                            "--allow-legacy-contract"]) == 0
    captured = capsys.readouterr()
    assert "AVISO" in captured.err
    diag = json.loads(captured.out)
    assert diag["legacy_contract"] is True
    assert diag["domain_kind"] == "legacy_missing"
    assert diag["diagnostic_only"] is True
    assert diag["product_status"] == "diagnostic_legacy_contract"
    assert diag["domain_enforced"] is False
    assert np.isclose(diag["area_analyzed_ha"], 0.18)
