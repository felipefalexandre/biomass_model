# 146 — Passo 20: re-tentativa R-06 read-only, sweep QA G6, drill de reprodutibilidade e D-T7

**Data:** 2026-12-18 · **Base:** commit `ed86651` · **Natureza:** auditoria/verificação read-only + implementação/testes de QA sweep e scripts de ledger/drill; nenhum retreino, nenhuma promoção, nenhum champion; `data/` histórico somente leitura; novos artefatos pequenos em `data/reference/` versionados/commitados.

**Baseline de testes:** **362 passed, 0 failed, 0 errors, 0 skipped** (`junit_p20_final.xml`, 44,8 s; `sha256=8412b388f9a732ca852c039566dd16beb2b54d97ab8a6fa4ad5ab8144a4a725f`). Era **361** ao fim do Passo 19; **+1** teste nesta rodada (`tests/test_qa.py::test_qa_raster_sweep_aggregates_status_and_flags_without_modifying`). Baseline única atualizada em `docs/130`.

**Decisões registradas antes do código:** `docs/135 §14` — D-T36 (sweep QA G6 read-only), D-T37 (drill de reprodutibilidade), D-T38 (re-tentativa R-06 read-only/ledger v2) e D-T7-passo20.

---

## 1. Passo 20.0 — fechamentos de baixo risco

### 1.1 Evidências pequenas novas/versionadas

| Arquivo novo | bytes | SHA-256 |
|---|---:|---|
| `data/reference/validation/qa_raster_sweep_v1.json` | 38.091 | `6809541874ff646ccd2456eb9e62e3efb7f380cc2d07fa80cd51db513ed8a207` |
| `data/reference/validation/r06_retry_readonly_2026_12_18_v1.json` | 8.924 | `ffa1662931debfd034127bcbce696e06d4813456d4383b63d6d22946512c14f6` |
| `data/reference/validation/r06_block_ledger_v2.json` | 28.628 | `ef507376a608745e313332331e52fb2ab483fa510f425cfc552b6c62e416356e` |
| `data/reference/validation/reproducibility_drill_v1.json` | 13.292 | `7c1bc4581fee055a23a5df7adc056156db3b9ddfe4e7c8c6b9ded3040023e25c` |

Nenhum novo manifesto em `data/manifests/` necessário; nenhum artefato histórico/registry/bundle/mapa foi alterado.

### 1.2 Verificação de `docs/135 §10–§13` (agora também §14) e model cards

Comando (`python -X utf8` com regex `^\| D-T.. ` e contagem de seções):

- IDs únicos: `D-T24`–`D-T38` cada 1; `D-T7-passo16/17/18/19/20` cada 1.
- Seções únicas: `## 10. Decisões P do Passo 16` 1; `## 11. … Passo 17` 1; `## 12. Confirmações e decisões P do Passo 18` 1; `## 13. … Passo 19` 1; `## 14. Decisões P do Passo 20` 1.
- Notas de resultado D-T26/D-T24 (`Resultado Passo 17`) presentes.

**Gates dos model cards conferidos (3 cards `model_card_v1`, inalterados):** `gates_assessment.G0 = "partial_experimental_model_card_only_not_complete_for_MRV"`, `G2 = "open_g2_draft_no_final_validation_D-T25"`, `G3 = "blocked_D-T17_high_biomass_IC_not_calibrated"`, `G4 = "partial_IBGE_raster_stratification_named_substitute_fallback"`, `G6 = "partial_QA_warn"`, `G7 = "experimental_changelog_present"`; status `experimental=true`, `champion=false`, `mrv_ready=false`, `mrv_status=not_MRV`. Nenhum card alega G0 completo para MRV ou altera G2.

### 1.3 G2 não foi alterado por decreto

`g2_acceptance_current_v1.json` (`c07a49e1…`) permanece a referência: **`status=blocked`**, `g2_closed=false`, `promotion_eligible=false`, `n_eligible=0`, `temporal_not_evaluated` na linha congelada (`map_year=None`), `stratum_Amazônia_count_0_lt_30`, `stratum_Cerrado_count_0_lt_30`; LOSO `ok`, holdout I08 excluído. Nenhum número/estado de G2 foi modificado por decreto nesta rodada.

---

## 2. Passo 20 — R-06: re-tentativa automatizada read-only (D-T38)

Comando: `python tools/r06_readonly_retry.py` → `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`, 17 checagens em 10 fontes; `access_mode=read-only; sem login, sem simulação`; `new_coordinates_or_eligible_data=false`).

| Fonte | Checagem pública (2026-12-18) | HTTP / SHA-256 da resposta | Resultado |
|---|---|---|---|
| I22 Mendeley | `public-api/datasets/x7nrbr98yt`; arquivo local `.xlsx` | 200 / `c1692ca4…`; local `e6a5fb96…` (inalterado) | só `serra_da_mocidade_v1.xlsx` sem lat/lon por parcela; sem coords |
| I20 AFEX | catálogo EIDC JSON; HEAD zip; zip/CSV/treatments locais | 200 / `721c64d1…`; local `7f9c9a65…`/`2284c51f…`/`c0a47a1a…` | metadados/CSV sem coords por parcela; sem coords |
| I19 ForestPlots | DOI pacote, site e data-packages | HTTP 200 (páginas/registro) / `8613c209…`, `861e12ce…`, `b6f51747…` | exige registro/login; sem pacote anônimo com coords |
| I23 ForestGEO | portal público | HTTP 403 / sem resposta | sem dados plot-level anônimos |
| I21 GEO-TREES | `data.geo-trees.org` | 200 / `e38f6430…` | página pública só mapa/GeoWiki; sem dados plot-level |
| I16 Zimbres | Figshare API `16616488` | 200 / `ed2113e2…` | único arquivo é o PDF do artigo; sem base plot-level |
| I17 Costa | Crossref DOI `10.1016/j.foreco.2021.119155` | 200 / `2758fe8b…` | sem link de depósito de dados identificado no metadado |
| I18 Sano/Bispo | página MDPI `rs12172685` | 200 / `83c85c57…` | 15 parcelas 0,10 ha de 2014 (pré-2017) → não elegível D-T25 |
| I10 Maracá censo | arquivo local `.xlsm` | `6f77a61f…` (inalterado) | mesmo sítio do holdout I08; sem altura/espécie/WD |
| I07 RAINFOR | `tree_data.csv` local | `fd297f56…` (inalterado) | sem área/altura/WD |

**Nenhuma coordenada/dado pós-2017 elegível surgiu;** nenhuma ingestão/LOSO foi acionada (não havia dado elegível a ingerir) e G2 segue `draft` (`g2_closed=false`, `promotion_eligible=false`, `n_eligible=0`). **Ledger v2:** `python tools/update_r06_ledger_v2.py` → `r06_block_ledger_v2.json` (`ef507376…`, 10 blocos; preserva v1 `8bd79eb9…`; `previous_version` e `retry_audit` com hashes; donos/prazos mantidos 2027-01-31/2027-02-10; `last_readonly_retry_2026_12_18` por fonte; `g2_state= draft`, `new_coordinates_or_eligible_data=false`). Nada de login/simulação de acesso.

---

## 3. Passo 20 — G6/QA: varredura read-only dos rasters históricos (D-T36)

Implementado `qa_raster_sweep` em `src/biomass_model/qa.py` (agregação por status/flag/check sem alterar arquivos) + teste `tests/test_qa.py::test_qa_raster_sweep_aggregates_status_and_flags_without_modifying` (verifica agregação, hash por raster, flags `zero_agb`/`acima_faixa`/`raster_sem_crs`/`raster_unreadable` e que bytes dos rasters não mudam). Comando `python tools/qa_raster_sweep.py` selecionou **24 rasters** de mapa/validação (`roots=validation_base,benchmark,product_c`; padrão de nome `(agb|local_map|regenerated|mapgrid)`; insumos S2/DEM/S1/NDFI/ALS excluídos) e gravou `qa_raster_sweep_v1.json` (`68095418…`, read-only; nenhum raster regravado).

**Resumo (`qa_raster_sweep_v1.json`):**

- `n_rasters=24`, `status=warn`; `by_status={pass:1, warn:23, fail:0}`; `by_flag={}` (nenhuma anomalia crítica `flag`).
- `by_check_status`: `crs` pass 24; `grade_nao_rotacionada` pass 24; `valores_finitos` warn 23/pass 1; `zero_nodata` pass 24; `faixa_agbd` pass 24; `bordas` warn 11/pass 13.
- **Achados (avisos não mascarados; sem fail/flag):** NoData esperado de domínio/recorte (`_regenerated_5km.tif` e `par2018_agb_5km.tif` 13.845/28.900 NoData, borda 0,444; `local_model_par*` 12.838–13.044/28.900 NoData, borda 0,469–0,491; `par21_agb_map_ndfi_mt.tif` 1.265/1.764 NoData e borda 0,464; `par21_agb_map_mt50_v2/mt55/ndfi/ndfi_mt50` 984–1.037/1.764 NoData; `par2018_agb_map.tif` 2/1.764; `eba_on_mapgrid*.tif` 680/28.900). Único `pass`: `par2018_agb_map_ndfi.tif`. Dono QA/geoespacial; ticket de acompanhamento G6/R-15 (warnings de cobertura/NoData, não erro de faixa/CRS/grade). Nenhum raster/arquivo histórico foi alterado; `mrv-check --map-raster` existente permanece como checagem individual; o sweep é diagnóstico read-only e não fecha G6 plenamente.

---

## 4. Passo 20 — Drill de reprodutibilidade em diretório temporário (D-T37)

Comando: `python tools/reproducibility_drill.py` → `reproducibility_drill_v1.json` (`7c1bc458…`). Workdir isolado `data/processed/reproducibility_drill/work` (ignorado; cópia da árvore de entrada sem `reissue_v2`); todos os comandos retornaram 0; nenhum arquivo histórico sobrescrito.

| Alvo | Esperado | Obtido | Match |
|---|---|---|---|
| `ready_r04_v3.csv` (`--generated-at 2026-12-15T00:00:00+00:00`) | `29ed02f2…` | `29ed02f2…` | ✅ byte-idêntico |
| `ready_r04_v3` manifesto | `b4ad7a34…` | `b4ad7a34…` | ✅ byte-idêntico |
| `model_card_produto_c_paragominas_2018_v1.json` | `84a477ba…` | `84a477ba…` | ✅ byte-idêntico |
| `model_card_produto_c_paragominas_2018_v2.json` | `05f6dfe7…` | `05f6dfe7…` | ✅ byte-idêntico |
| `model_card_reissue_v2.json` | `d74ce9b7…` | `d74ce9b7…` | ✅ byte-idêntico |
| `reissue_v2.json` relatório bruto (`--reissued-at 2026-12-15T17:42:12+00:00`) | `255f7621…` | `11cb70c8…` | ❌ só por hashes `.joblib` |
| contratos `reissue_v2/*.contract.json` (11) | hashes do relatório | mesmos hashes | ✅ 11/11 |
| bundles `.joblib` reemitidos (11) | hashes do relatório | novos hashes | ❌ 0/11 byte-idênticos |

**Interpretação (como `docs/133 §6.5`):** contratos JSON são determinísticos com `--reissued-at` fixo (11/11 conferem); `ready_r04_v3.csv`/manifesto e os 3 model cards (após isolar o relatório `reissue_v2` versionado) são byte-determinísticos; `.joblib` reemitidos (11/11) não são byte-idênticos (joblib/sklearn) e o relatório `reissue_v2.json` difere **apenas** nos campos `reissued_bundle.sha256` — `reissue_v2_report_matches_except_joblib_hashes=true`; o que é estável é contrato/hash lógico e hashes de entrada. Nenhuma divergência inesperada em artefato determinístico; nada a corrigir antes de mudanças.

---

## 5. Passo 20 — R-24/D-T24, R-13/R-09, D-T7 e backlog

- **R-24/R-12:** D-T31/D-T24 mantidas — sem novo mapa-template nesta janela; IBGE 1:250k v2026 oficial per-map para estratificação/reporte (não preditor D-T26); `r24_ibge_fitofisionomia_v1.json` (`4ae02ab3…`), `r24_ibge_par2018_map42_v1.json` (`fbfc05f7…`), Produto C v2 (`2afde345…`), v1 (`66bb9d0d…`), model cards (`84a477ba…`/`05f6dfe7…`/`d74ce9b7…`) e `mapbiomas_groups_temporary_v1` preservados.
- **R-13/R-09:** protocolo `r13_r09_acceptance_protocol_v1.json` (`dbbf022a…`, `blocked_without_real_data`) mantido; **nenhum número de aceitação** produzido; D-T17 ativo; revisão 2027-01-31.
- **R-12/D-T26:** `fitofisionomia_paired_v1.json` (`c613670c…`) `avaliado_mantido_bloqueado` (`width_worse`); `cat_fitofisionomia_*` segue bloqueado.

**Matriz D-T7 atualizada (Passo 20):**

| Item D-T7 | Status | Evidência |
|---|---|---|
| 10a.1 alvo misturado resolvido | ✅ fechado | `docs/134 §1.0`; testes de alvo |
| 10b decisões P escritas | ✅ fechado | `docs/135` D-T1–D-T38 + §14 + forma de aceite §6 |
| D-T6 / D-T13 exportação versionada | ✅ fechado | `ready_r04_v2/v3` (599 linhas; `29ed02f2…`; manifesto `b4ad7a34…`); drill confirma CSV/manifesto byte-idênticos |
| R-08 / D-T14 | ✅ fechado (decisão: não adotar) | `docs/139 §2`, `calibration_r08_v1.json` |
| R-20 / R-21 / R-22 / R-14 | ✅ fechados | `docs/138 §3`, `docs/140 §3` |
| R-24 / D-T24 | ✅ fechado para fonte/estratificação por mapa | `4ae02ab3…`, `fbfc05f7…`, `2afde345…`; D-T31 |
| G0/G7 model card experimental | ✅ lacuna de card fechada para status experimental (não MRV completo) | 3 cards `model_card_v1` e validador/testes; drill byte-idêntico (`84a477ba…`, `05f6dfe7…`, `d74ce9b7…`) |
| G6/QA sweep | ⚠️ diagnóstico read-only (não fecha G6) | `qa_raster_sweep_v1.json` (`68095418…`): 24 rasters, 1 pass/23 warn/0 fail/0 flags; avisos NoData/borda |
| R-06 / G2 real | ⚠️ parcial/bloqueado | `g2_acceptance_current_v1.json` (`c07a49e1…`): blocked/0 elegível/temporal não avaliado; retry `ffa16629…` sem nova coord; ledger v2 `ef507376…` (10 blocos, donos/prazos 2027-01-31/2027-02-10) |
| R-13 | ⚠️ parcial (D-T34/D-T30) | protocolo `dbbf022a…` blocked; 0 sítios independentes no polígono vs ≥30 |
| R-09 | ⚠️ parcial (D-T34/D-T30) | protocolo 85–95% IC90 por bioma/estrato; OOF interno ~0,90 não é aceite |
| D-T17 | ⚠️ ativo | IC90 Maracá 0,333 em biomassa alta; nenhum IC de produto como calibrado |
| R-12 / D-T26 | ⚠️ bloqueado (avaliado) | `fitofisionomia_paired_v1.json` `c613670c…`: `avaliado_mantido_bloqueado` (`width_worse`) |
| R-11 | ✅ fechado | `support_min_n_v1`, `reissue_v2` |
| R-10 | ⏸️ adiado | só com fonte externa + decisão |
| R-17 | ⚠️ diagnóstico sem vencedor | `architecture_benchmark_v1.json`; nenhuma candidata registrada/promovida |
| R-18 / R-19 | ⏸️ backlog P2/P3 | SITS/temporal e embeddings/active learning; dependentes de G2/partições externas |

**Decisão:** retreino **continua adiado**; nenhum aceite `d_t7_acceptance_v1` assinado; **promoção impossível sem G2 final** (gate R-02 continua recusando os 11 challengers); nenhuma candidata R-17 registrada/promovida; registry `sha256=99d8ce3c4315a78dc4f9efd26c302b98846209c0d71b6349287637c8e1b7231d` (11 challengers, 0 champion); futuros retreinos, se aprovados, seriam `*_v2`/challengers com antigos preservados. Backlog mantido: R-10 (não lenhoso, fonte externa + decisão), R-18 (SITS/temporal), R-19 (embeddings/active learning), R-17 (re-avaliação só após G2/partições externas).

---

## 6. Verificação, ledger e arquivos

**Comandos e saídas:**

- `python tools/r06_readonly_retry.py` → `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`, 17 checks/10 fontes; `new_coordinates_or_eligible_data=false`).
- `python tools/update_r06_ledger_v2.py` → `r06_block_ledger_v2.json` (`ef507376…`, 10 blocos; v1 preservado `8bd79eb9…`; retry `ffa16629…`).
- `python tools/qa_raster_sweep.py` → `qa_raster_sweep_v1.json` (`68095418…`; 24 rasters, 23 warn/1 pass/0 fail/0 flags; nenhum raster regravado).
- `python tools/reproducibility_drill.py` → `reproducibility_drill_v1.json` (`7c1bc458…`; CSV/manifesto/cards byte-idênticos; contratos 11/11; bundles 0/11; relatório difere só em hashes joblib; workdir temporário ignorado).
- `python -m pytest --junitxml=data/processed/junit_p20_final.xml -q --disable-warnings` → **362 passed, 0 failed, 0 errors, 0 skipped** (`sha256=8412b388…`).

**Código/ferramentas novos/alterados:** `src/biomass_model/qa.py` (`qa_raster_sweep`), `tools/qa_raster_sweep.py`, `tools/r06_readonly_retry.py`, `tools/update_r06_ledger_v2.py`, `tools/reproducibility_drill.py`; teste novo `tests/test_qa.py` (+1).

**Preservados:** `data/reference/model_registry/registry.json` (`99d8ce3c…`), `reissue_v1.json` (`bb1f8b47…`), `reissue_v2.json` (`255f7621…`), model cards (`84a477ba…`, `05f6dfe7…`, `d74ce9b7…`), `produto_c_paragominas_2018_v1.json` (`66bb9d0d…`), `produto_c_paragominas_2018_v2_ibge_fitofisionomia.json` (`2afde345…`), `g2_draft_v1.json` (`fc1065c1…`), `g2_acceptance_current_v1.json` (`c07a49e1…`), `fitofisionomia_paired_v1.json` (`c613670c…`), `r24_ibge_fitofisionomia_v1.json` (`4ae02ab3…`), `r24_ibge_par2018_map42_v1.json` (`fbfc05f7…`), `r13_r09_acceptance_protocol_v1.json` (`dbbf022a…`), `r06_block_ledger_v1.json` (`8bd79eb9…`), `g2_pass18_report_v1.json` (`16f2522f…`), `g2_pass17_report_v1.json` (`41d47446…`), `ready_r04_v2/v3`, bundles/mapas históricos.

**Documentação:** `docs/130` atualizado (baseline 362/`8412b388…`, cabeçalho após Passo 20, linha R-06 com retry/ledger v2/drill e linha G6/QA sweep `68095418…`); `HANDOFF.md` com a seção “Passo 20 concluído — ponto de retomada (2026-12-18)”.

**Ledger `data/`:** 4 artefatos novos versionados em `data/reference/validation/` (tabela §1.1) commitados; `data/processed/reproducibility_drill/` e `data/processed/*.log`/`junit_p20_final.xml` ignorados; nenhum bruto novo em `data/raw/`. Após commit: `git status --porcelain -- data/` vazio. Nenhum champion; nenhum retreino/promoção.
