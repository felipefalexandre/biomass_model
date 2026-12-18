"""Passo 21/22 — indice versionado de rastreabilidade G7 (D-T41/D-T44).

Indexa SHA-256 dos JSONs de ``data/reference/validation/`` e
``data/manifests/`` (exceto o proprio indice e os relatorios de auditoria
gerados), hashes canonicos (registry/reissue/ready) e documentos/ADRs/model
cards exigidos. Na versao 2, os 1.383 manifests de camadas e as 7 validacoes
antigas sem mencao em docs sao marcados como legado congelado
(``legacy=true``/``frozen=true``), sem reprocessamento. Nao altera nenhum
artefato indexado.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

REF = Path("data/reference/validation")

CANONICAL = [
    ("registry", "data/reference/model_registry/registry.json"),
    ("reissue_v1", "data/reference/model_registry/reissue_v1.json"),
    ("reissue_v2", "data/reference/model_registry/reissue_v2.json"),
    ("ready_r04_v3_csv", "data/processed/feature_store/biome/ready_r04_v3.csv"),
    ("ready_r04_v3_manifest",
     "data/processed/feature_store/biome/ready_r04_v3.manifest.json"),
]

_REQUIRED_V1 = [
    ("adr_readme", "ADR/README.md"),
    ("adr", "ADR/0027-hierarquia-referencia.md"),
    ("adr", "ADR/0028-produto-poligono.md"),
    ("adr", "ADR/0030-resolucao-30m-oficial.md"),
    ("adr", "ADR/0032-ingestao-canonica-inventarios.md"),
    ("adr", "ADR/0033-champion-challenger.md"),
    ("adr", "ADR/0037-chuva-merge-era5-demais-variaveis.md"),
    ("adr", "ADR/0038-regra-temporal-vegetacao-agb-total.md"),
    ("doc", "docs/130_development_unblock_roadmap.md"),
    ("doc", "docs/135_decisions_p_passo10.md"),
    ("doc", "docs/146_passo20_qa_sweep_retry_r06_drill.md"),
]
REQUIRED_DOCUMENTS_V1 = list(_REQUIRED_V1)
REQUIRED_DOCUMENTS_V2 = [
    *_REQUIRED_V1,
    ("doc", "docs/147_passo21_g6_triage_qa_tables_r06_intake_g7_audit.md"),
    ("doc", "docs/148_passo22_g6_findings_g7_legacy_r06_packets.md"),
]
REQUIRED_DOCUMENTS_V3 = [
    *REQUIRED_DOCUMENTS_V2,
    ("doc", "docs/149_passo23_g6_assessment_gates_g0_g7.md"),
    ("doc", "docs/150_passo24_r06_monitoring_retry.md"),
    ("doc", "docs/151_passo25_produto_c_templates_decision.md"),
    ("doc", "docs/152_passo26_r13_r09_dossier_d_t7_milestones.md"),
    ("doc", "docs/153_passo27_bloqueio_lote23_27_verificacao.md"),
    ("doc", "docs/154_passo28_g5_environment_lock_drill_v2.md"),
    ("doc", "docs/155_passo29_gate_assessments_g7_v3.md"),
    ("doc", "docs/156_passo32_backlog_feasibility_r18_r19_r10.md"),
    ("doc", "docs/157_passo30_r06_status_report.md"),
    ("doc", "docs/158_passo31_bloqueio_lote28_32_verificacao.md"),
]
REQUIRED_DOCUMENTS_V4 = [
    *REQUIRED_DOCUMENTS_V3,
    ("doc", "docs/159_passo33_process_guards.md"),
    ("doc", "docs/160_passo34_35_sensibilidade_alometrica_r24_divergencia.md"),
    ("doc", "docs/161_passo36_g3_g4_diagnosticos_sem_aceite.md"),
    ("doc", "docs/162_passo37_master_index_g7_v4.md"),
    ("doc", "docs/163_passo38_runbook_operacional.md"),
    ("doc", "docs/164_passo39_bloqueio_contingente.md"),
    ("doc", "docs/165_lote33_39_verificacao.md"),
]
REQUIRED_DOCUMENTS_V5 = [
    *REQUIRED_DOCUMENTS_V4,
    ("doc", "docs/166_passo40_ci_automacao_minima.md"),
    ("doc", "docs/167_passo41_dataset_card_ready_r04_v3.md"),
    ("doc", "docs/168_passo42_preflight_coordenadas.md"),
    ("doc", "docs/169_docs_index_consolidation.md"),
    ("doc", "docs/170_passo44_assessments_v3.md"),
    ("doc", "docs/171_passo45_open_decisions.md"),
    ("doc", "docs/172_passo46_master_index_v2_g7_v5.md"),
    ("doc", "docs/173_lote40_47_verificacao.md"),
    ("doc", "docs/174_passo47_bloqueio_contingente.md"),
]
REQUIRED_DOCUMENTS_V6 = [
    *REQUIRED_DOCUMENTS_V5,
    ("doc", "docs/175_passo48_triagem_open_decisions_v2.md"),
    ("doc", "docs/176_passo49_hook_pre_commit.md"),
    ("doc", "docs/177_passo50_drill_m1_fixture.md"),
    ("doc", "docs/178_passo51_gate_closure_gaps.md"),
    ("doc", "docs/179_passo52_integridade_monitor.md"),
    ("doc", "docs/180_passo53_dependency_audit.md"),
    ("doc", "docs/181_passo54_master_index_v3_g7_v6.md"),
    ("doc", "docs/182_lote48_55_verificacao.md"),
    ("doc", "docs/183_passo55_bloqueio_contingente.md"),
]
REQUIRED_DOCUMENTS_V7 = [
    *REQUIRED_DOCUMENTS_V6,
    ("doc", "docs/184_passo56_rebuild_drill.md"),
    ("doc", "docs/185_passo57_coverage_baseline.md"),
    ("doc", "docs/186_passo58_backlog_feasibility_v2.md"),
    ("doc", "docs/187_passo59_health_check_runbook_v2.md"),
    ("doc", "docs/188_passo60_master_snapshots.md"),
    ("doc", "docs/189_passo61_model_card_experimental_v2.md"),
    ("doc", "docs/190_passo62_m1_request_packet.md"),
    ("doc", "docs/191_passo63_master_index_v4_g7_v7.md"),
    ("doc", "docs/192_lote56_64_verificacao.md"),
    ("doc", "docs/193_passo64_bloqueio_contingente.md"),
]

MODEL_CARDS = [
    "data/reference/validation/model_card_produto_c_paragominas_2018_v1.json",
    "data/reference/validation/model_card_produto_c_paragominas_2018_v2.json",
    "data/reference/validation/model_card_reissue_v2.json",
]

EXCLUDED_V1 = [
    "data/reference/validation/g7_traceability_index_v1.json",
    "data/reference/validation/g7_traceability_v1.json",
]
EXCLUDED_V2 = [
    "data/reference/validation/g7_traceability_index_v1.json",
    "data/reference/validation/g7_traceability_index_v2.json",
    "data/reference/validation/g7_traceability_v1.json",
    "data/reference/validation/g7_traceability_v2.json",
]
EXCLUDED_V3 = [
    "data/reference/validation/g7_traceability_index_v1.json",
    "data/reference/validation/g7_traceability_index_v2.json",
    "data/reference/validation/g7_traceability_index_v3.json",
    "data/reference/validation/g7_traceability_v1.json",
    "data/reference/validation/g7_traceability_v2.json",
    "data/reference/validation/g7_traceability_v3.json",
]
EXCLUDED_V4 = [
    "data/reference/validation/g7_traceability_index_v1.json",
    "data/reference/validation/g7_traceability_index_v2.json",
    "data/reference/validation/g7_traceability_index_v3.json",
    "data/reference/validation/g7_traceability_index_v4.json",
    "data/reference/validation/g7_traceability_v1.json",
    "data/reference/validation/g7_traceability_v2.json",
    "data/reference/validation/g7_traceability_v3.json",
    "data/reference/validation/g7_traceability_v4.json",
]
EXCLUDED_V5 = [
    "data/reference/validation/g7_traceability_index_v1.json",
    "data/reference/validation/g7_traceability_index_v2.json",
    "data/reference/validation/g7_traceability_index_v3.json",
    "data/reference/validation/g7_traceability_index_v4.json",
    "data/reference/validation/g7_traceability_index_v5.json",
    "data/reference/validation/g7_traceability_v1.json",
    "data/reference/validation/g7_traceability_v2.json",
    "data/reference/validation/g7_traceability_v3.json",
    "data/reference/validation/g7_traceability_v4.json",
    "data/reference/validation/g7_traceability_v5.json",
]
EXCLUDED_V6 = [
    *EXCLUDED_V5,
    "data/reference/validation/g7_traceability_index_v6.json",
    "data/reference/validation/g7_traceability_v6.json",
]
EXCLUDED_V7 = [
    *EXCLUDED_V6,
    "data/reference/validation/g7_traceability_index_v7.json",
    "data/reference/validation/g7_traceability_v7.json",
]

NON_LEGACY_REFERENCE_V5 = {
    "data/reference/dataset_card_ready_r04_v3_v1.json",
}
NON_LEGACY_REFERENCE_V7 = NON_LEGACY_REFERENCE_V5 | {
    "data/reference/model_card_experimental_v2.json",
}

LEGACY_VALIDATION = {
    "data/reference/validation/frozen_pre2017_manifest.json",
    "data/reference/validation/frozen_pre2017_proximity_summary.json",
    "data/reference/validation/landsat_evaluation_summary.json",
    "data/reference/validation/landsat_train_manifest.json",
    "data/reference/validation/ornl_inventory_audit.json",
    "data/reference/validation/rainfor_audit.json",
    "data/reference/validation/validation_proximity_summary.json",
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--version", type=int, choices=(1, 2, 3, 4, 5, 6, 7),
                        default=2)
    parser.add_argument("--out", default=None)
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--docs", default="docs")
    args = parser.parse_args(argv)
    root = Path(args.root)
    version = int(args.version)
    out_rel = args.out or (
        REF / f"g7_traceability_index_v{version}.json"
    ).as_posix()
    excluded = {
        1: EXCLUDED_V1, 2: EXCLUDED_V2, 3: EXCLUDED_V3, 4: EXCLUDED_V4,
        5: EXCLUDED_V5, 6: EXCLUDED_V6, 7: EXCLUDED_V7,
    }[version]
    required_spec = {
        1: REQUIRED_DOCUMENTS_V1, 2: REQUIRED_DOCUMENTS_V2,
        3: REQUIRED_DOCUMENTS_V3, 4: REQUIRED_DOCUMENTS_V4,
        5: REQUIRED_DOCUMENTS_V5, 6: REQUIRED_DOCUMENTS_V6,
        7: REQUIRED_DOCUMENTS_V7,
    }[version]
    docs_texts = {
        p.relative_to(root).as_posix(): p.read_text(encoding="utf-8", errors="replace")
        for p in sorted((root / args.docs).glob("*.md"))
    }

    def documented_in(sha: str) -> list[str]:
        prefix = sha[:8]
        return [rel for rel, text in docs_texts.items() if prefix in text]

    excluded_set = {Path(x).as_posix() for x in excluded}
    canonical_spec = list(CANONICAL)
    if version >= 3:
        canonical_spec.append(
            ("environment_lock_v1", "data/reference/environment_lock_v1.json")
        )
    canonical_paths = {Path(rel).as_posix() for _, rel in canonical_spec}
    patterns = ["data/reference/validation/*.json", "data/manifests/*.json"]
    if version >= 4:
        patterns = ["data/reference/**/*.json", "data/manifests/*.json"]
    artifacts = []
    seen_artifact_paths: set[str] = set()
    for pattern in patterns:
        for p in sorted(root.glob(pattern)):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if rel in excluded_set or rel in canonical_paths:
                continue
            if rel in seen_artifact_paths:
                continue
            seen_artifact_paths.add(rel)
            sha = _sha256(p)
            doc_refs = documented_in(sha)
            legacy = False
            legacy_category = None
            if version >= 2:
                if rel.startswith("data/manifests/") and not doc_refs:
                    legacy = True
                    legacy_category = "legacy_manifest_feature_store"
                elif rel in LEGACY_VALIDATION:
                    legacy = True
                    legacy_category = "legacy_validation"
                elif (
                    version >= 4
                    and rel.startswith("data/reference/")
                    and not rel.startswith("data/reference/validation/")
                    and not (
                        version >= 5 and rel in (
                            NON_LEGACY_REFERENCE_V7 if version >= 7
                            else NON_LEGACY_REFERENCE_V5
                        )
                    )
                ):
                    legacy = True
                    parent = Path(rel).parent.name or "reference"
                    legacy_category = f"legacy_reference_{parent}"
            entry = {
                "path": rel,
                "sha256": sha,
                "bytes": int(p.stat().st_size),
                "documented_in": doc_refs,
                "legacy": bool(legacy),
                "frozen": bool(legacy),
                "legacy_category": legacy_category,
            }
            artifacts.append(entry)
    canonical = []
    for role, rel in canonical_spec:
        p = root / rel
        if not p.exists():
            raise FileNotFoundError(f"canonical ausente: {rel}")
        sha = _sha256(p)
        canonical.append({
            "role": role, "path": rel, "sha256": sha,
            "bytes": int(p.stat().st_size),
            "documented_in": documented_in(sha),
        })
    required_documents = []
    for kind, rel in required_spec:
        p = root / rel
        required_documents.append({
            "path": rel, "kind": kind, "exists": p.exists(),
        })
    model_cards = []
    for rel in MODEL_CARDS:
        p = root / rel
        model_cards.append({
            "path": rel, "exists": p.exists(),
            "sha256": _sha256(p) if p.exists() else None,
        })
    n_legacy = int(sum(1 for a in artifacts if a.get("legacy")))
    schema_by_version = {
        1: "g7_traceability_index_v1",
        2: "g7_traceability_index_v2",
        3: "g7_traceability_index_v3",
        4: "g7_traceability_index_v4",
        5: "g7_traceability_index_v5",
        6: "g7_traceability_index_v6",
        7: "g7_traceability_index_v7",
    }
    ticket_by_version = {
        1: "G7/D-T41 (Passo 21)",
        2: "G7/D-T44 (Passo 22)",
        3: "G7/D-T44/D-T51 (Passo 29)",
        4: "G7/D-T44/D-T59 (Passo 37)",
        5: "G7/D-T44/D-T67 (Passo 46)",
        6: "G7/D-T44/D-T74 (Passo 54)",
        7: "G7/D-T44/D-T82 (Passo 63)",
    }
    index = {
        "schema_version": schema_by_version[version],
        "date": args.date,
        "ticket": ticket_by_version[version],
        "scope": "JSONs de data/reference/validation/ + data/manifests/; "
                 "hashes canonicos registry/reissue_v1/reissue_v2/ready_r04_v3; "
                 "ADRs/docs/model cards/changelog",
        "exclude_self": bool(version >= 2),
        "documented_policy": "documented_in lista docs/*.md que contem o prefixo "
                             "de 8 hex do SHA-256; nao-legado sem mencao e "
                             "inventariado como undocumented (informativo)",
        "n_artifacts": len(artifacts),
        "n_legacy_artifacts": n_legacy,
        "artifacts": artifacts,
        "canonical_artifacts": canonical,
        "required_documents": required_documents,
        "model_cards": model_cards,
        "excluded": excluded,
    }
    if version >= 2:
        index["legacy_policy"] = (
            "1.383 manifests de camadas do feature store e 7 validacoes antigas "
            "sao legado congelado: indexados com legacy=true/frozen=true e "
            "conferidos por hash, sem exigir mencao em docs e sem reprocessamento; "
            "o indice exclui a si proprio e aos indices/relatorios de auditoria "
            "gerados para evitar auto-referencia; G7 permanece parcial"
        )
    out = root / out_rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "out": out_rel,
        "sha256": _sha256(out),
        "schema_version": index["schema_version"],
        "n_artifacts": len(artifacts),
        "n_legacy_artifacts": n_legacy,
        "n_documented": int(sum(1 for a in artifacts if a["documented_in"])),
        "n_canonical": len(canonical),
        "n_required_documents": len(required_documents),
        "required_documents_missing": [
            d["path"] for d in required_documents if not d["exists"]
        ],
        "model_cards_missing": [c["path"] for c in model_cards if not c["exists"]],
        "excluded": excluded,
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
