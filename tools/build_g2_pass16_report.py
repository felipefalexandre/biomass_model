"""Passo 16 — relatório consolidado de aquisição R-06 e decisão G2 (draft).

Consolida a aquisição/ingestão de I22 (Beltrán-Alemán 2021), o bloqueio
formal das demais fontes prioritárias, a lacuna D-T25 e a decisão de manter
``g2_closed=false``. Não promove modelo nem altera registry/dados históricos.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

REF = Path("data/reference/validation")
OUT = REF / "g2_pass16_report_v1.json"


def _sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    coverage = json.loads((REF / "g2_draft_coverage_v1.json").read_text(encoding="utf-8"))
    ingest = json.loads(
        (REF / "beltran_aleman_2021_ingest_v1.json").read_text(encoding="utf-8")
    )
    draft = json.loads((REF / "g2_draft_v1.json").read_text(encoding="utf-8"))

    files = {
        name: {
            "path": (REF / name).as_posix(),
            "sha256": _sha256(REF / name),
        }
        for name in (
            "g2_draft_v1.json",
            "g2_loso_v1.json",
            "g2_source_checklist_v1.json",
            "g2_draft_coverage_v1.json",
            "beltran_aleman_2021_source_checklist_v1.json",
            "beltran_aleman_2021_ingest_v1.json",
            "beltran_aleman_2021_observations_v1.csv",
        )
    }

    blocks = [
        {"source_id": "I19", "source": "ForestPlots_network",
         "status": "bloqueado_acesso_por_registro",
         "what_is_missing": "registro/login ForestPlots.net e aceite de termos "
                            "(CC-BY-SA; ex. 10.5521/forestplots.net/2025_3); "
                            "inclui metadados/coords de PSM-01/02/03 e outras parcelas",
         "owner": "ciencia/dados", "deadline": "2027-01-31",
         "action": "solicitar registro; baixar pacotes/metadados e deduplicar "
                   "contra IFN/RAINFOR/PLOS/Maraca"},
        {"source_id": "I22", "source": "BeltranAleman2021",
         "status": "ingerido_parcial_sem_coordenadas",
         "what_is_missing": "coordenadas lat/lon das parcelas PSM-01/02/03 ausentes "
                            "no deposito Mendeley; apenas 3 parcelas; PSM-03 0.192 ha; "
                            "altura medida em 341/722",
         "owner": "ciencia/dados", "deadline": "2027-01-31",
         "action": "obter coords oficiais via ForestPlots (PSM-01/02/03) ou autores; "
                   "sem coords nao elegivel D-T25; usar como evidencia de equacao/"
                   "alometria (tree_reproducible=true, 3 parcelas)",
         "evidence": files["beltran_aleman_2021_ingest_v1.json"]},
        {"source_id": "I23", "source": "ForestGEO_Manaus",
         "status": "bloqueado_acesso_registro",
         "what_is_missing": "acesso/registro ForestGEO; dados nao baixados; "
                            "1 parcela = 1 sitio (limite de independencia)",
         "owner": "ciencia/dados", "deadline": "2027-01-31",
         "action": "solicitar acesso e baixar metadados/dados"},
        {"source_id": "I10", "source": "MARACA_CENSO_ARVORE",
         "status": "bloqueado_ingerivel_para_G2",
         "what_is_missing": "sem altura e sem especie/WD por arvore; mesmo sitio de "
                            "I08 MARACA_PPBIO (holdout interno; nao usar como validacao "
                            "externa); exige decisao de alometria/imputacao",
         "owner": "ciencia/modelagem", "deadline": "2027-02-10",
         "action": "manter como auditoria alometrica/sensibilidade, nao como G2"},
        {"source_id": "I07", "source": "RAINFOR",
         "status": "bloqueado_metadados",
         "what_is_missing": "area, altura, WD, especie, condicao e data ausentes; "
                            "coords ~556 m; sem AGB/ha (T3)",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "action": "obter metadados completos ou manter apenas AGB total"},
        {"source_id": "I16", "source": "Zimbres2021",
         "status": "bloqueado_dados_plot_level_nao_publicados",
         "what_is_missing": "dados plot-level nao publicados",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "action": "solicitar aos autores dados com area/altura/WD/coords"},
        {"source_id": "I17", "source": "Costa2021",
         "status": "bloqueado_dados_nao_baixados",
         "what_is_missing": "dados plot-level nao baixados; coords/WD a verificar",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "action": "baixar e triar CEOS por parcela"},
        {"source_id": "I18", "source": "Sano2020",
         "status": "bloqueado_dados_nao_baixados",
         "what_is_missing": "dados plot-level nao baixados; area/coords/WD a verificar",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "action": "baixar (Cerrado, n=15) e triar; insuficiente sozinho para >=30"},
        {"source_id": "I20", "source": "Cunha2021_AFEX",
         "status": "bloqueado_dados_nao_baixados",
         "what_is_missing": "dados plot-level nao baixados; altura/WD ausentes; "
                            "documentar fertilizacao",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "action": "baixar e documentar controle de fertilizacao"},
        {"source_id": "I21", "source": "GEO_TREES",
         "status": "bloqueado_acesso_login",
         "what_is_missing": "acesso por login; dados nao baixados",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "action": "solicitar acesso e baixar parcela-a-parcela"},
    ]

    payload = {
        "schema_version": "g2_pass16_report_v1",
        "date": "2026-12-17",
        "ticket": "R-06/R-07 (Passo 16)",
        "decision_docs": "docs/135 §10 (D-T24, D-T25, D-T26, D-T27)",
        "files": files,
        "acquisition": {
            "new_source": {
                "source_id": "I22",
                "source": "BeltranAleman2021",
                "status": "adquirido_ingerido_auditado",
                "doi": ingest["doi"],
                "license": ingest["license"],
                "raw_sha256": ingest["raw_file"]["sha256"],
                "raw_sha256_matches_mendeley": ingest["raw_file"]["sha256_matches_mendeley"],
                "tree_reproducible": ingest["tree_reproducible"],
                "n_plots": ingest["summary"]["n_plots"],
                "n_records": ingest["summary"]["n_records"],
                "n_valid": ingest["summary"]["n_valid"],
                "agb_mg_ha_by_plot": {
                    r["plot_id"]: r["agb_mg_ha"] for r in ingest["summary"]["plots"]
                },
                "coordinates_available": False,
                "ceos_levels": ingest["ceos_check"]["by_level"],
                "g2_eligible_D_T25": False,
                "g2_eligibility_reason": "sem coordenadas de parcela; 3 parcelas; "
                                         "nao atinge >=30 independentes pos-2017 "
                                         "por bioma/estrato",
            },
            "blocks": blocks,
        },
        "g2_draft_coverage": {
            "primary_kept_by_level": coverage["breakdown"]["primary_kept"]["by_level"],
            "primary_kept_by_source": {
                k: {"n": v["n"], "by_level": v["by_level"],
                    "failed_criteria": {c: n for c, n in v["failed_criteria"].items() if n}}
                for k, v in coverage["breakdown"]["by_source_primary_kept"].items()
            },
            "post2017_independent_eligible": coverage["g2_gap_project_criterion"][
                "post2017_independent_eligible"
            ],
            "gaps": coverage["g2_gap_project_criterion"]["gaps"],
        },
        "g2_decision": {
            "draft_to_final": "manter_draft",
            "status": "draft",
            "g2_closed": False,
            "promotion_eligible": False,
            "criteria_not_met": [
                "D-T25: 0 parcelas independentes pos-2017 elegiveis (I22 sem coords e "
                "apenas 3 parcelas; fontes pos-2017 bloqueadas por acesso/registro)",
                "D-T25: >=30 parcelas independentes por bioma/estrato nao atingido; "
                "referencia condicional pre-2017 (Amazonia 54, Cerrado 27) nao conta",
                "g2_draft_v1 ja registrava g2_closed=false; nenhuma fonte nova "
                "elegivel nesta janela",
            ],
            "unchanged": {
                "draft_file": files["g2_draft_v1.json"],
                "loso_file": files["g2_loso_v1.json"],
                "checklist_file": files["g2_source_checklist_v1.json"],
                "draft_status": draft["status"],
                "draft_g2_closed": draft["g2_closed"],
            },
        },
        "r13_r09_decision": {
            "decision": "D-T27: permanecem parciais/pendentes",
            "owner": "ciencia/modelagem",
            "deadline": "2027-01-31",
            "reason": "sem G2 final/D-T25; I22 adquirido mas sem coords/3 parcelas; "
                      "D-T17 ativo (nenhum IC de produto como calibrado em biomassa alta)",
        },
        "registry_untouched": True,
        "champion": False,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": OUT.as_posix(),
        "sha256": _sha256(OUT),
        "new_source": payload["acquisition"]["new_source"],
        "g2_decision": payload["g2_decision"]["draft_to_final"],
        "n_blocks": len(blocks),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
