# 140 — Passo 14: 14.0, Produto C real, R-14, R-17

**Data:** 2026-12-15 · **Natureza:** execução/implementação/testes; nenhum retreino, nenhuma promoção, nenhum champion; `data/` rastreado limpo.

**Baseline de testes:** **330 passed, 0 failed, 0 errors, 0 skipped** (`junit_p14_final.xml`). Era 324 ao fim do Passo 13; +6 testes nesta rodada (reproducibility_features 3, produto_c_flow 1, architecture_benchmark 2).

## 1. Passo 14.0 — fechamentos de baixo risco

### 1.1 Versionamento dos JSONs de evidência pequenos

Copiados byte-a-byte para `data/reference/validation/` e `git add`/commit nesta rodada:

| arquivo versionado | sha256 | origem |
|---|---|---|
| `data/reference/validation/calibration_r08_v1.json` | `513c55eaf359578309a2153def4e047e8d1a9b2e23ac102c55f0795c7848ecb2` | `data/processed/feature_store/biome/calibration_r08_v1.json` (match=True) |
| `data/reference/validation/r09_conformal_aoa_v1.json` | `2a49309c755416b65a82fcdc08dca0e1b4b4e99dffa2d5a7eab08b0de3bbc338` | `data/processed/feature_store/biome/r09_conformal_aoa_v1.json` (match=True) |
| `data/reference/validation/ready_r04_v2.manifest.json` | `5920541e57d063adbbbb85948b0dd73ca334da24c80cd9fc253031dd1587779a` | `data/processed/feature_store/biome/ready_r04_v2.manifest.json` (match=True) |
| `data/reference/validation/ready_r04_v3.manifest.json` | `b4ad7a34ea08187a6268e9f9a202b8828ea8aca90c981aaeb0cd06d56ec14154` | `data/processed/feature_store/biome/ready_r04_v3.manifest.json` (match=True) |
| `data/reference/validation/architecture_benchmark_v1.json` | `3b0dba0152bbc0fe78afc32bd4ea841389300e46ea0854d3a1ec2117dfeb0f0d` | `data/processed/feature_store/biome/architecture_benchmark_v1.json` (match=True) |
| `data/reference/validation/produto_c_paragominas_2018_v1.json` | `66bb9d0d73a5575963ec89efe92df0bff347976a25f95c9756650f55901ba8c2` | `data/processed/produto_c/produto_c_paragominas_2018_v1.json` (match=True) |

### 1.2 Raiz-causa precisa (registrada em docs/139 §1.2)

`src/biomass_model/feature_store.py`, função `FeatureStore.register_observations`, lista `drop` (~linhas 58–60) removia explicitamente `mapbiomas_class` (`or c in (..., "mapbiomas_class", "feature_na")`), e `META_COLUMNS` não o listava — por isso `observations.csv` tem 34 colunas sem `mapbiomas_class`. O `ready.csv` histórico tinha 610 classes porque `FeatureStore.export()` sobreviveu via `layers/static.csv` (611 linhas/610 classes; `upsert_layer` só remove `META_COLUMNS`, que não tinha `mapbiomas_class`; o merge left devolveu a classe para as 610 linhas com `static`, 6.865 ficaram NaN). Correção: preservar em `observations` e incluir em `META_COLUMNS`; `ready_r04_v3` gerado sem sobrescrever v2.

### 1.3 D-T17 — bloqueador G3 em biomassa alta

Registrado em docs/135 §8: cobertura IC90 de **0,333** em Maracá/biomassa alta (n=9; largura ~310 Mg/ha) bloqueia G3; **nenhum IC de produto (mapa/Produto C) é apresentado como calibrado em biomassa alta** até R-06/correção validada; ICs atuais são OOF internos/exploratórios.

### 1.4 Escopo do R-08 e baseline

docs/139 §2 destaca que R-08 é **diagnóstico com modelo surrogate** (RF 60 árvores), não acurácia dos 11 challengers. Baseline atualizada: 330 passed (`docs/130`).

## 2. Produto C em mapa real (R-13, metade executável)

- **Mapa:** `data/processed/validation_base/par2018_agb_5km_30m_degrad.tif` (`sha256=4c03cebd5a96a5a0a7e297766cf88670c265810ecef1edd5ea8ff7e89df86e15`, 30 m, EPSG:32722, 170×170, bandas agbd_mg_ha/domain_mask/s2_valid_fraction/ndfi/degraded_mask/mapbiomas_class/nodata_mask/.../aoa_inside).
- **Polígono real:** município de **Paragominas/PA** (IBGE Malha Municipal 2025, CD_MUN 1505502; arquivo novo derivado em `data/processed/produto_c/inputs/paragominas_municipio_ibge2025.gpkg`, `sha256=596f462778120a7d7af1f1505d3d4d56f760d0c3c19080cce11e12200e43ee37`; licença/fonte IBGE conforme LEIA-ME da malha).
- **Contrato:** `reissue_v2/s2_strict_amazon_baseline.contract.json` (sha256=be9b17d23b5cf3e41a20cc57c715ed2f709940161f3eccd515b05ca2f6eef75e, digest=ee92704d4f61c4b4082035d2ef13488023bf0e42e848c63ff54609dcb1c37ad0, supported_classes=[3, 6, 11, 12, 15]).
- **Saída versionada:** `data/reference/validation/produto_c_paragominas_2018_v1.json` (`sha256=66bb9d0d73a5575963ec89efe92df0bff347976a25f95c9756650f55901ba8c2`, cópia de `data/processed/produto_c/produto_c_paragominas_2018_v1.json`); `experimental=true`, `champion=false`, `model_status=experimental_sem_champion`.
- **Áreas (ha):** polígono=1939761.82; interseção com raster=2601.00; fora do raster=1937160.82; analisada=1445.58; excluída=1938316.24; zero_agb=0.00 (células=0).
- **AGB/estoque:** média=193.18 Mg/ha; mediana=194.91; total=279260.28 Mg (0.2793 Tg); IC90 espacial total=[274304.91, 283165.17]; soma Σ densidade×área=279260.28 (diferença=0.000000; matches=True).
- **Motivos (ha; podem sobrepor):** outside_domain_class=0.9, unsupported_class=799.2, degraded_ndfi=126.99, outside_aoa=0.0, nodata_or_cloud=319.59
- **Sem suporte via reissue_v2 (sem_calculo, área>0):** classe 21 (Mosaico de usos) área=89.01 ha motivo=classe sem suporte amostral no contrato; sem cálculo (política final por classe é R-11); classe 39 (Soja) área=386.19 ha motivo=classe sem suporte amostral no contrato; sem cálculo (política final por classe é R-11); classe 41 (Outras Lavouras Temporárias) área=324.00 ha motivo=classe sem suporte amostral no contrato; sem cálculo (política final por classe é R-11)
- **by_class (n):** classe 3: n_cells=16062, n_blocks=35, area=1445.58 ha, média=193.18, IC90=[189.75, 195.88]
- **Fitofisionomia:** status=`not_provided`; substituto=`mapbiomas_groups_temporary` version `mapbiomas_groups_temporary_v1` (is_ibge=False); grupos substitutos=['forest'].
- **Incerteza D-T10:** cobertos=['spatial_block_bootstrap']; não cobertos=['target_equations', 'model', 'sampling_disaggregation'] (not_available/null, nunca zero); combinado: sd_total=2693.33 Mg, sd_mean=1.86 Mg/ha, IC90 total=[274830.15, 283690.41] (seed=42; método quadratura).
- **QA R-15 (`qa_raster_map`):** status=`warn`; checks: crs=pass(0); grade_nao_rotacionada=pass(0); valores_finitos=warn(12838); zero_nodata=pass(0); faixa_agbd=pass(0); bordas=warn(361); fora_dominio=warn(10)

### 2.1 Justificativa de amostra insuficiente para validação de campo (R-13)

Disponibilidade read-only (validation_availability.json): `validation_base_all.csv` tem 114 linhas / 89 sítios únicos (PLOS2018 77, CEDA_MANAUS 23, MARACA_PPBIO 9, ORNL_SLB 5), **0 linhas dentro do mapa/polígono**; `frozen_pre2017_features.csv` tem 104 linhas (104 sítios; PLOS 50, ORNL_MODERN 31, CEDA 23), **0 dentro do mapa/polígono**. O critério de G2 do projeto exige ≥30 parcelas independentes triadas (docs/44 §7.5; critério do projeto, não do CEOS) e G2 real continua ausente (R-06). Logo, para este polígono não há amostra independente para validar estoque/IC de campo: **R-13 permanece parcial nessa metade**. Nenhum IC do Produto C é apresentado como calibrado em biomassa alta (D-T17).

## 3. R-14 — validação de features e reprodutibilidade

- `feature_catalog.validate_feature_columns` (novo em `feature_catalog.py`): bloqueia `als_*`, tokens GEDI/LiDAR/ICESat/ICESat2, `lon`/`lat`/aliases e colunas fora das famílias permitidas (`s2_, s1_, ls_, clim_, era5_, mb_, soil_, veg_, cat_, elev, slope, aspect, mapbiomas_class`); falha alto com motivo. Integrado a `train_field_model`, `predict_field_model` e `predict_map`/`predict_map_30m`.
- `reproducibility.py` + `train_field_model`: metrics/bundle e registry agora registram `data_sha256` (CSV), `features_sha256` (hash das colunas), `environment` (python/plataforma/numpy/pandas/scikit-learn/rasterio/scipy/joblib), `seed`, `commit`, `command`, `feature_validation` e `reproducibility.record_hash`; `register_model` copia esses campos ao registro. Artefatos grandes continuam fora do Git (reprodução por comando + hash; `ready/reissue` já versionados por relatório).
- Testes `tests/test_reproducibility_features.py` (3 passed): bloqueio positivo de `als_chm`, GEDI/LiDAR/ICESat, lon/lat e feature desconhecida; treino bloqueado com `als_chm`; mesmo comando/seed em fixture produz o mesmo `record_hash`, hashes de dados/features e registro no registry (fixture).

## 4. R-17 — benchmark diagnóstico de arquiteturas

Relatório versionado `data/reference/validation/architecture_benchmark_v1.json` (`sha256=3b0dba0152bbc0fe78afc32bd4ea841389300e46ea0854d3a1ec2117dfeb0f0d`); `n=599`, seed=42, trees=60, `winner=None`, `registry_changed=False`; candidatos: baseline_rf, shared_biome_fito, hierarchical_pooling, specialist_by_class, two_stage (versoes *_v1); folds espaciais (5) + LOSO (2 fontes), mesma seleção de features/imputação/seed; IC90 via cross_conformal OOF.

### spatial (5 folds)

| candidato | n | slope | sd_ratio | bias | RMSE | R² | IC90 cobertura | IC90 largura | OOF |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline_rf | 599 | 0.159 | 0.475 | 4.047 | 71.165 | 0.090 | 0.893 | 223.204 | 1.00 |
| shared_biome_fito | 599 | 0.224 | 0.528 | 2.693 | 68.032 | 0.168 | 0.903 | 212.192 | 1.00 |
| hierarchical_pooling | 599 | 0.161 | 0.479 | 3.358 | 71.140 | 0.090 | 0.895 | 223.106 | 1.00 |
| specialist_by_class | 599 | 0.151 | 0.594 | 8.645 | 76.984 | -0.065 | 0.893 | 252.002 | 1.00 |
| two_stage | 599 | 0.172 | 0.513 | 7.013 | 71.839 | 0.072 | 0.883 | 229.736 | 1.00 |

### loso (2 folds)

| candidato | n | slope | sd_ratio | bias | RMSE | R² | IC90 cobertura | IC90 largura | OOF |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline_rf | 599 | -0.089 | 0.295 | 201.934 | 218.661 | -7.594 | 0.539 | 478.140 | 1.00 |
| shared_biome_fito | 599 | -0.073 | 0.264 | 200.301 | 216.528 | -7.427 | 0.446 | 458.982 | 1.00 |
| hierarchical_pooling | 599 | -0.089 | 0.295 | 201.977 | 218.698 | -7.597 | 0.541 | 478.225 | 1.00 |
| specialist_by_class | 599 | -0.086 | 0.284 | 202.018 | 218.587 | -7.588 | 0.416 | 456.959 | 1.00 |
| two_stage | 599 | -0.068 | 0.243 | 202.482 | 218.275 | -7.563 | 0.280 | 411.046 | 1.00 |

**Por estrato (spatial, n explícito):**

| candidato | grupo | n | bias | RMSE |
|---|---|---:|---:|---:|
| baseline_rf | biome=Amazônia | 235 | -7.23 | 93.9 |
| baseline_rf | biome=Cerrado | 364 | 11.33 | 51.4 |
| baseline_rf | fitofisionomia_group=ecotone | 19 | -23.07 | 68.28 |
| baseline_rf | fitofisionomia_group=forest | 292 | -17.36 | 89.72 |
| baseline_rf | fitofisionomia_group=savanna | 271 | 28.39 | 45.67 |
| baseline_rf | fitofisionomia_group=unknown | 17 | 13.99 | 41.67 |
| shared_biome_fito | biome=Amazônia | 235 | -6.06 | 91.24 |
| shared_biome_fito | biome=Cerrado | 364 | 8.35 | 47.35 |
| shared_biome_fito | fitofisionomia_group=ecotone | 19 | -4.52 | 74.09 |
| shared_biome_fito | fitofisionomia_group=forest | 292 | -4.9 | 89.07 |
| shared_biome_fito | fitofisionomia_group=savanna | 271 | 8.22 | 31.94 |
| shared_biome_fito | fitofisionomia_group=unknown | 17 | 53.0 | 66.45 |

**Por faixa (spatial, baseline_rf):**

| faixa | n | bias | RMSE | IC90 cobertura |
|---|---:|---:|---:|---:|
| 0-50 | 413 | 36.68 | 48.64 | 0.956 |
| 50-100 | 81 | -13.86 | 33.42 | 1.0 |
| 100-150 | 47 | -55.25 | 64.48 | 0.979 |
| >=150 | 58 | -155.24 | 174.73 | 0.224 |

**Por fold (spatial, baseline_rf):** fold 0: n_train=501, n_test=78, rmse=100.33; fold 1: n_train=495, n_test=95, rmse=104.79; fold 2: n_train=493, n_test=93, rmse=70.48; fold 3: n_train=374, n_test=169, rmse=43.56; fold 4: n_train=421, n_test=164, rmse=50.76

**Decisão:** nenhum vencedor declarado; benchmark diagnóstico sob protocolo único (comparação pareada com baseline R-08: shared_biome_fito reduziu RMSE espacial 71,17→68,03 e melhorou slope 0,159→0,224, mas LOSO segue degradado (216,53 vs 218,66) e G2/R-06 não existe); limitações: OOF interno, sem validação externa, custo não avaliado, nenhuma candidata registrada/promovida no registry.

## 5. Verificação, ledger e retomada

- Suíte: **330 passed** (`junit_p14_final.xml`); registry `99d8ce3c4315a78dc4f9efd26c302b98846209c0d71b6349287637c8e1b7231d` (11 challengers, 0 champion); nenhum retreino/promoção; `reissue_v1`/`v2`, `ready.csv`, `features_ready.csv`, `ready_r04_v2/v3` preservados.
- `data/` rastreado: evidências pequenas copiadas para `data/reference/validation/` e commitadas nesta rodada; artefatos grandes/locais em `data/processed/` ignorados (produto C inputs, mapa real, JSONs de trabalho). `git status --porcelain -- data/` limpo após commit.
- **Onde paramos / retomada:** Passos 6–14 concluídos; D-T1–D-T20 em docs/135; suíte 330; pendências externas: R-06 (aquisição/registro de fontes independentes e G2 real), R-24/R-12 (camada IBGE de fitofisionomia), R-10 (fonte externa de não lenhoso). Retreino D-T7 segue adiado (R-24/aceite não assinado; D-T17 bloqueia IC calibrado em biomassa alta). Próximos: R-06/R-07 execução do plano docs/137 §5, validação de campo R-13, aceite R-09 85–95%, decisão D-T7 com `d_t7_acceptance_v1` se o dono optar, e backlog adiado R-18/R-19/R-17-promoção.