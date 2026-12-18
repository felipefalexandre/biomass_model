"""Mapa de snapshots historicos do indice mestre (D-T79, Passo 60).

Nao regrava master_traceability_index_v1/v2; cria
``master_traceability_snapshots_v1.json`` indexando v1/v2/v3 com status
(historical_not_reverified para v1/v2 com superseded_by v3; current para v3),
hashes e motivo. A guarda de cobertura aceita explicitamente artefatos
declarados historicos no mapa, falhando apenas para JSON nao indexado e nao
declarado historico.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .process_guards import check_g7_coverage, latest_g7_index_path  # noqa: F401

SNAPSHOT_V1_SCHEMA_VERSION = "master_traceability_snapshots_v1"
SNAPSHOT_V2_SCHEMA_VERSION = "master_traceability_snapshots_v2"
SNAPSHOT_PATHS = {
    1: "data/reference/validation/master_traceability_snapshots_v1.json",
    2: "data/reference/validation/master_traceability_snapshots_v2.json",
}
MASTER_INDEX_TEMPLATE = (
    "data/reference/validation/master_traceability_index_v{v}.json"
)


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_master_snapshots(
    root: str | Path = ".", *, snapshot_version: int = 1,
    date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root)
    if snapshot_version not in (1, 2):
        raise ValueError(f"snapshot_version invalido: {snapshot_version}")
    current_version = 3 if snapshot_version == 1 else 4
    schema = (
        SNAPSHOT_V1_SCHEMA_VERSION if snapshot_version == 1
        else SNAPSHOT_V2_SCHEMA_VERSION
    )
    snapshots = []
    for ver in range(1, current_version + 1):
        rel = MASTER_INDEX_TEMPLATE.format(v=ver)
        path = root_p / rel
        sha = _sha256(path)
        if sha is None:
            raise ValueError(f"indice mestre ausente: {rel}")
        is_current = ver == current_version
        snapshots.append({
            "version": ver,
            "path": rel,
            "sha256": sha,
            "bytes": int(path.stat().st_size),
            "status": "current" if is_current
            else "historical_not_reverified",
            "superseded_by": None if is_current else (
                MASTER_INDEX_TEMPLATE.format(v=current_version)
            ),
            "reason": (
                "indice mestre corrente"
                if is_current else
                "snapshot historico: fontes evoluíram (ex.: ci_local/"
                "docs169); nao regravado e nao reverificado"
            ),
        })
    report = {
        "schema_version": schema,
        "date": date,
        "ticket": "D-T79 (Passo 60)",
        "mode": "historical_snapshot_map",
        "current_version": current_version,
        "current": MASTER_INDEX_TEMPLATE.format(v=current_version),
        "n_snapshots": len(snapshots),
        "snapshots": snapshots,
        "rule": "versionados preservados; snapshots historicos marcados "
                "historical_not_reverified com superseded_by; current unico",
        "note": "D-T79: nenhum indice mestre historico regravado; JSON novo "
                "fora do indice corrente/G7 e sem declaracao historica falha "
                "a guarda de cobertura.",
    }
    issues = validate_master_snapshots(report, root_p)
    if issues:
        raise ValueError("master snapshots invalido: " + "; ".join(issues))
    return report


def validate_master_snapshots(
    report: dict[str, Any], root: str | Path = ".",
) -> list[str]:
    root_p = Path(root)
    issues: list[str] = []
    if report.get("schema_version") not in {
        SNAPSHOT_V1_SCHEMA_VERSION, SNAPSHOT_V2_SCHEMA_VERSION,
    }:
        issues.append(f"schema_version invalido: {report.get('schema_version')!r}")
    snaps = list(report.get("snapshots") or [])
    if not snaps:
        issues.append("snapshots vazio")
    current_entries = [s for s in snaps if s.get("status") == "current"]
    if len(current_entries) != 1:
        issues.append(f"deve haver exatamente 1 current (ha {len(current_entries)})")
    paths = {str(s.get("path")) for s in snaps}
    current_path = str(report.get("current") or "")
    if current_path not in paths:
        issues.append("current nao esta na lista de snapshots")
    if current_entries and current_entries[0].get("path") != current_path:
        issues.append("current divergente do status current")
    for item in snaps:
        rel = str(item.get("path") or "")
        path = root_p / rel
        actual = _sha256(path)
        if actual is None:
            issues.append(f"snapshot ausente: {rel}")
        elif actual != item.get("sha256"):
            issues.append(f"hash de snapshot divergente: {rel}")
        status = str(item.get("status") or "")
        if status not in {"current", "historical_not_reverified"}:
            issues.append(f"status invalido em {rel}: {status!r}")
        if status == "historical_not_reverified":
            if not str(item.get("superseded_by") or "").strip():
                issues.append(f"snapshot historico sem superseded_by: {rel}")
            elif str(item.get("superseded_by")) not in paths:
                issues.append(
                    f"superseded_by inexistente em {rel}: "
                    f"{item.get('superseded_by')}"
                )
            if not str(item.get("reason") or "").strip():
                issues.append(f"snapshot historico sem motivo: {rel}")
    return issues


def _historical_declared_paths(root_p: Path) -> set[str]:
    declared: set[str] = set()
    candidates = sorted(
        (root_p / "data/reference/validation").glob(
            "master_traceability_snapshots_v*.json"
        )
    )
    if not candidates:
        return declared
    latest = max(
        candidates,
        key=lambda p: int(p.stem.rsplit("_v", 1)[1])
        if p.stem.rsplit("_v", 1)[1].isdigit() else 0,
    )
    try:
        payload = json.loads(latest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return declared
    for item in payload.get("snapshots") or []:
        if item.get("status") == "historical_not_reverified":
            declared.add(str(item.get("path")).replace("\\", "/"))
    return declared


def check_traceability_coverage(
    root: str | Path = ".", *,
    index_path: str | Path | None = None,
) -> list[str]:
    """Guarda 33c atualizada: JSON deve estar no G7 ou declarado historico."""
    root_p = Path(root)
    idx = Path(index_path) if index_path is not None else latest_g7_index_path(root_p)
    issues: list[str] = []
    if idx is None:
        return ["indice G7 ausente"]
    if not idx.is_absolute():
        idx = root_p / idx
    g7 = json.loads(idx.read_text(encoding="utf-8"))
    covered: set[str] = set()
    for key in ("artifacts", "canonical_artifacts"):
        for entry in g7.get(key, []):
            covered.add(str(entry.get("path")).replace("\\", "/"))
    for item in g7.get("excluded", []):
        covered.add(str(item).replace("\\", "/"))
    historical = _historical_declared_paths(root_p)
    allowed_extra = historical
    for base_rel in ("data/reference", "data/manifests"):
        base = root_p / base_rel
        if not base.exists():
            continue
        for path in sorted(base.rglob("*.json")):
            rel = path.relative_to(root_p).as_posix()
            if rel in covered or rel in allowed_extra:
                continue
            issues.append(
                "JSON fora do indice G7 e sem declaracao historica: " + rel
            )
    return issues


__all__ = [
    "MASTER_INDEX_TEMPLATE",
    "SNAPSHOT_PATHS",
    "SNAPSHOT_V1_SCHEMA_VERSION",
    "SNAPSHOT_V2_SCHEMA_VERSION",
    "build_master_snapshots",
    "check_traceability_coverage",
    "validate_master_snapshots",
]
