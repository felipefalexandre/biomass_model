import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from biomass_model.contract import (
    build_contract,
    contract_domain,
    contract_supported_classes,
)
from biomass_model.model_registry.reissue import (
    contract_digest,
    observed_classes,
    reissue_bundle,
    reissue_contract,
    reissue_registry_contracts,
    sha256_file,
)
from biomass_model.training.inference import predict_field_model
from biomass_model.vegetation_mask import canonical_domain_classes


class _DummyModel:
    def predict(self, X):
        return np.full(len(X), 12.0)


def _legacy_bundle(tmp_path, classes=(3, 6, 15), name="legacy"):
    csv = tmp_path / f"{name}.csv"
    pd.DataFrame({
        "mapbiomas_class": list(classes),
        "agb_total_mg_ha": np.arange(len(classes), dtype="float64"),
        "s2_ndvi": np.full(len(classes), 0.5),
    }).to_csv(csv, index=False)
    contract = build_contract(
        ["s2_ndvi"],
        categorical_levels={"biome": ["Amazônia"]},
        aoa={"threshold": 1.0, "quantile": 0.95, "n_reference": 3},
        domain_classes=None,
        allow_empty_domain=True,
        support="mixed",
    )
    assert contract["domain_classes"] is None
    assert contract["domain_kind"] == "empty_override"
    bundle = {
        "model": _DummyModel(),
        "features": ["s2_ndvi"],
        "categorical_levels": {"biome": ["Amazônia"]},
        "aoa": None,
        "contract": contract,
        "target": "agb_total_mg_ha",
        "metadata": {"csv": str(csv), "promotion_ready": True},
    }
    path = tmp_path / f"{name}.joblib"
    joblib.dump(bundle, path)
    return path, csv, contract


def test_observed_classes_counts_and_missing(tmp_path):
    csv = tmp_path / "classes.csv"
    pd.DataFrame({"mapbiomas_class": [3, 3, 6, None, 33]}).to_csv(csv, index=False)
    out = observed_classes(csv)
    assert out["rows"] == 5
    assert out["counts"] == {3: 2, 6: 1, 33: 1}
    assert out["rows_without_class"] == 1
    assert set(out["observed"]) == {3, 6, 33}


def test_reissue_contract_preserves_metadata_and_declares_legacy_features():
    original = build_contract(
        ["s2_ndvi"], categorical_levels={"biome": ["Amazônia"]},
        aoa={"threshold": 1.0, "quantile": 0.95, "n_reference": 3},
        support="mixed", prediction_clip=(0.0, 500.0),
        domain_classes=None, allow_empty_domain=True,
    )
    assert original["domain_classes"] is None
    reissued = reissue_contract(
        original,
        supported_classes=(6, 3),
        original_bundle_sha256="a" * 64,
        source_csv="train.csv",
        source_csv_sha256="b" * 64,
        reissued_at="2026-12-15T00:00:00+00:00",
    )
    assert reissued["domain_classes"] == list(canonical_domain_classes())
    assert reissued["domain_kind"] == "canonical"
    assert reissued["supported_classes"] == [3, 6]
    assert reissued["support"] == "mixed"
    assert reissued["prediction_clip"] == [0.0, 500.0]
    assert reissued["categorical_levels"] == {"biome": ["Amazônia"]}
    assert reissued["aoa"]["n_reference"] == 3
    assert [f["name"] for f in reissued["features"]] == ["s2_ndvi"]
    assert reissued["reissue"]["original_contract_sha256"] == contract_digest(original)
    assert reissued["reissue"]["retrained"] is False
    assert reissued["reissue"]["promoted"] is False
    assert "mb_domain_years" in reissued["feature_semantics"]
    # o contrato original nao e mutado
    assert original["domain_classes"] is None
    assert "reissue" not in original


def test_reissue_contract_rejects_support_outside_domain():
    original = build_contract(["s2_ndvi"], allow_empty_domain=True, domain_classes=None)
    with pytest.raises(ValueError, match="fora do domínio|excluída"):
        reissue_contract(
            original,
            supported_classes=(3, 33),
            original_bundle_sha256="a" * 64,
            source_csv="train.csv",
            source_csv_sha256="b" * 64,
        )


def test_reissue_bundle_is_sidecar_and_preserves_original(tmp_path):
    bundle_path, csv, legacy_contract = _legacy_bundle(tmp_path)
    original_sha = sha256_file(bundle_path)
    csv_sha = sha256_file(csv)
    out_dir = tmp_path / "reissue_v1"

    entry = reissue_bundle(
        bundle_path, out_dir=out_dir, reissued_at="2026-12-15T00:00:00+00:00",
    )

    assert sha256_file(bundle_path) == original_sha
    assert sha256_file(csv) == csv_sha
    assert joblib.load(bundle_path)["contract"] == legacy_contract
    assert entry["dropped_outside_domain"] == 0
    assert entry["retrained"] is False
    assert entry["promoted"] is False
    assert entry["status"] == "challenger"

    new_bundle = joblib.load(entry["reissued_bundle"]["path"])
    contract = new_bundle["contract"]
    assert contract["domain_classes"] == list(canonical_domain_classes())
    assert contract["domain_kind"] == "canonical"
    assert contract["supported_classes"] == [3, 6, 15]
    assert contract_supported_classes(contract, canonical_domain_classes()) == (3, 6, 15)
    assert contract_domain(contract) == {
        "domain_classes": canonical_domain_classes(),
        "domain_kind": "canonical",
        "legacy_contract": False,
    }
    assert new_bundle["metadata"]["reissue"]["original_bundle"] == str(bundle_path)
    assert new_bundle["metadata"]["reissue"]["contract_sha256"] == entry["contract_sha256"]
    contract_file = json.loads(Path(entry["contract_file"]["path"]).read_text("utf-8"))
    assert contract_file == contract
    assert entry["reissued_bundle"]["sha256"] == sha256_file(entry["reissued_bundle"]["path"])


def test_reissue_bundle_reports_dropped_outside_domain(tmp_path):
    bundle_path, _, _ = _legacy_bundle(tmp_path, classes=(3, 33, 33))
    entry = reissue_bundle(
        bundle_path, out_dir=tmp_path / "reissue_v1",
        reissued_at="2026-12-15T00:00:00+00:00",
    )
    assert entry["dropped_outside_domain"] == 2
    assert entry["dropped_outside_domain_classes"] == [33]
    assert entry["supported_classes"] == [3]
    assert entry["class_counts"] == {3: 1, 33: 2}


def test_reissue_bundle_refuses_to_write_over_original(tmp_path):
    bundle_path, _, _ = _legacy_bundle(tmp_path)
    with pytest.raises(ValueError, match="sobrescrita"):
        reissue_bundle(bundle_path, out_dir=bundle_path.parent)


def test_reissued_bundle_flows_through_strict_inference(tmp_path):
    bundle_path, _, _ = _legacy_bundle(tmp_path, classes=(3, 6, 15))
    entry = reissue_bundle(
        bundle_path, out_dir=tmp_path / "reissue_v1",
        reissued_at="2026-12-15T00:00:00+00:00",
    )
    frame = pd.DataFrame({
        "mapbiomas_class": [3, 33],
        "s2_ndvi": [0.5, 0.5],
        "biome": ["Amazônia", "Amazônia"],
    })
    summary = predict_field_model(entry["reissued_bundle"]["path"], frame)
    assert summary["domain_kind"] == "canonical"
    assert summary["legacy_contract"] is False
    assert summary["n_outside_domain"] == 1
    assert summary["n_pred"] == 1
    assert summary["supported_classes"] == [3, 6, 15]


def _write_registry(tmp_path, status="challenger"):
    bundle_path, csv, _ = _legacy_bundle(tmp_path, name="model_a")
    metrics = tmp_path / "model_a.metrics.json"
    metrics.write_text(json.dumps({"n": 3}), encoding="utf-8")
    registry = {
        "version": 1,
        "models": [{
            "model_id": "model_a",
            "status": status,
            "model_path": str(bundle_path),
            "metrics_path": str(metrics),
            "metrics_sha256": sha256_file(metrics),
        }],
    }
    registry_path = tmp_path / "registry.json"
    registry_path.write_text(json.dumps(registry), encoding="utf-8")
    return registry_path, bundle_path, csv


def test_reissue_registry_writes_report_and_keeps_registry_untouched(tmp_path):
    registry_path, bundle_path, csv = _write_registry(tmp_path)
    reg_sha = sha256_file(registry_path)
    bundle_sha = sha256_file(bundle_path)
    report_path = tmp_path / "reissue_v1.json"

    report = reissue_registry_contracts(
        registry_path,
        out_dir=tmp_path / "reissue_v1",
        report_path=report_path,
        reissued_at="2026-12-15T00:00:00+00:00",
    )

    assert sha256_file(registry_path) == reg_sha
    assert sha256_file(bundle_path) == bundle_sha
    assert report["source_registry"]["sha256"] == reg_sha
    assert report["source_registry"]["statuses"] == ["challenger"]
    assert report["domain"]["domain_kind"] == "canonical"
    assert len(report["domain"]["domain_classes"]) == 24
    assert report["totals"] == {
        "models": 1, "retrained": 0, "promoted": 0, "champions": 0,
        "dropped_outside_domain": 0,
    }
    entry = report["models"][0]
    assert entry["model_id"] == "model_a"
    assert entry["source_csv"]["sha256"] == sha256_file(csv)
    assert entry["original_bundle"]["sha256"] == bundle_sha
    assert Path(entry["reissued_bundle"]["path"]).exists()
    assert Path(entry["contract_file"]["path"]).exists()
    on_disk = json.loads(report_path.read_text(encoding="utf-8"))
    assert on_disk == json.loads(json.dumps(report, ensure_ascii=False))


def test_reissue_registry_rejects_non_challenger(tmp_path):
    registry_path, _, _ = _write_registry(tmp_path, status="champion")
    with pytest.raises(ValueError, match="challengers"):
        reissue_registry_contracts(
            registry_path,
            out_dir=tmp_path / "reissue_v1",
            report_path=tmp_path / "reissue_v1.json",
        )
    assert not (tmp_path / "reissue_v1.json").exists()


def test_reissue_registry_dry_run_writes_nothing(tmp_path):
    registry_path, bundle_path, _ = _write_registry(tmp_path)
    bundle_sha = sha256_file(bundle_path)

    report = reissue_registry_contracts(
        registry_path,
        out_dir=tmp_path / "reissue_v1",
        report_path=tmp_path / "reissue_v1.json",
        dry_run=True,
    )

    assert report["dry_run"] is True
    assert not (tmp_path / "reissue_v1").exists()
    assert not (tmp_path / "reissue_v1.json").exists()
    assert sha256_file(bundle_path) == bundle_sha
    entry = report["models"][0]
    assert entry["dry_run"] is True
    assert entry["contract_sha256"]
    assert entry["reissued_bundle"]["sha256"] is None


def test_reissue_regeneration_is_deterministic_for_contracts_and_report(tmp_path):
    registry_path, _, _ = _write_registry(tmp_path)
    timestamp = "2026-12-15T00:00:00+00:00"

    first = reissue_registry_contracts(
        registry_path,
        out_dir=tmp_path / "run1" / "reissue_v1",
        report_path=tmp_path / "run1" / "reissue_v1.json",
        reissued_at=timestamp,
    )
    second = reissue_registry_contracts(
        registry_path,
        out_dir=tmp_path / "run2" / "reissue_v1",
        report_path=tmp_path / "run2" / "reissue_v1.json",
        reissued_at=timestamp,
    )

    def stable_view(report):
        fields = (
            "model_id", "domain_classes", "domain_kind", "domain_source",
            "supported_classes", "class_counts", "dropped_outside_domain",
            "contract_sha256", "original_contract_sha256", "source_csv",
        )
        models = []
        for entry in report["models"]:
            row = {key: entry[key] for key in fields}
            row["original_bundle_sha256"] = entry["original_bundle"]["sha256"]
            models.append(row)
        return {
            "reissue_version": report["reissue_version"],
            "generated_at": report["generated_at"],
            "source_registry": report["source_registry"],
            "domain": report["domain"],
            "conventions": report["conventions"],
            "upstream_vegetation_filter": report["upstream_vegetation_filter"],
            "models": models,
            "totals": report["totals"],
        }

    assert stable_view(first) == stable_view(second)
    assert first["models"][0]["contract_sha256"] == second["models"][0]["contract_sha256"]
    c1 = json.loads(Path(first["models"][0]["contract_file"]["path"]).read_text("utf-8"))
    c2 = json.loads(Path(second["models"][0]["contract_file"]["path"]).read_text("utf-8"))
    assert c1 == c2
    assert contract_digest(c1) == first["models"][0]["contract_sha256"]


def test_reissue_v2_applies_min_support_n_without_touching_v1(tmp_path):
    registry_path, _, _ = _write_registry(tmp_path)
    # classes no CSV legado sintetico: 3,6,15 (uma linha cada) => todas abaixo de n=3
    report = reissue_registry_contracts(
        registry_path,
        out_dir=tmp_path / "v2" / "reissue_v2",
        report_path=tmp_path / "v2" / "reissue_v2.json",
        reissued_at="2026-12-15T00:00:00+00:00",
        min_support_n=3,
        version="reissue_v2",
    )
    assert report["reissue_version"] == "reissue_v2"
    assert report["support_policy"]["version"] == "support_min_n_v1"
    entry = report["models"][0]
    assert entry["supported_classes"] == []
    assert entry["support_policy"]["min_support_n"] == 3
    assert set(entry["support_policy"]["class_support_detail"]["below_threshold"]) == {3, 6, 15}
    contract = json.loads(Path(entry["contract_file"]["path"]).read_text("utf-8"))
    assert contract["reissue"]["version"] == "reissue_v2"
    assert contract["support_policy"]["version"] == "support_min_n_v1"
    assert contract["supported_classes"] == []
    # v1 legado (sem min_support_n) continua com presenca=suporte e versao reissue_v1
    v1 = reissue_registry_contracts(
        registry_path,
        out_dir=tmp_path / "v1" / "reissue_v1",
        report_path=tmp_path / "v1" / "reissue_v1.json",
        reissued_at="2026-12-15T00:00:00+00:00",
    )
    assert v1["models"][0]["supported_classes"] == [3, 6, 15]
    assert v1["models"][0]["support_policy"] is None


def test_reissue_v2_boundary_keeps_class_at_threshold(tmp_path):
    bundle_path, _, _ = _legacy_bundle(tmp_path, classes=(3, 3, 3, 4, 4), name="boundary")
    entry = reissue_bundle(
        bundle_path, out_dir=tmp_path / "v2", reissued_at="2026-12-15T00:00:00+00:00",
        min_support_n=3, version="reissue_v2",
    )
    assert entry["supported_classes"] == [3]
    detail = entry["support_policy"]["class_support_detail"]
    assert detail["below_threshold"] == [4]
    assert 6 in detail["absent"]
