"""Model card experimental v2 com limitacoes acumuladas (D-T80, Passo 61).

Cria novo card (nunca sobrescreve cards v1/v2/reissue_v2) referenciando por
SHA-256 os artefatos de limitacao: R-16, R-24, D-T17, G2 blocked, G4
(799,20 ha sem suporte/13 classes), AOA 0,811, .joblib nao byte-reprodutivel,
dataset experimental. experimental=true, champion=false, sem approved_by,
mrv_ready=false; usos MRV/aceite/publicacao proibidos.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

MODEL_CARD_V2_SCHEMA_VERSION = "model_card_experimental_v2"
DEFAULT_PATH = "data/reference/model_card_experimental_v2.json"

EVIDENCE_PATHS = [
    "data/reference/validation/alometric_sensitivity_field_v1.json",
    "data/reference/validation/r24_divergence_v1.json",
    "data/reference/validation/g3_g4_diagnostics_v1.json",
    "data/reference/validation/g2_acceptance_current_v1.json",
    "data/reference/validation/r06_status_v1.json",
    "data/reference/validation/produto_c_paragominas_2018_v2_ibge_fitofisionomia.json",
    "data/reference/validation/reproducibility_drill_v2.json",
    "data/reference/validation/g5_assessment_v3.json",
    "data/reference/dataset_card_ready_r04_v3_v1.json",
    "data/processed/feature_store/biome/ready_r04_v3.csv",
    "data/reference/validation/ready_r04_v3.manifest.json",
    "data/reference/validation/master_traceability_index_v3.json",
    "data/reference/validation/g7_traceability_index_v6.json",
]


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _ref(root: Path, rel: str) -> dict[str, Any]:
    path = root / rel
    sha = _sha256(path)
    if sha is None:
        raise ValueError(f"artefato de limitacao ausente: {rel}")
    return {
        "path": rel,
        "sha256": sha,
        "bytes": int(path.stat().st_size),
    }


def build_model_card_v2(
    root: str | Path = ".", *, date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root)
    diag = json.loads(
        (root_p / "data/reference/validation/g3_g4_diagnostics_v1.json")
        .read_text(encoding="utf-8")
    )
    r24 = json.loads(
        (root_p / "data/reference/validation/r24_divergence_v1.json")
        .read_text(encoding="utf-8")
    )
    g2 = json.loads(
        (root_p / "data/reference/validation/g2_acceptance_current_v1.json")
        .read_text(encoding="utf-8")
    )
    aoa = float((diag.get("aoa_oof") or {}).get("overall", {}).get(
        "coverage_fraction"
    ))
    nonzero = (diag.get("unsupported_classes", {}).get("templates") or [{}])[0].get(
        "nonzero_rows"
    ) or []
    unsupported_ha = round(sum(float(x.get("area_ha") or 0.0) for x in nonzero), 2)
    n_classes_without = int(
        diag.get("unsupported_classes", {}).get("n_classes_without_observation") or 0
    )
    div0 = ((r24.get("templates") or [{}])[0].get("divergence") or {})
    evidence = {rel: _ref(root_p, rel) for rel in EVIDENCE_PATHS}
    limitations = [
        {
            "id": "R-16",
            "status": "executado_com_limitacoes",
            "statement": "Sensibilidade alometrica em AFEX 2021 e Maraca C4 e "
                         "diagnostica (nao validacao/acuracia); Chave 2014 e "
                         "Chave 2005 3-var bloqueadas sem altura total/WD; "
                         "IFN fora do escopo.",
            "evidence": [
                evidence["data/reference/validation/alometric_sensitivity_field_v1.json"],
            ],
        },
        {
            "id": "R-24",
            "status": "parcial",
            "statement": "Divergencia IBGE x substituto x MapBiomas no "
                         "template 5 km: TV area="
                         f"{div0.get('area_tv_distance')}, TV estoque="
                         f"{div0.get('stock_tv_distance')}, divergence_high="
                         f"{div0.get('divergence_high')}; IBGE oficial "
                         "mantido, substituto apenas fallback com aviso.",
            "evidence": [
                evidence["data/reference/validation/r24_divergence_v1.json"],
            ],
        },
        {
            "id": "D-T17",
            "status": "ativo",
            "statement": "D-T17 ativo: IC em biomassa alta sem cobertura "
                         "validada (cv_plus >=150 Mg/ha cobertura ~0,224, "
                         "largura ~205,6); nenhum IC de produto deve ser "
                         "apresentado como calibrado em biomassa alta.",
            "evidence": [
                evidence["data/reference/validation/g3_g4_diagnostics_v1.json"],
            ],
        },
        {
            "id": "G2",
            "status": str(g2.get("status") or "blocked"),
            "statement": "G2 blocked: 0 elegivel pos-2017; 0/30 por "
                         "bioma/estrato; temporal_not_evaluated; sem G2 "
                         "final/aceite.",
            "evidence": [
                evidence["data/reference/validation/g2_acceptance_current_v1.json"],
                evidence["data/reference/validation/r06_status_v1.json"],
            ],
        },
        {
            "id": "G4",
            "status": "parcial",
            "statement": f"G4 parcial: {unsupported_ha:.2f} ha sem suporte/"
                         f"sem calculo nos templates e {n_classes_without} "
                         "classes de vegetacao sem observacao no treino; AOA "
                         "apenas sinaliza.",
            "evidence": [
                evidence["data/reference/validation/g3_g4_diagnostics_v1.json"],
                evidence["data/reference/validation/produto_c_paragominas_2018_v2_ibge_fitofisionomia.json"],
            ],
        },
        {
            "id": "AOA",
            "status": "signal_only",
            "statement": f"AOA OOF real = {aoa:.3f} (cobertura de features; "
                         "nao e taxa de erro calibrada nem garantia de "
                         "acuracia).",
            "evidence": [
                evidence["data/reference/validation/g3_g4_diagnostics_v1.json"],
            ],
        },
        {
            "id": "G5-JOBLIB",
            "status": "not_byte_reproducible",
            "statement": "Blob .joblib nao e byte-reproducible (0/11); "
                         "excecao documentada com ticket "
                         "G5-JOBLIB-BLOB-NAO-DETERMINISTICO (dono engenharia/QA); "
                         "reprodutibilidade = record_hash + hashes de "
                         "dados/features + lock.",
            "evidence": [
                evidence["data/reference/validation/reproducibility_drill_v2.json"],
                evidence["data/reference/validation/g5_assessment_v3.json"],
            ],
        },
        {
            "id": "DATASET",
            "status": "experimental_not_mrv",
            "statement": "Dataset ready_r04_v3 e experimental (599 linhas, "
                         "142 colunas; 590 IFN_SFB + 9 MARACA_PPBIO), de "
                         "treino interno sob gates; nao e produto MRV.",
            "evidence": [
                evidence["data/reference/dataset_card_ready_r04_v3_v1.json"],
                evidence["data/processed/feature_store/biome/ready_r04_v3.csv"],
                evidence["data/reference/validation/ready_r04_v3.manifest.json"],
            ],
        },
        {
            "id": "G7",
            "status": "parcial",
            "statement": "G7 parcial (indice mestre v3 e G7 v6; auditoria "
                         "externa/G2 final pendentes); G2 blocked bloqueia "
                         "promocao/MRV.",
            "evidence": [
                evidence["data/reference/validation/master_traceability_index_v3.json"],
                evidence["data/reference/validation/g7_traceability_index_v6.json"],
            ],
        },
    ]
    card = {
        "schema_version": MODEL_CARD_V2_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T80 (Passo 61)",
        "model_status": "experimental_sem_champion",
        "experimental": True,
        "champion": False,
        "mrv_ready": False,
        "product_mrv": False,
        "g2_closed": False,
        "supersedes_note": "novo card experimental v2; model_card_v1/"
                           "model_card_v2/reissue_v2 preservados sem alteracao",
        "scope": {
            "target": "AGB acima do solo (Mg/ha e Mg)",
            "domain": "classes de vegetacao MapBiomas Colecao 11 (ADR-0038); "
                      "nao vegetacao fora",
            "resolution": "30 m oficial; 1 km experimental/diagnostico",
        },
        "limitations": limitations,
        "uses_permitted": [
            "pesquisa/diagnostico experimental read-only sob gates",
            "verificacao interna e comparacao com baseline em protocolo",
        ],
        "uses_prohibited": [
            "produto MRV / REDD+ / carbono",
            "aceite G2/G3/G4 ou publicacao como mapa validado",
            "promocao sem G2 final + gate R-02 + decisao do dono",
            "retreino sem d_t7_acceptance_v1 assinado (M4)",
            "uso de GEDI/LiDAR como feature ou prior em inferencia",
        ],
        "evidence": evidence,
        "evidence_hashes": {k: v["sha256"] for k, v in evidence.items()},
        "no_approval": True,
        "no_acceptance_number": True,
        "note": "D-T80: card experimental v2 com limitacoes acumuladas; "
                "approved_by ausente e mrv_ready=false por politica; nenhum "
                "status de portao alterado; 0 champion.",
    }
    issues = verify_model_card_v2(card, root_p)
    if issues:
        raise ValueError("model_card_experimental_v2 invalido: " + "; ".join(issues))
    return card


def verify_model_card_v2(card: dict[str, Any], root: str | Path = ".") -> list[str]:
    root_p = Path(root)
    issues: list[str] = []
    if card.get("schema_version") != MODEL_CARD_V2_SCHEMA_VERSION:
        issues.append(f"schema_version invalido: {card.get('schema_version')!r}")
    if card.get("experimental") is not True:
        issues.append("experimental deve ser true")
    if card.get("champion") is not False:
        issues.append("champion deve ser false")
    if card.get("mrv_ready") is True:
        issues.append("mrv_ready=true proibido")
    if card.get("mrv_ready") is not False:
        issues.append("mrv_ready deve ser false")
    if card.get("product_mrv") is True or card.get("g2_closed") is True:
        issues.append("card nao pode declarar product_mrv/g2_closed=true")
    if "approved_by" in card:
        issues.append("approved_by proibido no card experimental")
    for key, value in card.items():
        if key == "approved_by":
            issues.append("approved_by proibido no card experimental")
        if key == "mrv_ready" and value is True:
            issues.append("mrv_ready=true proibido")
    evidence = dict(card.get("evidence") or {})
    hashes = dict(card.get("evidence_hashes") or {})
    for rel, info in evidence.items():
        path = root_p / rel
        actual = _sha256(path)
        if actual is None:
            issues.append(f"artefato citado ausente: {rel}")
            continue
        if info.get("sha256") != actual:
            issues.append(f"hash divergente no artefato citado: {rel}")
        if hashes.get(rel) != actual:
            issues.append(f"evidence_hashes divergente: {rel}")
    required_ids = {"R-16", "R-24", "D-T17", "G2", "G4", "AOA",
                    "G5-JOBLIB", "DATASET", "G7"}
    ids = {str(l.get("id")) for l in card.get("limitations") or []}
    for needed in sorted(required_ids - ids):
        issues.append(f"limitacao obrigatoria ausente: {needed}")
    for lim in card.get("limitations") or []:
        for ev in lim.get("evidence") or []:
            rel = str(ev.get("path") or "")
            actual = _sha256(root_p / rel) if rel else None
            if actual is not None and actual != ev.get("sha256"):
                issues.append(f"hash de evidencia de limitacao divergente: {rel}")
    return issues


__all__ = [
    "DEFAULT_PATH",
    "EVIDENCE_PATHS",
    "MODEL_CARD_V2_SCHEMA_VERSION",
    "build_model_card_v2",
    "verify_model_card_v2",
]
