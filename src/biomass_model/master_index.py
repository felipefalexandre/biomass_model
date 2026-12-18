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
MASTER_INDEX_V2_SCHEMA_VERSION = "master_traceability_index_v2"
MASTER_INDEX_V3_SCHEMA_VERSION = "master_traceability_index_v3"
MASTER_INDEX_V4_SCHEMA_VERSION = "master_traceability_index_v4"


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


def latest_master_index_path(root: str | Path = ".") -> Path | None:
    """Retorna o indice mestre de maior versao existente (v2 > v1)."""
    base = Path(root) / "data" / "reference" / "validation"
    candidates = list(base.glob("master_traceability_index_v*.json"))
    if not candidates:
        return None

    def _version(path: Path) -> int:
        stem = path.stem
        try:
            return int(stem.rsplit("_v", 1)[1])
        except (IndexError, ValueError):
            return 0

    return max(candidates, key=_version)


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
    version: int = 1,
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
    if version >= 2:
        new_v2_files = [
            "data/reference/dataset_card_ready_r04_v3_v1.json",
            "data/reference/validation/coords_preflight_v1.json",
            "tools/ci_local.py",
            "src/biomass_model/ci_policy.py",
            "tests/test_ci_local.py",
            "docs/169_docs_index_consolidation.md",
        ]
        assessment_map = {
            "G0": "g0_assessment_v3.json",
            "G1": "g1_assessment_v3.json",
            "G3": "g3_assessment_v3.json",
            "G4": "g4_assessment_v3.json",
            "G5": "g5_assessment_v3.json",
            "G6": "g6_assessment_v3.json",
            "G7": "g7_assessment_v3.json",
        }
        for entry in entries:
            gate = str(entry.get("id"))
            if gate in assessment_map:
                v3_rel = (
                    "data/reference/validation/" + assessment_map[gate]
                )
                entry["status"] = _status(v3_rel)
                entry["evidence"] = [evidence(root_p, v3_rel)] + list(
                    entry.get("evidence") or []
                ) + [evidence(root_p, rel) for rel in new_v2_files]
                entry["docs"] = sorted(set(
                    list(entry.get("docs") or [])
                    + ["docs/166", "docs/167", "docs/168", "docs/169",
                       "docs/170"]
                ))
            elif gate == "G2":
                entry["docs"] = sorted(set(
                    list(entry.get("docs") or [])
                    + ["docs/166", "docs/167", "docs/168", "docs/169",
                       "docs/170", "docs/171"]
                ))
                entry["evidence"] = list(entry.get("evidence") or []) + [
                    evidence(root_p, rel) for rel in new_v2_files
                ]
            elif gate in {"R-16", "R-24", "R-06", "R-13/R-09", "D-T7",
                          "D-T17", "R-10", "R-18", "R-19", "R-17"}:
                entry["docs"] = sorted(set(
                    list(entry.get("docs") or []) + ["docs/170", "docs/171"]
                ))
        _add("D-T61", "decision", "executed",
             ["tools/ci_local.py", "src/biomass_model/ci_policy.py",
              "tests/test_ci_local.py"],
             ["docs/166", "docs/170"], owner="QA + engenharia",
             notes="CI somente leitura via runner local (fallback D-T61b sem "
                   "GHA/workflow); sem escrita em data/reference, sem rede, "
                   "sem git push; junit em data/processed")
        _add("ready_r04_v3", "dataset", "experimental_not_mrv",
             ["data/reference/dataset_card_ready_r04_v3_v1.json",
              "data/processed/feature_store/biome/ready_r04_v3.csv",
              "data/reference/validation/ready_r04_v3.manifest.json"],
             ["docs/167", "docs/170"], owner="ciencia/dados + QA",
             blocker="dataset experimental de treino; nao e produto MRV; "
                     "G2 blocked; D-T17 ativo; 0 champion",
             notes="599 linhas/142 colunas; 590 IFN_SFB + 9 MARACA_PPBIO")
        _add("D-T62", "decision", "executed",
             ["data/reference/dataset_card_ready_r04_v3_v1.json",
              "src/biomass_model/dataset_card.py",
              "tools/build_dataset_card.py",
              "tests/test_dataset_card.py"],
             ["docs/167", "docs/170"], owner="ciencia/dados + QA",
             notes="dataset card experimental de ready_r04_v3; 599 linhas/142 "
                   "colunas; verify_dataset_card falha em hash divergente")
        _add("D-T63", "validator", "read_only_fixture_not_real_data",
             ["data/reference/validation/coords_preflight_v1.json",
              "src/biomass_model/validation/coordinates_preflight.py",
              "tools/coords_preflight.py"],
             ["docs/168", "docs/170"], owner="geoespacial + ciencia/dados",
             blocker="M1 pendente: nenhum dado real pos-2017; preflight "
                     "executado apenas com fixture (ready_for_intake=false); "
                     "nunca grava ledger nem g2_closed=true")
        _add("D-T64", "decision", "executed",
             ["docs/169_docs_index_consolidation.md",
              "src/biomass_model/docs_index.py", "tools/build_docs_index.py",
              "README.md"],
             ["docs/169", "docs/170"], owner="engenharia + documentacao",
             notes="indice de navegacao cobre todos os docs/NNN; historico "
                   "preservado sem renumeracao; docs/130 com adendo")
        _add("D-T65", "decision", "executed",
             ["data/reference/validation/g0_assessment_v3.json",
              "data/reference/validation/g1_assessment_v3.json",
              "data/reference/validation/g3_assessment_v3.json",
              "data/reference/validation/g4_assessment_v3.json",
              "data/reference/validation/g5_assessment_v3.json",
              "data/reference/validation/g6_assessment_v3.json",
              "data/reference/validation/g7_assessment_v3.json"],
             ["docs/170"], owner="QA + ciencia",
             notes="7 assessments v3; status mantidos; evidencia nova CI/"
                   "dataset card/preflight/docs index com sha256; nenhuma "
                   "mudanca de status sem evidencia passa no validator")
        _add("D-T66", "decision", "reviewed_open_items",
             ["data/reference/validation/open_decisions_v1.json",
              "src/biomass_model/open_decisions.py",
              "tools/open_decisions_review.py"],
             ["docs/171", "docs/170"], owner="QA + ciencia",
             blocker="R-10/R-17/R-18/R-19 permanecem no backlog com motivo; "
                     "tickets G5-JOBLIB e G6-TABLE-READY-* abertos; D-T17 ativo",
             notes="63 decisoes P pendentes, 11 itens R sem dono/prazo no "
                   "docs/130 com dono indicado, 3 tickets, 4 backlog; nenhum "
                   "item fechado por decreto")
        _add("D-T67", "decision", "executed",
             ["tools/build_master_index.py",
              "tools/build_g7_traceability_index.py"],
             ["docs/172", "docs/170"], owner="QA + engenharia + ciencia",
             notes="indice mestre v2 e G7 v5 pos-commit idempotente; G7 "
                   "permanece parcial; auditoria externa e G2 final pendentes")
        for dt_id, status, doc in (
            ("D-T7-passo40", "deferred", "docs/166"),
            ("D-T7-passo41", "deferred", "docs/167"),
            ("D-T7-passo42", "deferred", "docs/168"),
            ("D-T7-passo43", "deferred", "docs/169"),
            ("D-T7-passo44", "deferred", "docs/170"),
            ("D-T7-passo45", "deferred", "docs/171"),
            ("D-T7-passo46", "deferred", "docs/172"),
            ("D-T7-passo47", "blocked_by_M1", "docs/174"),
        ):
            _add(dt_id, "decision", status, [],
                 [doc, "docs/135"], owner="dono do produto + ciencia",
                 blocker="retreino adiado/sem dado real; G2 blocked; "
                         "0 champion")
        if version == 2:
            return {
                "schema_version": MASTER_INDEX_V2_SCHEMA_VERSION,
                "date": date,
                "ticket": "D-T67 (Passo 46)",
                "rule": "hashes calculados dos arquivos versionados; sem "
                        "digitacao manual; status honestos; nenhum champion/MRV "
                        "completo",
                "n_entries": len(entries),
                "entries": entries,
                "note": "Indice mestre v2 inclui CI, dataset card, preflight, "
                        "docs/169, assessments v3, open_decisions e D-T61..D-T67; "
                        "preserva v1 3a558061; G7 v5 cobre este arquivo; G7 "
                        "permanece parcial.",
            }
        # ---- versao 3 (D-T74, Passo 54) ----
        new_v3_files = [
            "data/reference/validation/open_decisions_v2.json",
            "data/reference/validation/g7_assessment_v4.json",
            "data/reference/validation/gate_closure_gaps_v1.json",
            "data/reference/validation/data_integrity_monitor_v1.json",
            "data/reference/validation/dependency_audit_v1.json",
            "src/biomass_model/decision_triage.py",
            "tools/triage_open_decisions.py",
            "src/biomass_model/pre_commit_hook.py",
            "tools/pre_commit_check.py",
            "src/biomass_model/m1_playbook_drill.py",
            "tools/m1_playbook_drill.py",
            "src/biomass_model/gate_gaps.py",
            "tools/gate_closure_gaps.py",
            "src/biomass_model/integrity_monitor.py",
            "tools/integrity_monitor.py",
            "src/biomass_model/dependency_audit.py",
            "tools/dependency_audit.py",
        ]
        for entry in entries:
            if entry.get("id") in {"G0", "G1", "G2", "G3", "G4", "G5", "G6",
                                   "G7", "R-16", "R-24", "R-06", "R-13/R-09",
                                   "D-T7", "D-T17", "R-17"}:
                entry["evidence"] = list(entry.get("evidence") or []) + [
                    evidence(root_p, rel) for rel in new_v3_files
                ]
                entry["docs"] = sorted(set(
                    list(entry.get("docs") or [])
                    + [f"docs/{n}" for n in range(175, 183)]
                ))
        _add("D-T68", "decision", "executed",
             ["data/reference/validation/open_decisions_v2.json",
              "src/biomass_model/decision_triage.py",
              "tools/triage_open_decisions.py",
              "tests/test_open_decisions_v2.py"],
             ["docs/175", "docs/181"], owner="ciencia/dados + QA",
             notes="triagem das 63 decisoes de open_decisions_v1: 14 "
                   "documentais fechadas com closed_by+evidence_sha256; "
                   "cientificas/externas mantidas com dono/prazo; CVE-SCAN "
                   "externo; D-T17 nao fechado")
        _add("D-T69", "decision", "executed",
             ["tools/pre_commit_check.py", "src/biomass_model/pre_commit_hook.py",
              "tests/test_pre_commit_hook.py"],
             ["docs/176", "docs/181"], owner="engenharia + QA",
             notes="hook local opcional rapido (<1 min) fail-closed; instalacao "
                   "nunca sobrescreve hook existente; ci_local nao alterado no "
                   "Passo 49")
        _add("D-T70", "decision", "executed_fixture_only",
             ["src/biomass_model/m1_playbook_drill.py",
              "tools/m1_playbook_drill.py",
              "tests/test_m1_playbook_drill.py"],
             ["docs/177", "docs/181"], owner="engenharia + ciencia/modelagem",
             blocker="M1 real continua bloqueado; drill apenas em tmp_path "
                     "com prefixo drill_ e limpeza automatica",
             notes="preflight fixture -> intake -> ledger v3 fixture -> LOSO/"
                   "runner G2 -> dossie fixture -> status R-06 fixture; nada "
                   "em data/reference; ledger real intocado")
        _add("D-T71", "decision", "executed_planning_only",
             ["data/reference/validation/gate_closure_gaps_v1.json",
              "src/biomass_model/gate_gaps.py",
              "tools/gate_closure_gaps.py",
              "tests/test_gate_closure_gaps.py"],
             ["docs/178", "docs/181"], owner="QA + ciencia",
             notes="8 gaps para G0/G2/G3/G4/G7 com criterio/evidence_required/"
                   "dono/dependencia/prazo; G1/G5/G6 manutencao; nenhum status "
                   "alterado; assessments v3 intocados")
        _add("D-T72", "decision", "executed",
             ["data/reference/validation/data_integrity_monitor_v1.json",
              "src/biomass_model/integrity_monitor.py",
              "tools/integrity_monitor.py",
              "tests/test_integrity_monitor.py"],
             ["docs/179", "docs/181"], owner="engenharia + QA",
             notes="monitor read-only de hashes/card/rasters/registry; "
                   "no_change_no_new_status; stage opcional --with-integrity "
                   "sem alterar os 7 stages existentes")
        _add("D-T73", "decision", "executed",
             ["data/reference/validation/dependency_audit_v1.json",
              "src/biomass_model/dependency_audit.py",
              "tools/dependency_audit.py",
              "tests/test_dependency_audit.py"],
             ["docs/180", "docs/181"], owner="engenharia + QA",
             notes="auditoria offline de imports/lock; lock 374e369f intocado; "
                   "sem rede/instalacao; CVE-SCAN permanece externo")
        _add("D-T74", "decision", "executed",
             ["tools/build_master_index.py",
              "tools/build_g7_traceability_index.py"],
             ["docs/181", "docs/182"], owner="QA + engenharia + ciencia",
             notes="indice mestre v3 + G7 v6 pos-commit idempotentes; "
                   "g7_assessment_v4 com nota e G7 parcial; v1/v2 preservados")
        for dt_id, status, doc in (
            ("D-T7-passo48", "deferred", "docs/175"),
            ("D-T7-passo49", "deferred", "docs/176"),
            ("D-T7-passo50", "deferred", "docs/177"),
            ("D-T7-passo51", "deferred", "docs/178"),
            ("D-T7-passo52", "deferred", "docs/179"),
            ("D-T7-passo53", "deferred", "docs/180"),
            ("D-T7-passo54", "deferred", "docs/181"),
            ("D-T7-passo55", "blocked_by_M1", "docs/183"),
        ):
            _add(dt_id, "decision", status, [],
                 [doc, "docs/135"], owner="dono do produto + ciencia",
                 blocker="retreino adiado/sem dado real; G2 blocked; "
                         "0 champion")
        if version == 3:
            return {
                "schema_version": MASTER_INDEX_V3_SCHEMA_VERSION,
                "date": date,
                "ticket": "D-T74 (Passo 54)",
                "rule": "hashes calculados dos arquivos versionados; sem "
                        "digitacao manual; status honestos; nenhum champion/MRV "
                        "completo",
                "n_entries": len(entries),
                "entries": entries,
                "note": "Indice mestre v3 inclui open_decisions_v2, hook, drill, "
                        "gaps, monitor de integridade, auditoria de dependencias, "
                        "g7_assessment_v4 e D-T68..D-T74; preserva v1 3a558061 e "
                        "v2 f4a7e0a0 (snapshot historico); G7 v6 cobre este "
                        "arquivo; G7 permanece parcial.",
            }
        # ---- versao 4 (D-T82, Passo 63) ----
        new_v4_files = [
            "data/reference/validation/rebuild_drill_v1.json",
            "data/reference/validation/coverage_baseline_v1.json",
            "data/reference/validation/backlog_feasibility_v2.json",
            "data/reference/validation/health_check_v1.json",
            "data/reference/validation/master_traceability_snapshots_v1.json",
            "data/reference/model_card_experimental_v2.json",
            "data/reference/validation/m1_data_request_packet_v1.json",
            "data/reference/validation/operational_runbook_v2.json",
            "src/biomass_model/rebuild_drill.py",
            "tools/rebuild_drill.py",
            "src/biomass_model/coverage_baseline.py",
            "tools/coverage_baseline.py",
            "src/biomass_model/backlog_feasibility_deep.py",
            "tools/backlog_feasibility_deep.py",
            "src/biomass_model/health_check.py",
            "tools/health_check.py",
            "src/biomass_model/master_snapshots.py",
            "tools/build_master_snapshots.py",
            "src/biomass_model/model_card_v2.py",
            "tools/build_model_card_v2.py",
            "src/biomass_model/m1_request_packet.py",
            "tools/build_m1_request_packet.py",
        ]
        for entry in entries:
            if entry.get("id") in {
                "G0", "G1", "G2", "G3", "G4", "G5", "G6", "G7", "R-16",
                "R-24", "R-06", "R-13/R-09", "D-T7", "D-T17", "R-17",
                "R-10", "R-18", "R-19",
            }:
                entry["evidence"] = list(entry.get("evidence") or []) + [
                    evidence(root_p, rel) for rel in new_v4_files
                ]
                entry["docs"] = sorted(set(
                    list(entry.get("docs") or [])
                    + [f"docs/{n}" for n in range(184, 193)]
                ))
        _add("D-T75", "decision", "executed_with_documented_divergence",
             ["data/reference/validation/rebuild_drill_v1.json",
              "src/biomass_model/rebuild_drill.py",
              "tools/rebuild_drill.py", "tests/test_rebuild_drill.py"],
             ["docs/184", "docs/191"], owner="engenharia + QA",
             notes="rebuild em tmp: 5 derivados byte-identicos, ready_r04_v3 "
                   "rebuild_not_available (30 CSVs sao exports congelados), "
                   "7 assessments v3 divergentes por evolucao de fontes apos "
                   "o commit (hash_diff registrado; historicos nao sobrescritos)")
        _add("D-T76", "decision", "executed",
             ["data/reference/validation/coverage_baseline_v1.json",
              "src/biomass_model/coverage_baseline.py",
              "tools/coverage_baseline.py",
              "tests/test_coverage_baseline.py"],
             ["docs/185", "docs/191"], owner="engenharia + QA",
             notes="coverage.py ausente: fallback declarado honesto "
                   "(modulos/linhas/testes por arquivo); guarda de nao-"
                   "regressao em modulos criticos; stage opcional "
                   "--with-coverage sem alterar stages default")
        _add("D-T77", "decision", "executed",
             ["data/reference/validation/backlog_feasibility_v2.json",
              "src/biomass_model/backlog_feasibility_deep.py",
              "tools/backlog_feasibility_deep.py",
              "tests/test_backlog_feasibility_deep.py"],
             ["docs/186", "docs/191"], owner="ciencia/dados + engenharia",
             blocker="R-18/R-19 permanecem blocked (sits/embeddings/cubos "
                     "ausentes/unknown; M2/decisao do dono); nenhum piloto",
             notes="probe offline R/Rscript disponiveis; sits ausente; sem "
                   "credenciais MapBiomas/SITS; torch/transformers ausentes; "
                   "open_decisions_v3 nao criado (classe externa nao mudou)")
        _add("D-T78", "decision", "executed",
             ["data/reference/validation/health_check_v1.json",
              "data/reference/validation/operational_runbook_v2.json",
              "src/biomass_model/health_check.py",
              "tools/health_check.py",
              "tests/test_health_check.py"],
             ["docs/187", "docs/191"], owner="engenharia + QA",
             notes="health_check unico (11 checks, default sem pytest "
                   "completo, --full opcional, sem rede); runbook v2 com "
                   "cadencia e previous_version v1 3e51c4f1 preservado; "
                   "--verify verde")
        _add("D-T79", "decision", "executed",
             ["data/reference/validation/master_traceability_snapshots_v1.json",
              "src/biomass_model/master_snapshots.py",
              "tools/build_master_snapshots.py",
              "tests/test_master_snapshots.py"],
             ["docs/188", "docs/191"], owner="QA + engenharia",
             notes="mapa de snapshots marca v1 3a558061/v2 f4a7e0a0 como "
                   "historical_not_reverified superseded_by v3; nenhum "
                   "versionado regravado; guarda aceita historico declarado "
                   "e falha para JSON novo fora de ambos")
        _add("D-T80", "decision", "executed",
             ["data/reference/model_card_experimental_v2.json",
              "src/biomass_model/model_card_v2.py",
              "tools/build_model_card_v2.py",
              "tests/test_model_card_experimental_v2.py"],
             ["docs/189", "docs/191"], owner="ciencia/modelagem + QA",
             notes="model card experimental v2 com limitacoes R-16/R-24/"
                   "D-T17/G2/G4/AOA/G5 joblib/dataset/G7; experimental, "
                   "champion=false, sem approved_by, mrv_ready=false; cards "
                   "anteriores preservados; nenhum status de portao alterado")
        _add("D-T81", "decision", "executed",
             ["data/reference/validation/m1_data_request_packet_v1.json",
              "src/biomass_model/m1_request_packet.py",
              "tools/build_m1_request_packet.py",
              "tests/test_m1_request_packet.py"],
             ["docs/190", "docs/191"], owner="ciencia/dados + engenharia",
             notes="pacote M1 draft_not_sent; sent_at=null; g2_closed=false; "
                   "follow_up.not_sent preservado em r06_contact_packets_v2 "
                   "(eba6db5d); sem contato disparado")
        _add("D-T82", "decision", "executed",
             ["tools/build_master_index.py",
              "tools/build_g7_traceability_index.py"],
             ["docs/191", "docs/192"], owner="QA + engenharia + ciencia",
             notes="indice mestre v4 + snapshots v2 + G7 v7 pos-commit "
                   "idempotentes; g7_assessment_v5 com nota e G7 parcial; "
                   "v1-v3 preservados")
        for dt_id, status, doc in (
            ("D-T7-passo56", "deferred", "docs/184"),
            ("D-T7-passo57", "deferred", "docs/185"),
            ("D-T7-passo58", "deferred", "docs/186"),
            ("D-T7-passo59", "deferred", "docs/187"),
            ("D-T7-passo60", "deferred", "docs/188"),
            ("D-T7-passo61", "deferred", "docs/189"),
            ("D-T7-passo62", "deferred", "docs/190"),
            ("D-T7-passo63", "deferred", "docs/191"),
            ("D-T7-passo64", "blocked_by_M1", "docs/193"),
        ):
            _add(dt_id, "decision", status, [],
                 [doc, "docs/135"], owner="dono do produto + ciencia",
                 blocker="retreino adiado/sem dado real; G2 blocked; "
                         "0 champion")
        return {
            "schema_version": MASTER_INDEX_V4_SCHEMA_VERSION,
            "date": date,
            "ticket": "D-T82 (Passo 63)",
            "rule": "hashes calculados dos arquivos versionados; sem "
                    "digitacao manual; status honestos; nenhum champion/MRV "
                    "completo",
            "n_entries": len(entries),
            "entries": entries,
            "note": "Indice mestre v4 inclui rebuild drill, coverage baseline, "
                    "backlog feasibility v2, health check, snapshots v1, model "
                    "card experimental v2, pacote M1, runbook v2 e "
                    "D-T75..D-T82; preserva v1-v3 (snapshots historicos em "
                    "master_traceability_snapshots_v2); G7 v7 cobre este "
                    "arquivo; G7 permanece parcial.",
        }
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
    "MASTER_INDEX_V2_SCHEMA_VERSION",
    "MASTER_INDEX_V3_SCHEMA_VERSION",
    "MASTER_INDEX_V4_SCHEMA_VERSION",
    "build_master_index",
    "evidence",
    "latest_master_index_path",
    "verify_master_index",
]
