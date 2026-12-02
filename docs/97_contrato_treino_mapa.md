# 97 — Contrato treino↔mapa e paridade de features (PAR 2018)

**Status:** contrato implementado e testado; a paridade real **encontrou e corrigiu** duas features
do modelo ausentes no caminho raster (`s2_evi`, `mb_history_years`). Resta um **descompasso de
suporte** (janela 10 m no treino × média 30 m no mapa) em `slope`, `aspect`, `s2_valid_fraction`
e na amplitude de NDVI. O mapa de 5 km existente **não é reprodutível** com o código corrigido
(média 185,8 → 190,1), com a mesma máscara.

## 1. O que o contrato registra

- `src/biomass_model/contract.py`:
  - `build_contract(features, ...)` grava, por feature: **fonte, unidade, grupo, política de
    ausentes**; e no bundle: **suporte, janela temporal, classes de domínio, clipping de predição,
    níveis categóricos e AOA**.
  - `check_features(frame, features, context)`: falha com `KeyError` se faltar coluna; devolve
    `X`, máscara de finitude e relatório (`n_rows_nonfinite`, `nonfinite_features`).
- `training/field.py`: o bundle passa a incluir `contract` (support `not_recorded` por padrão).
- `training/inference.predict_field_model` e `inference/map.predict_map`/`predict_map_30m`:
  - exigem as features do bundle (sem `reindex` silencioso);
  - separam **NoData** (`nodata_mask`), **fora do domínio** (`outside_domain_flag`) e
    **extrapolação** (`extrapolation_flag`/`aoa_inside`);
  - aplicam o `prediction_clip` e a **AOA do bundle**;
  - o mapa grava a 7ª banda `nodata_mask`.

## 2. Paridade real (PAR 2018, ponto central, `half_m=10`)

Ferramenta: `tools/check_train_map_parity.py` (tabular via `build_observation_features` ×
raster via `build_features_30m`, no pixel mais próximo). Saídas:
`data/reference/audit/parity_par2018.csv`/`.json`.

- Classe MapBiomas: **3 / 3**; fitofisionomia: forest / forest.
- Features comuns: 24. Após a correção, `only_tabular = {agb_mg_ha, agb_uncertainty_mg_ha}`
  (alvo/metadados) e `only_raster = {ndfi}` (adicionado à parte). **Nenhuma feature do modelo
  ausente no raster.**

| Feature | tabular | raster | delta | rel |
|---|---:|---:|---:|---:|
| `s2_evi` | 2,9027 | 2,9080 | +0,0052 | **+0,18%** |
| `mb_history_years` | 11 | 11 | 0 | 0 |
| `mb_domain/forest/savanna_years`, `mb_changes`, `mb_years_since_change` | — | — | 0 | 0 |
| `elev` | 117,03 | 117,96 | +0,93 m | +0,8% |
| `s2_blue/green/red` | — | — | +1,8% a +5,8% | — |
| `s2_nir/swir16/swir22` | — | — | −1,3% a +1,7% | — |
| `s2_ndvi/ndmi/ndii/nbr/nirv` | — | — | −2,0% a −3,0% | — |
| `s2_valid_fraction` | 1,000 | 0,767 | −0,233 | **−23,3 pp** |
| `slope` | 4,516 | 2,978 | −1,539 | **−34,1%** |
| `aspect` | 345,42 | 95,57 | (circular) | não comparável linearmente |
| `s2_ndvi_amp` | 0,163 | 0,222 | +0,059 | **+36,1%** |
| `s2_ndvi_p10` | 0,676 | 0,604 | −0,072 | −10,7% |

## 3. Achado 1 — features do modelo ausentes no raster (corrigido)

O modelo `amazon_maraca` usa 25 features, incluindo **`s2_evi` (importância 29,4%, a maior)** e
**`mb_history_years`**. O `build_features_30m`/`build_cell_features` não as produzia:

- o raster anual tem 16 bandas, **sem EVI**;
- `_mb_history` não retornava `mb_history_years`.

Correção em `inference/map.py`:
- `_add_evi(cells)` deriva `s2_evi = 2,5·(nir−red)/(nir+6·red−7,5·blue+1)` das bandas — mesma
  fórmula do caminho tabular (`observation_features._optical_features`);
- `_mb_history` passa a retornar `mb_history_years = len(anos)`.

Depois da correção, a paridade reproduz `s2_evi` (2,903 vs 2,908) e `mb_history_years` (11 vs 11).

## 4. Achado 2 — descompasso de suporte (não resolvido)

O treino calcula features em **janela de 10 m** (`half_m=10`), enquanto o mapa usa **média 30 m**
das bandas e `terrain_features` por ponto. Isso explica:
- `slope` −34% e `aspect` fora de fase (variável circular; exigir tratamento próprio);
- `s2_valid_fraction` 1,0 (fração na janela) vs 0,767 (banda `valid_fraction` do compósito);
- `s2_ndvi_amp` +36% e `s2_ndvi_p10` −11% (estatísticas de janela vs média).

Bandas e índices diferem 1–6% — aceitável, mas **é um shift de covariáveis** entre treino e mapa
que pode contribuir para o viés espacial observado (`docs/93`, `docs/94`, `docs/96`).

## 5. Achado 3 — o mapa de 5 km existente não é reprodutível

Regenerando `par2018_agb_5km.tif` com o código corrigido e o modelo atual:

| | antigo (15:35) | regenerado (corrigido) |
|---|---:|---:|
| pixels válidos | 15.055 | **15.055** (mesma máscara) |
| AGB média | 185,8 | **190,1** |
| AGB mín/máx | 155/217 | 152,7/256,5 |

Diferença nos pixels válidos: média **+4,3**, |dif| média **6,5**, p95 **18,6**, máx **50,4**
(12.571 de 15.055 pixels com |dif| > 1). O mapa antigo foi gerado com o código/modelo anterior e
**não** é reproduzível pelo estado atual. Consequência: os benchmarks `docs/93/94/96` usam o mapa
de 185,8; o sinal (superestimação) não muda, mas as magnitudes devem ser recomputadas sobre o mapa
regenerado.

## 6. Próximos passos (decisão necessária)

1. **Definir o suporte canônico** das features (10 m vs 30 m) e alinhar treino e mapa — em
   particular `slope`/`aspect`/`s2_valid_fraction`/`ndvi_amp`.
2. Regenerar o mapa, o **Produto C** e os benchmarks sobre o mapa consistente.
3. Avaliar o impacto do shift de covariáveis no viés espacial (não apenas do treino).
4. Só então promover comando explícito de promoção (ADR-0033).

## 7. Testes e arquivos

- Testes: `tests/test_contract.py` (contrato + EVI), `tests/test_train_field.py` (flags);
  suíte **141 passed**.
- `src/biomass_model/contract.py`, `inference/map.py`, `training/inference.py`,
  `training/field.py`.
- `tools/check_train_map_parity.py`; `data/reference/audit/parity_par2018.csv`/`.json`.
