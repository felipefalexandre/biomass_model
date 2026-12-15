"""Registro JSON de modelos candidatos e champions."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

REGISTRY_FILE = "registry.json"
VALID_STATUS = {"challenger", "champion", "retired"}
PROMOTION_EVIDENCE_SCHEMA_VERSION = "promotion_evidence_v1"
_HEX64 = set("0123456789abcdef")


def promotion_evidence_schema() -> dict[str, Any]:
    """Schema minimo da evidencia versionada de promocao (R-02)."""
    return {
        "schema_version": PROMOTION_EVIDENCE_SCHEMA_VERSION,
        "required_fields": {
            "schema_version": PROMOTION_EVIDENCE_SCHEMA_VERSION,
            "model_id": "id do challenger promovido",
            "commit": "hash do commit (>=7 hex)",
            "contract_version": "reissue_v2 (canônico; reissue_v1 só auditoria)",
            "domain_kind": "canonical",
            "supported_classes": "lista de inteiros (classes com suporte no contrato reemitido)",
            "contract_sha256": "sha256 (64 hex) do contrato reemitido",
            "gates": {
                "G2": {
                    "status": "pass",
                    "report": "caminho do relatorio de validacao independente",
                    "sha256": "sha256 (64 hex) do relatorio",
                }
            },
        },
        "note": (
            "promocao exige reason nao vazio + evidencia com hash/commit; "
            "register_model nao cria champion."
        ),
    }


def _is_hex(value: Any, min_len: int) -> bool:
    text = str(value or "").strip().lower()
    return len(text) >= min_len and all(ch in "0123456789abcdef" for ch in text)


def validate_promotion_evidence(evidence: dict[str, Any], *, model_id: str) -> None:
    """Valida evidencia de promocao (fail-closed)."""
    errors: list[str] = []
    if not isinstance(evidence, dict):
        raise ValueError("evidência de promoção inválida: deve ser objeto JSON")
    if evidence.get("schema_version") != PROMOTION_EVIDENCE_SCHEMA_VERSION:
        errors.append(
            f"schema_version deve ser {PROMOTION_EVIDENCE_SCHEMA_VERSION}"
        )
    if str(evidence.get("model_id") or "") != str(model_id):
        errors.append("model_id da evidência não confere com o modelo")
    if not _is_hex(evidence.get("commit"), 7):
        errors.append("commit ausente ou inválido")
    if evidence.get("contract_version") != "reissue_v2":
        errors.append("contract_version deve ser 'reissue_v2' (reissue_v1 só auditoria)")
    if evidence.get("domain_kind") != "canonical":
        errors.append("domain_kind deve ser 'canonical'")
    supported = evidence.get("supported_classes")
    if (
        not isinstance(supported, list)
        or not supported
        or not all(isinstance(c, int) and not isinstance(c, bool) for c in supported)
    ):
        errors.append("supported_classes deve ser lista não vazia de inteiros")
    digest = str(evidence.get("contract_sha256") or "").strip().lower()
    if len(digest) != 64 or any(ch not in _HEX64 for ch in digest):
        errors.append("contract_sha256 deve ser sha256 de 64 hex")
    if "approved_by" in evidence and str(evidence.get("approved_by") or "").strip() == "":
        errors.append("approved_by vazio")
    gates = evidence.get("gates")
    if not isinstance(gates, dict):
        errors.append("gates ausente")
    else:
        g2 = gates.get("G2")
        if not isinstance(g2, dict) or g2.get("status") != "pass":
            errors.append("gate G2 ausente ou não aprovado")
        else:
            if not str(g2.get("report") or "").strip():
                errors.append("gate G2 sem report")
            g2_sha = str(g2.get("sha256") or "").strip().lower()
            if len(g2_sha) != 64 or any(ch not in _HEX64 for ch in g2_sha):
                errors.append("gate G2 sem sha256 válido do report")
    if errors:
        raise ValueError("evidência de promoção inválida: " + "; ".join(errors))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _portable_path(path: Path) -> str:
    """Caminho relativo ao diretório de trabalho se dentro dele; senão absoluto.

    Facilita continuar o registro em outro clone do repositório sem gravar
    ``C:\\Users\\...`` no JSON versionado.
    """
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(Path.cwd().resolve()))
    except ValueError:
        return str(resolved)


def load_registry(registry_dir: str | Path) -> dict[str, Any]:
    path = Path(registry_dir) / REGISTRY_FILE
    if not path.exists():
        return {"version": 1, "models": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if "models" not in data:
        data["models"] = []
    return data


def _save_registry(registry_dir: str | Path, data: dict[str, Any]) -> Path:
    root = Path(registry_dir)
    root.mkdir(parents=True, exist_ok=True)
    path = root / REGISTRY_FILE
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    tmp.replace(path)
    return path


def _metrics_summary(metrics: dict[str, Any]) -> dict[str, Any]:
    overall = metrics.get("overall", {})
    keys = ("n", "r2", "rmse", "mae", "medae", "bias", "rmse_relative", "mae_relative")
    return {key: overall.get(key) for key in keys if key in overall}


def register_model(
    metrics_path: str | Path,
    registry_dir: str | Path,
    *,
    model_id: str | None = None,
    family: str = "field_first",
    status: str = "challenger",
    notes: str = "",
) -> dict[str, Any]:
    if status not in VALID_STATUS:
        raise ValueError(f"status inválido: {status}")
    if status == "champion":
        raise ValueError(
            "register_model não pode criar champion; use register challenger e "
            "promote_model com reason + evidência versionada (R-02)"
        )
    metrics_file = Path(metrics_path)
    metrics = json.loads(metrics_file.read_text(encoding="utf-8"))
    model_id = model_id or metrics_file.stem.replace(".metrics", "")
    metrics_hash = _sha256(metrics_file)
    if metrics_file.name.endswith(".metrics.json"):
        base = metrics_file.with_name(metrics_file.name[:-len(".metrics.json")])
    else:
        base = metrics_file.with_suffix("")
    model_path = base.with_suffix(".joblib")
    predictions_path = base.parent / f"{base.name}.predictions.csv"

    registry = load_registry(registry_dir)
    existing = next((m for m in registry["models"] if m["model_id"] == model_id), None)
    record = {
        "model_id": model_id,
        "family": family,
        "status": status,
        "created_at": _now(),
        "metrics_path": _portable_path(metrics_file),
        "metrics_sha256": metrics_hash,
        "model_path": _portable_path(model_path) if model_path.exists() else None,
        "predictions_path": (_portable_path(predictions_path)
                             if predictions_path.exists() else None),
        "target": metrics.get("target", "agb_mg_ha"),
        "n": metrics.get("n"),
        "n_features": metrics.get("n_features") or len(metrics.get("features", [])),
        "cv_mode": metrics.get("cv_mode"),
        "oof_coverage": metrics.get("oof_coverage"),
        "promotion_ready": metrics.get("promotion_ready"),
        "promotion_blockers": metrics.get("promotion_blockers"),
        "data_sha256": metrics.get("data_sha256",
                                   (metrics.get("reproducibility") or {}).get("data_sha256")),
        "features_sha256": metrics.get("features_sha256",
                                       (metrics.get("reproducibility") or {}).get("features_sha256")),
        "environment": metrics.get("environment",
                                   (metrics.get("reproducibility") or {}).get("environment")),
        "seed": metrics.get("seed", (metrics.get("reproducibility") or {}).get("seed")),
        "commit": metrics.get("commit",
                              (metrics.get("reproducibility") or {}).get("commit")),
        "command": metrics.get("command",
                               (metrics.get("reproducibility") or {}).get("command")),
        "reproducibility": metrics.get("reproducibility"),
        "feature_validation": metrics.get("feature_validation"),
        "metrics": _metrics_summary(metrics),
        "notes": notes,
    }
    if existing:
        record["created_at"] = existing.get("created_at", record["created_at"])
        record["history"] = existing.get("history", []) + [{
            "event": "re-registered", "at": _now(), "status": status,
            "metrics_sha256": metrics_hash,
        }]
        record["status"] = existing.get("status", status) if status == "challenger" else status
        registry["models"] = [record if m["model_id"] == model_id else m for m in registry["models"]]
    else:
        record["history"] = [{"event": "registered", "at": _now(), "status": status}]
        registry["models"].append(record)
    registry["updated_at"] = _now()
    path = _save_registry(registry_dir, registry)
    return {"registry": str(path), "model": record}


def list_models(registry_dir: str | Path, *, family: str | None = None) -> pd.DataFrame:
    registry = load_registry(registry_dir)
    rows = []
    for model in registry["models"]:
        if family and model.get("family") != family:
            continue
        row = {
            "model_id": model.get("model_id"),
            "family": model.get("family"),
            "status": model.get("status"),
            "target": model.get("target"),
            "n": model.get("n"),
            "n_features": model.get("n_features"),
            "cv_mode": model.get("cv_mode"),
            "created_at": model.get("created_at"),
        }
        row.update(model.get("metrics", {}))
        rows.append(row)
    return pd.DataFrame(rows)


def compare_models(
    registry_dir: str | Path,
    *,
    metric: str = "rmse",
    family: str | None = None,
    ascending: bool = True,
) -> pd.DataFrame:
    table = list_models(registry_dir, family=family)
    if table.empty or metric not in table.columns:
        return table
    return table.sort_values(metric, ascending=ascending).reset_index(drop=True)


def promote_model(
    registry_dir: str | Path,
    model_id: str,
    *,
    reason: str = "",
    evidence_path: str | Path | None = None,
    approved_by: str = "",
    canonical_contract_report: str | Path | None = None,
) -> dict[str, Any]:
    """Promove challenger a champion somente com reason + evidência versionada.

    Fail-closed: exige ``reason`` não vazio, ``approved_by`` não vazio,
    ``evidence_path`` existente e válido (schema ``promotion_evidence_v1`` com
    commit, ``domain_kind``, ``supported_classes``, ``contract_sha256`` e gate
    G2 aprovado), ``promotion_ready=True`` sem ``promotion_blockers``, e
    ``metrics_path`` existente com ``metrics_sha256`` conferido.
    """
    if not str(reason or "").strip():
        raise ValueError("promoção exige reason não vazio")
    if not str(approved_by or "").strip():
        raise ValueError("promoção exige approved_by não vazio")
    if evidence_path is None or not str(evidence_path).strip():
        raise ValueError(
            "promoção exige evidência versionada (evidence_path) com hash/commit"
        )
    evidence_file = Path(evidence_path)
    if not evidence_file.exists():
        raise FileNotFoundError(f"evidência de promoção ausente: {evidence_file}")
    evidence = json.loads(evidence_file.read_text(encoding="utf-8"))
    validate_promotion_evidence(evidence, model_id=model_id)
    g2 = (evidence.get("gates") or {}).get("G2") or {}
    report_path = Path(str(g2.get("report")))
    if not report_path.is_absolute():
        report_path = evidence_file.parent / report_path
    if not report_path.exists():
        raise ValueError(
            f"evidência de promoção inválida: relatório G2 ausente ({report_path})"
        )
    if _sha256(report_path) != str(g2.get("sha256")).strip().lower():
        raise ValueError(
            "evidência de promoção inválida: sha256 do relatório G2 diverge"
        )
    evidence_hash = _sha256(evidence_file)

    registry = load_registry(registry_dir)
    target = next((m for m in registry["models"] if m["model_id"] == model_id), None)
    if target is None:
        raise KeyError(f"modelo {model_id!r} não registrado")
    report_path = (
        Path(canonical_contract_report) if canonical_contract_report is not None
        else Path(__file__).resolve().parents[3]
        / "data" / "reference" / "model_registry" / "reissue_v2.json"
    )
    if canonical_contract_report is not None and not report_path.exists():
        raise FileNotFoundError(f"relatório canônico ausente: {report_path}")
    if report_path.exists():
        canonical = json.loads(report_path.read_text(encoding="utf-8"))
        canonical_entry = next(
            (m for m in canonical.get("models", []) if m.get("model_id") == model_id),
            None,
        )
        if canonical_entry is not None:
            v1_path = report_path.with_name("reissue_v1.json")
            if v1_path.exists():
                v1_report = json.loads(v1_path.read_text(encoding="utf-8"))
                v1_entry = next(
                    (m for m in v1_report.get("models", [])
                     if m.get("model_id") == model_id),
                    None,
                )
                if (v1_entry is not None
                        and evidence.get("contract_sha256") == v1_entry.get("contract_sha256")):
                    raise ValueError(
                        "contract_sha256 corresponde ao contrato reissue_v1 "
                        "(não canônico; reissue_v1 só auditoria); use reissue_v2"
                    )
            if evidence.get("contract_sha256") != canonical_entry.get("contract_sha256"):
                raise ValueError(
                    "contract_sha256 diverge do contrato canônico reissue_v2 "
                    f"para {model_id!r}"
                )
            if (sorted(int(c) for c in evidence.get("supported_classes") or [])
                    != sorted(int(c) for c in canonical_entry.get("supported_classes") or [])):
                raise ValueError(
                    "supported_classes da evidência diverge do contrato "
                    f"canônico reissue_v2 para {model_id!r}"
                )
    if target.get("promotion_ready") is not True:
        raise ValueError(f"modelo {model_id!r} não tem promotion_ready=True")
    if target.get("promotion_blockers"):
        raise ValueError(
            f"modelo {model_id!r} tem promotion_blockers: "
            f"{target.get('promotion_blockers')}"
        )
    metrics_path_raw = target.get("metrics_path")
    metrics_expected = target.get("metrics_sha256")
    if not metrics_path_raw:
        raise ValueError(f"modelo {model_id!r} sem metrics_path; promoção recusada")
    metrics_file = Path(str(metrics_path_raw))
    if not metrics_file.is_absolute():
        metrics_file = Path.cwd() / metrics_file
    if not metrics_file.exists():
        raise ValueError(
            f"metrics_path ausente para {model_id!r}: {metrics_file}"
        )
    actual_metrics_sha = _sha256(metrics_file)
    if not metrics_expected or actual_metrics_sha != str(metrics_expected).lower():
        raise ValueError(
            f"metrics_sha256 divergente para {model_id!r}: registro="
            f"{metrics_expected} atual={actual_metrics_sha}"
        )
    family = target.get("family")
    demoted = []
    for model in registry["models"]:
        if model.get("family") != family or model is target:
            continue
        if model.get("status") == "champion":
            model["status"] = "retired"
            model.setdefault("history", []).append({
                "event": "demoted", "at": _now(), "by": model_id, "reason": reason,
            })
            demoted.append(model["model_id"])
    target["status"] = "champion"
    target.setdefault("history", []).append({
        "event": "promoted", "at": _now(), "reason": reason, "demoted": demoted,
        "approved_by": str(approved_by).strip(),
        "evidence_path": _portable_path(evidence_file),
        "evidence_sha256": evidence_hash,
        "evidence_commit": str(evidence.get("commit")),
        "metrics_sha256": metrics_expected,
        "contract_sha256": evidence.get("contract_sha256"),
        "domain_kind": evidence.get("domain_kind"),
        "supported_classes": evidence.get("supported_classes"),
    })
    registry["updated_at"] = _now()
    path = _save_registry(registry_dir, registry)
    return {
        "registry": str(path), "promoted": model_id, "demoted": demoted,
        "evidence_sha256": evidence_hash,
        "approved_by": str(approved_by).strip(),
    }
