import numpy as np
import pandas as pd
import pytest

from biomass_model.contract import build_contract
from biomass_model.mrv import check_predictions
from biomass_model.vegetation_mask import canonical_domain_classes


def test_mrv_checks_pass(tmp_path):
    df = pd.DataFrame({
        "pixel_row": [0, 0, 1, 1], "pixel_col": [0, 1, 0, 1], "year": [2020] * 4,
        "pred": [10.0, 12.0, 14.0, 16.0], "agbd": [11.0, 13.0, 15.0, 17.0],
        "lo": [5.0] * 4, "hi": [20.0] * 4, "mapbiomas_class": [3, 3, 4, 4],
        "aoa_inside": [True] * 4,
    })
    csv = tmp_path / "p.csv"
    df.to_csv(csv, index=False)
    res = check_predictions(csv)
    assert res["status"] in ("pass", "warn")
    gates = {c["gate"]: c for c in res["checks"]}
    assert gates["G6"]["status"] == "pass"


def test_mrv_flags_duplicates_and_range(tmp_path):
    df = pd.DataFrame({
        "pixel_row": [0, 0], "pixel_col": [0, 0], "pred": [-1.0, 999.0],
        "mapbiomas_class": [3, 4],
    })
    csv = tmp_path / "p.csv"
    df.to_csv(csv, index=False)
    res = check_predictions(csv)
    assert res["status"] == "fail"
    names = {c["check"]: c["status"] for c in res["checks"]}
    assert names["duplicatas espaciais/temporais"] == "fail"


def _prediction_frame():
    return pd.DataFrame({
        "pixel_row": [0, 0, 1, 1, 2],
        "pixel_col": [0, 1, 0, 1, 0],
        "year": [2020] * 5,
        "pred": [10.0, 12.0, 14.0, 16.0, 18.0],
        "agbd": [11.0, 13.0, 15.0, 17.0, 19.0],
        "lo": [5.0] * 5,
        "hi": [20.0] * 5,
        "mapbiomas_class": [3, 4, 15, 33, np.nan],
        "aoa_inside": [True] * 5,
        "nodata_flag": [False, False, False, False, True],
        "outside_domain_flag": [False, False, False, True, False],
    })


def test_mrv_canonical_domain_and_category_separation(tmp_path):
    csv = tmp_path / "p.csv"
    _prediction_frame().to_csv(csv, index=False)
    res = check_predictions(csv, supported_classes=(3, 4))
    assert res["domain_classes"] == list(canonical_domain_classes())
    assert res["domain_kind"] == "canonical"
    assert res["legacy_contract"] is False
    checks = {c["check"]: c for c in res["checks"]}
    assert "fora do domínio [33]" in checks["cobertura de domínio"]["detail"]
    assert "15" in checks["classes sem suporte amostral"]["detail"]
    assert checks["classes sem suporte amostral"]["status"] == "warn"
    assert "1 pixels fora do domínio" in checks["pixels fora do domínio"]["detail"]
    assert "1 pixels NoData" in checks["pixels NoData"]["detail"]


def test_mrv_domain_override_is_reduced_and_separate_from_unsupported(tmp_path):
    csv = tmp_path / "p.csv"
    _prediction_frame().to_csv(csv, index=False)
    res = check_predictions(csv, domain_classes=(3, 4), supported_classes=(3, 4))
    assert res["domain_classes"] == [3, 4]
    assert res["domain_kind"] == "reduced"
    checks = {c["check"]: c for c in res["checks"]}
    # classes 15 e 33 ficam fora do domínio reduzido; não há classe sem suporte
    detail = checks["cobertura de domínio"]["detail"]
    assert "15" in detail and "33" in detail
    assert "não suportadas 0" in checks["classes sem suporte amostral"]["detail"]


def test_mrv_legacy_contract_strict_and_diagnostic(tmp_path):
    csv = tmp_path / "p.csv"
    _prediction_frame().to_csv(csv, index=False)
    legacy = {"version": 1, "domain_classes": None}
    with pytest.raises(ValueError, match="fail-closed"):
        check_predictions(csv, contract=legacy)
    res = check_predictions(csv, contract=legacy, allow_legacy_contract=True)
    assert res["legacy_contract"] is True
    assert res["domain_kind"] == "legacy_missing"
    assert res["domain_classes"] is None
    checks = {c["check"]: c for c in res["checks"]}
    assert checks["cobertura de domínio"]["status"] == "warn"
    assert "legacy_missing" in checks["cobertura de domínio"]["detail"]
    # contrato canônico grava domínio e suporte
    contract = build_contract(["pred"], supported_classes=(3, 4))
    res_contract = check_predictions(csv, contract=contract)
    assert res_contract["domain_kind"] == "canonical"
    assert res_contract["supported_classes"] == [3, 4]
    with pytest.raises(ValueError, match="não ambos"):
        check_predictions(csv, contract=contract, domain_classes=(3, 4))


def test_mrv_g3_autodetects_observed_and_interval_columns(tmp_path):
    n = 10
    df = pd.DataFrame({
        "pixel_row": list(range(n)),
        "pixel_col": [0] * n,
        "year": [2020] * n,
        "pred": [10.0] * n,
        "observed": [11.0] * (n - 1) + [30.0],
        "agbd_lo90": [5.0] * n,
        "agbd_hi90": [20.0] * n,
        "mapbiomas_class": [3] * n,
        "aoa_inside": [True] * n,
    })
    csv = tmp_path / "p_observed.csv"
    df.to_csv(csv, index=False)
    res = check_predictions(csv)
    assert res["g3_columns"] == {
        "observed": "observed", "lo": "agbd_lo90", "hi": "agbd_hi90",
    }
    checks = {c["check"]: c for c in res["checks"]}
    assert checks["cobertura IC"]["status"] == "pass"
    assert "obs=observed" in checks["cobertura IC"]["detail"]
    assert "n=10" in checks["cobertura IC"]["detail"]


def test_mrv_check_cli_autodetects_observed(tmp_path, capsys):
    import json

    import biomass_model.cli as cli

    n = 10
    df = pd.DataFrame({
        "pixel_row": list(range(n)),
        "pixel_col": [0] * n,
        "year": [2020] * n,
        "pred": [10.0] * n,
        "observed": [11.0] * (n - 1) + [30.0],
        "agbd_lo90": [5.0] * n,
        "agbd_hi90": [20.0] * n,
        "mapbiomas_class": [3] * n,
        "aoa_inside": [True] * n,
    })
    csv = tmp_path / "p_cli.csv"
    df.to_csv(csv, index=False)
    assert cli.main(["mrv-check", "--csv", str(csv)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["g3_columns"]["observed"] == "observed"
    assert report["domain_kind"] == "canonical"
