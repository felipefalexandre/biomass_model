# 138 — Passo 12: 12.0, D-T6 (ready_r04_v2), R-20/R-21/R-22 e prontidão D-T7

**Data:** 2026-12-15 · **Base:** commits `08db8d2`, `eb6cfc8` + alterações locais.
**Natureza:** implementação/testes/documentação; nenhum retreino, nenhuma promoção, nenhum
artefato histórico sobrescrito; `data/` rastreado limpo.

**Baseline de testes:** **314 passed, 0 failed, 0 errors, 0 skipped** (`junit_p12.xml`,
17,4 s). Era 299 ao fim do Passo 11; +15 testes nesta rodada (landsat_map_parity 2,
history_window_parity 1, train_field +2, allometry_protocol 4, loso_evaluation 2,
ready_r04_v2 2, model_registry +2).

---

## 1. Passo 12.0 — fechamentos de baixo risco

### 1.1 Norma de contrato canônico e teste negativo R-02
- Norma registrada em `docs/137 §9`: **canônico = `reissue_v2`; `reissue_v1` só
  auditoria; embutido legado = diagnóstico**; upgrade de bundle legado = `reissue_bundle`;
  uso na CLI/documentação com `--model .../reissue_v2/<model>.joblib` e `--contract
  .../reissue_v2/<model>.contract.json` (sidecar adjacente idêntico ao embutido).
- `model_registry/registry.py`: `validate_promotion_evidence` exige
  `contract_version == "reissue_v2"`; `promote_model(..., canonical_contract_report=None)`
  carrega `reissue_v2.json` (default) e:
  - recusa hash igual ao `contract_sha256` do `reissue_v1.json` correspondente
    (“reissue_v1 só auditoria”);
  - recusa `contract_sha256` divergente do `reissue_v2.json`;
  - recusa `supported_classes` divergente do contrato canônico v2.
- Testes (`tests/test_model_registry.py`, 8 passed):
  `test_promote_rejects_v1_or_divergent_contract_hash` (cópia do registry real: hash v1,
  hash divergente e evidência sem `contract_version` recusados; registro da cópia
  inalterado) e `test_promotion_evidence_schema_r23_includes_domain_support_contract`.
- **R-23 confirmado/fechado:** schema de evidência inclui `domain_kind`,
  `supported_classes`, `contract_sha256`, `contract_version`; teste negativo cobre
  ausência de cada campo; linha de status atualizada em `docs/130`.

### 1.2 R-16 — protocolo alométrico completo
- `allometry/protocol.py`: `validate_equation_registry`, `classify_dap_domain`,
  `source_coverage_summary`, `ALOMETRIC_SENSITIVITY_PLAN` e `load_equation_registry`.
  Regras: `SFB_painel` (222) é `catalogo`/`conferir_na_fonte` e vetado para execução;
  equações de cálculo exigem unidade `Mg/arvore`; domínio de DAP (`d_min_cm`/`d_max_cm`)
  classificado em `abaixo_dominio`/`dentro`/`acima_dominio`/`dap_invalido`; H/WD
  declarados (`requer_h`, `requer_wd`) com cobertura/rank por fonte no protocolo de
  ingestão (`inventory.tree_sources`); nota de sensibilidade alométrica em amostra de
  campo permanece **planejada** (`ALOMETRIC_SENSITIVITY_PLAN.status="planned"`).
- Testes (`tests/test_allometry_protocol.py`, 4 passed) sobre o CSV real
  (`data/reference/equacoes_alimetricas.csv`, 230 linhas): 222 catálogo, 127 exigem H,
  3 exigem WD; execução de `Eq.1` (catálogo) bloqueada; `AGB_Chave_2014` com
  `min_dap_cm=5` marca DAP 4 como `abaixo_dominio`; unidades/status inválidos recusados;
  fronteiras de DAP; cobertura por tipo (`padrao_pantropical` n=3, 2/3 exigem WD).
- Protocolo textual (vetos, domínio de DAP, H/WD cobertura/rank, sensibilidade) em
  `allometry/protocol.py` (docstring/constantes) e nesta seção; nenhum coeficiente
  inventado para o painel IFN.

### 1.3 R-07 — LOSO integrado à avaliação
- `validation/source_eval.py::evaluate_leave_one_source_out(frame, source_col, target_col,
  feature_cols, model_factory, preprocess_fn, ...)` usa
  `leave_one_source_out_folds`; `preprocess_fn(train, test)` recebe apenas o treino do
  fold para ajuste; modelo ajustado apenas no treino; falha `AssertionError` se a fonte
  held-out aparecer no treino; relatório `loso_eval_v1` com métricas por fonte/fold, n,
  cobertura OOF, overall e `leakage_checks`. Exportado em `validation/__init__.py`.
- Testes (`tests/test_loso_evaluation.py`, 2 passed): relatório por fonte/fold com n,
  cobertura OOF=1.0 e `preprocess` vendo apenas as 2 fontes de treino; nenhum conjunto de
  teste entra em pré-processamento/ajuste.
- **Relatório fixture (3 fontes × 6 linhas, Ridge, fixture sintética — não é acurácia
  real):** `n=18`, `n_oof=18`, `oof_coverage=1.0`, overall `r2=-0.9149`, `rmse=12.247`,
  `mae=10.0`, `bias=0.0`; folds:
  | fold | held_out | train_sources | n_train | n_test | r2 | rmse | bias |
  |---|---|---|---:|---:|---:|---:|---:|
  | 0 | A | B,C | 12 | 6 | -18.286 | 15.0 | 15.0 |
  | 1 | B | A,C | 12 | 6 | 1.000 | 9,76e-8 | 0.0 |
  | 2 | C | A,B | 12 | 6 | -18.286 | 15.0 | -15.0 |
  `train_sources_seen_by_preprocess = [[B,C],[A,C],[A,B]]` (sem vazamento).

### 1.4 docs/130 atualizado
Nova seção “Status de execução (após Passo 12)” com status por item
(fechado/parcial/bloqueado/backlog) e evidência; R-23 marcado fechado.

---

## 2. D-T6 — exportação versionada `ready_r04_v2`

- Novo módulo `src/biomass_model/target_export.py` (`build_ready_r04_v2`,
  `collect_historical_csv_inventory`) e script `tools/build_ready_r04_v2.py`.
- Comando executado (read-only sobre fontes):
  ```
  python tools/build_ready_r04_v2.py \
    --ready data/processed/feature_store/biome/ready.csv \
    --features data/processed/features/features_ready.csv \
    --out data/processed/feature_store/biome/ready_r04_v2.csv \
    --manifest data/processed/feature_store/biome/ready_r04_v2.manifest.json \
    --inventory-root data/processed/features/train_611_temporal \
    --generated-at 2026-12-15T00:00:00+00:00
  ```
- **Resultado observado:**
  - `ready_r04_v2.csv`: **599 linhas**, 142 colunas,
    `sha256=29ed02f28a59d45969277b8500f610cb0ab8779f140edc66648ca2abed702460`
    (1.073.077 bytes). Todas as 599 linhas `agb_target_definition="total_v1"`.
  - `ready_r04_v2.manifest.json`:
    `sha256=5920541e57d063adbbbb85948b0dd73ca334da24c80cd9fc253031dd1587779a`
    (1.489.598 bytes), `target_version="agb_target_v1"`,
    `schema_version="ready_r04_v2_manifest_v1"`.
  - `woody_fallback` excluídos e listados: **6.876** linhas (6.865
    `mapbiomas_class_missing`, 11 `unknown_class`); valores lenhosos variam de
    0,08138220103 a 1944,75045 (23 >500; 2 <0,1) — os outliers históricos aparecem na
    lista de exclusão com valor/motivo de fallback.
  - Plausibilidade nas 599 linhas mantidas: `plausibility_flag`/`plausibility_reason`
    gravados com motivo; `n_flagged=0` (motivo vazio quando não flagrado).
  - Consistência: `agb_total = woody + nonwoody` com resíduo máximo **0.0**;
    `low <= total <= high` verdadeiro.
  - `historical_csvs_frozen`: **30 CSVs** do inventário docs/136 com hash/n linhas/status
    `frozen_historical_no_overwrite`.
- **Fontes preservadas:** hashes antes/depois idênticos —
  `ready.csv=912ae59b172a3c72917bbc5636a14f730f33af3c538e7287552516384250b763`,
  `features_ready.csv=546fc9e0dfa5e0a4913da5da80ed76923d51fa5d8aec414d7068064439b42448`.
  O código recusa (`ValueError`) escrever em `ready.csv`/`features_ready.csv`.
- **Insumo de treino novo:** `data/processed/feature_store/biome/ready_r04_v2.csv`
  (com `ready_r04_v2.manifest.json`) é a exportação canônica de alvo total para novos
  treinos. Os **30 CSVs históricos permanecem congelados** e não são regenerados nem
  sobrescritos; os bundles atuais continuam como histórico.
- Testes (`tests/test_ready_r04_v2.py`, 2 passed): exclusão/listagem de fallback,
  `agb_target_definition="total_v1"`, plausibilidade com motivo, consistência
  `total=woody+nonwoody` e `low<=total<=high`, manifesto reproduzível byte-a-byte com
  `--generated-at` fixo e recusa de sobrescrever `ready.csv`/`features_ready.csv`.
- Ledger (arquivos locais ignorados por `.gitignore:16`, sem alterar git de `data/`):
  `ready_r04_v2.csv` (`29ed02f2…`) e `ready_r04_v2.manifest.json` (`5920541e…`) em
  `data/processed/feature_store/biome/`; `git status --porcelain -- data/` vazio.

---

## 3. R-20 / R-21 / R-22 (desbloqueio D-T7)

### R-20 — extrator Landsat no caminho de mapa
- `frozen_validation.landsat_feature_dicts_for_points(raster_path, lon, lat,
  point_half_m=15.0)` reproduz o protocolo de treino (`raster_stats_parcel` janela 3×3 +
  `landsat_feature_dict`) abrindo o raster uma vez.
- `inference/map.py`: `build_cell_features`, `build_features_30m`, `predict_map` e
  `predict_map_30m` aceitam `landsat_tif`; quando fornecido geram as features `ls_*` por
  célula e registram `landsat_source`; CLI `annual-map --landsat-tif`. Sem o raster, os 6
  bundles Landsat continuam apenas tabulares (e falham fail-closed se `ls_*` exigido).
- Teste (`tests/test_landsat_map_parity.py`, 2 passed): mesma célula/ponto no caminho de
  mapa vs `extract_landsat_training.py` (`raster_stats_parcel` +
  `landsat_feature_dict`) → todas as features `ls_*` idênticas (rtol/atol 1e-9), tanto
  no helper quanto via `build_cell_features(..., landsat_tif=...)`; `meta["history_window"]
  == {"start":2007,"end":2007}` no teste.

### R-21 — `history_start` alinhado ao mapa (2007)
- `features.HISTORY_START_DEFAULT = 2007`; `build_training_table` default
  `history_start=2007` (era 2004) e summary grava `history_window`; `inference/map.py`
  `_mb_history` default e chamadas usam a constante; meta de `build_cell_features`/
  `build_features_30m` e info do mapa registram `history_window={"start":2007,
  "end":year-1}`; `train_field_model` registra `history_window` em metadata, contrato
  (`history_window` com `protocol="map_history_start_2007"`) e resultado.
- Testes: `tests/test_history_window_parity.py` (defaults treino=mapa=2007; mesma janela
  sintética 2007–2012 produz mesmos `mb_forest_frac`/`mb_domain_frac`/
  `mb_vegetation_frac`, `mb_changes=1`, `mb_history_years=6`);
  `test_train_field_records_history_window_and_contract_parity`.

### R-22 — `by_class` com n explícito para todas as classes
- `training/field.py`: todas as classes presentes entram em `by_class`; n≥3 recebem
  métricas com `metrics_status="ok"`; n<3 entram com `n`, `metrics_status=
  "not_reported_n_lt_3"` e `reason` (“n<3: métricas instáveis não reportadas”), sem
  campos de métrica instáveis.
- Teste: `test_train_field_by_class_reports_all_classes_with_status` ({3,4,6}: classe 3
  ok; classes 4 e 6 com n=1 sem `rmse`, status/motivo declarados).

### R-24/R-12 — bloqueio mantido e substituto nomeado
- Sem camada IBGE de fitofisionomia (só malha municipal 2025); bloqueio mantido
  (`docs/137 §4`). Substituto nomeado `mapbiomas_groups_temporary` ganhou
  `fitofisionomia_substitute_version="mapbiomas_groups_temporary_v1"` e
  `fitofisionomia_substitute_is_ibge=false`; `by_fitofisionomia` continua vazio/
  `not_provided` e source diz “NAO e fitofisionomia IBGE”; teste atualizado
  (`test_polygon_fitofisionomia_substitute_is_named_and_not_ibge`). Reabrir apenas se
  surgir acesso/licença/hash da camada IBGE.

---

## 4. Matriz de prontidão de retreino D-T7 (fim do Passo 12)

| Item D-T7 | Status | Evidência |
|---|---|---|
| 10a.1 alvo misturado resolvido | ✅ fechado | `agb_target_definition`/exclusão default testados (`docs/134 §1.0`, `test_target_to_observations_prevents_silent_mixed_target`) |
| 10b decisões P escritas | ✅ fechado | `docs/135` D-T1–D-T12 + forma de aceite §6 |
| D-T6 exportação versionada | ✅ fechado | `ready_r04_v2.csv` (599 linhas; `29ed02f2…`) + manifesto (`5920541e…`), 30 CSVs históricos congelados |
| R-20 extrator Landsat no mapa | ✅ fechado | helper + mapa + paridade célula-a-célula (`test_landsat_map_parity.py`) |
| R-21 `history_start`/janela | ✅ fechado | default 2007 + contrato/metadados + paridade (`test_history_window_parity.py`) |
| R-22 `by_class` n explícito | ✅ fechado | todas classes com n/status/motivo (`test_train_field_by_class_reports_all_classes_with_status`) |
| R-24 fitofisionomia IBGE / aceite | ⚠️ **bloqueado** | sem camada IBGE local; substituto temporário nomeado, não é IBGE; não fecha o critério |
| R-07 LOSO reutilizável | ✅ parcial/fechado para fixture | `validation/source_eval.py` + testes; aquisição externa R-06 pendente |
| R-16 protocolo alométrico | ✅ schema+protocolo; sensibilidade planejada | `inventory/tree_sources.py`, `allometry/protocol.py` |

**Decisão desta rodada: retreino ADIADO.** Nenhum retreino foi executado; nenhum
champion; registry `99d8ce3c…` com 11 challengers. Como R-24 permanece bloqueado, a
via de “aceite restrito do bloco de fitofisionomia” **não foi assinada**: caso o dono
opte por seguir sem `by_fitofisionomia` IBGE, deve usar o schema
`d_t7_acceptance_v1` (`docs/135 §6`) com escopo explícito (modelos/biomas/anos/classes),
defeito conhecido no model card (R-24, R-06 G2 pendente etc.), `approved_by` + data e
prazo de revisão; até essa assinatura e a decisão explícita do dono, o gate D-T7
permanece fechado. Promoção continua impossível sem evidência G2 real (R-02/R-06).

---

## 5. Próximos passos (Passo 13) e backlog adiado

- **Próximo sprint P1:** R-08 (calibração/regressão à média dentro dos folds usando
  `ready_r04_v2`, sem correção pós-hoc), R-09 restante (conformal agrupado/jackknife+/CV+
  com cobertura por bioma/fold; caracterização de AOA), R-15 (QA automatizado por
  fonte/ano/classe/raster integrado ao `mrv-check`). R-10 só com fonte externa e decisão
  registrada.
- **Backlog explícito (adiado com motivo):** R-14 (catálogo/hashes de features no
  treino), R-17 (benchmark de arquiteturas), R-18 (piloto SITS/temporal), R-19
  (embeddings/active learning) — P2/P3 dependentes de R-06/R-07 e validação externa;
  não executar antes de G2/partições independentes.

---

## 6. Verificação final

| Comando | Resultado |
|---|---|
| `python -m pytest -q -p no:warnings --junitxml=.../junit_p12.xml` | **314 passed, 0 failed, 0 errors, 0 skipped** (17,4 s) |
| `tests/test_model_registry.py` / `tests/test_polygon_raster.py` | 8 / 22 passed |
| `tests/test_landsat_map_parity.py` / `tests/test_history_window_parity.py` | 2 / 1 passed |
| `tests/test_allometry_protocol.py` / `tests/test_loso_evaluation.py` | 4 / 2 passed |
| `tests/test_ready_r04_v2.py` / `tests/test_train_field.py` | 2 / 16 passed |
| `git status --porcelain -- data/` | vazio (data/ limpo; ready_r04_v2/manifest em `data/processed/` ignorado) |
| `registry.json` | `99d8ce3c4315a78dc4f9efd26c302b98846209c0d71b6349287637c8e1b7231d`; 11 challengers; 0 champion |
| `reissue_v1.json` / `reissue_v2.json` | `bb1f8b47…` (inalterado) / `255f7621…` (inalterado) |
| `ready.csv` / `features_ready.csv` | hashes inalterados (antes = depois; ver §2) |
| `ready_r04_v2.csv` / manifesto | `29ed02f2…` / `5920541e…`; manifesto reproduzível com `--generated-at` fixo |

### Limitações
1. R-24 permanece bloqueado (sem camada IBGE); o substituto nomeado não é IBGE e não
   fecha G4.
2. `ready_r04_v2` excluiu 6.876 linhas `woody_fallback` (classe MapBiomas ausente/unknown);
   apenas as 599 linhas com total_v1 permanecem no insumo de treino novo; a lista de
   exclusão está no manifesto. A plausibilidade das linhas mantidas não flagrou nenhuma;
   os outliers lenhosos históricos estão entre as linhas excluídas.
3. O componente espacial da R-13 e a sensibilidade alométrica permanecem planejados; G2
   real (R-06) depende de aquisição externa.
4. Nenhum retreino/promoção foi executado; o gate R-02 continua recusando os 11.
