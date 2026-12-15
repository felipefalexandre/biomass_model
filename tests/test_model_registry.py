import json
import shutil
from pathlib import Path

import pytest

from biomass_model.model_registry import (
    compare_models,
    list_models,
    load_registry,
    promote_model,
    promotion_evidence_schema,
    register_model,
    validate_promotion_evidence,
)


def _metrics(path, rmse):
    data = {
        "target": "agb_mg_ha",
        "n": 10,
        "n_features": 3,
        "cv_mode": "spatial_block_buffer",
        "overall": {"n": 10, "r2": 0.1, "rmse": rmse, "mae": 1.0, "bias": 0.0},
        "features": ["a", "b", "c"],
        "promotion_ready": True,
        "promotion_blockers": [],
    }
    path.write_text(json.dumps(data), encoding="utf-8")


def _evidence(path, model_id, **overrides):
    report = path.with_name(path.stem + "_g2_report.json")
    report.write_text(json.dumps({"gate": "G2", "status": "pass"}), encoding="utf-8")
    import hashlib

    report_sha = hashlib.sha256(report.read_bytes()).hexdigest()
    evidence = {
        "schema_version": "promotion_evidence_v1",
        "model_id": model_id,
        "commit": "abcdef1234567",
        "contract_version": "reissue_v2",
        "domain_kind": "canonical",
        "supported_classes": [3, 4],
        "contract_sha256": "a" * 64,
        "gates": {
            "G2": {
                "status": "pass",
                "report": report.name,
                "sha256": report_sha,
            }
        },
    }
    evidence.update(overrides)
    path.write_text(json.dumps(evidence), encoding="utf-8")
    return path


def test_registry_saves_relative_paths_inside_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    metrics = tmp_path / "model_a.metrics.json"
    _metrics(metrics, 10.0)
    register_model(metrics, tmp_path / "registry")
    rec = load_registry(tmp_path / "registry")["models"][0]
    assert not Path(rec["metrics_path"]).is_absolute()
    assert rec["metrics_path"] == "model_a.metrics.json"


def test_registry_register_compare_promote(tmp_path):
    registry = tmp_path / "registry"
    a = tmp_path / "model_a.metrics.json"
    b = tmp_path / "model_b.metrics.json"
    _metrics(a, 10.0)
    _metrics(b, 8.0)

    register_model(a, registry, family="field_first")
    register_model(b, registry, family="field_first")
    table = list_models(registry)
    assert set(table["model_id"]) == {"model_a", "model_b"}

    ranked = compare_models(registry, metric="rmse")
    assert ranked.iloc[0]["model_id"] == "model_b"

    evidence = _evidence(tmp_path / "evidence_b.json", "model_b")
    result = promote_model(
        registry, "model_b", reason="melhor RMSE", evidence_path=evidence,
        approved_by="revisor-teste",
    )
    assert result["promoted"] == "model_b"
    assert result["evidence_sha256"]
    reg = load_registry(registry)
    status = {m["model_id"]: m["status"] for m in reg["models"]}
    assert status["model_b"] == "champion"
    assert status["model_a"] == "challenger"
    history = next(m for m in reg["models"] if m["model_id"] == "model_b")["history"]
    promoted = next(h for h in history if h["event"] == "promoted")
    assert promoted["evidence_commit"] == "abcdef1234567"
    assert promoted["domain_kind"] == "canonical"
    assert promoted["supported_classes"] == [3, 4]
    assert promoted["contract_sha256"] == "a" * 64
    assert promoted["approved_by"] == "revisor-teste"
    assert promoted["metrics_sha256"]


def test_register_model_cannot_create_champion(tmp_path):
    metrics = tmp_path / "model_a.metrics.json"
    _metrics(metrics, 10.0)
    with pytest.raises(ValueError, match="champion"):
        register_model(metrics, tmp_path / "registry", status="champion")
    assert not (tmp_path / "registry" / "registry.json").exists()


def test_promote_requires_reason_and_valid_versioned_evidence(tmp_path):
    registry = tmp_path / "registry"
    metrics = tmp_path / "model_a.metrics.json"
    _metrics(metrics, 10.0)
    register_model(metrics, registry)
    evidence = _evidence(tmp_path / "evidence.json", "model_a")

    with pytest.raises(ValueError, match="reason"):
        promote_model(registry, "model_a", reason="  ", evidence_path=evidence,
                      approved_by="revisor-teste")
    with pytest.raises(ValueError, match="approved_by"):
        promote_model(registry, "model_a", reason="ok", evidence_path=evidence)
    with pytest.raises(ValueError, match="evidência"):
        promote_model(registry, "model_a", reason="ok", approved_by="revisor-teste")
    with pytest.raises(FileNotFoundError):
        promote_model(
            registry, "model_a", reason="ok",
            evidence_path=tmp_path / "missing.json",
            approved_by="revisor-teste",
        )
    bad = _evidence(tmp_path / "bad.json", "model_a", domain_kind="reduced")
    with pytest.raises(ValueError, match="domain_kind"):
        promote_model(registry, "model_a", reason="ok", evidence_path=bad, approved_by="revisor-teste")
    bad = _evidence(
        tmp_path / "bad_support.json", "model_a", supported_classes=[],
    )
    with pytest.raises(ValueError, match="supported_classes"):
        promote_model(registry, "model_a", reason="ok", evidence_path=bad, approved_by="revisor-teste")
    bad = _evidence(tmp_path / "bad_contract.json", "model_a",
                    contract_sha256="xyz")
    with pytest.raises(ValueError, match="contract_sha256"):
        promote_model(registry, "model_a", reason="ok", evidence_path=bad, approved_by="revisor-teste")
    bad = _evidence(tmp_path / "bad_g2.json", "model_a",
                    gates={"G2": {"status": "warn"}})
    with pytest.raises(ValueError, match="G2"):
        promote_model(registry, "model_a", reason="ok", evidence_path=bad, approved_by="revisor-teste")
    bad = _evidence(tmp_path / "wrong_model.json", "model_b")
    with pytest.raises(ValueError, match="model_id"):
        promote_model(registry, "model_a", reason="ok", evidence_path=bad, approved_by="revisor-teste")
    bad = _evidence(tmp_path / "bad_g2_sha.json", "model_a")
    bad_payload = json.loads(bad.read_text(encoding="utf-8"))
    bad_payload["gates"]["G2"]["sha256"] = "c" * 64
    bad.write_text(json.dumps(bad_payload), encoding="utf-8")
    with pytest.raises(ValueError, match="sha256"):
        promote_model(registry, "model_a", reason="ok", evidence_path=bad, approved_by="revisor-teste")
    bad = _evidence(tmp_path / "missing_g2_report.json", "model_a")
    bad_payload = json.loads(bad.read_text(encoding="utf-8"))
    bad_payload["gates"]["G2"]["report"] = "nao_existe.json"
    bad.write_text(json.dumps(bad_payload), encoding="utf-8")
    with pytest.raises(ValueError, match="ausente"):
        promote_model(registry, "model_a", reason="ok", evidence_path=bad, approved_by="revisor-teste")

    # o registro não foi alterado por nenhuma tentativa recusada
    status = {m["model_id"]: m["status"] for m in load_registry(registry)["models"]}
    assert status == {"model_a": "challenger"}

    schema = promotion_evidence_schema()
    assert "domain_kind" in schema["required_fields"]
    assert "supported_classes" in schema["required_fields"]
    assert "contract_sha256" in schema["required_fields"]
    validate_promotion_evidence(
        json.loads(evidence.read_text(encoding="utf-8")), model_id="model_a",
    )

    result = promote_model(
        registry, "model_a", reason="evidência completa", evidence_path=evidence,
        approved_by="revisor-teste",
    )
    assert result["promoted"] == "model_a"
    assert result["approved_by"] == "revisor-teste"


def test_promote_verifies_metrics_path_and_sha256(tmp_path):
    registry = tmp_path / "registry"
    metrics = tmp_path / "model_a.metrics.json"
    _metrics(metrics, 10.0)
    register_model(metrics, registry)
    evidence = _evidence(tmp_path / "evidence.json", "model_a")
    registry_file = registry / "registry.json"
    payload = json.loads(registry_file.read_text(encoding="utf-8"))
    payload["models"][0]["metrics_sha256"] = "0" * 64
    registry_file.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="metrics_sha256"):
        promote_model(
            registry, "model_a", reason="ok", evidence_path=evidence,
            approved_by="revisor-teste",
        )
    payload["models"][0]["metrics_sha256"] = _sha(metrics)
    payload["models"][0]["metrics_path"] = str(tmp_path / "ausente.metrics.json")
    registry_file.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="metrics_path"):
        promote_model(
            registry, "model_a", reason="ok", evidence_path=evidence,
            approved_by="revisor-teste",
        )
    assert load_registry(registry)["models"][0]["status"] == "challenger"


def _sha(path):
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_real_registry_copy_refuses_promotion_of_all_11_challengers(tmp_path):
    real_registry = (
        Path(__file__).resolve().parents[1]
        / "data" / "reference" / "model_registry" / "registry.json"
    )
    if not real_registry.exists():
        pytest.skip("registry real ausente neste ambiente")
    copy = tmp_path / "registry"
    copy.mkdir()
    registry_copy = copy / "registry.json"
    shutil.copy2(real_registry, registry_copy)
    original_bytes = registry_copy.read_bytes()
    registry = load_registry(copy)
    model_ids = [m["model_id"] for m in registry["models"]]
    assert len(model_ids) == 11
    evidence = _evidence(tmp_path / "valid_but_unused.json", "outro_modelo")

    for model_id in model_ids:
        with pytest.raises(ValueError, match="evidência"):
            promote_model(
                copy, model_id, reason="tentativa de teste",
                approved_by="revisor-teste",
            )
        with pytest.raises(ValueError, match="model_id"):
            promote_model(
                copy, model_id, reason="tentativa de teste", evidence_path=evidence,
                approved_by="revisor-teste",
            )
    assert registry_copy.read_bytes() == original_bytes
    assert {m["status"] for m in load_registry(copy)["models"]} == {"challenger"}


def _real_registry_copy(tmp_path):
    real_registry = (
        Path(__file__).resolve().parents[1]
        / "data" / "reference" / "model_registry" / "registry.json"
    )
    if not real_registry.exists():
        pytest.skip("registry real ausente neste ambiente")
    copy = tmp_path / "registry"
    copy.mkdir()
    shutil.copy2(real_registry, copy / "registry.json")
    return copy


def test_promote_rejects_v1_or_divergent_contract_hash(tmp_path):
    copy = _real_registry_copy(tmp_path)
    report_dir = Path(__file__).resolve().parents[1] / "data" / "reference" / "model_registry"
    v1 = json.loads((report_dir / "reissue_v1.json").read_text(encoding="utf-8"))
    v2 = json.loads((report_dir / "reissue_v2.json").read_text(encoding="utf-8"))
    v1_entry = v1["models"][0]
    model_id = v1_entry["model_id"]
    v2_entry = next(m for m in v2["models"] if m["model_id"] == model_id)

    evidence_v1 = _evidence(
        tmp_path / "evidence_v1.json", model_id,
        contract_sha256=v1_entry["contract_sha256"],
        supported_classes=v2_entry["supported_classes"],
    )
    with pytest.raises(ValueError, match="reissue_v1"):
        promote_model(
            copy, model_id, reason="teste", evidence_path=evidence_v1,
            approved_by="revisor-teste",
        )
    evidence_bad = _evidence(
        tmp_path / "evidence_bad_hash.json", model_id,
        contract_sha256="f" * 64,
        supported_classes=v2_entry["supported_classes"],
    )
    with pytest.raises(ValueError, match="diverge"):
        promote_model(
            copy, model_id, reason="teste", evidence_path=evidence_bad,
            approved_by="revisor-teste",
        )
    evidence_no_version = _evidence(tmp_path / "evidence_no_version.json", model_id)
    payload = json.loads(evidence_no_version.read_text(encoding="utf-8"))
    payload.pop("contract_version")
    evidence_no_version.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="contract_version"):
        promote_model(
            copy, model_id, reason="teste", evidence_path=evidence_no_version,
            approved_by="revisor-teste",
        )


def test_promotion_evidence_schema_r23_includes_domain_support_contract():
    schema = promotion_evidence_schema()["required_fields"]
    for key in ("domain_kind", "supported_classes", "contract_sha256",
                "contract_version"):
        assert key in schema
    base = {
        "schema_version": "promotion_evidence_v1",
        "model_id": "m",
        "commit": "abcdef1234567",
        "contract_version": "reissue_v2",
        "domain_kind": "canonical",
        "supported_classes": [3],
        "contract_sha256": "a" * 64,
        "gates": {"G2": {"status": "pass", "report": "r.json", "sha256": "b" * 64}},
    }
    validate_promotion_evidence(base, model_id="m")
    for key in ("domain_kind", "supported_classes", "contract_sha256",
                "contract_version"):
        broken = dict(base)
        broken.pop(key)
        with pytest.raises(ValueError):
            validate_promotion_evidence(broken, model_id="m")
