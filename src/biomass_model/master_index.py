"""Indice mestre de rastreabilidade (D-T59, Passo 37).

Reune, a partir dos artefatos versionados, R-item/D-T/gate -> status ->
evidencia (arquivo+sha256) -> docs -> bloqueio/dono/prazo. Os hashes sao
sempre calculados dos arquivos (sem digitacao manual). Verificador:
- confere hash de toda evidencia referenciada;
- confere que o indice G7 mais recente cobre todos os JSONs de
  data/reference/ e data/manifests/ (mesma guarda do Passo 33c).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .process_guards import check_g7_coverage, latest_g7_index_path

MASTER_INDEX_SCHEMA_VERSION = "master_traceability_index_v1"


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def evidence(root: str | Path, rel: str) -> dict[str, Any]:
    root_p = Path(root)
    path = root_p / rel
    return {
        "path": rel.replace("\\", "/"),
        "exists": path.exists() and path.is_file(),
        "bytes": int(path.stat().st_size) if path.exists() else None,
        "sha256": _sha256(path),
    }


def verify_master_index(index: dict[str, Any], root: str | Path) -> list[str]:
    root_p = Path(root)
    issues: list[str] = []
    for entry in index.get("entries", []):
        for ev in entry.get("evidence", []):
            rel = str(ev.get("path") or "")
            if not rel:
                issues.append(f"entrada {entry.get('id')}: evidencia sem path")
                continue
            path = root_p / rel
            actual = _sha256(path)
            expected = ev.get("sha256")
            if not path.exists():
                issues.append(f"entrada {entry.get('id')}: evidencia ausente {rel}")
            elif expected and actual != expected:
                issues.append(
                    f"entrada {entry.get('id')}: hash divergente em {rel} "
                    f"(esperado {str(expected)[:8]}…, atual {str(actual)[:8]}…)"
                )
    index_path = latest_g7_index_path(root_p)
    if index_path is None:
        issues.append("indice G7 ausente para guarda de cobertura")
    else:
        issues.extend(check_g7_coverage(root_p, index_path))
    return issues


def build_master_index(
    root: str | Path = ".",
    *,
    date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root)

    def _load(rel: str) -> dict:
        return json.loads((root_p / rel).read_text(encoding="utf-8"))

    def _status(rel: str) -> str:
        return str(_load(rel).get("status"))

    entries: list[dict[str, Any]] = []

    def _add(entry_id: str, kind: str, status: str, evidence_rels: list[str],
             docs: list[str], *, owner: str | None = None,
             deadline: str | None = None, blocker: str | None = None,
             notes: str | None = None) -> None:
        entries.append({
            "id": entry_id,
            "kind": kind,
            "status": status,
            "owner": owner,
            "deadline": deadline,
            "blocker": blocker,
            "docs": docs,
            "evidence": [evidence(root_p, rel) for rel in evidence_rels],
            "notes": notes,
        })

    # Gates G0-G7 (G2 e G6 tem artefatos proprios; G3/G4/G7 usam v2 com nota)
    _add("G0", "gate", _status("data/reference/validation/g0_assessment_v1.json"),
         ["data/reference/validation/g0_assessment_v1.json",
          "data/reference/validation/model_card_produto_c_paragominas_2018_v2.json",
          "data/reference/validation/model_card_reissue_v2.json"],
         ["docs/145", "docs/149", "docs/155", "docs/162"],
         owner="dono do produto + ciencia",
         blocker="cards experimentais; MRV completo exige G2/G3/G4")
    _add("G1", "gate", _status("data/reference/validation/g1_assessment_v1.json"),
         ["data/reference/validation/g1_assessment_v1.json",
          "data/reference/validation/g6_ready_table_findings_v1.json",
          "data/processed/feature_store/biome/ready_r04_v3.csv"],
         ["docs/155", "docs/162"], owner="ciencia/dados",
         notes="fechado com excecoes legadas (ready.csv lenhoso intocado)")
    g2 = _load("data/reference/validation/g2_acceptance_current_v1.json")
    _add("G2", "gate", str(g2.get("status")),
         ["data/reference/validation/g2_acceptance_current_v1.json",
          "data/reference/validation/r13_r09_dossier_v1.json"],
         ["docs/145", "docs/149", "docs/152", "docs/162"],
         owner="ciencia/modelagem", deadline="2027-01-31/2027-02-10 (M1)",
         blocker="0 elegivel pos-2017 por bioma/estrato; temporal_not_evaluated; "
                 "promocao exige G2 final")
    _add("G3", "gate", _status("data/reference/validation/g3_assessment_v2.json"),
         ["data/reference/validation/g3_assessment_v2.json",
          "data/reference/validation/g3_g4_diagnostics_v1.json",
          "data/reference/validation/r09_conformal_aoa_v1.json"],
         ["docs/155", "docs/161", "docs/162"],
         owner="ciencia/modelagem", blocker="D-T17 ativo; R-09/R-13 bloqueados")
    _add("G4", "gate", _status("data/reference/validation/g4_assessment_v2.json"),
         ["data/reference/validation/g4_assessment_v2.json",
          "data/reference/validation/g3_g4_diagnostics_v1.json",
          "data/reference/validation/r24_divergence_v1.json"],
         ["docs/155", "docs/160", "docs/161", "docs/162"],
         owner="geoespacial + ciencia/modelagem",
         blocker="AOA nao calibrada; 13 classes sem suporte/observacao; "
                 "2 templates IBGE")
    _add("G5", "gate", _status("data/reference/validation/g5_assessment_v1.json"),
         ["data/reference/validation/g5_assessment_v1.json",
          "data/reference/validation/reproducibility_drill_v2.json",
          "data/reference/environment_lock_v1.json"],
         ["docs/154", "docs/155", "docs/162"], owner="engenharia/QA",
         notes="fechado com excecao documentada .joblib not_byte_reproducible")
    _add("G6", "gate", _status("data/reference/validation/g6_assessment_v1.json"),
         ["data/reference/validation/g6_assessment_v1.json",
          "data/reference/validation/g6_ready_table_findings_v1.json",
          "data/reference/validation/qa_raster_sweep_v1.json",
          "data/reference/validation/qa_table_sweep_v1.json"],
         ["docs/147", "docs/148", "docs/149", "docs/162"],
         owner="QA + ciencia/dados",
         notes="excecoes legadas com dono/ticket; ready.csv intocado")
    _add("G7", "gate", _status("data/reference/validation/g7_assessment_v2.json"),
         ["data/reference/validation/g7_assessment_v2.json",
          "data/reference/validation/g7_traceability_index_v3.json",
          "data/reference/validation/g7_traceability_v3.json"],
         ["docs/155", "docs/162"], owner="QA + ciencia",
         blocker="G7 parcial: promocao/auditoria justificada so com G2 final; "
                 "auditoria externa pendente")

    # Itens / fontes / documentos
    _add("R-16", "item", "executado_com_limitacoes",
         ["data/reference/validation/alometric_sensitivity_field_v1.json",
          "data/reference/equacoes_alometricas.csv",
          "src/biomass_model/allometry/protocol.py"],
         ["docs/160", "docs/162"], owner="ciencia/modelagem + dados",
         notes="sensibilidade diagnostica AFEX/Maraca; nao e validacao/acuracia; "
               "3var/Chave2014 bloqueadas sem altura total")
    _add("R-24", "item", "parcial",
         ["data/reference/validation/r24_divergence_v1.json",
          "data/reference/validation/r24_ibge_fitofisionomia_v1.json",
          "data/reference/validation/r24_ibge_par2018_map42_v1.json",
          "data/reference/validation/produto_c_paragominas_2018_v2_ibge_fitofisionomia.json"],
         ["docs/160", "docs/162"], owner="QA + geoespacial + ciencia",
         blocker="IBGE oficial mantido; substituto fallback com aviso; R-24 "
                 "parcial (licenca/cobertura por template; nao fechar por decreto)")
    r06 = _load("data/reference/validation/r06_status_v1.json")
    _add("R-06", "item", str(r06.get("status")),
         ["data/reference/validation/r06_status_v1.json",
          "data/reference/validation/r06_block_ledger_v2.json",
          "data/reference/validation/r06_contact_packets_v2.json",
          "data/reference/validation/g2_acceptance_current_v1.json"],
         ["docs/157", "docs/164", "docs/162"],
         owner="ciencia/dados", deadline="2027-01-31/2027-02-10 (M1)",
         blocker="sem coordenadas/dados reais pos-2017; retry so em data nova")
    _add("R-13/R-09", "item", _status("data/reference/validation/r13_r09_dossier_v1.json"),
         ["data/reference/validation/r13_r09_dossier_v1.json",
          "data/reference/validation/r13_r09_acceptance_protocol_v1.json",
          "data/reference/validation/g2_acceptance_current_v1.json"],
         ["docs/152", "docs/161", "docs/162"], owner="ciencia/modelagem",
         blocker="M2/M3 bloqueados; nenhum numero de aceitacao; D-T17 ativo")
    feasibility = _load("data/reference/validation/backlog_feasibility_v1.json")
    for item_id in ("R-10", "R-18", "R-19"):
        item = (feasibility.get("items") or {}).get(item_id, {})
        _add(item_id, "item", str(item.get("status")),
             ["data/reference/validation/backlog_feasibility_v1.json"],
             ["docs/156", "docs/162"], owner=item.get("owner"),
             blocker=item.get("reason"),
             notes="backlog exploratorio; nenhum piloto/treino/registry")
    _add("D-T7", "decision", "deferred_blocked_milestones",
         ["data/reference/validation/r13_r09_dossier_v1.json",
          "data/reference/validation/g2_acceptance_current_v1.json",
          "data/reference/validation/r06_status_v1.json"],
         ["docs/152", "docs/164", "docs/162"], owner="dono do produto + ciencia",
         blocker="M1-M3 bloqueados; M4/M5 nao iniciados; sem d_t7_acceptance_v1")
    _add("D-T17", "decision", "active",
         ["data/reference/validation/r09_conformal_aoa_v1.json",
          "data/reference/validation/g3_g4_diagnostics_v1.json"],
         ["docs/155", "docs/161", "docs/162"], owner="ciencia/modelagem",
         blocker="IC90 Maraca 0.333 em biomassa alta sem correcao validada")
    _add("R-17", "item", "blocked_until_M2",
         ["data/reference/validation/architecture_benchmark_v1.json"],
         ["docs/140", "docs/152", "docs/162"], owner="ciencia/modelagem",
         blocker="reavaliacao de arquiteturas somente apos M2/G2 final")
    for dt_id, doc in (
        ("D-T55", "docs/159"), ("D-T56", "docs/160"), ("D-T57", "docs/160"),
        ("D-T58", "docs/161"), ("D-T59", "docs/162"), ("D-T60", "docs/163"),
    ):
        _add(dt_id, "decision", "executed", [], [doc, "docs/135", "docs/162"],
             owner="QA + ciencia + engenharia")
    return {
        "schema_version": MASTER_INDEX_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T59 (Passo 37)",
        "rule": "hashes calculados dos arquivos versionados; sem digitacao manual; "
                "status honestos; nenhum champion/MRV completo",
        "n_entries": len(entries),
        "entries": entries,
        "note": "Indice mestre R-item/D-T/gate -> status -> evidencia -> docs -> "
                "bloqueio/dono/prazo; G7 v4 cobre este arquivo e os demais "
                "artefatos do lote; G7 permanece parcial.",
    }


__all__ = [
    "MASTER_INDEX_SCHEMA_VERSION",
    "build_master_index",
    "evidence",
    "verify_master_index",
]
