"""Runbook operacional de retomada (D-T60, Passo 38).

Gera um runbook versionado a partir do estado atual, com comandos
condicionados a data/estado, marcos M1-M5, prazos, proibicoes e uma lista de
artefatos-chave com SHA-256 calculado. ``verify_runbook`` falha se algum
hash mudou/arquivo ausente (mini-verificador).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

RUNBOOK_SCHEMA_VERSION = "operational_runbook_v1"


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


KEY_ARTIFACTS: list[dict[str, str]] = [
    {"path": "data/reference/model_registry/registry.json", "role": "registry"},
    {"path": "data/reference/environment_lock_v1.json", "role": "environment_lock"},
    {"path": "data/processed/feature_store/biome/ready_r04_v3.csv", "role": "canonical_export"},
    {"path": "data/reference/validation/ready_r04_v3.manifest.json", "role": "canonical_manifest"},
    {"path": "data/reference/validation/g2_acceptance_current_v1.json", "role": "g2_runner"},
    {"path": "data/reference/validation/r13_r09_acceptance_protocol_v1.json", "role": "r13_r09_protocol"},
    {"path": "data/reference/validation/r13_r09_dossier_v1.json", "role": "r13_r09_dossier"},
    {"path": "data/reference/validation/r06_block_ledger_v2.json", "role": "r06_ledger"},
    {"path": "data/reference/validation/r06_retry_readonly_2026_12_18_v1.json", "role": "r06_retry"},
    {"path": "data/reference/validation/r06_contact_packets_v2.json", "role": "r06_packets"},
    {"path": "data/reference/validation/r06_status_v1.json", "role": "r06_status"},
    {"path": "data/reference/validation/backlog_feasibility_v1.json", "role": "backlog_feasibility"},
    {"path": "data/reference/validation/reproducibility_drill_v2.json", "role": "drill_v2"},
    {"path": "data/reference/validation/g6_assessment_v1.json", "role": "g6_assessment"},
    {"path": "data/reference/validation/g0_assessment_v1.json", "role": "g0_assessment"},
    {"path": "data/reference/validation/g1_assessment_v1.json", "role": "g1_assessment"},
    {"path": "data/reference/validation/g3_assessment_v2.json", "role": "g3_assessment"},
    {"path": "data/reference/validation/g4_assessment_v2.json", "role": "g4_assessment"},
    {"path": "data/reference/validation/g5_assessment_v1.json", "role": "g5_assessment"},
    {"path": "data/reference/validation/g7_assessment_v2.json", "role": "g7_assessment"},
    {"path": "data/reference/validation/alometric_sensitivity_field_v1.json", "role": "r16_sensitivity"},
    {"path": "data/reference/validation/r24_divergence_v1.json", "role": "r24_divergence"},
    {"path": "data/reference/validation/g3_g4_diagnostics_v1.json", "role": "g3_g4_diagnostics"},
    {"path": "data/reference/validation/master_traceability_index_v1.json", "role": "master_index"},
]


def verify_runbook(runbook: dict[str, Any], root: str | Path = ".") -> list[str]:
    root_p = Path(root)
    issues: list[str] = []
    for item in runbook.get("key_artifacts", []):
        rel = str(item.get("path") or "")
        expected = item.get("sha256")
        path = root_p / rel
        actual = _sha256(path)
        if actual is None:
            issues.append(f"artefato-chave ausente: {rel}")
        elif actual != expected:
            issues.append(
                f"hash do artefato-chave mudou: {rel} "
                f"(esperado {str(expected)[:8]}…, atual {actual[:8]}…)"
            )
    return issues


def build_operational_runbook(root: str | Path = ".", *, date: str = "2026-12-18") -> dict[str, Any]:
    root_p = Path(root)

    def _load(rel: str) -> dict:
        p = root_p / rel
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def _status(rel: str) -> str | None:
        return _load(rel).get("status")

    registry = _load("data/reference/model_registry/registry.json")
    models = registry.get("models", [])
    statuses: dict[str, int] = {}
    for model in models:
        st = str(model.get("status"))
        statuses[st] = statuses.get(st, 0) + 1
    r06 = _load("data/reference/validation/r06_status_v1.json")
    milestones = r06.get("milestones", {})
    key_artifacts = []
    for spec in KEY_ARTIFACTS:
        path = root_p / spec["path"]
        key_artifacts.append({
            "path": spec["path"],
            "role": spec["role"],
            "exists": path.exists(),
            "bytes": int(path.stat().st_size) if path.exists() else None,
            "sha256": _sha256(path),
        })
    commands = [
        {
            "step": "baseline_suite",
            "when": "qualquer retomada",
            "command": "python -m pytest --junitxml=data/processed/junit_<lote>_final.xml -q --disable-warnings",
        },
        {
            "step": "process_guards",
            "when": "qualquer alteracao de docs/artefatos",
            "command": "python -m pytest tests/test_process_guards.py -q --disable-warnings",
        },
        {
            "step": "r06_retry_readonly",
            "when": "SOMENTE em data nova (> ultimo retry 2026-12-18); mesma data nao reexecuta",
            "command": "python tools/r06_readonly_retry.py  # somente data nova; nunca sobrescrever versao anterior",
        },
        {
            "step": "r06_status_report",
            "when": "SOMENTE com mudanca real de estado ou a pedido do dono",
            "command": "python tools/r06_status_report.py --date <data> --previous-status data/reference/validation/r06_status_v1.json --out <nova_versao_status.json>",
        },
        {
            "step": "r06_intake_real",
            "when": "M1 satisfeito (coords/dados reais pos-2017); real_data_confirmed=true SOMENTE com dados reais",
            "command": "python tools/r06_intake.py --source-id <Ixx> --observations <csv> --checklist <csv> --raw <bruto> --map-year <ano> --ledger-v2 data/reference/validation/r06_block_ledger_v2.json --ledger-v3 <nova_versao_ledger> --real-data-confirmed",
        },
        {
            "step": "g2_runner_real",
            "when": "M1/M2 com dados reais e LOSO real; nunca fechar G2 sem real_data_confirmed=true",
            "command": "python tools/run_g2_acceptance.py",
        },
        {
            "step": "r13_r09_dossier",
            "when": "apos G2 final fechado (M2); atualizar dossie/protocolo",
            "command": "python tools/build_r13_r09_dossier.py",
        },
        {
            "step": "environment_lock_check",
            "when": "antes de rodar drill/retreino",
            "command": "python tools/check_environment_lock.py --lock data/reference/environment_lock_v1.json",
        },
        {
            "step": "drill_reproducibility",
            "when": "apos mudancas de artefatos/release",
            "command": "python tools/reproducibility_drill.py",
        },
        {
            "step": "assessments_and_master_index",
            "when": "apos novos artefatos/assessments",
            "command": "python tools/build_g6_assessment.py && python tools/build_gate_assessments.py --date <data> --tests-passed <N> --junit-sha256 <sha> && python tools/build_master_index.py",
        },
        {
            "step": "g7_audit",
            "when": "pos-commit, com arvore limpa; usar ultimo indice G7",
            "command": "python tools/audit_g7_traceability.py --date <data>",
        },
        {
            "step": "runbook_verify",
            "when": "antes de retomar; falha se hash de artefato-chave mudou",
            "command": "python tools/build_runbook.py --verify",
        },
        {
            "step": "r06_status_again",
            "when": "se data nova + new_coordinates_or_eligible_data=true -> Passo 31/39 (nao outros); se nada mudou, registrar sem mudanca",
            "command": "python tools/r06_status_report.py --date <data> --previous-status <ultimo_status> --out <nova_versao_ou_nao_escrita>",
        },
    ]
    return {
        "schema_version": RUNBOOK_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T60 (Passo 38)",
        "purpose": "runbook unico para qualquer retomada humana ou agente",
        "state": {
            "gates": {
                "G0": _status("data/reference/validation/g0_assessment_v1.json"),
                "G1": _status("data/reference/validation/g1_assessment_v1.json"),
                "G2": _status("data/reference/validation/g2_acceptance_current_v1.json"),
                "G3": _status("data/reference/validation/g3_assessment_v2.json"),
                "G4": _status("data/reference/validation/g4_assessment_v2.json"),
                "G5": _status("data/reference/validation/g5_assessment_v1.json"),
                "G6": _status("data/reference/validation/g6_assessment_v1.json"),
                "G7": _status("data/reference/validation/g7_assessment_v2.json"),
            },
            "registry": {
                "path": "data/reference/model_registry/registry.json",
                "sha256": _sha256(root_p / "data/reference/model_registry/registry.json"),
                "n_models": len(models), "status_counts": statuses,
                "champions": int(statuses.get("champion", 0)),
            },
            "r06_status": r06.get("status"),
            "g2_closed": bool(_load(
                "data/reference/validation/g2_acceptance_current_v1.json"
            ).get("g2_closed")),
            "milestones": milestones,
            "deadlines": {
                "2027-01-31": ["I22", "I20", "I19", "I23"],
                "2027-02-10": ["I07", "I10", "I16", "I17", "I18", "I21"],
            },
        },
        "prohibitions": [
            "Nunca g2_closed=true sem dado real confirmado (real_data_confirmed=true).",
            "Nunca retreinar sem d_t7_acceptance_v1 assinado pelo dono (M4).",
            "Nunca promover modelo sem G2 final + gate R-02 (evidencia promotion_evidence_v1) + decisao explicita.",
            "Nunca simular acesso/login/coordenadas ou preencher resposta de pacote de contato.",
            "Nunca sobrescrever artefatos/ledgers/indices/docs versionados (v1/v2/...): criar nova versao.",
            "Nunca alterar data/ historico, registry, bundles, tabelas, rasters, mapas ou brutos.",
            "Nenhum champion e nenhum aceite MRV sem G2/G3/G4 completos.",
        ],
        "commands": commands,
        "milestones_order": ["M1", "M2", "M3", "M4", "M5"],
        "key_artifacts": key_artifacts,
        "verification": {
            "rule": "verify_runbook confere SHA-256 de todos os key_artifacts; "
                    "qualquer mudanca/ausencia falha.",
        },
        "note": "Runbook D-T60 read-only; hashes calculados; aponta para marcos "
                "M1-M5 e prazos; G7 v4 posterior cobre este arquivo.",
    }


__all__ = [
    "KEY_ARTIFACTS",
    "RUNBOOK_SCHEMA_VERSION",
    "build_operational_runbook",
    "verify_runbook",
]
