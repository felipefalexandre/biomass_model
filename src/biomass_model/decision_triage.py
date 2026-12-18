"""Triagem documental das decisoes P pendentes (D-T68, Passo 48).

Le ``open_decisions_v1.json`` (preservado) e classifica cada pendencia em
documental, cientifica ou externa. Somente classe documental pode mudar para
``closed_documented``, sempre com ``closed_by``, ``evidence_path`` e
``evidence_sha256`` verificavel. Classes cientifica/externa permanecem
pendentes com dono e prazo. Item externo CVE-SCAN entra como classe externa
(D-T73).
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

OPEN_DECISIONS_V2_SCHEMA_VERSION = "open_decisions_v2"
V1_PATH = "data/reference/validation/open_decisions_v1.json"
V1_EXPECTED_SHA256 = (
    "50ed89b1e48a00536aba448ac734a7d3138b43d47834d62968b12b3a9352b5cc"
)
CLOSED_BY = "D-T68 (Passo 48) triagem documental"

DOCUMENTARY_IDS = {
    "D-T12 (R-16)", "D-T18", "D-T39", "D-T40", "D-T41", "D-T43",
    "D-T46", "D-T49", "D-T51", "D-T52", "D-T59", "D-T65", "D-T66",
    "D-T67",
}
SCIENTIFIC_IDS = {
    "D-T14", "D-T15", "D-T17", "D-T25", "D-T26", "D-T26-confirmado",
    "D-T28", "D-T48", "D-T56", "D-T58",
}

DOCUMENTARY_EVIDENCE = {
    "D-T12 (R-16)": "docs/138_passo12_ready_v2_r20_r21_r22_canonical.md",
    "D-T18": "docs/140_passo14_produto_c_real_r14_r17.md",
    "D-T39": "docs/147_passo21_g6_triage_qa_tables_r06_intake_g7_audit.md",
    "D-T40": "docs/147_passo21_g6_triage_qa_tables_r06_intake_g7_audit.md",
    "D-T41": "docs/147_passo21_g6_triage_qa_tables_r06_intake_g7_audit.md",
    "D-T43": "docs/148_passo22_g6_findings_g7_legacy_r06_packets.md",
    "D-T46": "docs/149_passo23_g6_assessment_gates_g0_g7.md",
    "D-T49": "docs/152_passo26_r13_r09_dossier_d_t7_milestones.md",
    "D-T51": "docs/155_passo29_gate_assessments_g7_v3.md",
    "D-T52": "docs/155_passo29_gate_assessments_g7_v3.md",
    "D-T59": "docs/162_passo37_master_index_g7_v4.md",
    "D-T65": "data/reference/validation/g7_assessment_v3.json",
    "D-T66": "data/reference/validation/open_decisions_v1.json",
    "D-T67": "data/reference/validation/g7_traceability_index_v5.json",
}

CVE_ITEM = {
    "id": "CVE-SCAN",
    "decision_excerpt": "Varredura de vulnerabilidade/CVE das dependencias "
                        "(supply chain): exige rede/ferramenta externa e "
                        "decisao do dono; nao executada neste lote (D-T73).",
    "owner": "dono do produto + engenharia/QA",
    "deadline": "sem prazo (exige rede e decisao do dono)",
    "next_step": "decisao do dono sobre permitir varredura CVE com rede/"
                 "ferramenta externa; nenhuma instalacao/atualizacao no lote",
}


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def classify_decision(item: dict[str, Any]) -> str:
    decision_id = str(item.get("id") or "")
    if decision_id in DOCUMENTARY_IDS:
        return "documentary"
    if decision_id in SCIENTIFIC_IDS:
        return "scientific"
    if decision_id.startswith("D-T7-passo") or decision_id in {
        "D-T21", "D-T22", "D-T27", "D-T30", "D-T30-confirmado", "D-T54",
    }:
        return "external"
    text = (str(item.get("decision_excerpt") or "") + " " +
            str(item.get("next_step") or "")).lower()
    if any(token in text for token in (
        "m1", "coordenada", "dados reais", "licen", "prazo", "extern",
    )):
        return "external"
    return "scientific"


def build_open_decisions_v2(
    root: str | Path = ".", *, date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root)
    v1_path = root_p / V1_PATH
    v1_sha = _sha256(v1_path)
    if v1_sha != V1_EXPECTED_SHA256:
        raise ValueError(
            f"open_decisions_v1.json divergente: {v1_sha} != {V1_EXPECTED_SHA256}"
        )
    v1 = json.loads(v1_path.read_text(encoding="utf-8"))
    if v1.get("schema_version") != "open_decisions_v1":
        raise ValueError("open_decisions_v1.json schema inesperado")
    items: list[dict[str, Any]] = []
    for source in v1.get("pending_decisions") or []:
        item = copy.deepcopy(source)
        decision_id = str(item.get("id") or "")
        category = classify_decision(item)
        out = {
            "id": decision_id,
            "decision_excerpt": item.get("decision_excerpt"),
            "class": category,
            "status": "pending",
            "closed": False,
            "owner": str(item.get("owner") or "").strip(),
            "deadline": str(item.get("deadline") or "").strip(),
            "next_step": str(item.get("next_step") or "").strip(),
            "source_v1_status": item.get("status"),
            "source": V1_PATH,
        }
        if not out["owner"]:
            raise ValueError(f"item sem dono: {decision_id}")
        if category == "documentary":
            evidence_path = DOCUMENTARY_EVIDENCE.get(decision_id)
            if not evidence_path:
                raise ValueError(
                    f"item documental sem evidencia mapeada: {decision_id}"
                )
            evidence_sha = _sha256(root_p / evidence_path)
            if evidence_sha is None:
                raise ValueError(
                    f"evidencia documental ausente: {evidence_path}"
                )
            out.update({
                "status": "closed_documented",
                "closed": True,
                "closed_by": CLOSED_BY,
                "evidence_path": evidence_path,
                "evidence_sha256": evidence_sha,
                "rationale": "estrutura/naming/escopo/politica ja praticada "
                             "com evidencia versionada; fechamento documental "
                             "sem alterar status de portao",
            })
        else:
            if not out["deadline"]:
                raise ValueError(f"item {category} sem prazo: {decision_id}")
        items.append(out)

    cve = dict(CVE_ITEM)
    cve.update({
        "class": "external", "status": "pending", "closed": False,
        "source": "D-T73 (Passo 53)",
    })
    items.append(cve)

    closed = [i for i in items if i["status"] == "closed_documented"]
    pending = [i for i in items if i["status"] == "pending"]
    by_class = {
        "documentary": sum(1 for i in items if i["class"] == "documentary"),
        "scientific": sum(1 for i in items if i["class"] == "scientific"),
        "external": sum(1 for i in items if i["class"] == "external"),
    }
    pending_by_class = {
        cls: sum(1 for i in pending if i["class"] == cls)
        for cls in ("documentary", "scientific", "external")
    }
    report = {
        "schema_version": OPEN_DECISIONS_V2_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T68 (Passo 48)",
        "mode": "documental_triage_read_only",
        "source_v1": {
            "path": V1_PATH,
            "sha256": v1_sha,
            "bytes": int(v1_path.stat().st_size),
            "n_pending_v1": int(v1.get("n_pending_decisions") or len([
                i for i in items if i.get("source") == V1_PATH and i["class"]
            ])),
        },
        "classification_rule": (
            "a) documentary: estrutura/naming/escopo de artefato/politica ja "
            "praticada com evidencia versionada pode fechar now como "
            "closed_documented; b) scientific: exige escolha do dono e fica "
            "pendente; c) external: depende de dado/prazo/rede e fica pendente"
        ),
        "counts": {
            "n_items_total": len(items),
            "n_from_v1": int(len(v1.get("pending_decisions") or [])),
            "n_added_external": 1,
            "documentary": by_class["documentary"],
            "scientific": by_class["scientific"],
            "external": by_class["external"],
            "closed_documented": len(closed),
            "pending_total": len(pending),
            "pending_by_class": pending_by_class,
        },
        "closed_count": len(closed),
        "pending_count": len(pending),
        "items": items,
        "closed_documented": [
            {
                "id": i["id"], "closed_by": i["closed_by"],
                "evidence_path": i["evidence_path"],
                "evidence_sha256": i["evidence_sha256"],
            }
            for i in closed
        ],
        "d_t17_closed": any(
            i["id"] == "D-T17" and i["status"] != "pending" for i in items
        ),
        "gate_status_changed": False,
        "no_closure_by_decree": True,
        "note": "D-T68: somente classe documental fecha com closed_by + "
                "evidence_sha256; classes cientifica/externa permanecem "
                "pendentes com dono/prazo; nenhum portao/aceite/champion "
                "alterado.",
    }
    issues = validate_open_decisions_v2(report, root_p)
    if issues:
        raise ValueError("open_decisions_v2 invalido: " + "; ".join(issues))
    return report


def validate_open_decisions_v2(
    report: dict[str, Any], root: str | Path = ".",
) -> list[str]:
    root_p = Path(root)
    issues: list[str] = []
    if report.get("schema_version") != OPEN_DECISIONS_V2_SCHEMA_VERSION:
        issues.append(f"schema_version invalido: {report.get('schema_version')!r}")
    if report.get("gate_status_changed") is not False:
        issues.append("triage nao pode alterar status de portao")
    if report.get("no_closure_by_decree") is not True:
        issues.append("no_closure_by_decree deve ser true")
    items = list(report.get("items") or [])
    if not items:
        issues.append("itens ausentes")
    closed_actual = 0
    pending_actual = 0
    for item in items:
        if not isinstance(item, dict):
            issues.append("item invalido")
            continue
        item_id = str(item.get("id") or "?")
        category = str(item.get("class") or "")
        status = str(item.get("status") or "")
        if category not in {"documentary", "scientific", "external"}:
            issues.append(f"classe invalida em {item_id}: {category!r}")
        if not str(item.get("owner") or "").strip():
            issues.append(f"item sem dono: {item_id}")
        if status == "closed_documented":
            closed_actual += 1
            if category != "documentary":
                issues.append(f"classe nao documental fechada: {item_id} ({category})")
            if not str(item.get("closed_by") or "").strip():
                issues.append(f"fechamento sem closed_by: {item_id}")
            evidence_sha = str(item.get("evidence_sha256") or "")
            evidence_path = str(item.get("evidence_path") or "")
            if len(evidence_sha) != 64 or any(
                c not in "0123456789abcdef" for c in evidence_sha.lower()
            ):
                issues.append(f"fechamento sem evidence_sha256 valido: {item_id}")
            if not evidence_path:
                issues.append(f"fechamento sem evidence_path: {item_id}")
            else:
                actual = _sha256(root_p / evidence_path)
                if actual is not None and actual != evidence_sha:
                    issues.append(f"evidence_sha256 divergente em {item_id}: {evidence_path}")
        elif status == "pending":
            pending_actual += 1
            if category in {"scientific", "external"}:
                if not str(item.get("deadline") or "").strip():
                    issues.append(f"item {category} pendente sem prazo: {item_id}")
                if not str(item.get("next_step") or "").strip():
                    issues.append(f"item {category} pendente sem proximo passo: {item_id}")
        else:
            issues.append(f"status invalido em {item_id}: {status!r}")
    counts = dict(report.get("counts") or {})
    if int(counts.get("closed_documented") or 0) != closed_actual:
        issues.append("counts.closed_documented divergente")
    if int(counts.get("pending_total") or 0) != pending_actual:
        issues.append("counts.pending_total divergente")
    source_n = int((report.get("source_v1") or {}).get("n_pending_v1") or 0)
    if closed_actual == 0:
        if pending_actual >= source_n:
            issues.append("sem fechamento documental exige motivo registrado")
    elif pending_actual >= source_n + int(counts.get("n_added_external") or 0):
        issues.append("v2 sem reducao de pendencias frente a v1")
    if report.get("d_t17_closed") is True:
        issues.append("D-T17 nao pode ser fechado nesta triagem")
    for item in items:
        if item.get("id") == "D-T17" and item.get("status") != "pending":
            issues.append("D-T17 deve permanecer pendente")
    return issues


__all__ = [
    "CLOSED_BY",
    "DOCUMENTARY_EVIDENCE",
    "DOCUMENTARY_IDS",
    "OPEN_DECISIONS_V2_SCHEMA_VERSION",
    "SCIENTIFIC_IDS",
    "V1_EXPECTED_SHA256",
    "V1_PATH",
    "build_open_decisions_v2",
    "classify_decision",
    "validate_open_decisions_v2",
]
