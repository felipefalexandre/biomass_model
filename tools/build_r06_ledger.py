"""Passo 19 — ledger operacional de bloqueios R-06 e protocolo R-13/R-09.

Gera:
- data/reference/validation/r06_block_ledger_v1.json (tabela única de
  bloqueios + templates de pedido + checklist pré-preenchido + próximo comando)
- data/reference/validation/r13_r09_acceptance_protocol_v1.json (protocolo
  pré-definido D-T34; status blocked sem dados reais)

Não simula acesso nem inventa coordenadas; não altera registry/artefatos.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

REF = Path("data/reference/validation")
LEDGER_OUT = REF / "r06_block_ledger_v1.json"
PROTOCOL_OUT = REF / "r13_r09_acceptance_protocol_v1.json"

PIPELINE = [
    "ceos_source_checklist_v1",
    "sha256_brutos",
    "ingestao_canonica_area_coords_H_WD_periodo",
    "tree_source_v1_tree_reproducible_true_se_tree_level",
    "validation_source_eval_loso_preprocess_treino_baseline_identica",
    "tools/run_g2_acceptance.py",
]


def _sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


BLOCK_SPECS: list[dict[str, Any]] = [
    {
        "source_id": "I22", "source": "BeltranAleman2021 (PSM-01/02/03)",
        "license": "CC BY 4.0 (Mendeley Data doi:10.17632/x7nrbr98yt.1)",
        "owner": "ciencia/dados", "deadline": "2027-01-31",
        "what_is_missing": "coordenadas oficiais PSM-01/02/03; 3 parcelas; "
                           "PSM-03 0,192 ha <0,25 ha; altura 341/676",
        "vacancies": "Amazônia; capacidade máxima 2 parcelas elegíveis (PSM-01/02) "
                     "após coords; PSM-03 falha área",
        "next_command": "solicitar coords via ForestPlots.net/autores; após resposta: "
                        "registrar hash/licença, atualizar CSV/adaptador de coords, "
                        "rodar python tools/ingest_beltran_aleman.py e "
                        "python tools/run_g2_acceptance.py",
        "request_template": (
            "Assunto: Solicitacao de coordenadas oficiais das parcelas PSM-01/02/03 "
            "(Serra da Mocidade, doi:10.17632/x7nrbr98yt.1)\n"
            "Solicitamos latitude/longitude oficiais (datum/precisao, >=4 casas) das "
            "parcelas PSM-01, PSM-02 e PSM-03 do deposito Mendeley CC BY 4.0, "
            "para validacao independente pos-2017 (D-T25). Confirmar area (0,530/"
            "0,334/0,192 ha) e termos de uso; responder ate 2027-01-31.\n"
        ),
    },
    {
        "source_id": "I20", "source": "Cunha2021_AFEX (B1P1..B4P8)",
        "license": "OGL-UK-3.0 (Open Government Licence v3; NERC EIDC)",
        "owner": "ciencia/dados", "deadline": "2027-01-31",
        "what_is_missing": "coordenadas lat/lon das 32 parcelas; sem altura total; "
                           "decisão registrada sobre desenho de fertilização "
                           "(4 blocos x 8 tratamentos, controle n=4)",
        "vacancies": "Amazônia; até 32 parcelas 0,25 ha se coords + decisão de "
                     "desenho aceita; não contabilizado hoje",
        "next_command": "solicitar coords B1P1..B4P8 aos autores/EIDC e registrar "
                        "decisão de fertilização; após resposta: hash/licença, "
                        "atualizar adaptador coords, rodar python tools/ingest_afex.py "
                        "e python tools/run_g2_acceptance.py",
        "request_template": (
            "Assunto: Solicitacao de coordenadas das 32 parcelas AFEX "
            "(doi:10.5285/c2587e20-ba4a-4444-8ce9-ccdec15b0aa3, OGL v3)\n"
            "Solicitamos latitude/longitude oficiais (precisao >=4 casas) de "
            "B1P1..B4P8, e confirmacao de area (50x50 m), licenca OGL v3 e "
            "orientacao sobre uso das parcelas fertilizadas (tratamentos x controle) "
            "como referencia externa; responder ate 2027-01-31.\n"
        ),
    },
    {
        "source_id": "I19", "source": "ForestPlots_network",
        "license": "termos ForestPlots.net; pacotes CC-BY-SA (DOI por modulo)",
        "owner": "ciencia/dados", "deadline": "2027-01-31",
        "what_is_missing": "registro/login e aceite de termos; pacotes/metadados "
                           "(inclui PSM-01/02/03 e outras parcelas Amazonia/Cerrado)",
        "vacancies": "Amazônia + Cerrado; nº elegível pós-2017 a confirmar após registro",
        "next_command": "criar/concluir registro ForestPlots.net; baixar metadados/"
                        "pacote; rodar ceos_source_checklist_v1 + sha256 + ingestão + "
                        "validation/source_eval.py + python tools/run_g2_acceptance.py",
        "request_template": (
            "Assunto: Solicitacao de registro/acesso ForestPlots.net\n"
            "Solicitamos acesso registrado a pacotes/metadados publicos (CC-BY-SA) "
            "com parcelas pos-2017, incluindo PSM-01/02/03; aceitamos termos e "
            "forneceremos coordenadas com precisao >=4 casas, area, altura/WD e "
            "datas para triagem CEOS; previsao 2027-01-31.\n"
        ),
    },
    {
        "source_id": "I23", "source": "ForestGEO_Manaus",
        "license": "termos ForestGEO (Smithsonian; acesso mediante registro)",
        "owner": "ciencia/dados", "deadline": "2027-01-31",
        "what_is_missing": "acesso/registro ForestGEO; dados nao baixados; "
                           "1 parcela = 1 sitio (limite de independencia)",
        "vacancies": "Amazônia; limitada (1 parcela/1 sitio), não substitui >=30",
        "next_command": "solicitar acesso; após dados: ceos_source_checklist_v1 + "
                        "sha256 + ingestão + LOSO + runner",
        "request_template": (
            "Assunto: Solicitacao de acesso aos dados ForestGEO Manaus\n"
            "Solicitamos termos de acesso e metadados/dados de censo pos-2017 "
            "(coords, area, altura/WD/documentacao), reconhecendo que 1 parcela "
            "conta como 1 sitio; responder ate 2027-01-31.\n"
        ),
    },
    {
        "source_id": "I10", "source": "MARACA_CENSO_ARVORE",
        "license": "CC BY 4.0",
        "owner": "ciencia/modelagem", "deadline": "2027-02-10",
        "what_is_missing": "sem altura/especie/WD por arvore; mesmo sitio do holdout "
                           "interno I08 MARACA_PPBIO (D-T25 proibe I08 como validacao externa)",
        "vacancies": "nunca fecha vaga G2 (holdout interno proibido em D-T25)",
        "next_command": "nao usar para G2; manter apenas auditoria alometrica/"
                        "sensibilidade (sem ingestao como validacao externa)",
        "request_template": (
            "Uso restrito: auditar alometria/sensibilidade local; nunca contar "
            "como validacao externa G2 (mesmo sitio do holdout I08, D-T25).\n"
        ),
    },
    {
        "source_id": "I07", "source": "RAINFOR",
        "license": "OGL-UK-3.0",
        "owner": "ciencia/dados", "deadline": "2027-02-10",
        "what_is_missing": "area, altura, WD, especie, condicao e data ausentes; "
                           "coords ~556 m; sem AGB/ha (T3)",
        "vacancies": "Amazônia/Cerrado (capacidade pós-2017 desconhecida)",
        "next_command": "solicitar metadados completos; após dados: "
                        "ceos_source_checklist_v1 + sha256 + ingestão + LOSO + runner",
        "request_template": (
            "Assunto: Solicitacao de metadados de area/altura/WD/data RAINFOR\n"
            "Solicitamos metadados por parcela (area, altura, densidade de madeira, "
            "especie/condicao, data, coordenadas >=4 casas) para triagem CEOS/D-T25; "
            "licenca OGL-UK-3.0; responder ate 2027-02-10.\n"
        ),
    },
    {
        "source_id": "I16", "source": "Zimbres2021",
        "license": "CC BY 4.0 (artigo Figshare; dados plot-level a confirmar)",
        "owner": "ciencia/dados", "deadline": "2027-02-10",
        "what_is_missing": "dados plot-level nao publicos no Figshare (so PDF); "
                           "1.373 parcelas de campo 1995-2020 + LiDAR; necessario "
                           "coords/area/data/H/WD/AGB por parcela",
        "vacancies": "Cerrado; potencial >30 após filtro pós-2017/coords/area/H/WD/CEOS",
        "next_command": "solicitar base plot-level aos autores/Figshare; após dados: "
                        "ceos_source_checklist_v1 + sha256 + ingestão + LOSO + runner",
        "request_template": (
            "Assunto: Solicitacao da base plot-level Zimbres et al. 2021 (Cerrado)\n"
            "Solicitamos a tabela de parcelas de campo (n=1.373; coords >=4 casas, "
            "area, data, equacao, AGB, H/WD e licenca) do estudo doi:10.1016/"
            "j.foreco.2021.119615 (Figshare 16616488 tem apenas o PDF) para "
            "triagem CEOS/D-T25; responder ate 2027-02-10.\n"
        ),
    },
    {
        "source_id": "I17", "source": "Costa2021",
        "license": "a confirmar",
        "owner": "ciencia/dados", "deadline": "2027-02-10",
        "what_is_missing": "dados plot-level nao baixados; coords/WD a verificar",
        "vacancies": "Cerrado/Amazônia (capacidade a confirmar)",
        "next_command": "localizar deposito/licenca e solicitar dados; após dados: "
                        "ceos_source_checklist_v1 + sha256 + ingestão + LOSO + runner",
        "request_template": (
            "Assunto: Solicitacao de dados plot-level Costa et al. 2021 "
            "(doi:10.1016/j.foreco.2021.119155)\n"
            "Solicitamos disponibilidade, licenca e metadados por parcela "
            "(coords, area, data, H/WD, equacao/AGB) para triagem CEOS/D-T25; "
            "responder ate 2027-02-10.\n"
        ),
    },
    {
        "source_id": "I18", "source": "Sano2020/Bispo2020 (10.3390/rs12172685)",
        "license": "artigo open access MDPI; licenca de dados a confirmar",
        "owner": "ciencia/dados", "deadline": "2027-02-10",
        "what_is_missing": "dados plot-level nao baixados; 15 parcelas 0,10 ha de "
                           "2014 (pre-2017) nao atendem D-T25 (area/periodo); n~15<30",
        "vacancies": "não fecha vaga (0 elegível por area/periodo)",
        "next_command": "usar apenas contexto/condicional; nao contar para D-T25",
        "request_template": (
            "Uso apenas como contexto/condicional: 15 parcelas 20x50 m (0,10 ha) de "
            "2014 nao atendem area/periodo D-T25.\n"
        ),
    },
    {
        "source_id": "I21", "source": "GEO_TREES",
        "license": "termos GEO-TREES (acesso por login)",
        "owner": "ciencia/dados", "deadline": "2027-02-10",
        "what_is_missing": "acesso por login; dados nao baixados; sitios na regiao "
                           "e licenca a confirmar",
        "vacancies": "Amazônia/Cerrado (capacidade a confirmar)",
        "next_command": "solicitar login/termos; após dados: ceos_source_checklist_v1 "
                        "+ sha256 + ingestão + LOSO + runner",
        "request_template": (
            "Assunto: Solicitacao de acesso GEO-TREES\n"
            "Solicitamos credenciais/termos e catalogo de sitios pos-2017 com "
            "metadados (coords >=4 casas, area, H/WD, datas, licenca) para triagem "
            "CEOS/D-T25; responder ate 2027-02-10.\n"
        ),
    },
]


def _make_ledger() -> dict[str, Any]:
    source_report = REF / "g2_pass18_report_v1.json"
    pass18 = json.loads(source_report.read_text(encoding="utf-8"))
    blocks = []
    for spec in BLOCK_SPECS:
        block = {
            **spec,
            "license": spec["license"],
            "owner": spec["owner"],
            "deadline": spec["deadline"],
            "prefilled_ceos_checklist": {
                "area_ha": ">=0,25 ha por parcela (ou upscaled declarado)",
                "coords": "<=30 m ou >=4 casas decimais; lat/lon explicitos",
                "height": "altura documentada ou metodo declarado (tree_source_v1)",
                "wood_density": "WD documentada ou lookup GWDB com rank/source",
                "period": "pos-2017 (>=2018); map_year avaliado no ceos-check",
                "license": spec["license"],
                "independent": "nunca usado em ajuste/hiperparametro/calibracao; "
                               "fora do buffer de 25 km; nunca holdout I08",
            },
            "response_ingestion_pipeline": PIPELINE,
        }
        blocks.append(block)
    return {
        "schema_version": "r06_block_ledger_v1",
        "date": "2026-12-17",
        "source_audit": {
            "path": source_report.as_posix(),
            "sha256": _sha256(source_report),
        },
        "reference_block_count": len(blocks),
        "policy": "nao simular acesso; login/pedido fica bloqueio formal; qualquer "
                  "resposta entra por ceos_source_checklist_v1 + SHA-256 + "
                  "ingestao canonica (tree_source_v1 se tree-level) + LOSO real; "
                  "sem dados reais G2 continua draft",
        "blocks": blocks,
    }


def _make_protocol() -> dict[str, Any]:
    return {
        "schema_version": "r13_r09_acceptance_protocol_v1",
        "date": "2026-12-17",
        "decision_docs": "docs/135 §13 D-T34",
        "status": "blocked_without_real_data",
        "r09": {
            "criterion": "cobertura IC90 empirica 85-95% em sitios independentes "
                         "pos-2017, reportada por bioma/estrato com n explicito e "
                         "largura media do IC, sob cv_plus/grouped_conformal",
            "methods": ["cv_plus", "grouped_conformal"],
            "coverage_nominal": 0.90,
            "coverage_acceptance_interval": [0.85, 0.95],
            "by_stratum_required": ["Amazônia", "Cerrado"],
            "n_min_independent_plots_project": 30,
            "respect_constraints": [
                "D-T17: nenhum IC de produto apresentado como calibrado em biomassa "
                "alta ate correcao validada em sitios independentes",
                "D-T30/D-T27: R-09 parcial/pendente; revisao 2027-01-31",
                "sem sitios do holdout I08; sem condicionais pre-2017",
            ],
            "outputs_required": [
                "n por bioma/estrato", "largura media IC90",
                "cobertura empirica IC90", "metodo cv_plus/grouped_conformal",
                "hashes dos inputs e relatorio",
            ],
        },
        "r13": {
            "criterion": "validacao de estoque/IC do Produto C em sitios independentes "
                         "dentro/ao redor do poligono",
            "checks": [
                "stock_sum_check.matches=true (soma densidade*area = total)",
                "uncertainty D-T10 com components used/excluded declarados "
                "(ausente=not_available, nunca zero)",
                "fitofisionomia_source e by_fitofisionomia_status reportados",
                "AOA declarada",
                "n >= 30 parcelas independentes do projeto; sem holdout I08",
            ],
            "respect_constraints": [
                "D-T17 ativo (sem IC calibrado em biomassa alta)",
                "D-T30/D-T27: R-13 parcial/pendente; revisao 2027-01-31",
                "sitios independentes pos-2017, nunca usados no ajuste",
            ],
            "outputs_required": [
                "n por estrato/fonte/fold", "estoque Mg e IC90",
                "soma densidade*area conferida", "componentes D-T10",
                "hashes dos inputs e relatorio",
            ],
        },
        "execution_rule": (
            "sem dados reais elegiveis (D-T25/G2 final), status permanece "
            "'blocked_without_real_data' e nenhum numero de aceitacao e produzido; "
            "qualquer execucao futura exige registro em docs/135 antes do codigo"
        ),
    }


def main() -> int:
    ledger = _make_ledger()
    protocol = _make_protocol()
    LEDGER_OUT.write_text(
        json.dumps(ledger, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    PROTOCOL_OUT.write_text(
        json.dumps(protocol, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "ledger": {"path": LEDGER_OUT.as_posix(), "sha256": _sha256(LEDGER_OUT),
                   "n_blocks": len(ledger["blocks"])},
        "protocol": {"path": PROTOCOL_OUT.as_posix(),
                     "sha256": _sha256(PROTOCOL_OUT),
                     "status": protocol["status"]},
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
