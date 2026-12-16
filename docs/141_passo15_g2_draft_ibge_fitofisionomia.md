# 141 — Passo 15: R-06/R-07 (G2 draft), R-24/R-12 (IBGE) e prontidão D-T7

**Data:** 2026-12-16 · **Base:** commit `42b3666` · **Natureza:** execução/implementação/testes; nenhum retreino, nenhuma promoção, nenhum champion; `data/` histórico somente leitura; `data/reference/` novo versionado e commitado.

**Baseline de testes:** **334 passed, 0 failed, 0 errors, 0 skipped** (`junit_p15_final.xml`, 28,1 s; `sha256=d476ebe4e7f36097b49c92e2b2889c1e1a9af72e23ce892931be5a35fadfe1e3`). Era **330** ao fim do Passo 14; **+4** testes nesta rodada (3 em `tests/test_g2_draft.py`, 1 em `tests/test_loso_evaluation.py`) e asserções novas de `ibge_raster`/`ok` em `tests/test_polygon_raster.py`. Baseline única atualizada em `docs/130`.

**Decisões registradas antes do fechamento:** `docs/135 §9` (D-T21 a D-T23 e D-T7-passo15).

---

## 1. Passo 15.1 — R-06/R-07: execução do plano de aquisição/registro

### 1.1 Revisão read-only das prioridades e artefatos locais

Revisão do plano `docs/137 §5` e checagem de artefatos locais (sem alterar dado bruto):

| Prioridade | Fontes | Estado verificado nesta janela |
|---|---|---|
| imediata | I03 PLOS2018, I04 CEDA_Manaus, I05 ORNL_SLB/FN2015 | **processadas** na linha congelada pré-2017 (3 fontes reais); artefatos presentes com SHA-256 |
| alta | I19 ForestPlots, I22 Beltrán-Alemán, I23 ForestGEO, I10 Maracá censo | **bloqueadas**: registro/termos/acesso ou dados plot-level não baixados; I10 está local (`.xlsm`) mas **não ingerível para G2** (sem altura/espécie, mesmo sítio do holdout) |
| média | I07 RAINFOR, I16 Zimbres, I17 Costa, I18 Sano, I20 AFEX, I21 GEO-TREES | **bloqueadas**: metadados ausentes (RAINFOR), dados plot-level não publicados/baixados ou login |
| bloqueada/excluída | I02, I06, I11, I12, I13, I14, I15, I08/I09 | mantidas como exclusão/benchmark/contexto; I06 (ORNL 2018) segue excluído |

**Auditoria local do censo Maracá (I10, read-only, não ingerido):** `maracá_data_base_forest-inventory.xlsm` (235.566 B, `sha256=6f77a61f2249af4230a2d4dd0063857921c6612308877c57387df81b3faef638`): **3.122 linhas × 14 colunas**, **129 parcelas**, `tree` 2.897 / `palm` 225, 4 censos (`date_C1` 2015-12-08..2016-03-04; C4 2019-01-15..2019-01-20), coordenadas 6 casas; **sem altura e sem espécie/WD por árvore**; mesmo sítio de I08 `MARACA_PPBIO` → não é independente. Bloqueio registrado.

### 1.2 Checklist CEOS por fonte + SHA-256

Comando: `python tools/run_g2_draft.py` (leitura de `data/reference/validation/independent_inventory_eligibility.csv`, `sha256` registrado no relatório).

Saídas versionadas:

| Arquivo | SHA-256 |
|---|---|
| `data/reference/validation/g2_source_checklist_v1.json` | `3c81c075b05bb7015a91420bf8bb5e0880b05e25b919dd3c5d7d0014b141153d` |
| `data/reference/validation/g2_loso_v1.json` | `5e4d68ff16c4e3044853ea17be38ab76c975251db32efe14e82e0f542da58719` |
| `data/reference/validation/g2_loso_predictions_v1.csv` | `45dedbfc62acb0740a7fc91688df489f4b628beba18e5bd7dd57275584c3c245` |
| `data/reference/validation/g2_draft_v1.json` | `fc1065c11b425a7335420abad838c55602e17f348ca1ee7926f595d7e2872ecd` |

Hashes dos artefatos brutos/congelados (tabela completa em `g2_source_checklist_v1.json.artifact_hashes`):

| Fonte | Artefato | bytes | SHA-256 |
|---|---|---:|---|
| PLOS2018 | `plos_s3.xlsx` | 116.300 | `a175fde712f5f983a08307abe1c2979318385577fca4b188a26a39ae91b630eb` |
| CEDA_MANAUS | `Manaus2014_Plots100x60m_AGB.shp` | 3.244 | `cddcaaaaa61259b0d45ab56255860e54d8daf6f5192a9c221d029374185c7505` |
| CEDA_MANAUS | `..._AGB.dbf` | 8.745 | `30fa7c663010e2c2196f24c65eff9bb63916992fbc547d554f847783430b9de0` |
| ORNL_MODERN_FN2015 | `FN_A01_2015_inventory_plots.zip` | 5.954 | `0755aebcec06bc346e926e9a8e08286391b13196c7736ed187ddec2ff6b8372e` |
| ORNL_MODERN_FN2015 | `FN_A01_2015_Inventory.csv` (extraído) | 94.914 | `dc64f4533613b293320afba83f657ddd6dfcdaa45b6e16b83319f5778fe71400` |
| FROZEN_PRE2017 | `frozen_pre2017_features.csv` | 148.859 | `b7d6d7da33818592cac41591f0633d30d8be9735c234c05875db297ca3c9a1db` |
| FROZEN_PRE2017 | `frozen_pre2017_parcels.csv` | 56.550 | `f6af931841babba91b08bbcebb83167c8d361bd71ada95cde38243963d36b71f` |
| RAINFOR (auditoria) | `tree_data.csv` | 278.359 | `fd297f5686b5d8d7ec155ba71c0133d80f3e6a6fbe38b18aa649d33f2eafeee7` |
| MARACA_PPBIO | `biomass_carbon.xlsx` | 31.795 | `7288a554d5b1fc9627a93bb261ecf8d6aed39fff0cbb585d69eaf9a813c48955` |
| MARACA_PPBIO | `location_plot.xlsx` | 16.113 | `c917a9be9d5c74dcc15b0e5ee35c0a6b2f40d71d4a8726573e1f6e9569362c45` |
| MARACA_CENSO_I10 | `maracá_data_base_forest-inventory.xlsm` | 235.566 | `6f77a61f2249af4230a2d4dd0063857921c6612308877c57387df81b3faef638` |

`protocol='ceos_source_checklist_v1'`, `n_sources=23` classificadas (tabela completa no JSON, mesma leitura de `docs/137 §5`); o relatório anexa `blocks` por fonte (o quê falta, dono, prazo):

| ID | Fonte | Status | Falta / bloqueio | Dono | Prazo |
|---|---|---|---|---|---|
| I19 | ForestPlots_network | bloqueado_acesso_por_registro | registro/termos e download dos pacotes CC-BY-SA | ciência/dados | 2027-01-27 |
| I22 | BeltranAleman2021 | bloqueado_dados_nao_baixados | dados plot-level (RR), coords/altura/WD/período a verificar | ciência/dados | 2027-01-27 |
| I23 | ForestGEO_Manaus | bloqueado_acesso_registro | acesso/registro; 1 parcela = 1 sítio | ciência/dados | 2027-01-27 |
| I10 | MARACA_CENSO_ARVORE | bloqueado_ingerivel_para_G2 | sem altura/espécie/WD por árvore; mesmo sítio de I08 | ciência/modelagem | 2027-02-10 |
| I07 | RAINFOR | bloqueado_metadados | sem área/altura/WD/espécie/data; coords ~556 m; sem AGB/ha (T3) | ciência/dados | 2027-02-10 |
| I16 | Zimbres2021 | bloqueado_plot_level_nao_publicado | dados plot-level não publicados | ciência/dados | 2027-02-10 |
| I17 | Costa2021 | bloqueado_dados_nao_baixados | dados não baixados; coords/WD a verificar | ciência/dados | 2027-02-10 |
| I18 | Sano2020 | bloqueado_dados_nao_baixados | dados não baixados; área/coords/WD a verificar | ciência/dados | 2027-02-10 |
| I20 | Cunha2021_AFEX | bloqueado_dados_nao_baixados | dados não baixados; altura/WD ausentes; documentar fertilização | ciência/dados | 2027-02-10 |
| I21 | GEO_TREES | bloqueado_acesso_login | acesso por login; dados não baixados | ciência/dados | 2027-02-10 |
| I03 | PLOS2018 | processado_condicional_frozen | área/suporte não informado; H/WD parciais; coords de sítio; pré-2017 | ciência | revisão 2027-01-31 |
| I04 | CEDA_MANAUS | processado_condicional_frozen | alometria não detalhada no shapefile; H/WD parciais; pré-2017 | ciência | revisão 2027-01-31 |
| I05 | ORNL_SLB/FN2015 | processado_condicional_frozen | FN 2015 sem polígono (ponto), subparcela 0,025 ha; 2018 excluído | ciência | revisão 2027-01-31 |

### 1.3 LOSO real (R-07) com baseline sob protocolo idêntico

Comando: `python tools/run_g2_draft.py` → `g2_loso_v1.json` / `g2_loso_predictions_v1.csv`.

Protocolo (`g2_loso_v1.json.protocol`): `target=agb_mg_ha` (linha congelada pré-2017, alvo lenhoso documentado); **48 features** (`ls_*` 32 + `elev/slope/aspect/mapbiomas_class` + `mb_*` causais, excluindo `mb_class_tm*`); `RandomForestRegressor(n_estimators=60, min_samples_leaf=3, max_depth=12, random_state=42)`; **imputação por mediana ajustada somente no treino de cada fold**; baseline simples = média do alvo no treino do fold; folds `leave-one-source-out` (`validation/source_eval.py`); filtro `validation_primary_kept` (≤25 km do treino IFN excluído); `min_test=min_train=1`; cobertura OOF **1,0**; checagem de fontes disjuntas `sources_disjoint=true`. Nenhum sítio do fold de teste entra no ajuste do modelo/imputação.

**Primary kept (n=81: PLOS 27, CEDA 23, FN 31):**

| Modelo | n | R² | RMSE | MAE | Viés | slope | sd_ratio | r |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RF baseline | 81 | **0,3171** | **60,70** | 48,09 | +0,85 | 0,308 | 0,547 | 0,563 |
| média (baseline simples) | 81 | −0,6819 | 95,26 | 83,69 | −1,00 | — | — | — |

Por fonte (RF, primary kept):

| Fonte (held-out) | n | n_train | R² | RMSE | Viés |
|---|---:|---:|---:|---:|---:|
| CEDA_MANAUS | 23 | 58 | −1,188 | 52,21 | +12,83 |
| ORNL_MODERN_FN2015 | 31 | 50 | −0,083 | 79,10 | −39,07 |
| PLOS2018 | 27 | 54 | −22,097 | 39,36 | +36,47 |

Por bioma (RF, primary kept): Amazônia n=54, R² −0,227, RMSE 68,94, viés −16,96; Cerrado n=27, R² −22,097, RMSE 39,36, viés +36,47.

Por classe MapBiomas (RF, primary kept, n explícito): classe 3 n=55 (R² −0,239, RMSE 68,91, viés −15,32); classe 4 n=19 (R² −18,461, RMSE 39,97, viés +36,96); classe 21 n=3 (R² −33,39, RMSE 30,25, viés +30,10); classes 12 n=2 e 15 n=2 → `not_reported_n_lt_3` (sem métricas). Faixas: 0–50 n=31 (RMSE 41,73, viés +37,81); 50–100 n=8 (RMSE 68,93, viés +63,29); 100–150 n=22 (RMSE 29,39, viés +0,06); 150–300 n=19 (RMSE 87,61, viés −74,05); ≥300 n=1 não reportado.

**Conjunto completo (n=104):** RF R² **0,3786**, RMSE **56,78**, MAE 46,39, viés +15,92 (slope 0,402, sd_ratio 0,614); média R² −1,1119, RMSE 104,68. Por fonte (RF): CEDA n=23 R² −1,745/RMSE 58,48/viés +30,15; FN n=31 R² 0,008/RMSE 75,71/viés −28,60; PLOS n=50 R² −14,092/RMSE 39,74/viés +36,97. Por bioma: Amazônia n=54 R² −0,226/RMSE 68,90/viés −3,58; Cerrado n=50 R² −14,092/RMSE 39,74/viés +36,97.

**Leitura:** o RF supera a média no agregado, mas **não transfere entre fontes** (R² por fonte negativo; CEDA e PLOS invertem ordenação); erro alto e regressão à média (slope 0,31; sd_ratio 0,55), coerente com R-08. É evidência LOSO real das 3 fontes congeladas, **não** validação G2 plena.

### 1.4 `ceos-check` anexado e rascunho G2

`ceos-check` (via `screen_reference_plots`, `map_year=None` → `temporal_checked=false`; metadados de definição/alometria preenchidos para 73 linhas PLOS/CEDA a partir da tabela de validação base, rastreável em `metadata_handling`):

- 104 parcelas triadas: **54 `full` / 50 `conditional`** (PLOS 50 conditional por área/suporte ausente; CEDA 23 e FN 31 full nos campos disponíveis). Primary kept: 81 = 54 full / 27 conditional.
- `criteria_pass_counts`: metadata 104, allometry 104 (texto não vazio), definition 104 (após preenchimento), area 54, coords 104, temporal 104 (não avaliado), independent 104.
- **Interpretação explícita no JSON:** `full` é triagem automática sem `criterion_temporal`; **não** significa validação CEOS plena: CEDA tem equação não detalhada, PLOS tem área/suporte desconhecido e equação de sítio, FN tem ponto sem polígono e subparcela 0,025 ha; altitude/WD por árvore são parciais/ausentes. A linha pré-2017 segue **condicional** (`docs/125`, `docs/128`).

`g2_draft_v1.json` (`schema_version=g2_draft_v1`, `status=draft`, `g2_closed=false`, `promotion_eligible=false`, `champion=false`, `registry_changed=false`; flags `nao_fecha_g2`, `rascunho_nao_validacao_oficial`, `sem_promocao`): 3 fontes reais processadas, hashes, checklist, LOSO all/primary, estratificação, `ceos_check`, 13 blocos por fonte, notas de limitação (fontes congeladas pré-2017 condicionais; 0 sítios pós-2017; Maracá holdout interno; R-24/R-13/R-09 pendências). **Nenhuma conclusão de G2 fechado e nenhuma promoção.**

### 1.5 R-13 / R-09 — decisão de fechamento (D-T22)

**Decisão registrada:** R-13 e R-09 **permanecem parciais/pendentes**; não há fechamento do aceite de 85–95% em sítios independentes nesta rodada porque (i) o G2 draft usa apenas fontes congeladas pré-2017 condicionais, (ii) **0 sítios independentes pós-2017** foram adquiridos, (iii) o Produto C real não contém sítios independentes no polígono/mapa (`docs/140 §2.1`), (iv) D-T17 (cobertura IC90 0,333 em Maracá/biomassa alta) bloqueia apresentar IC como calibrado em biomassa alta. **Dono:** ciência/modelagem. **Prazo:** revisão em **2027-01-31** (imediatamente após o primeiro conjunto independente pós-2017 adquirido/ingerido, R-06). Nenhum IC do mapa/Produto C é apresentado como calibrado em biomassa alta.

---

## 2. Passo 15.2 — R-24/R-12: camada IBGE de fitofisionomia

**Checagem read-only inicial:** `data/raw/ibge/` continha apenas `malha_2025/BR_Municipios_2025.*` (malha municipal, `LEIA-ME.txt` `sha256=5ae61d51a30abca9648c6c251899e41c5109abb02e44f90187bb8eb3954dbd5c`), sem camada de fitofisionomia; crosswalks tabulares em `data/reference/` (`fitofisionomias_crosswalk.csv`, `ibge_legenda1_para_mapbiomas.csv`, `ifn_correspondencia_ibge.csv`). Em seguida, a fonte oficial `geoftp.ibge.gov.br/.../versao_2026` foi acessada (HEAD 200, `vege_area.zip` 371.806.036 B) e a camada foi **obtida** com o comando já existente:

```powershell
python -m biomass_model.cli ibge-vegetacao --out-dir data/raw/ibge/versao_2026 --version 2026
```

**Aquisição/licença/hash (manifesto versionado `data/manifests/ibge_vegetacao_20261216T182402Z.json`, `sha256=7538092e3025c6d947086b87c7c3c0b6ce88566a83a070a8a827191796ae9040`):**

| Arquivo | bytes | SHA-256 |
|---|---:|---|
| `vege_area.zip` | 371.806.036 | `bcacc74011c86ba11ef4f4826bed38836340191208c9e98e821d52f0d68a5fb7` |
| `vege_tabelas.zip` | 14.188.091 | `cafc4fc8a909a13405a496818f63f1ddaa5419a968d029c7d04d89eb2115008c` |
| `atributos_vege.pdf` | 296.891 | `12489d47ba87087a77323951f22ebd4ad53c5b6b442109259c1c00ab3364d613` |

Licença: **IBGE — dados públicos (verificar termos de uso e citação)**; versão 2026; camada áreas `vege_area.shp` (461.530.600 B, EPSG:4674, 145.458 polígonos, campo `legenda_2` presente). Cópia/registro completo em `data/reference/validation/r24_ibge_fitofisionomia_v1.json` (`sha256=4ae02ab3cfe9a08b8493d9f408d2f39dd7a1e42a892ef83b23f853324b526568`).

**Rasterização alinhada ao mapa de Paragominas 2018 (5 km, 30 m, EPSG:32722):**

```powershell
python -m biomass_model.cli fitofisionomia --vector data/raw/ibge/versao_2026/areas/vege_area.shp `
  --template data/processed/validation_base/par2018_agb_5km_30m_degrad.tif `
  --out data/processed/fitofisionomia/par2018_5km_ibge_legenda2.tif --attribute legenda_2
```

- Saída: 3 classes (Floresta Ombrófila Densa Submontana 16.238 px / 1.461,42 ha; Pecuária (pastagens) 7.868 px / 708,12 ha; Vegetação Secundária 4.794 px / 431,46 ha); `par2018_5km_ibge_legenda2.json` (`sha256=c7535659a5945b029baef1fceab1da93c6b242eec4a840dc024b61a8e30f6bec`); raster `sha256=8aa0082b9bb93a815cba5c1369beb04975b60c7eeb859458d128ab1b1decd8fc`.
- **Validação de CRS/grade:** `crs_equal=true`, `transform_equal=true`, `shape_equal=true` (EPSG:32722, 170×170, pixel 30×−30 m, `all_touched=false`).

**Paridade temática (reconciliação IBGE × MapBiomas na mesma grade):**

```powershell
python -m biomass_model.cli fitofisionomia-reconcile --fit-raster data/processed/fitofisionomia/par2018_5km_ibge_legenda2.tif `
  --mapbiomas-raster data/processed/fitofisionomia/par2018_5km_mapbiomas_class.tif `
  --codes data/processed/fitofisionomia/par2018_5km_ibge_legenda2.json `
  --out data/processed/fitofisionomia/par2018_5km_ibge_mapbiomas_reconcile.csv
```

`sha256=5ed7540c7a294e525c292e13306981397c15b8f5c639813bafe811944c94b266`; 28.890 px / 2.600,10 ha; grupos IBGE: `forest` 1.461,42 ha (56,2%), `anthropogenic` 708,12 ha (27,2%), `secondary` 430,56 ha (16,6%). É composição/coerência, **não acurácia**.

**Produto C v2 — `by_fitofisionomia` real reaberto:**

```powershell
python tools/run_produto_c_ibge_fitofisionomia.py
```

Saída `data/processed/produto_c/produto_c_paragominas_2018_v2_ibge_fitofisionomia.json` e cópia versionada `data/reference/validation/produto_c_paragominas_2018_v2_ibge_fitofisionomia.json` (`sha256=2afde345a860edb6eccff867eeb25d07f3833a99c4faeac519802322f46aac4d`):

- `fitofisionomia_source="ibge_raster"`, `by_fitofisionomia_status="ok"`, `fitofisionomia_substitute=null` (substituto não usado nesta saída); mesma área analisada/total de v1 (1.445,58 ha; 279.260,28 Mg; `stock_sum_check.matches=true`), experimental, sem champion.
- `by_fitofisionomia`: Floresta Ombrófila Densa Submontana 989,01 ha / 194,53 Mg ha⁻¹ / 192.392,12 Mg; Pecuária (pastagens) 154,71 ha / 183,88 / 28.448,71 Mg; Vegetação Secundária 301,86 ha / 193,54 / 58.419,45 Mg.
- **v1 preservado** (`data/reference/validation/produto_c_paragominas_2018_v1.json`, `sha256=66bb9d0d73a5575963ec89efe92df0bff347976a25f95c9756650f55901ba8c2`).
- **Alternativa temporária reafirmada:** `mapbiomas_groups_temporary_v1` (`is_ibge=false`) permanece nomeada para mapas/áreas sem camada IBGE; nunca rotulada como IBGE. `by_fitofisionomia` real OK para o mapa de Paragominas 2018; outros mapas/anos exigem rasterizar na respectiva grade. Preditor de fitofisionomia não é adicionado sem ganho em validação espacial (ADR-0029).

---

## 3. Passo 15.3 — Prontidão de retreino D-T7 e promoção

| Item D-T7 | Status | Evidência |
|---|---|---|
| 10a.1 alvo misturado resolvido | ✅ | `docs/134 §1.0`, testes de alvo/target_observations |
| 10b decisões P escritas | ✅ | `docs/135` D-T1–D-T23 + forma de aceite §6 |
| D-T6 / D-T13 exportação versionada | ✅ | `ready_r04_v2`/`v3` (599 linhas; `29ed02f2…`; manifesto `b4ad7a34…`); 30 CSVs congelados — `docs/138 §2`, `docs/139 §1` |
| R-20 extrator Landsat no mapa | ✅ | `test_landsat_map_parity.py` — `docs/138 §3` |
| R-21 `history_start`/janela | ✅ | default 2007 + paridade — `docs/138 §3` |
| R-22 `by_class` n explícito | ✅ | todas as classes com n/status/motivo — `docs/138 §3` |
| R-14 validação de features/reprodutibilidade | ✅ | `docs/140 §3` |
| R-24 fitofisionomia IBGE | ✅ reaberto (camada/licença/hash/raster/paridade) | `r24_ibge_fitofisionomia_v1.json`; Produto C v2 `ibge_raster/ok` — `docs/141 §2`; mapas/anos adicionais exigem rasterização própria |
| R-06 / R-07 G2 real | ⚠️ parcial | checklist + hashes + LOSO real + `g2_draft_v1.json` (`g2_closed=false`); 3 fontes pré-2017 condicionais; 0 sítios pós-2017 — `docs/141 §1` |
| R-13 validação de campo/estoque | ⚠️ parcial | Produto C v1/v2 experimentais; 0 sítios independentes no polígono vs ≥30 critério do projeto; dono ciência/modelagem; revisão 2027-01-31 — `docs/141 §1.5` |
| R-09 aceite 85–95% independente | ⚠️ parcial | OOF interno ~0,90; aceite em sítios independentes não avaliável sem R-06; D-T17 bloqueia IC calibrado em biomassa alta; revisão 2027-01-31 |
| R-11 política de suporte mínimo | ✅ | `support_min_n_v1`, `reissue_v2` — `docs/137 §2` |

**Decisão:** retreino **continua adiado**. Nenhum aceite `d_t7_acceptance_v1` foi assinado (forma em `docs/135 §6`); se o dono optar por seguir com pendências residuais (ex.: R-24 em outros mapas/anos), o aceite exige escopo restrito, defeito no model card, `approved_by` + data e prazo de revisão, e não pode cobrir mudança de população não diagnosticada. **Promoção segue impossível sem G2 real**: o gate R-02 continua recusando os 11 challengers; nenhuma candidata R-17 é registrada/promovida. **Registry intacto** (`sha256=99d8ce3c4315a78dc4f9efd26c302b98846209c0d71b6349287637c8e1b7231d`, 11 challengers, 0 champion). Backlog mantido: R-10 (não lenhoso, só com fonte externa + decisão), R-18 (piloto SITS/temporal), R-19 (embeddings/active learning), P2/P3 dependentes de G2/partições externas.

---

## 4. Verificação, ledger e arquivos

**Comandos e saídas:**

- `python -m pytest --junitxml=junit_p15_final.xml -q --disable-warnings` → **334 passed, 0 failed, 0 errors, 0 skipped** (arquivo local `data/processed/junit_p15_final.xml`, `sha256=d476ebe4e7f36097b49c92e2b2889c1e1a9af72e23ce892931be5a35fadfe1e3`).
- `python tools/run_g2_draft.py` → 4 relatórios com hashes na tabela §1.2.
- `python -m biomass_model.cli ibge-vegetacao --out-dir data/raw/ibge/versao_2026 --version 2026` → 4 downloads, shapefile `vege_area.shp`; manifesto `7538092e…`.
- `python -m biomass_model.cli fitofisionomia ...` → 3 classes; raster `8aa0082b…`, codes `c7535659…`.
- `python -m biomass_model.cli fitofisionomia-reconcile ...` → CSV `5ed7540c…`.
- `python tools/run_produto_c_ibge_fitofisionomia.py` → v2 `2afde345…`.
- `python tools/audit_r24_ibge.py` → `r24_ibge_fitofisionomia_v1.json` `4ae02ab3…`.

**Artefatos versionados novos em `data/` (commitados nesta rodada):**

| Arquivo | SHA-256 |
|---|---|
| `data/reference/validation/g2_source_checklist_v1.json` | `3c81c075b05bb7015a91420bf8bb5e0880b05e25b919dd3c5d7d0014b141153d` |
| `data/reference/validation/g2_loso_v1.json` | `5e4d68ff16c4e3044853ea17be38ab76c975251db32efe14e82e0f542da58719` |
| `data/reference/validation/g2_loso_predictions_v1.csv` | `45dedbfc62acb0740a7fc91688df489f4b628beba18e5bd7dd57275584c3c245` |
| `data/reference/validation/g2_draft_v1.json` | `fc1065c11b425a7335420abad838c55602e17f348ca1ee7926f595d7e2872ecd` |
| `data/reference/validation/r24_ibge_fitofisionomia_v1.json` | `4ae02ab3cfe9a08b8493d9f408d2f39dd7a1e42a892ef83b23f853324b526568` |
| `data/reference/validation/produto_c_paragominas_2018_v2_ibge_fitofisionomia.json` | `2afde345a860edb6eccff867eeb25d07f3833a99c4faeac519802322f46aac4d` |
| `data/manifests/ibge_vegetacao_20261216T182402Z.json` | `7538092e3025c6d947086b87c7c3c0b6ce88566a83a070a8a827191796ae9040` |

**Código/ferramentas novos:** `src/biomass_model/validation/g2_draft.py` (hashes, métricas OOF estratificadas com `min_n=3`, montagem do draft explícito), `src/biomass_model/validation/source_eval.py` (`return_oof=True`), `tools/run_g2_draft.py`, `tools/audit_r24_ibge.py`, `tools/run_produto_c_ibge_fitofisionomia.py`; testes `tests/test_g2_draft.py` e `tests/test_loso_evaluation.py` (+ `tests/test_polygon_raster.py` asserções `ibge_raster`/`ok`).

**Preservados/não tocados:** `data/reference/model_registry/registry.json` (`99d8ce3c…`), `reissue_v1.json` (`bb1f8b47…`), `reissue_v2.json` (`255f7621…`), `produto_c_paragominas_2018_v1.json` (`66bb9d0d…`), `frozen_pre2017_features.csv` (`b7d6d7da…`), `frozen_pre2017_parcels.csv` (`f6af9318…`), `ready_r04_v2/v3`, bundles/mapas históricos. Nenhum champion; nenhum retreino/promoção. `data/raw/ibge/versao_2026` (≈900 MB com shapefile) é ignorado pelo Git; a proveniência está no manifesto e nos hashes versionados. `data/` rastreado limpo após commit.

**Limitações:** G2 draft é condicional/pré-2017 e não fecha G2; LOSO mostra baixa transferência entre fontes; altura/WD/área seguem ausentes/parciais em várias fontes; IBGE 1:250.000 é mais grosseira que o mapa de 30 m e só foi rasterizada para a janela de Paragominas 2018; R-13/R-09 permanecem pendentes de sítios independentes pós-2017; D-T17 impede apresentar IC como calibrado em biomassa alta.
