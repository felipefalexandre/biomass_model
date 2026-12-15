import json

import joblib
import numpy as np
import pandas as pd
import pytest

from biomass_model.contract import (
    build_contract,
    contract_digest,
    resolve_contract,
)
from biomass_model.training.inference import predict_field_model


class _DummyModel:
    def predict(self, X):
        return np.full(len(X), 10.0)


def _bundle(tmp_path, name="model"):
    csv = tmp_path / f"{name}.csv"
    pd.DataFrame({
        "mapbiomas_class": [3, 4, 33],
        "agb_total_mg_ha": [10.0, 20.0, 30.0],
        "s2_ndvi": [0.5, 0.6, 0.7],
    }).to_csv(csv, index=False)
    contract = build_contract(["s2_ndvi"], supported_classes=(3, 4))
    bundle = {
        "model": _DummyModel(),
        "features": ["s2_ndvi"],
        "categorical_levels": {},
        "aoa": None,
        "contract": contract,
        "target": "agb_total_mg_ha",
        "metadata": {"csv": str(csv), "dropped_outside_domain": 7},
    }
    path = tmp_path / f"{name}.joblib"
    joblib.dump(bundle, path)
    return path, contract


def _write_sidecar(path, contract):
    sidecar = path.with_suffix(".contract.json")
    sidecar.write_text(json.dumps(contract), encoding="utf-8")
    return sidecar


def test_resolve_contract_defaults_to_embedded(tmp_path):
    path, contract = _bundle(tmp_path)
    bundle = joblib.load(path)
    resolved, info = resolve_contract(bundle, model_path=path)
    assert resolved == contract
    assert info["source"] == "embedded"
    assert info["sha256"] == contract_digest(contract)


def test_resolve_contract_accepts_identical_sidecar_and_rejects_divergence(tmp_path):
    path, contract = _bundle(tmp_path)
    bundle = joblib.load(path)
    sidecar = _write_sidecar(path, contract)

    resolved, info = resolve_contract(bundle, model_path=path)
    assert resolved == contract
    assert info["source"] == "sidecar"
    assert info["path"] == str(sidecar)

    tampered = dict(contract)
    tampered["supported_classes"] = [3]
    sidecar.write_text(json.dumps(tampered), encoding="utf-8")
    with pytest.raises(ValueError, match="diverge"):
        resolve_contract(bundle, model_path=path)


def test_resolve_contract_explicit_sidecar_missing_raises(tmp_path):
    path, _ = _bundle(tmp_path)
    bundle = joblib.load(path)
    with pytest.raises(FileNotFoundError):
        resolve_contract(bundle, contract_path=tmp_path / "nao_existe.json")


def test_sidecar_next_to_legacy_embedded_contract_fails(tmp_path):
    """Sidecar ao lado de contrato legado embutido falha (fail-closed).

    Upgrade de bundle legado e feito por ``reissue_bundle`` (que grava o
    contrato canonico no bundle e o sidecar correspondente), nunca por sidecar
    avulso ao lado de um bundle legado.
    """
    from biomass_model.model_registry.reissue import reissue_bundle

    legacy_path, _, _ = _legacy_bundle(tmp_path)
    bundle = joblib.load(legacy_path)
    canonical = build_contract(["s2_ndvi"], supported_classes=(3, 4))
    _write_sidecar(legacy_path, canonical)
    with pytest.raises(ValueError, match="diverge"):
        resolve_contract(bundle, model_path=legacy_path)

    # O caminho suportado e reissue_bundle (bundle novo com contrato embutido).
    out_dir = tmp_path / "reissue"
    entry = reissue_bundle(
        legacy_path, out_dir=out_dir,
        reissued_at="2026-12-15T00:00:00+00:00",
    )
    upgraded = joblib.load(entry["reissued_bundle"]["path"])
    resolved, info = resolve_contract(
        upgraded, model_path=entry["reissued_bundle"]["path"],
    )
    assert info["source"] == "sidecar"
    assert resolved["domain_kind"] == "canonical"


def test_sidecar_without_embedded_requires_declared_hash(tmp_path):
    sidecar_path = tmp_path / "x.contract.json"
    contract = build_contract(["s2_ndvi"], supported_classes=(3,))
    sidecar_path.write_text(json.dumps(contract), encoding="utf-8")
    digest = contract_digest(contract)

    resolved, info = resolve_contract(
        {"metadata": {"reissue": {"contract_sha256": digest}}},
        contract_path=sidecar_path,
    )
    assert resolved == contract
    assert info["source"] == "sidecar"

    wrong = {"metadata": {"reissue": {"contract_sha256": "0" * 64}}}
    with pytest.raises(ValueError, match="diverge"):
        resolve_contract(wrong, contract_path=sidecar_path)
    with pytest.raises(ValueError, match="exige hash declarado"):
        resolve_contract({}, contract_path=sidecar_path)


def _legacy_bundle(tmp_path, name="legacy_sidecar"):
    csv = tmp_path / f"{name}.csv"
    pd.DataFrame({
        "mapbiomas_class": [3, 4],
        "agb_mg_ha": [10.0, 20.0],
        "s2_ndvi": [0.5, 0.6],
    }).to_csv(csv, index=False)
    legacy_contract = build_contract(
        ["s2_ndvi"], domain_classes=None, allow_empty_domain=True,
    )
    bundle = {
        "model": _DummyModel(),
        "features": ["s2_ndvi"],
        "categorical_levels": {},
        "aoa": None,
        "contract": legacy_contract,
        "target": "agb_mg_ha",
        "metadata": {"csv": str(csv)},
    }
    path = tmp_path / f"{name}.joblib"
    joblib.dump(bundle, path)
    return path, csv, legacy_contract


def test_predict_field_reports_contract_and_domain_counts(tmp_path):
    path, contract = _bundle(tmp_path)
    _write_sidecar(path, contract)
    frame = pd.DataFrame({
        "mapbiomas_class": [3, 4, 33],
        "s2_ndvi": [0.5, 0.6, 0.7],
    })
    summary = predict_field_model(path, frame)
    assert summary["contract_source"] == "sidecar"
    assert summary["contract_sha256"] == contract_digest(contract)
    assert summary["dropped_outside_domain"] == 7
    assert summary["n_outside_domain"] == 1
    assert summary["n_nodata"] == 0
    assert summary["n_pred"] == 2
    assert summary["n_unsupported_class"] == 0


def test_predict_field_fails_closed_on_divergent_adjacent_sidecar(tmp_path):
    path, contract = _bundle(tmp_path)
    tampered = dict(contract)
    tampered["domain_kind"] = "reduced"
    _write_sidecar(path, tampered)
    frame = pd.DataFrame({"mapbiomas_class": [3], "s2_ndvi": [0.5]})
    with pytest.raises(ValueError, match="diverge"):
        predict_field_model(path, frame)
