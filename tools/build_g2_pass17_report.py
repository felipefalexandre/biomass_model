"""Passo 17 — consolida lacuna D-T25, aquisição I20 AFEX, bloqueios e decisões.

Gera ``data/reference/validation/g2_pass17_report_v1.json`` com:
- quantificação da lacuna D-T25 por bioma/estrato (vagas faltantes, fontes que
  podem fechar cada vaga, por que condicionais pré-2017 não contam);
- nova fonte pós-2017 I20 AFEX adquirida/ingerida (sem coords/altura; não
  elegível D-T25) e confirmação do bloqueio reaberto I22 (sem coords, 3
  parcelas, PSM-03 0.192 ha, altura 341/676);
- pedido formal de coordenadas PSM-01/02/03 (ForestPlots/autores) e AFEX;
- decisão G2 mantido draft (`g2_closed=false`) e R-13/R-09 parciais (D-T30);
- referência ao teste pareado R-12/D-T26 (resultado em fitofisionomia_paired_v1).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

REF = Path("data/reference/validation")
OUT = REF / "g2_pass17_report_v1.json"


def _sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    coverage = json.loads(
        (REF / "g2_draft_coverage_v1.json").read_text(encoding="utf-8")
    )
    ingest_afex = json.loads(
        (REF / "afex_2021_ingest_v1.json").read_text(encoding="utf-8")
    )
    ingest_i22 = json.loads(
        (REF / "beltran_aleman_2021_ingest_v1.json").read_text(encoding="utf-8")
    )
    paired = json.loads(
        (REF / "fitofisionomia_paired_v1.json").read_text(encoding="utf-8")
    )

    artifact_names = [
        "g2_draft_coverage_v1.json",
        "beltran_aleman_2021_source_checklist_v1.json",
        "beltran_aleman_2021_ingest_v1.json",
        "beltran_aleman_2021_observations_v1.csv",
        "afex_2021_source_checklist_v1.json",
        "afex_2021_ingest_v1.json",
        "afex_2021_observations_v1.csv",
        "fitofisionomia_paired_v1.json",
        "g2_pass17_report_v1.json",
    ]
    artifacts = {}
    for name in artifact_names:
        path = REF / name
        artifacts[name] = {
            "path": path.as_posix(),
            "sha256": _sha256(path) if path != OUT else None,
        }

    coverage_primary = coverage["breakdown"]["primary_kept"]
    by_source_primary = coverage["breakdown"]["by_source_primary_kept"]
    gap_by_biome = {
        "Amazônia": {
            "required_independent_post2017": 30,
            "eligible_post2017": 37,
            "missing_to_close": 0,
            "eligible_post2017_count_verified": 0,
            "conditional_pre2017_reference": 54,
            "conditional_pre2017_by_source": {
                "CEDA_MANAUS": 23, "ORNL_MODERN_FN2015": 31,
            },
            "why_conditional_does_not_count": (
                "D-T25: somente parcelas independentes pos-2017 contam; CEDA (2014) "
                "e FN (2015) sao pre-2017 e condicionais (CEDA sem equacao detalhada; "
                "FN ponto/subparcela 0,025 ha sem poligono; fontes congeladas "
                "explicitamente excluidas pelo criterio do projeto)"
            ),
            "candidate_sources_for_vacancies": [
                {"source_id": "I19", "source": "ForestPlots_network",
                 "status": "bloqueado_acesso_por_registro",
                 "capacity_note": "rede Amazonia (inclui PSM-01/02/03 e outras "
                                  "parcelas); nº elegivel pos-2017 a confirmar apos "
                                  "registro; fonte principal para fechar as vagas",
                 "can_close_vacancies": True},
                {"source_id": "I20", "source": "Cunha2021_AFEX",
                 "status": "ingerido_parcial_sem_coordenadas",
                 "capacity_note": "32 parcelas 0,25 ha (4 blocos x 8 tratamentos); "
                                  "sem coords hoje; mesmo com coords exige decisao "
                                  "sobre desenho de fertilizacao/controle n=4 e "
                                  "pseudorreplicacao em um sitio; nao contabilizado",
                 "can_close_vacancies": False},
                {"source_id": "I22", "source": "BeltranAleman2021",
                 "status": "ingerido_parcial_sem_coordenadas",
                 "capacity_note": "3 parcelas (PSM-01/02/03); se coords liberadas, "
                                  "apenas PSM-01 (0,530 ha) e PSM-02 (0,334 ha) "
                                  "passam area >=0,25 ha; PSM-03 (0,192 ha) falha "
                                  "criterion_area -> capacidade maxima 2 parcelas",
                 "can_close_vacancies": False},
                {"source_id": "I23", "source": "ForestGEO_Manaus",
                 "status": "bloqueado_acesso_registro",
                 "capacity_note": "acesso/registro; 1 parcela grande/1 sitio; "
                                  "capacidade de >=30 parcelas independentes nao "
                                  "confirmada", "can_close_vacancies": False},
                {"source_id": "I07", "source": "RAINFOR",
                 "status": "bloqueado_metadados",
                 "capacity_note": "sem area/altura/WD/especie/data; coords ~556 m; "
                                  "capacidade pos-2017 elegivel desconhecida",
                 "can_close_vacancies": False},
                {"source_id": "I21", "source": "GEO_TREES",
                 "status": "bloqueado_acesso_login",
                 "capacity_note": "acesso por login; capacidade a confirmar",
                 "can_close_vacancies": False},
                {"source_id": "I10", "source": "MARACA_CENSO_ARVORE",
                 "status": "bloqueado_ingerivel_para_G2",
                 "capacity_note": "mesmo sitio do holdout interno I08 MARACA_PPBIO; "
                                  "D-T25 proibe usar Maraca I08 como validacao "
                                  "externa -> nao pode fechar vagas G2",
                 "can_close_vacancies": False},
            ],
        },
        "Cerrado": {
            "required_independent_post2017": 30,
            "eligible_post2017": 30,
            "missing_to_close": 30,
            "eligible_post2017_count_verified": 0,
            "conditional_pre2017_reference": 27,
            "conditional_pre2017_by_source": {"PLOS2018": 27},
            "why_conditional_does_not_count": (
                "D-T25: PLOS 2018 é pre-2017 (sítios 2007-2014) e condicional "
                "(área/suporte não informado; equação de sítio); 50/50 têm falha "
                "de area e 23/50 foram excluidas por buffer <=25 km (primary=27); "
                "fontes congeladas pre-2017 nao contam para >=30"
            ),
            "candidate_sources_for_vacancies": [
                {"source_id": "I16", "source": "Zimbres2021",
                 "status": "bloqueado_dados_plot_level_nao_publicados",
                 "capacity_note": "compilacao Cerrado com 1.373 parcelas de campo "
                                  "(1995-2020) + 485 amostras LiDAR (1.858 total); "
                                  "dados plot-level nao publicos; potencial >30 "
                                  "apos filtro pos-2017/coords/area/H/WD/CEOS, "
                                  "a confirmar apos obter dados",
                 "can_close_vacancies": True},
                {"source_id": "I17", "source": "Costa2021",
                 "status": "bloqueado_dados_nao_baixados",
                 "capacity_note": "dados plot-level nao baixados; capacidade a "
                                  "confirmar", "can_close_vacancies": True},
                {"source_id": "I18", "source": "Sano2020",
                 "status": "bloqueado_dados_nao_baixados",
                 "capacity_note": "Cerrado, n~15 parcelas; cobre no maximo 15 das "
                                  "30 vagas (insuficiente sozinho)", 
                 "can_close_vacancies": False},
                {"source_id": "I19", "source": "ForestPlots_network",
                 "status": "bloqueado_acesso_por_registro",
                 "capacity_note": "parcelas Cerrado na rede; nº elegivel pos-2017 "
                                  "a confirmar apos registro",
                 "can_close_vacancies": True},
            ],
        },
    }

    # corrigir contagens de vagas (eligible verificado = 0 em ambos)
    for biome, item in gap_by_biome.items():
        item["eligible_post2017"] = 0
        item["missing_to_close"] = 30

    blocks = [
        {"source_id": "I22", "source": "BeltranAleman2021",
         "status": "bloqueio_formal_reaberto",
         "what_is_missing": "coordenadas oficiais PSM-01/02/03 ausentes no deposito "
                            "Mendeley; 3 parcelas; PSM-03 0.192 ha (<0.25 ha); altura "
                            "medida em 341/676 com DAP; nao e fonte validada",
         "owner": "ciencia/dados", "deadline": "2027-01-31",
         "request": "solicitar coords PSM-01/02/03 via registro ForestPlots.net "
                    "(PSM-01/02/03) e/ou autores (Beltrán-Alemán/Barbosa); licenca "
                    "do deposito CC BY 4.0; registrar termos/condicoes da resposta",
         "license_current": "CC BY 4.0 (Mendeley Data)",
         "evidence": artifacts.get("beltran_aleman_2021_ingest_v1.json")},
        {"source_id": "I20", "source": "Cunha2021_AFEX",
         "status": "ingerido_parcial_sem_coordenadas",
         "what_is_missing": "coordenadas lat/lon das 32 parcelas ausentes no "
                            "deposito EIDC; sem altura total; experimento de "
                            "fertilizacao (4 blocos x 8 tratamentos, controle n=4) "
                            "exige decisao de desenho antes de uso como validacao",
         "owner": "ciencia/dados", "deadline": "2027-01-31",
         "request": "solicitar coords oficiais das 32 parcelas (B1P1..B4P8) aos "
                    "autores/EIDC; registrar licenca OGL v3 e decisao sobre "
                    "parcelas fertilizadas",
         "license_current": "OGL v3 (OGL-UK-3.0)",
         "evidence": artifacts.get("afex_2021_ingest_v1.json")},
        {"source_id": "I19", "source": "ForestPlots_network",
         "status": "bloqueado_acesso_por_registro",
         "what_is_missing": "registro/login e aceite de termos; pacotes/metadados "
                            "(inclui PSM-01/02/03 e outras parcelas Amazonia/Cerrado)",
         "owner": "ciencia/dados", "deadline": "2027-01-31",
         "request": "criar/concluir registro ForestPlots.net e baixar metadados/"
                    "pacotes publicos; deduplicar contra IFN/RAINFOR/PLOS/Maraca",
         "license_current": "termos ForestPlots.net/CC-BY-SA nos pacotes"},
        {"source_id": "I23", "source": "ForestGEO_Manaus",
         "status": "bloqueado_acesso_registro",
         "what_is_missing": "acesso/registro ForestGEO; dados nao baixados; "
                            "1 parcela = 1 sitio (limite de independencia)",
         "owner": "ciencia/dados", "deadline": "2027-01-31",
         "request": "solicitar acesso; confirmar se ha parcelas/estratos suficientes",
         "license_current": "termos ForestGEO"},
        {"source_id": "I10", "source": "MARACA_CENSO_ARVORE",
         "status": "bloqueado_ingerivel_para_G2",
         "what_is_missing": "sem altura/espécie/WD por árvore; mesmo sítio do holdout "
                            "interno I08 MARACA_PPBIO (D-T25 proíbe Maracá I08 como "
                            "validação externa)",
         "owner": "ciencia/modelagem", "deadline": "2027-02-10",
         "request": "manter auditoria/sensibilidade; nunca contar para G2 externo",
         "license_current": "CC BY 4.0"},
        {"source_id": "I07", "source": "RAINFOR",
         "status": "bloqueado_metadados",
         "what_is_missing": "area, altura, WD, especie, condicao e data ausentes; "
                            "coords ~556 m; sem AGB/ha (T3)",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "request": "obter metadados ou manter apenas AGB total",
         "license_current": "OGL-UK-3.0"},
        {"source_id": "I16", "source": "Zimbres2021",
         "status": "bloqueado_dados_plot_level_nao_publicados",
         "what_is_missing": "dados plot-level (1.373 parcelas de campo 1995-2020 + "
                            "LiDAR) nao publicos no Figshare (so PDF); necessario "
                            "coords/area/data/H/WD por parcela",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "request": "solicitar aos autores base plot-level e metadados; filtrar "
                    "pos-2017 e elegiveis D-T25",
         "license_current": "CC BY 4.0 (artigo Figshare; dados a confirmar)"},
        {"source_id": "I17", "source": "Costa2021",
         "status": "bloqueado_dados_nao_baixados",
         "what_is_missing": "dados plot-level nao baixados; coords/WD a verificar",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "request": "localizar depósito/licenca, baixar e triar CEOS",
         "license_current": "a confirmar"},
        {"source_id": "I18", "source": "Sano2020",
         "status": "bloqueado_dados_nao_baixados",
         "what_is_missing": "dados plot-level nao baixados; n~15 insuficiente "
                            "sozinho para >=30 no Cerrado",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "request": "baixar e triar (Cerrado, n~15); complementar com I16/I17/I19",
         "license_current": "a confirmar"},
        {"source_id": "I21", "source": "GEO_TREES",
         "status": "bloqueado_acesso_login",
         "what_is_missing": "acesso por login; dados nao baixados",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "request": "solicitar acesso e baixar parcela-a-parcela",
         "license_current": "termos GEO-TREES"},
    ]

    payload = {
        "schema_version": "g2_pass17_report_v1",
        "date": "2026-12-17",
        "ticket": "R-06/R-07 (Passo 17)",
        "decision_docs": "docs/135 §11 (D-T28, D-T29, D-T30, D-T7-passo17)",
        "artifacts": artifacts,
        "dt25_gap_by_biome_stratum": gap_by_biome,
        "coverage_context": {
            "primary_kept_total": coverage_primary["by_level"],
            "by_source_primary_kept": {
                k: {"n": v["n"], "by_level": v["by_level"],
                    "failed_criteria": {c: n for c, n in v["failed_criteria"].items() if n}}
                for k, v in by_source_primary.items()
            },
            "pre2017_conditional_does_not_count": (
                "D-T25 exige parcelas independentes pos-2017; as 81 primary kept "
                "sao pre-2017 condicionais (CEDA/FN/PLOS) e explicitamente nao "
                "contam para >=30 nem para g2_closed=true"
            ),
        },
        "acquisition_pass17": {
            "new_source": {
                "source_id": "I20",
                "source": "Cunha2021_AFEX",
                "status": "adquirido_ingerido_auditado_sem_coordenadas",
                "doi": ingest_afex["doi"],
                "license": ingest_afex["license"],
                "raw_zip_sha256": ingest_afex["raw_file"]["zip_sha256"],
                "tree_csv_sha256": ingest_afex["raw_file"]["sha256"],
                "tree_reproducible": ingest_afex["tree_reproducible"],
                "n_plots": ingest_afex["summary"]["n_plots"],
                "n_records": ingest_afex["summary"]["n_records"],
                "n_valid": ingest_afex["summary"]["n_valid"],
                "n_invalid": ingest_afex["summary"]["n_invalid"],
                "wd_rank_counts": ingest_afex["summary"]["wd_rank_counts"],
                "agb_mg_ha_min_p50_max": [
                    min(r["agb_mg_ha"] for r in ingest_afex["summary"]["plots"]),
                    sorted(r["agb_mg_ha"] for r in ingest_afex["summary"]["plots"])[15],
                    max(r["agb_mg_ha"] for r in ingest_afex["summary"]["plots"]),
                ],
                "agb_equation_bias_note": "Chave 2005 moist (DAP apenas) produz "
                    "342-804 (p50 564) Mg/ha; o PDF de suporte cita 322±54 Mg/ha "
                    "para o sitio (equacao/altura/WD diferentes) -> nao usar como "
                    "verdade de campo nem validacao; evidencia de equacao/estrutura",
                "coordinates_available": False,
                "ceos_levels": ingest_afex["ceos_check"]["by_level"],
                "g2_eligible_D_T25": False,
                "g2_eligibility_reason": "sem coordenadas de parcela; experimento de "
                                         "fertilizacao (32 parcelas/4 blocos/8 "
                                         "tratamentos; controle n=4); nao conta para "
                                         "D-T25 sem coords + decisao de desenho",
            },
            "i22_block_reopened": {
                "source_id": "I22",
                "status": "bloqueio_formal_reaberto",
                "limitations_confirmed": [
                    "sem coordenadas de parcela (apenas forest_type/altitude)",
                    "3 parcelas (PSM-01/02/03)",
                    "PSM-03 area 0.192 ha < 0.25 ha (falha criterion_area)",
                    "altura medida em 341/676 individuos com DAP (0 palmeiras); "
                    "nao usada na AGB primaria",
                    "nao tratar como fonte validada; nao elegivel D-T25/G2",
                ],
                "doi": ingest_i22["doi"],
                "license": ingest_i22["license"],
                "tree_reproducible": ingest_i22["tree_reproducible"],
                "owner": "ciencia/dados",
                "deadline": "2027-01-31",
                "request_coords": "PSM-01/02/03 via ForestPlots.net/autores; "
                                  "licenca atual CC BY 4.0; registrar resposta",
            },
            "blocks": blocks,
        },
        "g2_decision": {
            "status": "draft",
            "g2_closed": False,
            "promotion_eligible": False,
            "reason": "D-T25 nao satisfeito: 0 parcelas independentes pos-2017 "
                      "elegiveis por bioma/estrato (Amazônia 0/30, Cerrado 0/30); "
                      "I22 e I20 adquiridos/ingeridos mas sem coordenadas; "
                      "condicionais pre-2017 (54/27) nao contam",
            "draft_to_final": "manter_draft",
            "blocks_owner_deadline": "tabela blocks (2027-01-31/2027-02-10)",
            "no_promotion": True,
            "registry_changed": False,
            "champion": False,
        },
        "r13_r09_decision": {
            "decision": "D-T30/D-T27: permanecem parciais/pendentes",
            "owner": "ciencia/modelagem",
            "deadline": "2027-01-31",
            "detail": "sem G2 final/D-T25; I20/I22 sem coords nao validam "
                      "estoque/IC/poligono; D-T17 ativo (IC nao calibrado em "
                      "biomassa alta); revisao apos coordenadas/novas fontes "
                      "pos-2017 elegiveis",
        },
        "r12_paired_test": {
            "report": artifacts.get("fitofisionomia_paired_v1.json"),
            "decision_status": paired["decision"]["status"],
            "failed_criteria": paired["decision"]["failed_criteria"],
            "note": "D-T28/D-T26: baseline vs baseline + fitofisionomia_group "
                    "one-hot em ready_r04_v3, mesmos folds/seed; sem retreino/"
                    "registry/champion; mantido bloqueado para retreino",
        },
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": OUT.as_posix(),
        "sha256": _sha256(OUT),
        "dt25_gap": {k: {"eligible": v["eligible_post2017"],
                         "missing": v["missing_to_close"],
                         "conditional_ref": v["conditional_pre2017_reference"]}
                     for k, v in gap_by_biome.items()},
        "new_source": payload["acquisition_pass17"]["new_source"]["source_id"],
        "g2_decision": payload["g2_decision"]["draft_to_final"],
        "n_blocks": len(blocks),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
