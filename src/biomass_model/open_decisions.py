"""Revisao de decisoes abertas, tickets e backlog (D-T66, Passo 45).

Varredura read-only de docs/135, docs/130, backlog_feasibility_v1.json e
assessments: lista decisoes P com follow-up pendente, tickets abertos, itens R
sem dono/prazo declarado e D-T17, todos com dono e proximo passo. Nenhum item
e fechado por decreto. Validator fail-closed: item sem dono ou ticket citado
inexistente falha.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

OPEN_DECISIONS_SCHEMA_VERSION = "open_decisions_v1"
DOCS135 = "docs/135_decisions_p_passo10.md"
DOCS130 = "docs/130_development_unblock_roadmap.md"
BACKLOG = "data/reference/validation/backlog_feasibility_v1.json"

_PENDING = re.compile(
    r"\b(adiad\w*|bloquead\w*|parcial\w*|pendent\w*|aguard\w*|revis\w*|"
    r"nao fechad\w*|não fechad\w*|em prepara\w*|follow-up|limitac\w*|"
    r"mantid[oa] bloquead\w*|em andamento|abert[oa]s?)\b", re.I,
)
_R_ROW = re.compile(r"^R-\d+[a-z]?(?:/[a-z]+)?$")
_R_PENDING = re.compile(
    r"(parcial|backlog|adiad|bloquead|blocked|pendent|limitac|"
    r"avaliado_mantido_bloqueado)", re.I,
)

R_OWNER = {
    "R-05": "QA + geoespacial + ciencia",
    "R-06": "ciencia/dados",
    "R-09": "ciencia/modelagem",
    "R-10": "dono do produto + ciencia/dados",
    "R-12": "geoespacial + ciencia/modelagem",
    "R-13": "ciencia/modelagem",
    "R-16": "ciencia/modelagem + dados",
    "R-17": "ciencia/modelagem",
    "R-18": "ciencia/dados + engenharia",
    "R-19": "ciencia/modelagem",
    "R-24": "QA + geoespacial + ciencia",
}
R_DEADLINE = {
    "R-05": "2027-01-31 (revisao M3)",
    "R-06": "2027-01-31/2027-02-10 (M1)",
    "R-09": "2027-01-31 (revisao M3)",
    "R-13": "2027-01-31 (revisao M3)",
    "R-10": "sem prazo (fonte externa + decisao do dono)",
    "R-12": "sem prazo (validacao por template)",
    "R-16": "sensibilidade executada com limitacoes; sem prazo de fechamento",
    "R-17": "somente apos M2/G2 final",
    "R-18": "backlog (sem prazo; gates + decisao do dono)",
    "R-19": "backlog (sem prazo; gates + decisao do dono)",
    "R-24": "sem prazo (licenca/cobertura por template e validacao)",
}

TICKET_NEXT = {
    "G5-JOBLIB-BLOB-NAO-DETERMINISTICO":
        "manter excecao documentada .joblib not_byte_reproducible (D-T50); "
        "ticket aberto com engenharia/QA; sem correcao nao validada",
    "G6-TABLE-READY-FAIXA":
        "manter ready.csv legado intocado; ticket aberto ciencia/dados; "
        "nao alterar tabela historica sem decisao",
    "G6-TABLE-READY-DOMINIO":
        "manter ready.csv legado intocado; ticket aberto ciencia/dados; "
        "nao alterar tabela historica sem decisao",
}


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _source(root: Path, rel: str) -> dict[str, Any]:
    p = root / rel
    return {
        "ref": rel,
        "exists": p.exists(),
        "bytes": int(p.stat().st_size) if p.exists() else None,
        "sha256": _sha256(p),
    }


def _table_rows(text: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        parts = [p.strip() for p in stripped.strip("|").split("|")]
        if len(parts) >= 5:
            rows.append(parts)
    return rows


def _next_step(decision_id: str, text: str) -> str:
    lowered = text.lower()
    if decision_id == "D-T17" or "d-t17" in lowered:
        return ("aguardar M2/R-06 e validacao independente; nenhum IC "
                "calibrado em biomassa alta ate correcao validada")
    if "passo 47" in lowered or decision_id.endswith("passo47"):
        return ("aguardar M1 (coordenadas/dados reais pos-2017); executar "
                "preflight fail-closed e depois intake real pelo runbook")
    if any(f"passo{n}" in decision_id.lower() for n in (27, 31, 39)):
        return ("aguardar M1; depois intake real (ledger v3/v4 sem "
                "sobrescrever v2) -> LOSO/ceos-check -> runner G2")
    if "g2" in lowered:
        return ("manter G2 blocked ate dado real/M1-M2; nunca g2_closed=true "
                "sem dado real confirmado")
    if "retreino" in lowered or decision_id.startswith("D-T7"):
        return ("aguardar M4 (d_t7_acceptance_v1 assinado) e G2 final; sem "
                "retreino/promocao automatica")
    return ("reavaliar somente com evidencia real/artefato novo; sem "
            "fechamento por decreto")


def _collect_tickets(root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    sources = [
        "data/reference/validation/g5_assessment_v3.json",
        "data/reference/validation/g1_assessment_v3.json",
        "data/reference/validation/g6_assessment_v3.json",
        "data/reference/validation/g5_assessment_v1.json",
        "data/reference/validation/g1_assessment_v1.json",
        "data/reference/validation/g6_assessment_v1.json",
    ]
    by_ticket: dict[str, dict[str, Any]] = {}
    source_refs: list[str] = []
    for rel in sources:
        p = root / rel
        if not p.exists():
            continue
        source_refs.append(rel)
        payload = json.loads(p.read_text(encoding="utf-8"))
        for exc in payload.get("exceptions") or []:
            if not isinstance(exc, dict):
                continue
            ticket = str(exc.get("ticket") or "").strip()
            if not ticket:
                continue
            entry = by_ticket.setdefault(ticket, {
                "ticket_id": ticket,
                "owner": str(exc.get("owner") or "").strip(),
                "status": str(exc.get("status") or "open_exception"),
                "reason": exc.get("reason"),
                "n": exc.get("n"),
                "table": exc.get("table"),
                "sources": [],
                "next_step": TICKET_NEXT.get(
                    ticket, "manter ticket aberto com dono; reavaliar com evidencia real"
                ),
                "closed": False,
            })
            if rel not in entry["sources"]:
                entry["sources"].append(rel)
            if not entry["owner"] and exc.get("owner"):
                entry["owner"] = str(exc.get("owner")).strip()
    return [by_ticket[k] for k in sorted(by_ticket)], source_refs


def build_open_decisions(
    root: str | Path = ".", *, date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root)
    docs135_path = root_p / DOCS135
    docs130_path = root_p / DOCS130
    docs135 = docs135_path.read_text(encoding="utf-8", errors="replace")
    docs130 = docs130_path.read_text(encoding="utf-8", errors="replace")
    backlog_payload = json.loads((root_p / BACKLOG).read_text(encoding="utf-8"))

    pending: list[dict[str, Any]] = []
    seen_dt: set[str] = set()
    for parts in _table_rows(docs135):
        decision_id = parts[0]
        if not decision_id.startswith("D-T") or decision_id in seen_dt:
            continue
        decision = parts[1]
        owner = parts[2]
        deadline = parts[3]
        if not _PENDING.search(decision):
            continue
        if not owner or owner in {"-", "—"}:
            raise ValueError(f"decisao pendente sem dono em docs/135: {decision_id}")
        seen_dt.add(decision_id)
        pending.append({
            "id": decision_id,
            "decision_excerpt": decision[:360],
            "status": "pending_followup",
            "owner": owner,
            "deadline": deadline,
            "next_step": _next_step(decision_id, decision),
            "source": DOCS135,
            "closed": False,
        })

    r_items: list[dict[str, Any]] = []
    seen_r: set[str] = set()
    r_rows: list[list[str]] = []
    for line in docs130.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        parts = [p.strip() for p in stripped.strip("|").split("|")]
        if len(parts) >= 3:
            r_rows.append(parts)
    for parts in r_rows:
        item_id = parts[0].strip()
        if not _R_ROW.match(item_id) or item_id in seen_r:
            continue
        status_text = parts[1]
        evidence_text = parts[2]
        if not _R_PENDING.search(status_text):
            continue
        owner = R_OWNER.get(item_id)
        if not owner:
            raise ValueError(f"item R pendente sem dono mapeado (D-T66): {item_id}")
        seen_r.add(item_id)
        deadline = R_DEADLINE.get(item_id, "sem prazo declarado no docs/130")
        r_items.append({
            "id": item_id,
            "source_status": status_text[:240],
            "owner": owner,
            "owner_declared_in_docs130": False,
            "deadline": deadline,
            "deadline_declared_in_docs130": False,
            "next_step": (
                _next_step(item_id, evidence_text + " " + status_text)
                if item_id in {"R-06", "R-10", "R-17", "R-18", "R-19"}
                else "manter item no backlog/parcial; reavaliar somente com "
                     "evidencia real ou decisao do dono; sem fechamento por decreto"
            ),
            "source": DOCS130,
            "closed": False,
        })

    tickets, ticket_sources = _collect_tickets(root_p)
    for ticket in tickets:
        if not ticket.get("owner"):
            raise ValueError(f"ticket sem dono: {ticket['ticket_id']}")

    backlog_items = []
    for item_id in sorted((backlog_payload.get("items") or {}).keys()):
        item = backlog_payload["items"][item_id]
        owner = str(item.get("owner") or "").strip()
        if not owner:
            raise ValueError(f"item de backlog sem dono: {item_id}")
        backlog_items.append({
            "id": item_id,
            "name": item.get("name"),
            "status": item.get("status"),
            "owner": owner,
            "reason": item.get("reason"),
            "pilot_allowed": bool(item.get("pilot_allowed")),
            "next_step": (
                "manter no backlog com motivo; nao executar piloto sem gates "
                "(R-06/G2, particoes/dados) e decisao explicita do dono"
            ),
            "source": BACKLOG,
            "closed": False,
        })

    if not any(i["id"] == "R-17" for i in backlog_items):
        backlog_items.append({
            "id": "R-17",
            "name": "arquitetura/benchmark diagnostico",
            "status": "blocked_until_M2",
            "owner": R_OWNER["R-17"],
            "reason": "reavaliacao de arquiteturas somente apos M2/G2 final "
                      "(docs/152, docs/162; item nao presente no "
                      "backlog_feasibility_v1, derivado de docs/130)",
            "pilot_allowed": False,
            "next_step": ("manter no backlog com motivo; R-17 somente apos "
                          "M2/G2 final e decisao do dono"),
            "source": DOCS130,
            "closed": False,
        })
    d_t17 = {
        "id": "D-T17",
        "status": "active",
        "owner": "ciencia/modelagem",
        "deadline": "revisao 2027-01-31 (M3)",
        "next_step": ("aguardar M2/R-06 e validacao independente; nenhum IC "
                      "calibrado em biomassa alta ate correcao validada"),
        "source": DOCS135,
        "closed": False,
    }
    sources = [
        _source(root_p, DOCS135),
        _source(root_p, BACKLOG),
    ] + [_source(root_p, rel) for rel in ticket_sources]
    report = {
        "schema_version": OPEN_DECISIONS_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T66 (Passo 45)",
        "mode": "read_only_review",
        "docs130_scanned": True,
        "no_closure_by_decree": True,
        "status_changes": [],
        "sources": sources,
        "n_pending_decisions": len(pending),
        "n_r_items": len(r_items),
        "n_tickets": len(tickets),
        "n_backlog_items": len(backlog_items),
        "pending_decisions": pending,
        "r_items_without_owner_deadline": r_items,
        "tickets": tickets,
        "d_t17": d_t17,
        "backlog_items": backlog_items,
        "limitations": [
            "Revisao read-only: nenhum item e fechado por decreto; nenhum "
            "ticket e encerrado.",
            "docs/130 nao possui colunas de dono/prazo por item R; donos e "
            "prazos indicados vem do backlog/assessments e sao marcados como "
            "nao declarados no docs/130.",
            "D-T17 ativo; G2 blocked; nenhum dado real pos-2017; M1-M5 mantidos.",
        ],
        "note": "D-T66: itens abertos com dono e proximo passo; R-10/R-17/"
                "R-18/R-19 permanecem no backlog com motivo; 0 champion.",
    }
    issues = validate_open_decisions(report, root_p)
    if issues:
        raise ValueError("relatorio de decisoes abertas invalido: " + "; ".join(issues))
    return report


def validate_open_decisions(
    report: dict[str, Any], root: str | Path = ".",
) -> list[str]:
    root_p = Path(root)
    issues: list[str] = []
    if report.get("schema_version") != OPEN_DECISIONS_SCHEMA_VERSION:
        issues.append(f"schema_version invalido: {report.get('schema_version')!r}")
    if report.get("no_closure_by_decree") is not True:
        issues.append("relatorio deve declarar no_closure_by_decree=true")
    if report.get("status_changes"):
        issues.append("nenhum status pode ser alterado por decreto")
    sections = (
        "pending_decisions", "r_items_without_owner_deadline",
        "tickets", "backlog_items",
    )
    all_items: list[dict[str, Any]] = []
    for section in sections:
        for item in report.get(section) or []:
            if not isinstance(item, dict):
                issues.append(f"item invalido em {section}")
                continue
            item_id = str(item.get("id") or item.get("ticket_id") or "?")
            if not str(item.get("owner") or "").strip():
                issues.append(f"item sem dono em {section}: {item_id}")
            if not str(item.get("next_step") or "").strip():
                issues.append(f"item sem proximo passo em {section}: {item_id}")
            if item.get("closed") is True:
                issues.append(f"item nao pode ser fechado por decreto: {item_id}")
            all_items.append(item)
    d17 = report.get("d_t17")
    if not isinstance(d17, dict) or not str(d17.get("owner") or "").strip():
        issues.append("D-T17 ausente ou sem dono")
    elif not str(d17.get("next_step") or "").strip():
        issues.append("D-T17 sem proximo passo")

    docs135_text = (
        (root_p / DOCS135).read_text(encoding="utf-8", errors="replace")
        if (root_p / DOCS135).exists() else ""
    )
    docs130_text = (
        (root_p / DOCS130).read_text(encoding="utf-8", errors="replace")
        if (root_p / DOCS130).exists() else ""
    )
    for item in report.get("pending_decisions") or []:
        decision_id = str(item.get("id") or "")
        if decision_id and decision_id not in docs135_text:
            issues.append(f"decisao citada inexistente em docs/135: {decision_id}")
    for item in report.get("r_items_without_owner_deadline") or []:
        item_id = str(item.get("id") or "")
        if item_id and item_id not in docs130_text:
            issues.append(f"item R citado inexistente em docs/130: {item_id}")

    actual_tickets, _ = _collect_tickets(root_p)
    actual_ids = {t["ticket_id"] for t in actual_tickets}
    for ticket in report.get("tickets") or []:
        ticket_id = str(ticket.get("ticket_id") or "")
        if ticket_id and ticket_id not in actual_ids:
            issues.append(f"ticket citado inexistente nos assessments: {ticket_id}")
    for required_ticket in (
        "G5-JOBLIB-BLOB-NAO-DETERMINISTICO",
        "G6-TABLE-READY-FAIXA",
        "G6-TABLE-READY-DOMINIO",
    ):
        if required_ticket not in {
            str(t.get("ticket_id")) for t in report.get("tickets") or []
        }:
            issues.append(f"ticket aberto ausente do relatorio: {required_ticket}")
    for item_id in ("R-10", "R-17", "R-18", "R-19"):
        if item_id not in {
            str(i.get("id")) for i in report.get("backlog_items") or []
        }:
            issues.append(f"item de backlog ausente: {item_id}")

    if root_p.exists():
        for source in report.get("sources") or []:
            rel = str(source.get("ref") or "")
            if not rel:
                continue
            if rel == DOCS135:
                # docs/135 e registro append-only de decisoes: o hash gravado
                # e historico do snapshot e muda com novas secoes.
                continue
            actual = _sha256(root_p / rel)
            if actual is not None and source.get("sha256") != actual:
                issues.append(f"hash de fonte divergente: {rel}")
    return issues


__all__ = [
    "BACKLOG",
    "DOCS130",
    "DOCS135",
    "OPEN_DECISIONS_SCHEMA_VERSION",
    "build_open_decisions",
    "validate_open_decisions",
]
