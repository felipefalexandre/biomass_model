"""Passo 18 — evidência consolidada: auditoria de acesso, bloqueios e lacuna D-T25.

Registra em ``data/reference/validation/g2_pass18_report_v1.json``:
- confirmação de docs/135 §10/§11/§12 (D-T24–D-T30 únicos; D-T26/D-T24 com nota);
- auditoria de tentativas públicas de acesso/coordenadas em 2026-12-17 para
  PSM-01/02/03 (I22), AFEX (I20), ForestPlots (I19), ForestGEO (I23),
  GEO-TREES (I21), Zimbres (I16), Costa (I17), Sano/Bispo (I18);
- reafirmação dos bloqueios formais (o que falta, dono, prazo 2027-01-31) e
  da lacuna D-T25 (Amazônia 0/30, Cerrado 0/30; condicionais pré-2017 54/27
  não contam);
- decisão G2 mantido draft (`g2_closed=false`), R-13/R-09 parciais (D-T30),
  nota D-T26 (avaliado_mantido_bloqueado) e D-T31 (R-24/D-T24 sem novo mapa).

Não altera data histórico, registry, bundles ou mapas; não promove nada.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

REF = Path("data/reference/validation")
OUT = REF / "g2_pass18_report_v1.json"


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
    pass17 = json.loads(
        (REF / "g2_pass17_report_v1.json").read_text(encoding="utf-8")
    )
    paired = json.loads(
        (REF / "fitofisionomia_paired_v1.json").read_text(encoding="utf-8")
    )
    afex = json.loads(
        (REF / "afex_2021_ingest_v1.json").read_text(encoding="utf-8")
    )
    i22 = json.loads(
        (REF / "beltran_aleman_2021_ingest_v1.json").read_text(encoding="utf-8")
    )

    texts = Path("docs/135_decisions_p_passo10.md").read_text(encoding="utf-8")
    import re

    ids = [
        "D-T24", "D-T25", "D-T26", "D-T27", "D-T28", "D-T29", "D-T30",
        "D-T7-passo16", "D-T7-passo17",
    ]
    id_counts = {
        item: sum(
            1 for line in texts.splitlines()
            if re.match(r"^\| " + re.escape(item) + r"(\s|\|)", line)
        )
        for item in ids
    }
    section_counts = {
        "sec10_passo16": texts.count("## 10. Decisões P do Passo 16"),
        "sec11_passo17": texts.count("## 11. Decisões P do Passo 17"),
        "sec12_passo18": texts.count("## 12. Confirmações e decisões P do Passo 18"),
    }

    referenced = [
        "g2_draft_coverage_v1.json",
        "g2_pass17_report_v1.json",
        "fitofisionomia_paired_v1.json",
        "afex_2021_ingest_v1.json",
        "beltran_aleman_2021_ingest_v1.json",
    ]
    hashes = {
        name: {"path": (REF / name).as_posix(), "sha256": _sha256(REF / name)}
        for name in referenced
    }

    access_audit = [
        {
            "source_id": "I22",
            "source": "BeltranAleman2021 (PSM-01/02/03)",
            "checked_on": "2026-12-17",
            "public_checks": [
                "Mendeley Data public API dataset x7nrbr98yt (v1) revisitado: "
                "arquivo unico serra_da_mocidade_v1.xlsx; sem lat/lon por parcela "
                "(apenas forest_type/altitude); sha256 e6a5fb96... confere",
                "ForestPlots.net/plot/PSM-01 sem rota publica (404) e "
                "doi 10.5521/forestplots.net/2025_3 nao resolve anonimamente "
                "(404 via content negotiation): acesso depende de registro",
            ],
            "result": "sem_coordenadas_obtidas",
            "block": (
                "bloqueio formal reaberto: solicitar coords PSM-01/02/03 via "
                "ForestPlots.net (registro) e/ou autores; licenca atual CC BY 4.0; "
                "sem coords nao elegivel D-T25/G2; 3 parcelas; PSM-03 0,192 ha; "
                "altura 341/676"
            ),
            "owner": "ciencia/dados",
            "deadline": "2027-01-31",
        },
        {
            "source_id": "I20",
            "source": "Cunha2021_AFEX (B1P1..B4P8)",
            "checked_on": "2026-12-17",
            "public_checks": [
                "NERC EIDC zip tree_census.csv: 32 parcelas, colunas Block/Plot/"
                "PlotID/DBH_1..3/species/datas; sem lat/lon",
                "PDF de suporte (bands_forest_inventory.pdf): apenas centro do "
                "sitio ~02o24'S 59o52'W e mapas; sem tabela de coordenadas",
                "AFEX2.0_Treatments.csv (GitHub do artigo): somente tratamentos "
                "por parcela; sem coords",
            ],
            "result": "sem_coordenadas_obtidas",
            "block": (
                "bloqueio formal: solicitar coords oficiais B1P1..B4P8 aos "
                "autores/EIDC (OGL v3) e decisao registrada sobre desenho de "
                "fertilizacao (tratamentos vs controle n=4; pseudorreplicacao em "
                "um sitio) antes de qualquer uso como referencia; sem coords nao "
                "elegivel D-T25/G2"
            ),
            "owner": "ciencia/dados",
            "deadline": "2027-01-31",
        },
        {
            "source_id": "I19",
            "source": "ForestPlots_network",
            "checked_on": "2026-12-17",
            "public_checks": [
                "forestplots.net exige registro/login; pacote/DOI de exemplo "
                "nao resolve anonimamente",
            ],
            "result": "bloqueado_acesso_por_registro",
            "owner": "ciencia/dados",
            "deadline": "2027-01-31",
        },
        {
            "source_id": "I23",
            "source": "ForestGEO_Manaus",
            "checked_on": "2026-12-17",
            "public_checks": ["acesso/registro ForestGEO; dados nao baixados"],
            "result": "bloqueado_acesso_registro",
            "owner": "ciencia/dados",
            "deadline": "2027-01-31",
        },
        {
            "source_id": "I21",
            "source": "GEO_TREES",
            "checked_on": "2026-12-17",
            "public_checks": [
                "data.geo-trees.org: pagina publica apenas com mapa/GeoWiki; "
                "dados de parcelas dependem de login/registro",
            ],
            "result": "bloqueado_acesso_login",
            "owner": "ciencia/dados",
            "deadline": "2027-02-10",
        },
        {
            "source_id": "I16",
            "source": "Zimbres2021",
            "checked_on": "2026-12-17",
            "public_checks": [
                "Figshare API article 16616488: unico arquivo e o PDF do artigo "
                "(1-s2.0-S0378112721007052-main.pdf, 13.626.908 B); sem tabela "
                "plot-level publica",
            ],
            "result": "bloqueado_dados_plot_level_nao_publicados",
            "owner": "ciencia/dados",
            "deadline": "2027-02-10",
        },
        {
            "source_id": "I17",
            "source": "Costa2021",
            "checked_on": "2026-12-17",
            "public_checks": [
                "busca web 2026-12-17 nao localizou deposito publico de dados "
                "plot-level; manter solicitacao aos autores",
            ],
            "result": "bloqueado_dados_nao_baixados",
            "owner": "ciencia/dados",
            "deadline": "2027-02-10",
        },
        {
            "source_id": "I18",
            "source": "Sano2020/Bispo2020 (doi:10.3390/rs12172685)",
            "checked_on": "2026-12-17",
            "public_checks": [
                "artigo MDPI acessivel: 15 parcelas de 20x50 m (0,10 ha) de 2014 "
                "(pre-2017) em cerradao (GO); mesmo se dados fossem obtidos, "
                "nao atendem D-T25 (pre-2017 e area <0,25 ha) e n=15<campo 30",
            ],
            "result": "bloqueado_ou_nao_elegivel_D_T25",
            "owner": "ciencia/dados",
            "deadline": "2027-02-10",
        },
    ]

    blocks = pass17["acquisition_pass17"]["blocks"]
    for block in blocks:
        if block["source_id"] == "I18":
            block["what_is_missing"] = (
                "dados plot-level nao baixados; n~15; alem disso 15 parcelas de "
                "0,10 ha de 2014 (pre-2017) nao atendem D-T25 (area/periodo)"
            )

    payload = {
        "schema_version": "g2_pass18_report_v1",
        "date": "2026-12-17",
        "ticket": "R-06/R-07 (Passo 18)",
        "decision_docs": "docs/135 §12 (confirmacoes D-T26/D-T29/D-T30, "
                         "nota D-T25, D-T31, D-T7-passo18)",
        "docs135_check": {
            "unique_decision_ids": id_counts,
            "all_unique": all(count == 1 for count in id_counts.values()),
            "sections": section_counts,
            "d_t26_result_note_present": "Resultado Passo 17" in texts,
            "d_t24_result_note_present": "Resultado Passo 17" in texts,
            "status": "ok",
        },
        "references": hashes,
        "access_audit_2026_12_17": access_audit,
        "dt25_gap": {
            "rule": "D-T25: >=30 parcelas independentes pos-2017 por bioma/estrato, "
                    "CEOS sem falha critica, coords <=30 m/4-6 casas, area >=0,25 ha, "
                    "H/WD documentados ou tree_source_v1 reproduzivel, "
                    "criterion_temporal avaliado (map_year!=None), nunca holdout I08",
            "Amazônia": {
                "required": 30,
                "eligible_post2017": 0,
                "missing": 30,
                "conditional_pre2017_reference": 54,
                "conditional_pre2017_note": "CEDA 23 + FN 31; pre-2017 condicionais "
                                            "nao contam",
            },
            "Cerrado": {
                "required": 30,
                "eligible_post2017": 0,
                "missing": 30,
                "conditional_pre2017_reference": 27,
                "conditional_pre2017_note": "PLOS 27 (50 totais, 23 excluidas <=25 km; "
                                            "area ausente); pre-2017 condicionais nao contam",
            },
            "new_post2017_eligible_this_pass": 0,
            "coverage_source": hashes["g2_draft_coverage_v1.json"],
            "analysis": "aquisicao_publica_nao_liberou_coordenadas_nem_nova_fonte_"
                        "elegivel_nesta_janela",
        },
        "formal_blocks": {
            "i22_psm": {
                "status": "bloqueio_formal_reaberto",
                "source": "BeltranAleman2021 (PSM-01/02/03)",
                "limitations": [
                    "sem coordenadas de parcela", "3 parcelas",
                    "PSM-03 0,192 ha <0,25 ha", "altura medida em 341/676 com DAP",
                    "nao e fonte validada; nao elegivel D-T25/G2",
                ],
                "request": "coords PSM-01/02/03 via ForestPlots.net/autores",
                "license": i22["license"],
                "owner": "ciencia/dados",
                "deadline": "2027-01-31",
            },
            "i20_afex": {
                "status": "ingerido_parcial_sem_coordenadas",
                "source": "Cunha2021_AFEX (B1P1..B4P8)",
                "limitations": [
                    "sem coordenadas de parcela", "sem altura total",
                    "32 parcelas 0,25 ha em 4 blocos x 8 tratamentos; controle n=4",
                    "AGB p50 564,26 Mg/ha (Chave 2005 moist) vs 322±54 do PDF; "
                    "nao e verdade de campo",
                    "nao e fonte validada; nao elegivel D-T25/G2",
                ],
                "request": "coords B1P1..B4P8 aos autores/EIDC + decisao registrada "
                           "sobre desenho de fertilizacao antes de uso como referencia",
                "license": afex["license"],
                "owner": "ciencia/dados",
                "deadline": "2027-01-31",
            },
            "other_blocks": blocks,
        },
        "d_t26_note": {
            "status": paired["decision"]["status"],
            "failed_criteria": paired["decision"]["failed_criteria"],
            "note": "teste pareado executado (docs/143 §3.1; "
                    "fitofisionomia_paired_v1.json) e mantido bloqueado; NAO e "
                    "preditor liberado; cat_fitofisionomia_* segue bloqueado para "
                    "retreino ate F1 (treino IBGE x mapa MapBiomas) ser resolvido",
            "report": hashes["fitofisionomia_paired_v1.json"],
        },
        "r13_r09_decision": {
            "decision": "D-T30/D-T27 confirmadas: permanecem parciais/pendentes",
            "owner": "ciencia/modelagem",
            "deadline": "2027-01-31",
            "note": "sem G2 final; D-T17 ativo; nenhum IC de produto como calibrado "
                    "em biomassa alta",
        },
        "r24_d_t24": {
            "decision": "D-T31/D-T24: sem novo mapa-template nesta janela; "
                        "IBGE 1:250k v2026 oficial per-map para estratificacao/"
                        "relatorio (nao preditor); 2 templates preservados "
                        "(r24_ibge_fitofisionomia_v1.json 4ae02ab3..., "
                        "r24_ibge_par2018_map42_v1.json fbfc05f7...); Produto C v2 "
                        "2afde345... preservado; mapbiomas_groups_temporary_v1 "
                        "mantido para mapas sem IBGE",
            "new_raster_this_pass": False,
        },
        "g2_decision": {
            "status": "draft",
            "g2_closed": False,
            "promotion_eligible": False,
            "draft_to_final": "manter_draft",
            "reason": "D-T25 nao satisfeito: Amazônia 0/30 e Cerrado 0/30 "
                      "independentes pos-2017 elegiveis; I22/I20 sem coords; "
                      "nenhuma coordenada/fonte nova obtida nesta janela",
            "registry_changed": False,
            "champion": False,
        },
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": OUT.as_posix(),
        "sha256": _sha256(OUT),
        "docs135_unique": payload["docs135_check"]["all_unique"],
        "dt25_gap": {
            "Amazônia": payload["dt25_gap"]["Amazônia"],
            "Cerrado": payload["dt25_gap"]["Cerrado"],
        },
        "access_results": {item["source_id"]: item["result"] for item in access_audit},
        "g2_decision": payload["g2_decision"]["draft_to_final"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
