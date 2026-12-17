# 145 — Passo 19: G0/G7 model card, G2 acceptance runner (dry-run), protocolo R-13/R-09, ledger R-06 e D-T7

**Data:** 2026-12-17 · **Base:** commit `9cb8d11` · **Natureza:** implementação/testes/auditoria read-only; nenhum retreino, nenhuma promoção, nenhum champion; `data/` histórico somente leitura; novos artefatos pequenos em `data/reference/` versionados/commitados.

**Baseline de testes:** **361 passed, 0 failed, 0 errors, 0 skipped** (`junit_p19_final.xml`, 27,0 s; `sha256=3d5b5ceedd3a941c68bc981909a697f8156222b86cb2236f6f9d81f17cc71777`). Era **342** ao fim do Passo 18; **+19** testes nesta rodada (`tests/test_model_card.py` 16 — 1 positivo + 15 negativos; `tests/test_g2_acceptance.py` 3). Baseline única atualizada em `docs/130`.

**Decisões registradas antes do código:** `docs/135 §13` — D-T32 (model card `model_card_v1`), D-T33 (G2 acceptance runner `g2_acceptance_runner_v1` dry-run), D-T34 (protocolo R-13/R-09), D-T35 (ledger/templates R-06) e D-T7-passo19.

---

## 1. Passo 19.0 — fechamentos de baixo risco

### 1.1 Evidências pequenas novas/versionadas

| Arquivo novo | bytes | SHA-256 |
|---|---:|---|
| `data/reference/validation/model_card_produto_c_paragominas_2018_v1.json` | 6.161 | `84a477bae5983f9c5f1608f1a626ea072f7e8f92f125f66ebfe92d62c5cd0538` |
| `data/reference/validation/model_card_produto_c_paragominas_2018_v2.json` | 6.443 | `05f6dfe7fae728239449741c059dd4e04b3d85c72e122929d286aac881fea28f` |
| `data/reference/validation/model_card_reissue_v2.json` | 10.571 | `d74ce9b7731d37a67f125ca6a409030fae227bb50f5453b1f9acfbdb3a03159a` |
| `data/reference/validation/g2_acceptance_current_v1.json` | 3.481 | `c07a49e1fdbb2ccadf9c0e99c90f3cd5b4a22f5522972f29c3ba5e37aea86dfe` |
| `data/reference/validation/r06_block_ledger_v1.json` | 18.637 | `8bd79eb9cd1ac5d9562fdf8cc900ac3c4d04063f2c0b06e25bb5d9586204116d` |
| `data/reference/validation/r13_r09_acceptance_protocol_v1.json` | 2.302 | `dbbf022a9dc6a5c28970d8e0b19d81008ca1615ca80e524bb28e3e085eb049cb` |

Nenhum novo manifesto em `data/manifests/` necessário nesta rodada; nenhum artefato histórico/registry/bundle/mapa foi alterado.

### 1.2 Verificação de `docs/135 §10–§12` (agora também §13)

Comando (`python -X utf8 -c` com regex `^\| D-T.. ` e contagem de seções):

- IDs únicos: `D-T24`–`D-T34` cada 1; `D-T7-passo16/17/18/19` cada 1.
- Seções únicas: `## 10. Decisões P do Passo 16` 1; `## 11. Decisões P do Passo 17` 1; `## 12. Confirmações e decisões P do Passo 18` 1; `## 13. Decisões P do Passo 19` 1.
- Notas de resultado presentes: D-T26 e D-T24 (`Resultado Passo 17`). Sem duplicidade; nenhuma correção necessária.

### 1.3 Ledger único de bloqueios R-06 (`r06_block_ledger_v1.json`, `8bd79eb9…`)

Consolidado a partir de `g2_pass18_report_v1.json` (`16f2522f…`), com checklist CEOS pré-preenchido, template de pedido, licença, dono, prazo e próximo comando; qualquer resposta entra por `ceos_source_checklist_v1` + SHA-256 + ingestão canônica (`tree_source_v1`/`tree_reproducible=true` se tree-level) + LOSO real sob baseline idêntica + `tools/run_g2_acceptance.py`. Acesso só por comando/API read-only; login/pedido permanece bloqueio formal, sem simular acesso.

| Fonte | O que falta | Licença | Dono | Prazo | Próximo comando/ação |
|---|---|---|---|---|---|
| I22 PSM-01/02/03 | coords oficiais; 3 parcelas; PSM-03 0,192 ha; altura 341/676 | CC BY 4.0 | ciência/dados | 2027-01-31 | pedir via ForestPlots.net/autores; após: `python tools/ingest_beltran_aleman.py` + `python tools/run_g2_acceptance.py` |
| I20 AFEX B1P1..B4P8 | coords das 32 parcelas; sem altura total; decisão de fertilização (controle n=4) | OGL-UK-3.0 | ciência/dados | 2027-01-31 | pedir autores/EIDC + decisão de desenho; após: `python tools/ingest_afex.py` + runner |
| I19 ForestPlots | registro/login e termos; pacotes/metadados (PSM + rede) | termos + CC-BY-SA | ciência/dados | 2027-01-31 | concluir registro; após: checklist + SHA + ingestão + LOSO + runner |
| I23 ForestGEO | acesso/registro; 1 parcela = 1 sítio | termos ForestGEO | ciência/dados | 2027-01-31 | solicitar acesso; após: checklist + SHA + ingestão + LOSO + runner |
| I10 Maracá censo | sem altura/espécie/WD; mesmo sítio holdout I08 (proibido em D-T25) | CC BY 4.0 | ciência/modelagem | 2027-02-10 | não usar para G2; só auditoria/sensibilidade |
| I07 RAINFOR | área/altura/WD/espécie/data; coords ~556 m; sem AGB/ha | OGL-UK-3.0 | ciência/dados | 2027-02-10 | pedir metadados completos; após: pipeline |
| I16 Zimbres | base plot-level não pública (Figshare só PDF; 1.373 parcelas campo + LiDAR) | CC BY 4.0 artigo; dados a confirmar | ciência/dados | 2027-02-10 | pedir tabela plot-level aos autores; após: pipeline |
| I17 Costa | dados plot-level não baixados; coords/WD a verificar | a confirmar | ciência/dados | 2027-02-10 | localizar depósito/licença; após: pipeline |
| I18 Sano/Bispo | 15 parcelas 0,10 ha de 2014 (pré-2017) → não elegível D-T25 | artigo MDPI; dados a confirmar | ciência/dados | 2027-02-10 | usar só contexto/condicional; não fecha vaga |
| I21 GEO-TREES | acesso por login; dados não baixados | termos GEO-TREES | ciência/dados | 2027-02-10 | solicitar login/termos; após: pipeline |

### 1.4 Nenhum item D-T25 fechado por decreto

`g2_acceptance_current_v1.json` (`c07a49e1…`, dry-run do conjunto atual com `real_data_confirmed=false`) confirma: **`status=blocked`**, `g2_closed=false`, `n_eligible=0`; falhas `temporal_not_evaluated`, `stratum_Amazônia_count_0_lt_30`, `stratum_Cerrado_count_0_lt_30`. `by_stratum`: Amazônia n_total=89/n_eligible=0/faltam 30; Cerrado n_total=50/n_eligible=0/faltam 30. **`criterion_temporal` permanece não avaliado (`map_year=None`) na linha congelada pré-2017** (104 observações; `temporal_checked=False`); I22 (map_year=2018) e I20 (map_year=2019) têm temporal avaliado, mas falham `coords_missing_or_coarse` (e I22 PSM-03 também `area_lt_min`). Nenhum conjunto condicional foi promovido a elegível.

---

## 2. Passo 19 — G0/G7: model card e changelog experimental (D-T32)

Implementado `src/biomass_model/model_card.py` (`MODEL_CARD_SCHEMA_VERSION="model_card_v1"`) com validador fail-closed: exige `schema_version`, `card_id`/`artifact_type`/`artifact_version`, status `experimental=true`/`champion=false`/`mrv_ready=false`/`mrv_status`, domínio efetivo (`source`, `domain_kind`, `domain_classes`, `supported_classes` ou `supported_classes_by_model`, `support_policy.version` e `min_support_n>=1`), alvo (`version`, `definition`, `woody_fallback_excluded=true`), grade para produto/mapa (`resolution_m>0`, `crs`, `year`, `source`), hashes SHA-256 válidos (64 hex, não vazio), limitações com `ticket`+`description` e changelog com `date`+`commit`+`change`; rejeita card sem domínio/suporte/hashes/limitações/changelog ou que alegue MRV/champion. Testes `tests/test_model_card.py` (1 positivo + 15 negativos parametrizados) passam.

Gerador: `python tools/build_model_card.py` → 3 cards versionados, todos válidos (`experimental=true`, `champion=false`, `mrv_ready=false`, `mrv_status=not_MRV`, 13 limitações com F1–F4/D-T17/D-T25/R-24-D-T24/R-12-D-T26/D-T26/D-T8/R-13/R-09/D-T7; changelog com data/commit):

| Card | Artefato | hashes | Validação | SHA-256 |
|---|---|---:|---|---|
| `model_card_produto_c_paragominas_2018_v1.json` | Produto C v1 (`66bb9d0d…`; substituto nomeado `mapbiomas_groups_temporary_v1`) | 8 | `valid=true`, 13 limitações, 2 changelog | `84a477ba…` |
| `model_card_produto_c_paragominas_2018_v2.json` | Produto C v2 (`2afde345…`; IBGE `ibge_raster`/`ok`; inclui hashes do raster/codes/vector IBGE) | 11 | `valid=true`, 13 limitações, 2 changelog | `05f6dfe7…` |
| `model_card_reissue_v2.json` | conjunto canônico `reissue_v2` (11 challengers, 0 champion; hashes de registry/reissue_v1/reissue_v2/ready_r04_v3+manifesto/11 bundle+contract+contract_file) | 38 | `valid=true`, 13 limitações, 2 changelog | `d74ce9b7…` |

Os cards trazem `gates_assessment` explícito: G0 = `partial_experimental_model_card_only_not_complete_for_MRV` (fecha a lacuna de card para o status experimental; **não** afirma G0 completo para MRV), G2 = `open_g2_draft_no_final_validation_D-T25`, G3 = `blocked_D-T17_high_biomass_IC_not_calibrated`, G4 = `partial_IBGE_raster_stratification_named_substitute_fallback`, G6 = `partial_QA_warn`, G7 = `experimental_changelog_present`. Nenhum bundle/registry/mapa histórico foi alterado; G2 não foi tocado.

---

## 3. Passo 19 — R-06: G2 acceptance runner (dry-run) (D-T33)

Implementado `src/biomass_model/validation/g2_acceptance.py` (`G2_ACCEPTANCE_SCHEMA_VERSION="g2_acceptance_runner_v1"`, `evaluate_g2_acceptance`), com validação D-T25: ≥30 parcelas independentes pós-2017 (`min_year=2018`) por bioma/estrato; CEOS sem falha crítica com `criterion_temporal` avaliado (`temporal_checked=True` e `map_year≠None`); coords ≤30 m ou ≥4 casas; área ≥0,25 ha; H/WD documentados ou `tree_reproducible=true`; independência (`independent=true` e `used_in_fit=false`); exclusão do holdout I08 (`MARACA_PPBIO`/`is_holdout_i08`); checagens do LOSO (schema, `n_oof`, `oof_coverage`, `overall`, `by_source`, `folds` sem vazamento, `leakage_checks.sources_disjoint`/`preprocess_fit_on_train_only`). Saída `status=closed|blocked` com `failures`, `failures_by_source` (n_total/n_eligible/reasons), `by_stratum`, `checks`; **`g2_closed=true` só com todos os critérios + `real_data_confirmed=True` explícito**; sem a flag adiciona `real_data_not_confirmed` e retorna `blocked`. Testes `tests/test_g2_acceptance.py` (3): fixture bloqueada (pré-2017/sem temporal → blocked), fixture sintética que cumpre D-T25 com 30 parcelas em cada bioma (closed só com `real_data_confirmed=True`; sem flag → blocked `real_data_not_confirmed`), holdout I08/`used_in_fit` nunca fecham.

**Execução atual (read-only):** `python tools/run_g2_acceptance.py` → `data/reference/validation/g2_acceptance_current_v1.json` (`c07a49e1…`). Entrada: 104 frozen pré-2017 + 3 I22 + 32 AFEX (fontes CEDA 23, FN 31, PLOS 50, BELTRAN_ALEMAN 3, AFEX 32); LOSO de `g2_loso_v1.json` (`loso_ok=true`; cobertura OOF 1,0; folds sem vazamento); `holdout_i08_excluded=true`; `temporal_evaluated=false`; **status `blocked`**, `g2_closed=false`, `n_eligible=0`. `failures`: `temporal_not_evaluated`, `stratum_Amazônia_count_0_lt_30`, `stratum_Cerrado_count_0_lt_30`. `failures_by_source`: AFEX 32 → coords/ceos_coords 32; BELTRAN 3 → coords 3, area/ceos_area 1; CEDA 23 → pre-2017/height_wd/temporal 23; FN 31 → pre-2017/height_wd/temporal 31; PLOS 50 → pre-2017/area/height_wd/temporal/ceos_area 50. Nenhum G2 final foi gerado; `promotion_eligible=false`, `registry_changed=false`, `champion=false`.

---

## 4. Passo 19 — R-13/R-09: protocolo de aceite pré-definido (D-T34)

`r13_r09_acceptance_protocol_v1.json` (`dbbf022a…`, `status=blocked_without_real_data`; decisão D-T34 em `docs/135 §13`):

- **R-09:** fechamento exige cobertura IC90 empírica **85–95%** em sítios independentes pós-2017, reportada por bioma/estrato com `n` explícito e largura média do IC, sob `cv_plus`/`grouped_conformal` (nominal 0.90); respeita D-T17 (nenhum IC de produto como calibrado em biomassa alta até correção validada), D-T30/D-T27; sem holdout I08 nem condicionais pré-2017.
- **R-13:** fechamento exige validação de estoque/IC do Produto C em sítios independentes dentro/ao redor do polígono, com `stock_sum_check.matches=true` (Σ densidade×área), `uncertainty` D-T10 com `covered_components`/`not_covered_components` declarados (ausente=`not_available`, nunca zero), `fitofisionomia_source`/`by_fitofisionomia_status` reportados, AOA declarada, n ≥30 parcelas independentes, sem holdout I08.
- Sem dados reais elegíveis o status permanece **`blocked_without_real_data`**; **nenhum número de aceitação foi produzido**. Nenhum executor de aceitação foi executado/necessário nesta rodada além do protocolo versionado.

---

## 5. Passo 19 — R-24/D-T24 (opcional) e D-T7

- **R-24/D-T24:** sem novo mapa-template demandado; D-T31/D-T24 mantidas (IBGE 1:250k v2026 oficial per-map para estratificação/reporte, não preditor D-T26). Preservados `r24_ibge_fitofisionomia_v1.json` (`4ae02ab3…`), `r24_ibge_par2018_map42_v1.json` (`fbfc05f7…`), Produto C v2 (`2afde345…`) e v1 (`66bb9d0d…`), substituto `mapbiomas_groups_temporary_v1` (`is_ibge=false`). Nenhuma rasterização nova.

**Matriz D-T7 atualizada (Passo 19):**

| Item D-T7 | Status | Evidência |
|---|---|---|
| 10a.1 alvo misturado resolvido | ✅ fechado | `docs/134 §1.0`; testes de alvo |
| 10b decisões P escritas | ✅ fechado | `docs/135` D-T1–D-T34 + §13 + forma de aceite §6 |
| D-T6 / D-T13 exportação versionada | ✅ fechado | `ready_r04_v2/v3` (599 linhas; `29ed02f2…`; manifesto `b4ad7a34…`) |
| R-08 / D-T14 | ✅ fechado (decisão: não adotar) | `docs/139 §2`, `calibration_r08_v1.json` |
| R-20 / R-21 / R-22 / R-14 | ✅ fechados | `docs/138 §3`, `docs/140 §3` |
| R-24 / D-T24 | ✅ fechado para fonte/estratificação por mapa | `4ae02ab3…`, `fbfc05f7…`, `2afde345…`, modelo G4 declarado no card |
| G0/G7 model card experimental | ✅ lacuna de card fechada para status experimental (não MRV completo) | 3 cards `model_card_v1` + validador + 16 testes; hashes `84a477ba…`, `05f6dfe7…`, `d74ce9b7…`
| R-06 / G2 real | ⚠️ parcial/bloqueado | runner dry-run `g2_acceptance_current_v1.json` (`c07a49e1…`): `blocked`, 0/30 em Amazônia e Cerrado, temporal não avaliado na linha congelada; ledger `r06_block_ledger_v1.json` (`8bd79eb9…`); G2 `draft`/`g2_closed=false` |
| R-13 | ⚠️ parcial (D-T34/D-T30) | protocolo `r13_r09_acceptance_protocol_v1.json` (`dbbf022a…`) status blocked; 0 sítios independentes no polígono vs ≥30; revisão 2027-01-31 |
| R-09 | ⚠️ parcial (D-T34/D-T30) | protocolo 85–95% por bioma/estrato/cv_plus/grouped_conformal; OOF interno ~0,90 não é aceite; revisão 2027-01-31 |
| D-T17 | ⚠️ ativo | IC90 Maracá 0,333 em biomassa alta; nenhum IC de produto como calibrado |
| R-12 / D-T26 | ⚠️ bloqueado (avaliado) | `fitofisionomia_paired_v1.json` (`c613670c…`): `avaliado_mantido_bloqueado` (`width_worse`); sem retreino/registry/champion |
| R-11 | ✅ fechado | `support_min_n_v1`, `reissue_v2` |
| R-10 | ⏸️ adiado | só com fonte externa + decisão |
| R-17 | ⚠️ diagnóstico sem vencedor | `architecture_benchmark_v1.json`; nenhuma candidata registrada/promovida |
| R-18 / R-19 | ⏸️ backlog P2/P3 | SITS/temporal e embeddings/active learning; dependentes de G2/partições externas |

**Decisão:** retreino **continua adiado**; nenhum aceite `d_t7_acceptance_v1` assinado (escopo restrito, defeito no model card com ticket, `approved_by`+data, prazo de revisão; não cobre mudança de população não diagnosticada). **Promoção impossível sem G2 final** (gate R-02 continua recusando os 11 challengers); nenhuma candidata R-17 registrada/promovida; registry `sha256=99d8ce3c4315a78dc4f9efd26c302b98846209c0d71b6349287637c8e1b7231d` (11 challengers, 0 champion); futuros retreinos, se aprovados, seriam `*_v2`/challengers com antigos preservados. Backlog mantido: R-10 (fonte externa + decisão), R-18 (SITS/temporal), R-19 (embeddings/active learning), R-17 (re-avaliação só após G2/partições externas).

---

## 6. Verificação, ledger e arquivos

**Comandos e saídas:**

- `python tools/build_model_card.py` → 3 cards válidos (`84a477ba…`, `05f6dfe7…`, `d74ce9b7…`); validação `valid=true`; `n_limitations=13`; `n_hashes=8/11/38`; status experimental/champion false/mrv_ready false.
- `python tools/run_g2_acceptance.py` → `g2_acceptance_current_v1.json` (`c07a49e1…`); `status=blocked`, `g2_closed=false`, `n_eligible=0`; falta 30 em Amazônia e 30 no Cerrado; `temporal_not_evaluated`; `loso_ok=true`; `holdout_i08_excluded=true`.
- `python tools/build_r06_ledger.py` → `r06_block_ledger_v1.json` (`8bd79eb9…`, 10 blocos com templates/checklist/próximo comando) e `r13_r09_acceptance_protocol_v1.json` (`dbbf022a…`, `blocked_without_real_data`).
- `python -m pytest --junitxml=data/processed/junit_p19_final.xml -q --disable-warnings` → **361 passed, 0 failed, 0 errors, 0 skipped** (`sha256=3d5b5ceedd3a941c68bc981909a697f8156222b86cb2236f6f9d81f17cc71777`).

**Código/ferramentas novos:** `src/biomass_model/model_card.py`, `src/biomass_model/validation/g2_acceptance.py`, `tools/build_model_card.py`, `tools/run_g2_acceptance.py`, `tools/build_r06_ledger.py`; testes `tests/test_model_card.py` (16) e `tests/test_g2_acceptance.py` (3).

**Preservados:** `data/reference/model_registry/registry.json` (`99d8ce3c…`), `reissue_v1.json` (`bb1f8b47…`), `reissue_v2.json` (`255f7621…`), `produto_c_paragominas_2018_v1.json` (`66bb9d0d…`), `produto_c_paragominas_2018_v2_ibge_fitofisionomia.json` (`2afde345…`), `g2_draft_v1.json` (`fc1065c1…`), `g2_loso_v1.json` (`5e4d68ff…`), `fitofisionomia_paired_v1.json` (`c613670c…`), `afex_2021_ingest_v1.json` (`643f6929…`), `beltran_aleman_2021_ingest_v1.json` (`63cf4c57…`), `r24_ibge_fitofisionomia_v1.json` (`4ae02ab3…`), `r24_ibge_par2018_map42_v1.json` (`fbfc05f7…`), `g2_pass18_report_v1.json` (`16f2522f…`), `ready_r04_v2/v3`, bundles/mapas históricos.

**Ledger `data/`:** novos versionados em `data/reference/validation/` listados em §1.1 (commitados); `data/processed/` (junit p19, logs) ignorado; nenhum novo bruto grande em `data/raw/`. Após commit: `git status --porcelain -- data/` vazio. Nenhum champion; nenhum retreino/promoção.
