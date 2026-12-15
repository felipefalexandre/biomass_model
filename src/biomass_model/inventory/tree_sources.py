"""Schema mínimo de ingestão de fontes árvore-a-árvore (R-16 / D-T12).

Uma fonte só pode ser ingerida como árvore-a-árvore reprodutível quando todos
os campos obrigatórios estão declarados: hash SHA-256 do arquivo de árvores,
equação alométrica + versão + executável + fonte, densidade da madeira com
fonte e rank, método de imputação de altura e regra de agregação por parcela.

Sem esses campos a ingestão é bloqueada (``ValueError``); ``tree_reproducible``
só é concedido em caso de sucesso. O schema não se aplica ao painel IFN (que
não tem dados por árvore) e não inventa coeficientes.
"""

from __future__ import annotations

from typing import Any

TREE_SOURCE_SCHEMA_VERSION = "tree_source_v1"
_HEX = set("0123456789abcdef")
VALID_WD_RANKS = {"species", "genus", "global", "family"}


def _is_hex64(value: Any) -> bool:
    text = str(value or "").strip().lower()
    return len(text) == 64 and all(ch in _HEX for ch in text)


def _nonempty(value: Any) -> bool:
    return value is not None and str(value).strip() != ""


def tree_source_requirements() -> dict[str, Any]:
    """Lista versionada dos campos exigidos (para documentação/testes)."""
    return {
        "schema_version": TREE_SOURCE_SCHEMA_VERSION,
        "required": {
            "tree_file_sha256": "SHA-256 (64 hex) do arquivo de árvores",
            "equation": {
                "name": "nome/identificador da equação",
                "version": "versão/referência",
                "executable": "true (coeficientes executáveis disponíveis)",
                "source": "fonte bibliográfica/código",
            },
            "wood_density": {
                "source": "fonte da WD (ex.: GWDD, local)",
                "rank": "species|genus|family|global",
            },
            "height_imputation": {
                "method": "método de imputação/medição de altura",
            },
            "plot_aggregation_rule": "regra de agregação por parcela/área",
        },
        "granted_flag": "tree_reproducible=true apenas com todos os campos",
        "ifn_note": (
            "painel IFN não tem dados por árvore; tree_reproducible continua false "
            "e nenhum coeficiente é inventado para o painel"
        ),
    }


def validate_tree_source_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    """Valida metadados de fonte árvore-a-árvore; bloqueia ingestão se incompleto."""
    if not isinstance(metadata, dict):
        raise ValueError("ingestão bloqueada: metadados devem ser objeto")
    errors: list[str] = []
    if not _is_hex64(metadata.get("tree_file_sha256")):
        errors.append("tree_file_sha256 must be 64 hex SHA-256")
    equation = metadata.get("equation")
    if not isinstance(equation, dict):
        errors.append("equation must be object {name, version, executable, source}")
    else:
        for key in ("name", "version", "source"):
            if not _nonempty(equation.get(key)):
                errors.append(f"equation.{key} missing")
        if equation.get("executable") is not True:
            errors.append("equation.executable must be true")
    wood = metadata.get("wood_density")
    if not isinstance(wood, dict):
        errors.append("wood_density must be object {source, rank}")
    else:
        if not _nonempty(wood.get("source")):
            errors.append("wood_density.source missing")
        rank = str(wood.get("rank") or "").strip().lower()
        if rank not in VALID_WD_RANKS:
            errors.append(f"wood_density.rank must be one of {sorted(VALID_WD_RANKS)}")
    height = metadata.get("height_imputation")
    if not isinstance(height, dict):
        errors.append("height_imputation must be object {method,...}")
    else:
        if not _nonempty(height.get("method")):
            errors.append("height_imputation.method missing")
    if not _nonempty(metadata.get("plot_aggregation_rule")):
        errors.append("plot_aggregation_rule missing")
    if errors:
        raise ValueError(
            "ingestão árvore-a-árvore bloqueada (" + TREE_SOURCE_SCHEMA_VERSION
            + "): " + "; ".join(errors)
        )
    return {
        **metadata,
        "schema_version": TREE_SOURCE_SCHEMA_VERSION,
        "tree_reproducible": True,
    }


def can_ingest_tree_source(metadata: dict[str, Any]) -> bool:
    try:
        validate_tree_source_metadata(metadata)
    except ValueError:
        return False
    return True


__all__ = [
    "TREE_SOURCE_SCHEMA_VERSION",
    "VALID_WD_RANKS",
    "can_ingest_tree_source",
    "tree_source_requirements",
    "validate_tree_source_metadata",
]
