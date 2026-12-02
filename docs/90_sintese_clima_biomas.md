# 90 — Recalibração com clima: Cerrado e síntese (Amazon + Cerrado)

**Status:** `cerrado_clim` treinado e avaliado. Clima **piora** a CV nos dois biomas com os
treinos atuais; no Amazonas melhora levemente o externo. Nenhum challenger promovido.

## 1. Cerrado

| Modelo | CV n | CV R² | CV RMSE | CV viés |
|---|---:|---:|---:|---:|
| `cerrado` (base) | 12 | **+0,038** | **7,99** | −0,55 |
| `cerrado_clim` | 12 | **−0,239** | 9,06 | −0,06 |

Com 29 linhas de treino, adicionar 6 features de clima **overfitta**: a CV piora de forma clara.
Não há sítio externo de Cerrado para avaliar — só CV.

## 2. Síntese (Amazon + Cerrado)

| Conjunto | base | clim |
|---|---:|---:|
| Amazon CV R² | −0,329 | −0,385 |
| Cerrado CV R² | +0,038 | −0,239 |
| Amazon FN viés / RMSE | −6,2 / 67,1 | **−1,2 / 66,7** |
| Amazon PAR viés / RMSE | +131,9 / 138,8 | **+123,1 / 130,2** |

- **Clima não melhora a CV** em nenhum bioma (piora Amazon e Cerrado).
- No **Amazonas externo**, há ganho marginal (viés FN e PAR menores), mas **não resolve** a
  superestimação de floresta degradada.
- Clima em 0,1° (~11 km) é covariável **regional**; não explica variação intra-sítio nem
  degradação. O gargalo continua sendo **tamanho/diversidade do treino**.

## 3. Decisão

- **Não promover** `amazon_clim` nem `cerrado_clim`.
- Manter o **módulo + cache** de chuva (`datasets/merge.py`,
  `data/reference/climate/merge_features.csv`) para uso futuro quando houver mais sítios,
  clima multi-ano e/ou sítios degradados.
- A base (sem clima) permanece a referência.

## 4. Artefatos para abrir

- `docs/figuras/recalibracao_clima_biomas.png` — CV (Amazon/Cerrado) e externo (FN/PAR);
- `data/reference/climate/recalibracao_clima_biomas.csv` — tabela de métricas;
- `data/reference/climate/merge_features.csv` — cache de chuva (135 pontos × 26 anos).

## 5. Limitações e próximos passos

- Treinos pequenos (35 Amazon, 29 Cerrado) e **sem sítios degradados**.
- Sem validação externa de Cerrado.
- Clima de 0,1° vs alvo 30 m; um único conjunto de features anuais.
- Próximos: mais sítios, **clima multi-ano** (anomalia acumulada, seca consecutiva), validação
  externa de Cerrado; quando houver degradados/alta biomassa, reavaliar clima.

## 6. Arquivos

- `tools/make_climate_summary.py`;
- `data/reference/climate/recalibracao_clima_biomas.csv`,
  `data/reference/climate/merge_features.csv`;
- `docs/figuras/recalibracao_clima_biomas.png`;
- `src/biomass_model/datasets/merge.py` (já em `docs/89`).
