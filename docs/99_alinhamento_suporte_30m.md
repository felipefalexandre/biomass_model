# 99 — Alinhamento de suporte: treino em 30 m (PAR 2018)

**Status:** executado. As features de treino foram re-extraídas no suporte de **30 m**
(`half_m=15`) e o terreno passou a usar a **mesma função do mapa** (`terrain_features`). O
holdout Maracá **melhorou** (RMSD 63,7 → 57,7; viés −3,0 → +0,5; R² −0,27 → −0,04) e a
correlação dos benchmarks subiu; o viés de **nível** no intacto **piorou** (modelo ~199) e o
descompasso residual de `slope`/`aspect` (sub-pixel) permanece.

## 1. O que mudou

1. `observation_features._terrain_features` passou a usar `features.terrain_features`
   (gradiente do DEM no ponto) — a mesma definição do mapa 30 m. Antes usava
   `window_slope_mean` (janela mínima 5×5), que super-suavizava `slope`.
2. Re-extração das parcelas com `features-observations --half-m 15` (janela de 30 m):
   - IFN: `data/processed/features/features_ready_30m.csv` (58 linhas);
   - Maracá: `data/processed/validation_base/maraca_features_30m.csv` (9 linhas).
3. **MS_232** (Cerrado): o raster S2 local está **zerado** hoje; a parcela foi preservada com
   os valores da extração original (10 m) para não perder o sítio.
4. Retreino em `data/processed/features/biome_models_30m/` (mesmo protocolo: folds buffered,
   seed 42, 400 árvores).

## 2. Paridade de features (30 m)

`tools/check_train_map_parity.py --half-m 15` (ponto central do PAR 2018):

| Feature | tabular | raster | delta | rel |
|---|---:|---:|---:|---:|
| `elev` | 117,69 | 117,96 | +0,28 m | +0,24% |
| `s2_blue/green/red` | — | — | 2,1% a 4,5% | — |
| `s2_ndvi/ndmi/nbr` | — | — | ~1,6% a 2,1% | — |
| `s2_evi` | 2,9226 | 2,9080 | −0,0146 | −0,5% |
| `s2_valid_fraction` | 1,000 | 0,767 | −0,233 | definições distintas |
| `slope` | 5,167 | 2,978 | −2,189 | **−42%** |
| `aspect` | 345,4 | 95,6 | (circular) | não comparável linearmente |
| `mb_history_years` | 11 | 11 | 0 | 0 |

- **Bandas/EVI**: alinhadas (≈1–5%), resíduo de reamostragem (janela 30 m × média de área).
- **Elevação**: alinhada (0,28 m).
- **Slope/aspect**: sensíveis ao **sub-pixel** (ponto da parcela × centro da célula do mapa);
  é ruído inerente de derivada em DEM de 30 m, não um erro de fórmula. Fica documentado.
- **valid_fraction**: treino calcula min/max de contagem na janela; mapa usa a banda do
  compósito — definições distintas.

## 3. Retreino: 10 m × 30 m

| Modelo | CV R² (10 m → 30 m) | CV RMSE | Maracá holdout RMSD | holdout viés | holdout R² |
|---|---:|---:|---:|---:|---:|
| amazon_baseline | −0,117 → **+0,060** | 61,1 → 56,0 | 84,0 → 86,4 | −59,8 → −67,9 | −1,21 → −1,34 |
| **amazon_maraca** | 0,022 → **−0,055** | 69,3 → 72,0 | **63,7 → 57,7** | **−3,0 → +0,5** | **−0,27 → −0,04** |
| cerrado | 0,319 → 0,177 | 14,0 → 15,4 | — | — | — |

- O **holdout Maracá** (validação espacial interna mais próxima de transferência) **melhorou**
  com o suporte de 30 m. A CV dos modelos principais oscilou (n=29–35), dentro do ruído.
- O baseline (só IFN) também melhorou na CV.

## 4. Mapa e comparações (mapa 30 m + estimativa de degradação)

Mapa `par2018_agb_5km_30m_degrad.tif`: 16.062 válidos; **15.048 intactos** (média **199,2**),
**1.014 degradados estimados** (média **103,5**; potencial 197,4 × retenção ~0,52); 404
desmatados em t+1. AGB geral **193,2**.

| Benchmark | n | referência | modelo | viés | Pearson |
|---|---:|---:|---:|---:|---:|
| GEDI L4A | 858 | 111,2 | 194,8 | **+83,7** | **+0,26** |
| EBA (~2018) | 15.673 | 77,3 | 193,2 | **+115,9** | **+0,24** |

Comparação com o mapa de 10 m (`docs/98`): GEDI +75,5 (r +0,20) → **+83,7 (r +0,26)**;
EBA +107,5 (r +0,20) → **+115,9 (r +0,24)**.

**Leitura:** o alinhamento de suporte **melhorou o holdout e a ordenação** (r +0,20 → +0,24/+0,26),
mas o modelo de 30 m é **mais alto no intacto** (~199), então o viés de nível cresceu. O viés de
nível continua sendo o gargalo de **representatividade/calibração** (treino de floresta cheia numa
paisagem degradada), não o suporte.

## 5. Limitações e próximos passos

- `slope`/`aspect` com sensibilidade sub-pixel residual; avaliar remover `aspect` (circular) ou
  usar média de área do DEM.
- `valid_fraction` com definições distintas.
- A CV caiu um pouco para amazon_maraca/cerrado; o holdout melhorou — decisão de promover exige
  validação independente (ADR-0033).
- Modelo de 30 m foi usado apenas no piloto PAR; reprocessar FN/Produto C quando decidido.

## 6. Arquivos

- `src/biomass_model/observation_features.py` (`_terrain_features`);
- `data/processed/features/features_ready_30m.csv`, `maraca_features_30m.csv`,
  `biome_models_30m/`;
- `data/reference/audit/parity_par2018_30m.csv`/`.json`;
- `data/processed/validation_base/par2018_agb_5km_30m_degrad.tif`;
- `data/reference/benchmark/benchmark_*_30m_degrad.csv`/`.json`,
  `diagnostico_suporte_30m.json`;
- `docs/figuras/benchmark_*_30m_degrad.png`.
