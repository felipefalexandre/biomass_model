"""Gap analysis de fechamento por portao (D-T71, Passo 51).

Plano read-only: para G0/G2/G3/G4/G7 lista criterio objetivo, evidencia
necessaria (artefato requerido + hash da evidencia bloqueadora atual), dono,
dependencia e prazo; G1/G5/G6 apenas manutencao das excecoes. Nenhum status
muda neste passo; assessments v3 intocados.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

GATE_GAPS_SCHEMA_VERSION = "gate_closure_gaps_v1"
PLAN_GATES = ("G0", "G2", "G3", "G4", "G7")
MAINTENANCE_GATES = ("G1", "G5", "G6")
ASSESSMENT_V3_FILES = {
    "G0": "data/reference/validation/g0_assessment_v3.json",
    "G1": "data/reference/validation/g1_assessment_v3.json",
    "G2": "data/reference/validation/g2_acceptance_current_v1.json",
    "G3": "data/reference/validation/g3_assessment_v3.json",
    "G4": "data/reference/validation/g4_assessment_v3.json",
    "G5": "data/reference/validation/g5_assessment_v3.json",
    "G6": "data/reference/validation/g6_assessment_v3.json",
    "G7": "data/reference/validation/g7_assessment_v3.json",
}


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _current_evidence(root: Path, rel: str) -> dict[str, Any]:
    path = root / rel
    sha = _sha256(path)
    if sha is None:
        raise ValueError(f"evidencia bloqueadora ausente: {rel}")
    return {
        "path": rel,
        "sha256": sha,
        "bytes": int(path.stat().st_size),
        "exists": True,
    }


def build_gate_closure_gaps(
    root: str | Path = ".", *, date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root)
    assessments: dict[str, Any] = {}
    for gate, rel in ASSESSMENT_V3_FILES.items():
        p = root_p / rel
        if not p.exists():
            raise ValueError(f"assessment ausente: {rel}")
        payload = json.loads(p.read_text(encoding="utf-8"))
        assessments[gate] = {
            "path": rel,
            "sha256": _sha256(p),
            "status": payload.get("status"),
        }

    def gap(gap_id: str, *, description: str, criterion: str,
            new_status: str, owner: str, dependency: str,
            deadline: str | None, required_artifact: str,
            current_evidence_rel: str) -> dict[str, Any]:
        return {
            "gap_id": gap_id,
            "description": description,
            "objective_criterion": criterion,
            "new_status_proposed": new_status,
            "owner": owner,
            "dependency": dependency,
            "deadline": deadline,
            "evidence_required": {
                "required_artifact": required_artifact,
                "hash_policy": "sha256 do novo artefato registrado no indice "
                               "mestre/G7 e em docs/NNN ao ser produzido",
                "current_blocking_evidence": _current_evidence(
                    root_p, current_evidence_rel
                ),
            },
        }

    gates: dict[str, Any] = {
        "G0": {
            "gate": "G0",
            "current_status": assessments["G0"]["status"],
            "next_status_proposed": "fechado_com_excecoes",
            "criteria_objective": "model cards versionados para a versao "
                                  "corrente do produto (nao experimentais) com "
                                  "dominio/suporte/limitacoes/changelog e "
                                  "G2/G3/G4 compativeis; MRV completo exige "
                                  "todos os portoes",
            "gaps": [
                gap(
                    "G0-CARDS", description="model cards atuais sao "
                    "experimentais (v1/v2/reissue_v2)",
                    criterion=">=3 model cards da versao corrente nao "
                              "experimentais, champion=false, com changelog e "
                              "limitacoes e validacao fail-closed",
                    new_status="fechado_com_excecoes",
                    owner="dono do produto + ciencia",
                    dependency="G2 final + G3/G4 + retreino aprovado (M5) e "
                               "nova versao de model card",
                    deadline="2027-01-31",
                    required_artifact="data/reference/validation/"
                                      "model_card_v3_exp_*.json (novas versoes)",
                    current_evidence_rel="data/reference/validation/"
                                         "model_card_reissue_v2.json",
                ),
            ],
        },
        "G2": {
            "gate": "G2",
            "current_status": assessments["G2"]["status"],
            "next_status_proposed": "closed",
            "criteria_objective": "D-T25 satisfeito com dados reais: >=30 "
                                  "parcelas independentes por bioma/estrato, "
                                  "coords<=30 m/4 casas, area>=0.25 ha, H/WD ou "
                                  "tree_source_v1, ano>=2018, sem I08, "
                                  "used_for_fit=false, temporal avaliado "
                                  "(map_year!=None), real_data_confirmed=true",
            "gaps": [
                gap(
                    "G2-M1-DATA", description="0 elegiveis pos-2017 por "
                    "bioma/estrato; M1 bloqueado sem coordenadas/dados reais",
                    criterion=">=30 parcelas independentes e elegiveis por "
                              "bioma/estrato recebidas e confirmadas "
                              "(real_data_confirmed=true) via preflight "
                              "ready_for_intake=true",
                    new_status="closed",
                    owner="ciencia/dados",
                    dependency="M1 (dado real pos-2017 com coordenadas); "
                               "Passos 47/55",
                    deadline="2027-01-31 / 2027-02-10 (M1)",
                    required_artifact="data/reference/validation/"
                                      "g2_acceptance_runner_v1.json + "
                                      "r06_block_ledger_v3.json",
                    current_evidence_rel="data/reference/validation/"
                                         "g2_acceptance_current_v1.json",
                ),
                gap(
                    "G2-LOSO-TEMPORAL", description="LOSO real e ceos-check "
                    "com map_year!=None ainda nao executados sobre dado real",
                    criterion="LOSO real sem vazamento (sources_disjoint, "
                              "preprocess_fit_on_train_only) + ceos-check "
                              "temporal_checked=true/map_year!=None + "
                              "real_data_confirmed=true => g2_final_v1.json "
                              "closed=true",
                    new_status="closed",
                    owner="ciencia/modelagem",
                    dependency="M1/M2; intake real (ledger v3/v4 sem "
                               "sobrescrever v2)",
                    deadline="2027-02-10",
                    required_artifact="data/reference/validation/"
                                      "g2_final_v1.json (closed=true)",
                    current_evidence_rel="data/reference/validation/"
                                         "r06_status_v1.json",
                ),
            ],
        },
        "G3": {
            "gate": "G3",
            "current_status": assessments["G3"]["status"],
            "next_status_proposed": "fechado_com_excecoes",
            "criteria_objective": "D-T17 resolvido com correcao validada em "
                                  "sitios independentes; R-09 com cobertura "
                                  "IC90 85-95% por bioma/estrato e R-13 "
                                  "estoque/IC conferindo (protocolo dbbf022a)",
            "gaps": [
                gap(
                    "G3-DT17", description="D-T17 ativo: IC90 0.224 (cv_plus) "
                    "em >=150 Mg/ha; sem correcao validada",
                    criterion="cobertura IC90 85-95% em todas as faixas "
                              "(incluindo >=150 Mg/ha) por bioma/estrato em "
                              "sitios independentes; correcao validada e "
                              "registrada; sem numero de aceite ate M3",
                    new_status="fechado_com_excecoes",
                    owner="ciencia/modelagem",
                    dependency="M2 (G2 final) + M3 e decisao do dono",
                    deadline="2027-01-31",
                    required_artifact="data/reference/validation/"
                                      "r13_r09_acceptance_v2.json",
                    current_evidence_rel="data/reference/validation/"
                                         "g3_g4_diagnostics_v1.json",
                ),
                gap(
                    "G3-DOSSIER", description="dossie R-13/R-09 "
                    "blocked_without_real_data; sem aceite",
                    criterion="dossie com g2_final closed + R-09/R-13 "
                              "completos (n>=30/sem I08/componentes D-T10), "
                              "assinatura explicita do dono fora do artefato",
                    new_status="fechado_com_excecoes",
                    owner="ciencia/modelagem",
                    dependency="M2/M3",
                    deadline="2027-01-31",
                    required_artifact="data/reference/validation/"
                                      "r13_r09_acceptance_v2.json",
                    current_evidence_rel="data/reference/validation/"
                                         "r13_r09_dossier_v1.json",
                ),
            ],
        },
        "G4": {
            "gate": "G4",
            "current_status": assessments["G4"]["status"],
            "next_status_proposed": "fechado_com_excecoes",
            "criteria_objective": "AOA com taxas de erro calibradas em "
                                  "sitios independentes; classes sem suporte "
                                  "declaradas com decisao; 2 templates IBGE "
                                  "mantidos e reconciliacao documentada",
            "gaps": [
                gap(
                    "G4-AOA", description="AOA apenas sinaliza; sem taxa de "
                    "erro calibrada fora/dentro",
                    criterion="AOA/IC com taxas de erro calibradas em "
                              "validacao independente por bioma/faixa; nenhum "
                              "numero de aceite sem M3",
                    new_status="fechado_com_excecoes",
                    owner="geoespacial + ciencia/modelagem",
                    dependency="M2/M3 e dados independentes",
                    deadline="2027-01-31",
                    required_artifact="data/reference/validation/"
                                      "g4_aoa_calibrated_evidence.json",
                    current_evidence_rel="data/reference/validation/"
                                         "g3_g4_diagnostics_v1.json",
                ),
                gap(
                    "G4-CLASSES", description="13 classes sem observacao no "
                    "treino e 3 classes sem suporte com area nos templates",
                    criterion="decisao documentada para classes sem suporte "
                              "(sem_calculo mantido ou suporte real) e "
                              "reconciliacao IBGE x substituto x MapBiomas "
                              "mantida com aviso (D-T57)",
                    new_status="fechado_com_excecoes",
                    owner="ciencia/modelagem + geoespacial",
                    dependency="decisao do dono (D-T48/D-T26) e dados",
                    deadline="2027-01-31",
                    required_artifact="data/reference/validation/"
                                      "g4_classes_support_decision_v1.json",
                    current_evidence_rel="data/reference/validation/"
                                         "r24_divergence_v1.json",
                ),
            ],
        },
        "G7": {
            "gate": "G7",
            "current_status": assessments["G7"]["status"],
            "next_status_proposed": "fechado_com_excecoes",
            "criteria_objective": "G2 final fechado e auditoria externa "
                                  "independente; indice/auditoria G7 cobrindo "
                                  "todos os artefatos com hashes e "
                                  "idempotencia pos-commit",
            "gaps": [
                gap(
                    "G7-G2-FINAL", description="G2 blocked impede fechamento "
                    "de G7/promocao",
                    criterion="g2_final_v1.json closed=true com "
                              "real_data_confirmed=true e auditoria externa "
                              "documentada; indice mestre/G7 v6 cobrindo "
                              "todos os JSONs sem divergencias",
                    new_status="fechado_com_excecoes",
                    owner="QA + ciencia",
                    dependency="M1/M2 e auditoria externa",
                    deadline="2027-01-31",
                    required_artifact="data/reference/validation/"
                                      "g2_final_v1.json + auditoria externa "
                                      "versionada",
                    current_evidence_rel="data/reference/validation/"
                                         "g7_traceability_index_v5.json",
                ),
            ],
        },
    }

    maintenance: dict[str, Any] = {}
    for gate in MAINTENANCE_GATES:
        rel = ASSESSMENT_V3_FILES[gate]
        payload = json.loads((root_p / rel).read_text(encoding="utf-8"))
        exceptions = list(payload.get("exceptions") or [])
        maintenance[gate] = {
            "gate": gate,
            "current_status": assessments[gate]["status"],
            "maintenance_rule": "manter status e excecoes com dono/ticket; "
                                "qualquer anomalia nao classificada/sem dono "
                                "reabre para parcial (fail-closed)",
            "exceptions": exceptions,
            "owner": "ciencia/dados + QA",
            "status_changed": False,
        }

    report = {
        "schema_version": GATE_GAPS_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T71 (Passo 51)",
        "mode": "planning_only_read_only",
        "status_changes": [],
        "statuses_applied": False,
        "assessments_v3": assessments,
        "gates": gates,
        "maintenance_gates": maintenance,
        "summary": {
            "n_plan_gates": len(gates),
            "n_maintenance_gates": len(maintenance),
            "n_gaps": sum(len(g["gaps"]) for g in gates.values()),
            "gates_complete_for_mrv": [],
        },
        "note": "D-T71: plano de fechamento; nenhum status alterado; "
                "assessments v3 intocados; G2 blocked; D-T17 ativo; 0 champion.",
    }
    issues = validate_gate_closure_gaps(report, root_p)
    if issues:
        raise ValueError("gate_closure_gaps invalido: " + "; ".join(issues))
    return report


def validate_gate_closure_gaps(
    report: dict[str, Any], root: str | Path = ".",
) -> list[str]:
    root_p = Path(root)
    issues: list[str] = []
    if report.get("schema_version") != GATE_GAPS_SCHEMA_VERSION:
        issues.append(f"schema_version invalido: {report.get('schema_version')!r}")
    if report.get("status_changes") != []:
        issues.append("status_changes deve ser vazio (plano, nao aceite)")
    if report.get("statuses_applied") is not False:
        issues.append("statuses_applied deve ser false")
    gates = dict(report.get("gates") or {})
    for gate in PLAN_GATES:
        info = gates.get(gate)
        if not isinstance(info, dict):
            issues.append(f"portao ausente: {gate}")
            continue
        if not str(info.get("criteria_objective") or "").strip():
            issues.append(f"portao sem criterio objetivo: {gate}")
        gaps = list(info.get("gaps") or [])
        if not gaps:
            issues.append(f"portao sem gaps: {gate}")
        if not str(info.get("next_status_proposed") or "").strip():
            issues.append(f"portao sem next_status_proposed: {gate}")
        for item in gaps:
            gap_id = str(item.get("gap_id") or "?")
            if not str(item.get("owner") or "").strip():
                issues.append(f"gap sem dono: {gate}/{gap_id}")
            if not str(item.get("objective_criterion") or "").strip():
                issues.append(f"gap sem criterio objetivo: {gate}/{gap_id}")
            new_status = str(item.get("new_status_proposed") or "").strip()
            evidence = item.get("evidence_required")
            if new_status:
                if not isinstance(evidence, dict) or not str(
                    evidence.get("required_artifact") or ""
                ).strip():
                    issues.append(
                        f"new_status_proposed sem evidence_required: {gate}/{gap_id}"
                    )
                else:
                    current = evidence.get("current_blocking_evidence") or {}
                    rel = str(current.get("path") or "")
                    sha = str(current.get("sha256") or "")
                    if not rel or len(sha) != 64:
                        issues.append(
                            f"evidence_required sem path/sha256: {gate}/{gap_id}"
                        )
                    else:
                        actual = _sha256(root_p / rel)
                        if actual is not None and actual != sha:
                            issues.append(
                                f"hash da evidencia bloqueadora divergente: "
                                f"{gate}/{gap_id} {rel}"
                            )
    maintenance = dict(report.get("maintenance_gates") or {})
    for gate in MAINTENANCE_GATES:
        info = maintenance.get(gate)
        if not isinstance(info, dict):
            issues.append(f"portao de manutencao ausente: {gate}")
            continue
        if info.get("status_changed") is not False:
            issues.append(f"manutencao nao pode mudar status: {gate}")
        if not str(info.get("maintenance_rule") or "").strip():
            issues.append(f"manutencao sem regra: {gate}")
        if not info.get("exceptions"):
            issues.append(f"manutencao sem excecoes: {gate}")
        for exc in info.get("exceptions") or []:
            if not str(exc.get("owner") or "").strip() or not str(
                exc.get("ticket") or ""
            ).strip():
                issues.append(f"excecao sem owner/ticket em {gate}")
    for gate, info in dict(report.get("assessments_v3") or {}).items():
        rel = str(info.get("path") or "")
        actual = _sha256(root_p / rel) if rel else None
        if actual is not None and actual != info.get("sha256"):
            issues.append(f"assessment v3 alterado: {gate}")
    return issues


__all__ = [
    "ASSESSMENT_V3_FILES",
    "GATE_GAPS_SCHEMA_VERSION",
    "MAINTENANCE_GATES",
    "PLAN_GATES",
    "build_gate_closure_gaps",
    "validate_gate_closure_gaps",
]
