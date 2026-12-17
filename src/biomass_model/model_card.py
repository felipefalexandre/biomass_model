"""Model card versionado para artefatos experimentais (G0/G7, D-T32).

Validação fail-closed de ``model_card_v1``: o card precisa declarar domínio
efetivo/suporte, alvo, grade (quando produto/mapa), hashes SHA-256,
limitações conhecidas com ticket e changelog; nunca pode alegar MRV/champion
ou ``mrv_ready=True`` no estágio experimental.
"""

from __future__ import annotations

from typing import Any

MODEL_CARD_SCHEMA_VERSION = "model_card_v1"
VALID_ARTIFACT_TYPES = {"product_c", "map", "bundle_set"}
_HEX = set("0123456789abcdefABCDEF")


def _nonempty(value: Any) -> bool:
    return value is not None and str(value).strip() != ""


def _is_hex64(value: Any) -> bool:
    text = str(value or "").strip()
    return len(text) == 64 and all(ch in _HEX for ch in text)


def validate_model_card(card: dict[str, Any]) -> dict[str, Any]:
    """Valida o card completo; levanta ValueError com a lista de erros."""
    if not isinstance(card, dict):
        raise ValueError("model_card invalido: deve ser objeto JSON")
    errors: list[str] = []
    if card.get("schema_version") != MODEL_CARD_SCHEMA_VERSION:
        errors.append(f"schema_version deve ser {MODEL_CARD_SCHEMA_VERSION!r}")
    for field in ("card_id", "artifact_type", "artifact_version"):
        if not _nonempty(card.get(field)):
            errors.append(f"{field} ausente/vazio")
    artifact_type = str(card.get("artifact_type", ""))
    if _nonempty(artifact_type) and artifact_type not in VALID_ARTIFACT_TYPES:
        errors.append(f"artifact_type invalido: {artifact_type!r}")

    status = card.get("status")
    if not isinstance(status, dict):
        errors.append("status ausente/objeto esperado")
    else:
        if status.get("experimental") is not True:
            errors.append("status.experimental deve ser true")
        if status.get("champion") is not False:
            errors.append("status.champion deve ser false")
        if status.get("mrv_ready") is not False:
            errors.append("status.mrv_ready deve ser false (experimental nao e MRV)")
        if not _nonempty(status.get("mrv_status")):
            errors.append("status.mrv_status ausente")

    domain = card.get("domain")
    if not isinstance(domain, dict):
        errors.append("domain ausente/objeto esperado")
    else:
        if not _nonempty(domain.get("source")):
            errors.append("domain.source ausente")
        if not _nonempty(domain.get("domain_kind")):
            errors.append("domain.domain_kind ausente")
        if not isinstance(domain.get("domain_classes"), list) or not domain.get("domain_classes"):
            errors.append("domain.domain_classes vazio/ausente")
        policy = domain.get("support_policy")
        if not isinstance(policy, dict) or not _nonempty(policy.get("version")):
            errors.append("domain.support_policy.version ausente")
        elif not isinstance(policy.get("min_support_n"), int) or int(policy["min_support_n"]) < 1:
            errors.append("domain.support_policy.min_support_n deve ser inteiro >=1")
        supported = domain.get("supported_classes")
        supported_by_model = domain.get("supported_classes_by_model")
        ok_supported = isinstance(supported, list) and len(supported) > 0
        if isinstance(supported_by_model, dict):
            ok_supported = ok_supported or any(
                isinstance(v, list) and len(v) > 0 for v in supported_by_model.values()
            )
        if not ok_supported:
            errors.append("domain.supported_classes ausente/vazio (ou supported_classes_by_model)")

    target = card.get("target")
    if not isinstance(target, dict):
        errors.append("target ausente/objeto esperado")
    else:
        if not _nonempty(target.get("version")):
            errors.append("target.version ausente")
        if not _nonempty(target.get("definition")):
            errors.append("target.definition ausente")
        if target.get("woody_fallback_excluded") is not True:
            errors.append("target.woody_fallback_excluded deve ser true")

    if artifact_type in {"product_c", "map"}:
        grid = card.get("grid")
        if not isinstance(grid, dict):
            errors.append("grid ausente/objeto esperado para produto/mapa")
        else:
            try:
                resolution = float(grid.get("resolution_m"))
                if not resolution > 0:
                    raise ValueError
            except (TypeError, ValueError):
                errors.append("grid.resolution_m invalido")
            if not _nonempty(grid.get("crs")):
                errors.append("grid.crs ausente")
            if grid.get("year") is None:
                errors.append("grid.year ausente")
            if not _nonempty(grid.get("source")):
                errors.append("grid.source ausente")

    hashes = card.get("hashes")
    if not isinstance(hashes, dict) or len(hashes) == 0:
        errors.append("hashes ausente/vazio")
    else:
        for key, value in hashes.items():
            if not _is_hex64(value):
                errors.append(f"hash invalido para {key!r} (esperado SHA-256 64 hex)")

    limitations = card.get("limitations")
    if not isinstance(limitations, list) or len(limitations) == 0:
        errors.append("limitations ausente/vazio")
    else:
        for i, item in enumerate(limitations):
            if not isinstance(item, dict) or not _nonempty(item.get("ticket")) \
                    or not _nonempty(item.get("description")):
                errors.append(f"limitation[{i}] exige ticket e description")

    changelog = card.get("changelog")
    if not isinstance(changelog, list) or len(changelog) == 0:
        errors.append("changelog ausente/vazio")
    else:
        for i, item in enumerate(changelog):
            if not isinstance(item, dict) or not _nonempty(item.get("date")) \
                    or not _nonempty(item.get("commit")) \
                    or not _nonempty(item.get("change")):
                errors.append(f"changelog[{i}] exige date, commit e change")

    if errors:
        raise ValueError("model_card invalido: " + "; ".join(errors))
    return {
        "valid": True,
        "card_id": str(card["card_id"]),
        "artifact_type": str(card["artifact_type"]),
        "artifact_version": str(card["artifact_version"]),
        "n_limitations": int(len(limitations)),
        "n_hashes": int(len(hashes)),
        "n_changelog": int(len(changelog)),
        "status": dict(status),
    }


__all__ = [
    "MODEL_CARD_SCHEMA_VERSION",
    "VALID_ARTIFACT_TYPES",
    "validate_model_card",
]
