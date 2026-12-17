# 142 — Passo 16: fechamentos, R-06 (fonte pós-2017 I22), R-24 generalizado e D-T7

**Data:** 2026-12-17 · **Base:** commit `2ba82fc` · **Natureza:** execução/implementação/testes; nenhum retreino, nenhuma promoção, nenhum champion; `data/` histórico somente leitura; novos artefatos em `data/reference/` versionados/commitados.

**Baseline de testes:** **337 passed, 0 failed, 0 errors, 0 skipped** (`junit_p16_final.xml`, 37,6 s; `sha256=da94408d716c680aeebd0a0b31e0274a7c915d7ff7a041ca94c096d3aa23553f`). Era **334** ao fim do Passo 15; **+3** testes nesta rodada (`tests/test_beltran_aleman.py` 2 + `tests/test_g2_draft.py` 1 novo `ceos_coverage_summary`). Baseline única atualizada em `docs/130`.

**Decisões registradas antes do código:** `docs/135 §10` (D-T24 escopo do raster IBGE; D-T25 critério de fechamento de G2; D-T26 fitofisionomia como preditor bloqueada sem teste pareado; D-T27 R-13/R-09 parciais até G2 final).

---

## 1. Passo 16.0 — fechamentos de baixo risco

### 1.1 Versionamento de evidências pequenas novas

Novos artefatos em `data/reference/validation/` (pequenos, versionados e commitados; nenhum novo manifesto em `data/manifests/` nesta rodada — a camada IBGE usa o manifesto do Passo 15 `ibge_vegetacao_20261216T182402Z.json`, `sha256=7538092e3025c6d947086b87c7c3c0b6ce88566a83a070a8a827191796ae9040`):

| Arquivo novo | bytes | SHA-256 |
|---|---:|---|
| `g2_draft_coverage_v1.json` | 9.537 | `222b5eef3745ccf084bc1b2267e793619e481ecad1332795e4184d35e995de1d` |
| `beltran_aleman_2021_source_checklist_v1.json` | 4.396 | `13bf45ae1dd0a1daa46df86f5ac53e28dde164ba0839d0f56f0526b3f9dbf290` |
| `beltran_aleman_2021_observations_v1.csv` | 3.000 | `c90751e2ea499c829d23d46aaf092d25bde67b39dfc8ce1f52025e15f410476e` |
| `beltran_aleman_2021_ingest_v1.json` | 7.413 | `63cf4c57c0f68a9f9bc09e238c62f05af09acdb7885e862e3bce46fe4c0ea730` |
| `g2_pass16_report_v1.json` | 9.781 | `723f7d09522d8b15a35344f6a4109fe17b808b176198b211b8b65916d0831a1c` |
| `r24_ibge_par2018_map42_v1.json` | 6.085 | `fbfc05f774a625e728610f9da334d553fec505fd2999263a1abbdcc3d48efbe7` |

Hashes conferidos por `hashlib.sha256` após a geração; os documentos abaixo registram comando e saída.

### 1.2 Cobertura real do G2 draft (comando: `python tools/audit_g2_coverage.py`)

Relatório `g2_draft_coverage_v1.json` (lido da linha congelada; mesmo `screen_reference_plots`, `map_year=None`):

- **104 parcelas totais:** 54 `full` + 50 `conditional`. Critérios falhos: **`criterion_area` 50** (PLOS), **`project_criterion_buffer` 23** (PLOS ≤25 km do treino IFN); metadata/allometry/definition/coords/independent = 0 falhas após preenchimento de 73 linhas PLOS/CEDA a partir da validação base; **`criterion_temporal` não avaliado** (`temporal_checked=false`; anos distintos por sítio).
- **Primary kept (n=81):** 54 `full` + 27 `conditional`; falha apenas de **`criterion_area` 27** (PLOS). Por fonte:
  - CEDA_MANAUS: n=23, 23 `full`, nenhum critério falho;
  - ORNL_MODERN_FN2015: n=31, 31 `full`, nenhum critério falho;
  - PLOS2018: n=27, 27 `conditional`, `criterion_area`=27 (área/suporte não informado; 23/50 excluídas por proximidade ≤25 km).
- **Leitura:** `full` é triagem automática dos campos disponíveis, sem `criterion_temporal`, e não equivale a validação CEOS plena (CEDA sem equação detalhada; FN ponto/subparcela 0,025 ha; PLOS sem área). A linha pré-2017 permanece condicional.

**Lacuna para o critério do projeto (`D-T25`; não é critério CEOS):** ≥30 parcelas **independentes pós-2017** por bioma/estrato, CEOS sem falha crítica, coords ≤30 m/4 casas, área/H/WD documentados, nunca o holdout Maracá.

| Bioma/estrato | Elegíveis pós-2017 (D-T25) | Necessário | Referência condicional pré-2017 (NÃO conta) | O que falta |
|---|---:|---:|---:|---|
| Amazônia | 0 | 30 | 54 (CEDA 23 + FN 31) | 30 parcelas independentes pós-2017 com coords; condicionais não contam |
| Cerrado | 0 | 30 | 27 (PLOS 27) | 30 pós-2017; faltam ≥3 mesmo na referência condicional (PLOS sem área; 23 excluídas ≤25 km) |

`g2_gap_project_criterion.g2_draft_decision` registra que o draft permanece draft (`g2_closed=false`); nenhuma fonte pós-2017 elegível nesta janela.

---

## 2. Passo 16 — R-06: aquisição/ingestão pós-2017 (fonte I22 Beltrán-Alemán 2021)

### 2.1 Fonte adquirida e auditada

- **Publicação/repositório:** Beltrán-Alemán et al. (2021), Mendeley Data v1, DOI **10.17632/x7nrbr98yt.1**, licença **CC BY 4.0**, arquivo `serra_da_mocidade_v1.xlsx` (74.334 B), `sha256=e6a5fb96989ea6f428be9f76b83c8704175108fdd4cb0b368a55f48af420f8da` — **confere** com o `sha256_hash` do metadado público do Mendeley Data; download por `public-files` (URL registrada no relatório de aquisição). Bruto em `data/raw/inventarios/beltran_aleman_2021/` (ignorado pelo Git).
- **Conteúdo real (auditado read-only):** planilha `Mendeley_Mocidade`, **722 indivíduos** (660 árvores + 62 palmeiras) em **3 parcelas/transecto** do PARNA Serra da Mocidade (RR), censo 3 em **2018-05-23/24**; áreas documentadas PSM-01 (Ab+As) **0,530 ha**, PSM-02 (LO) **0,334 ha**, PSM-03 (La+Ld) **0,192 ha**; DAP no censo 3 em 676 indivíduos (árvores 619, palmeiras 57); **altura medida em 341 árvores (0 palmeiras)**; espécies majoritariamente `Indet` (662); **sem coordenadas lat/lon por parcela** (somente `forest_type`/`altitude`; coordenadas PSM-01/02/03 via ForestPlots/autores).
- **Comando:** `python tools/ingest_beltran_aleman.py` (confere SHA-256; `tree_source_v1` validado; escreve observações canônicas e relatórios).

**Metadados R-16 (`tree_source_v1`):** `tree_reproducible=true` (`tree_file_sha256` do bruto; equação `AGB_Chave_2005_moist (trees) + AGB_palmeira_ORNL (palms)`, `executable=true`, versão/source; WD `data/reference/wood_density.csv` GWDD, lookup species>genus>global; altura: **sem imputação**, AGB primária não usa altura — altura 2018 preservada para auditoria H-D; agregação: soma AGB Mg de árvores/palmeiras DAP≥10 cm no censo 3 / área ha; indivíduos sem diâmetro no censo 3 excluídos).

**AGB por parcela (Chave 2005 moist para árvores; equação de palmeira ORNL para palmeiras):**

| Parcela | Área (ha) | Indivíduos válidos / inválidos | AGB (Mg/ha) | AGB total (Mg) |
|---|---:|---:|---:|---:|
| PSM-01 | 0,530 | 268 / 8 | **391,35** | 207,42 |
| PSM-02 | 0,334 | 234 / 27 | **276,20** | 92,25 |
| PSM-03 | 0,192 | 174 / 11 | **166,28** | 31,93 |

Total 676 válidos / 46 sem diâmetro no censo 3; WD lookup: global 680, species 21, genus 21 (árvores `Indet` → global 0,613; não usada em Chave 2005 moist). Observações canônicas: 3 linhas, `spatial_use=no_location`, `support_type=plot`, `geometry_wkt=""`, `lon/lat=NaN`, `evidence_tier=T3`, `fit_for_use=equation`, `independent=true`; `beltran_aleman_2021_observations_v1.csv` (`sha256=c90751e2…`), relatório `beltran_aleman_2021_ingest_v1.json` (`sha256=63cf4c57…`), checklist `beltran_aleman_2021_source_checklist_v1.json` (`sha256=13bf45ae…`). Árvores derivadas em `data/processed/beltran_aleman_2021/beltran_aleman_2021_trees_v1.csv` (`sha256=93bbc57fdd6c6404dc6e0081d902561de0564eeb1a2fd14506e39ff1984346e3`, ignorado).

**ceos-check anexado (3 parcelas, `map_year=2018`, `temporal_checked=true`):** 3 `conditional` — PSM-01/02 falham **`criterion_coords`** (sem coords); PSM-03 falha **`criterion_area`** (0,192 ha < 0,25 ha) **+ `criterion_coords`**. Checklist da fonte classifica coords `ausente`, área `informado`, altura `parcial`, WD `disponivel` por lookup global, período `informado`, licença `informado`.

**Elegibilidade G2 (D-T25):** **não elegível** — sem coordenadas de parcela e apenas 3 parcelas (não atinge ≥30 independentes pós-2017 por bioma/estrato; PSM-03 <0,25 ha). Por isso a fonte entra como evidência de equação/alometria/estrutura (`tree_reproducible=true`), não como validação espacial do mapa nem do Produto C. **Coordenadas oficiais PSM-01/02/03** ficam como bloqueio formal (ForestPlots/registro ou autores; dono ciência/dados; prazo **2027-01-31**).

### 2.2 Bloqueios formais por fonte e decisão G2 (comando: `python tools/build_g2_pass16_report.py`)

`g2_pass16_report_v1.json` (`sha256=723f7d09…`) consolida:

| Fonte | Status | Falta / bloqueio | Dono | Prazo |
|---|---|---|---|---|
| I19 ForestPlots | bloqueado_acesso_por_registro | registro/termos e download; inclui metadados/coords PSM-01/02/03 | ciência/dados | 2027-01-31 |
| I22 Beltrán-Alemán | **ingerido_parcial_sem_coordenadas** | coords das parcelas PSM-01/02/03 ausentes no Mendeley | ciência/dados | 2027-01-31 |
| I23 ForestGEO Manaus | bloqueado_acesso_registro | registro; 1 parcela = 1 sítio | ciência/dados | 2027-01-31 |
| I10 Maracá censo | bloqueado_ingerível_para_G2 | sem altura/espécie/WD; mesmo sítio I08 (não usar como validação externa) | ciência/modelagem | 2027-02-10 |
| I07 RAINFOR | bloqueado_metadados | sem área/altura/WD/espécie/data; coords ~556 m; sem AGB/ha | ciência/dados | 2027-02-10 |
| I16 Zimbres | bloqueado_plot_level_nao_publicado | dados plot-level não publicados | ciência/dados | 2027-02-10 |
| I17 Costa | bloqueado_dados_nao_baixados | dados plot-level não baixados | ciência/dados | 2027-02-10 |
| I18 Sano | bloqueado_dados_nao_baixados | dados não baixados; área/coords/WD a verificar | ciência/dados | 2027-02-10 |
| I20 Cunha/AFEX | bloqueado_dados_nao_baixados | dados não baixados; altura/WD ausentes; fertilização | ciência/dados | 2027-02-10 |
| I21 GEO-TREES | bloqueado_acesso_login | acesso por login; dados não baixados | ciência/dados | 2027-02-10 |

**Decisão G2 draft→final:** **manter `draft`** (`g2_closed=false`, `promotion_eligible=false`); não há fonte pós-2017 com coordenadas suficientes nesta janela; D-T25 não atendido (`0` parcelas independentes pós-2017 elegíveis; referência condicional pré-2017 não conta). **R-13/R-09:** decisão D-T27 mantida — parciais/pendentes, dono ciência/modelagem, revisão **2027-01-31**; I22 sem coords não pode alimentar validação de campo/estoque/IC espacial; **D-T17 continua** (nenhum IC de produto como calibrado em biomassa alta).

---

## 3. Passo 16 — R-24/R-12: consolidação e generalização da camada IBGE

**D-T24 registrada:** a camada IBGE 1:250.000 v2026 (`vege_area`, `legenda_2`, licença IBGE dados públicos; SHA-256 no manifesto/relatórios) é a **fonte oficial única** para `by_fitofisionomia` quando rasterizada na grade exata de cada mapa-template (validação CRS/transform/shape + hash no relatório), com uso em **estratificação/ avaliação/reporte de estoque**; não é preditor (D-T26), não é verdade de campo e não tem atribuição anual. Rasterização é **por mapa** (não um único artefato para todos os anos/municípios); `mapbiomas_groups_temporary_v1` (`is_ibge=false`) permanece substituto nomeado apenas onde não houver raster IBGE.

**Generalização de `tools/audit_r24_ibge.py`:** aceita agora `--template`, `--fit-raster`, `--codes`, `--reconcile-csv`, `--product-json`, `--product-v1`, `--out`, `--map-label`; preserva os defaults de Paragominas e o relatório histórico (`r24_ibge_fitofisionomia_v1.json`, `sha256=4ae02ab3…`, não reescrito). Demonstração em segundo template (`par2018_agb_map.tif`, 42×42, 30 m, EPSG:32722):

```powershell
python -m biomass_model.cli fitofisionomia --vector data/raw/ibge/versao_2026/areas/vege_area.shp `
  --template data/processed/validation_base/par2018_agb_map.tif `
  --out data/processed/fitofisionomia/par2018_map42_ibge_legenda2.tif --attribute legenda_2
python -m biomass_model.cli fitofisionomia-reconcile `
  --fit-raster data/processed/fitofisionomia/par2018_map42_ibge_legenda2.tif `
  --mapbiomas-raster data/processed/fitofisionomia/par2018_map42_mapbiomas_class.tif `
  --codes data/processed/fitofisionomia/par2018_map42_ibge_legenda2.json `
  --out data/processed/fitofisionomia/par2018_map42_ibge_mapbiomas_reconcile.csv
python tools/audit_r24_ibge.py --template data/processed/validation_base/par2018_agb_map.tif `
  --fit-raster data/processed/fitofisionomia/par2018_map42_ibge_legenda2.tif `
  --codes data/processed/fitofisionomia/par2018_map42_ibge_legenda2.json `
  --reconcile-csv data/processed/fitofisionomia/par2018_map42_ibge_mapbiomas_reconcile.csv `
  --product-json none --product-v1 none --map-label par2018_agb_map_42px `
  --out data/reference/validation/r24_ibge_par2018_map42_v1.json
```

Resultado (`r24_ibge_par2018_map42_v1.json`, `sha256=fbfc05f7…`): `grid_ok=true` (CRS/transform/shape iguais; 42×42; 30 m; `all_touched=false`), 1 classe IBGE (Floresta Ombrófila Densa Submontana, 1.764 px = 158,76 ha), reconciliação 100% `forest`/MapBiomas 3; `fitofisionomia_source="ibge_raster"`, `hash_no_relatorio=true`, `by_fitofisionomia_status="raster_validated_no_product_for_this_map"` (não há Produto C para esse recorte menor; o v2 de Paragominas permanece `2afde345…` e o v1 `66bb9d0d…` preservados). Nenhuma mudança de domínio; `mapbiomas_groups_temporary_v1` mantido.

**R-12 (preditor) — D-T26:** nenhum teste pareado de `cat_fitofisionomia_group_*`/IBGE como preditor foi executado nesta janela; continua **bloqueado para retreino** até teste pareado (mesmo split/blocos/buffer/seed/baseline, n explícito, ganho sustentado em OOF espacial/estrato) com decisão registrada. Nenhum preditor adicionado.

---

## 4. Passo 16 — D-T7 (retreino) e promoção

| Item D-T7 | Status | Evidência |
|---|---|---|
| 10a.1 alvo misturado resolvido | ✅ fechado | `docs/134 §1.0`; testes de alvo/target_observations |
| 10b decisões P escritas | ✅ fechado | `docs/135` D-T1–D-T27 + forma de aceite §6 |
| D-T6 / D-T13 exportação versionada | ✅ fechado | `ready_r04_v2`/`v3` (599 linhas; `29ed02f2…`; manifesto `b4ad7a34…`); 30 CSVs congelados |
| R-20 extrator Landsat no mapa | ✅ fechado | `test_landsat_map_parity.py` |
| R-21 `history_start`/janela | ✅ fechado | default 2007 + paridade treino↔mapa |
| R-22 `by_class` n explícito | ✅ fechado | todas as classes com n/status/motivo |
| R-14 validação de features/reprodutibilidade | ✅ fechado | `docs/140 §3` |
| R-08 / D-T14 calibração/regressão à média | ✅ fechado (não adotar transformação/recalibração) | `docs/139 §2`, `calibration_r08_v1.json` |
| R-24 fitofisionomia IBGE com dado real | ✅ fechado para a fonte/estratificação (por mapa; residual: rasterizar novos mapas) | `r24_ibge_fitofisionomia_v1.json` (`4ae02ab3…`), Produto C v2 (`2afde345…`), map42 generalizado (`fbfc05f7…`) — `docs/141 §2`, `docs/142 §3` |
| R-06 / G2 real | ⚠️ parcial/bloqueado | I22 pós-2017 adquirido/ingerido (`tree_reproducible=true`) mas **sem coords** e 3 parcelas; `g2_pass16_report_v1.json`: G2 mantido `draft`, `g2_closed=false`; D-T25 (0/30 pós-2017 por bioma); blocos com dono/prazo — `docs/142 §1.2/§2` |
| R-13 validação de campo/estoque | ⚠️ parcial | 0 sítios independentes no polígono vs ≥30 critério do projeto; I22 não tem coords; dono ciência/modelagem; revisão 2027-01-31 |
| R-09 aceite 85–95% independente | ⚠️ parcial (D-T22/D-T27) | OOF interno ~0,90; aceite independente não avaliável sem G2 final; revisão 2027-01-31 |
| D-T17 bloqueador G3 | ⚠️ ativo | Maracá IC90 cobertura 0,333 em biomassa alta; nenhum IC de produto como calibrado em biomassa alta |
| R-12 fitofisionomia preditor | ⚠️ bloqueado | D-T26: sem teste pareado; `cat_fitofisionomia_group_*` bloqueado para retreino |
| R-11 suporte mínimo | ✅ fechado | `support_min_n_v1`, `reissue_v2` |
| R-10 não lenhoso | ⏸️ adiado | só com fonte externa + decisão |
| R-17 benchmark arquiteturas | ⚠️ diagnóstico sem vencedor | `architecture_benchmark_v1.json`; nenhuma candidata registrada/promovida |
| R-18 / R-19 | ⏸️ backlog P2/P3 | SITS/temporal e embeddings/active learning; dependentes de G2/partições externas |

**Decisão:** retreino **continua adiado**; nenhum aceite `d_t7_acceptance_v1` assinado (forma em `docs/135 §6`: escopo restrito, defeito no model card com ticket, `approved_by`+data, prazo de revisão; não cobre mudança de população não diagnosticada). **Promoção impossível sem G2 final**: gate R-02 continua recusando os 11 challengers; nenhuma candidata R-17 registrada/promovida; registry `sha256=99d8ce3c4315a78dc4f9efd26c302b98846209c0d71b6349287637c8e1b7231d` (11 challengers, 0 champion); futuros retreinos, se aprovados, seriam `*_v2`/challengers com antigos preservados.

---

## 5. Backlog mantido e limitações

- **R-10** (calibração do não lenhoso): apenas com fonte externa + decisão; defaults/faixa low/high seguem não calibrados.
- **R-18** (piloto SITS/temporal) e **R-19** (embeddings/active learning): exploratórios P2/P3, dependentes de G2/partições externas; sem promoção.
- G2 permanece draft porque a única fonte pós-2017 adquirida (I22) não tem coordenadas de parcela e tem apenas 3 parcelas; o depósito público é CC BY 4.0 e serve como evidência alométrica/estrutural (`tree_reproducible=true`), mas não preenche D-T25.
- IBGE 1:250k é generalizado e estático; o raster é por mapa-template; Produto C v2 de Paragominas continua experimental, sem champion, com IC não calibrado em biomassa alta (D-T17) e validação de campo independente pendente.

---

## 6. Verificação, ledger e arquivos

**Comandos executados (saídas resumidas):**

- `python tools/audit_g2_coverage.py` → `g2_draft_coverage_v1.json` (`222b5eef…`); 104=54 full/50 conditional; primary 81=54/27; gaps 0/30 pós-2017 em Amazônia e Cerrado.
- `python tools/ingest_beltran_aleman.py` → `beltran_aleman_2021_source_checklist_v1.json` (`13bf45ae…`), `…_observations_v1.csv` (`c90751e2…`, 3 linhas), `…_ingest_v1.json` (`63cf4c57…`); bruto `e6a5fb96…` confere; PSM-01/02/03 = 391,35/276,20/166,28 Mg/ha; `tree_reproducible=true`; ceos 3 conditional (coords; PSM-03 área).
- `python tools/build_g2_pass16_report.py` → `g2_pass16_report_v1.json` (`723f7d09…`); `draft_to_final=manter_draft`; 10 blocos com dono/prazo.
- `python -m biomass_model.cli fitofisionomia ... --template par2018_agb_map.tif ...` + `fitofisionomia-reconcile ...` + `python tools/audit_r24_ibge.py ... --map-label par2018_agb_map_42px ...` → `r24_ibge_par2018_map42_v1.json` (`fbfc05f7…`); grid ok; 1 classe/158,76 ha; `fitofisionomia_source=ibge_raster`.
- `python -m pytest --junitxml=data/processed/junit_p16_final.xml -q --disable-warnings` → **337 passed, 0 failed, 0 errors, 0 skipped** (`sha256=da94408d…`).

**Código/ferramentas novos ou alterados:** `src/biomass_model/inventory/beltran_aleman.py` (novo), `src/biomass_model/validation/g2_draft.py` (`ceos_coverage_summary` novo), `tools/audit_g2_coverage.py`, `tools/ingest_beltran_aleman.py`, `tools/build_g2_pass16_report.py`, `tools/audit_r24_ibge.py` (generalizado com args, defaults preservados); testes `tests/test_beltran_aleman.py` (novo, 2), `tests/test_g2_draft.py` (+1).

**Ledger `data/`:** novos arquivos versionados em `data/reference/validation/` listados em §1.1 e commitados nesta rodada; `data/raw/ibge/versao_2026/` (≈1 GB) e `data/raw/inventarios/beltran_aleman_2021/` são ignorados; `data/processed/` (junit, árvores Beltran, rasters/csvs IBGE map42, logs) ignorado. Após commit: `git status --porcelain -- data/` vazio. **Preservados:** `data/reference/model_registry/registry.json` (`99d8ce3c…`), `reissue_v1.json` (`bb1f8b47…`), `reissue_v2.json` (`255f7621…`), `produto_c_paragominas_2018_v1.json` (`66bb9d0d…`), `produto_c_paragominas_2018_v2_ibge_fitofisionomia.json` (`2afde345…`), `r24_ibge_fitofisionomia_v1.json` (`4ae02ab3…`), `g2_draft_v1.json` (`fc1065c1…`), `frozen_pre2017_features.csv` (`b7d6d7da…`), `ready_r04_v2/v3`, bundles/mapas históricos.

**Hashes de artefatos preservados/referência:** `g2_draft_v1.json` `fc1065c1…`; `r24_ibge_fitofisionomia_v1.json` `4ae02ab3…`; `produto_c_paragominas_2018_v2_ibge_fitofisionomia.json` `2afde345…`; `beltran_aleman_2021_trees_v1.csv` (local ignorado) `93bbc57f…`.
