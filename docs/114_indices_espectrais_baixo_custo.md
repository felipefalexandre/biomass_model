# 114 — Índices espectrais de baixo custo (SAVI/OSAVI/MSAVI2/GNDVI/VARI/VIG/PSRI/PSSR/NDPI/kNDVI/AFRI)

**Status:** implementado. Os índices que dependem só das bandas S2 já extraídas foram
adicionados por uma **função compartilhada** usada na extração, no export do feature store e na
inferência do mapa (paridade treino↔mapa, docs/97). Não houve re-download: os índices são
derivados das bandas no export. O lote de +200 Cerrado continuava rodando; os números aqui são
da base **154 IFN + 9 Maracá** e serão reavaliados quando o lote fechar.

## 1. O que foi implementado

- Módulo novo `src/biomass_model/spectral_indices.py`:
  - `compute_indices(bands)` — fórmula única;
  - `add_spectral_indices(frame, prefix="s2")` — idempotente (não sobrescreve colunas existentes).
- Integração nos três pontos:
  - `observation_features._optical_features` (extração de novas observações);
  - `FeatureStore.export` (deriva para toda a base sem reextrair);
  - `inference.map._add_evi` (o mapa deriva os mesmos índices das bandas do raster anual).
- Bandas de entrada: `s2_blue`, `s2_green`, `s2_red`, `s2_nir`, `s2_swir16`, `s2_swir22`.

## 2. Fórmulas (reflectância 0–1)

| Índice | Fórmula | Observação |
|---|---|---|
| NDVI | (NIR−Red)/(NIR+Red) | já existia |
| EVI | 2.5(NIR−Red)/(NIR+6Red−7.5Blue+1) | já existia |
| SAVI | 1.5(NIR−Red)/(NIR+Red+0.5) | já existia no catálogo |
| OSAVI | (NIR−Red)/(NIR+Red+0.16) | **novo** |
| MSAVI2 | (2NIR+1−√((2NIR+1)²−8(NIR−Red)))/2 | já existia no catálogo |
| GNDVI | (NIR−Green)/(NIR+Green) | **novo** |
| VARI | (Green−Red)/(Green+Red−Blue) | **novo** |
| VIG | (Green−Red)/(Green+Red) | **novo** |
| PSRI | (Red−Green)/NIR ≈ (R680−R500)/R750 | **novo**; catálogo atualizado |
| PSSR | Red/Green | **novo** |
| NDPI | (NIR−(0.74·Red+0.26·SWIR1))/(NIR+(0.74·Red+0.26·SWIR1)) | **novo** |
| kNDVI | tanh(NDVI²) | **novo** |
| AFRI1600 | (NIR−0.5·SWIR1)/(NIR+0.5·SWIR1) | **novo** |
| AFRI2100 | (NIR−0.5·SWIR2)/(NIR+0.5·SWIR2) | **novo** |

Red-edge (NDRE, CIre, RENDVI, IRECI) **não** entram: o composto anual ainda não traz B5–B7/B8A
(ver docs/113 e o plano de red-edge).

## 3. Resultado observado (base 154 IFN + 9 Maracá)

### 3.1 Sinal univariado (Spearman com AGB)

- **Amazônia (n=33):** `s2_ndpi` **+0,523**; `s2_nbr` +0,497; `s2_afri2100` **+0,497**;
  `s2_nirv` +0,435; `s2_swir22` −0,368; `s2_vig` +0,352; `s2_pssr` −0,352; `s2_ndvi` +0,345.
- **Cerrado (n=121):** `s2_gndvi` **+0,342**; `s2_nirv` +0,304; `s2_ndvi` +0,295;
  `s2_ndpi` +0,283; `s2_evi` +0,275; `s2_green` −0,275.
- `s2_ndvi`, `s2_savi`, `s2_osavi`, `s2_msavi2` e `s2_kndvi` têm **o mesmo rho** — são
  transformações monotônicas do NDVI (ver ressalva na seção 4).

### 3.2 Retreino (mesma base, com × sem os índices)

| Modelo | n | CV R² (sem → com) | CV RMSE | Maracá R² (sem → com) | Maracá RMSD |
|---|---:|---:|---:|---:|---:|
| amazon_baseline | 32 | 0,204 → **0,181** | 88,9 → 90,2 | 0,773 → **0,761** | 26,9 → 27,6 |
| amazon_maraca | 38 | 0,175 → **0,140** | 89,1 → 90,9 | 0,139 → **0,220** | 52,4 → 49,9 |
| cerrado | 121 | −0,119 → **−0,069** | 25,6 → 25,0 | — | — |

- A **Amazônia** ficou praticamente estável (diferença dentro do ruído de n pequeno); o
  `amazon_maraca` melhorou o holdout Maracá (R² 0,14→0,22).
- O **Cerrado** melhorou (CV R² −0,12→−0,07), ainda negativo — a heterogeneidade persiste.

### 3.3 Ranking de importância (com os índices)

- **amazon_baseline:** `s2_nbr` 0,101; `s2_afri2100` **0,097**; `s2_nir` 0,088; `s2_nirv` 0,086;
  `s2_ndpi` **0,084**; `s2_green` 0,053.
- **amazon_maraca:** `s2_green` 0,097; `s2_nbr` 0,073; `s2_blue` 0,072; `elev` 0,067;
  `s2_nir` 0,061; `s2_afri2100` **0,060**.
- **cerrado:** `s2_green` 0,102; `s2_ndvi_p10` 0,082; `s2_vari` **0,076**; `slope` 0,064;
  `elev` 0,063; `aspect` 0,057; `s2_pssr` **0,052**; `s2_swir16` 0,046; `s2_gndvi` **0,044**;
  `s2_vig`/`s2_psri` 0,038.

Os índices que **realmente combinam bandas novas** (NDPI, AFRI, GNDVI, VARI, VIG, PSSR, PSRI)
entram no ranking. SAVI/OSAVI/MSAVI2/kNDVI **não** aparecem.

## 4. Ressalva metodológica (importante)

Para modelos de árvore (Random Forest), **transformações monotônicas de uma mesma variável não
mudam os cortes**. Como SAVI (L fixo), OSAVI, MSAVI2 e kNDVI são monotônicos em NDVI, eles são
**redundantes para RF** — servem para modelos lineares, interpretação de fundo de solo, ou se o
NDVI saturar de forma diferente, mas não devem ser vendidos como "features novas" num RF. O ganho
vem de NDPI/AFRI (combinam SWIR), GNDVI/VARI/VIG (verde) e PSRI/PSSR (senescência).

## 5. Backfill e reprodutibilidade

- **Não é preciso rebaixar/reprocessar** as observações já no store: o export deriva os índices
  das bandas (`FeatureStore.export` → `add_spectral_indices`).
- Novas extrações (`features-prepare`) já gravam os índices no layer `static`.
- O mapa (`predict_map`/`predict_map_30m`) deriva os mesmos índices do raster anual; se o modelo
  for treinado com eles, `check_features` valida a paridade.

## 6. Testes

- `tests/test_spectral_indices.py`: fórmulas, dependências de banda, idempotência e no-op.
- `tests/test_contract.py`: `_add_evi` continua adicionando `s2_evi` e não adiciona sem as bandas.
- `tests/test_feature_store.py`: export deriva `s2_savi`/`s2_gndvi`/`s2_ndvi`.
- Suíte completa executada (ver Handoff/commit).

## 7. Limitações e próximos passos

1. Números são da base **154+9**; reavaliar quando o lote de +200 Cerrado fechar e após
   reprocessar falhas.
2. Cerrado continua com CV negativo: os índices ajudam, mas **não substituem** estratificação
   (fitofisionomia/ecorregião) nem mais sítios.
3. Nenhuma promoção: é diagnóstico/challenger; promoção exige validação independente (ADR-0033).
4. Próximo ganho barato: **red-edge** (B5–B7/B8A) + NDRE/CIre/RENDVI/IRECI, que exige reprocessar
   o composto; e **solo/ecorregião** (docs/115).

## 8. Arquivos

- `src/biomass_model/spectral_indices.py` (novo);
- `src/biomass_model/observation_features.py`, `src/biomass_model/feature_store.py`,
  `src/biomass_model/inference/map.py`;
- `data/reference/features_biomassa.csv` (catálogo atualizado);
- `tests/test_spectral_indices.py`, `tests/test_contract.py`, `tests/test_feature_store.py`.
