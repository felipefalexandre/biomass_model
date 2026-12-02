# 91 — Clima multi-ano (anomalias acumuladas e anos secos)

**Status:** implementado e avaliado. Multi-ano **melhora marginalmente o externo** (Amazon),
mas **piora muito a CV** (overfit com treinos de 29–35 linhas). **Não promovido.**

## 1. Features multi-ano

Derivadas do cache anual por ponto, com **janelas terminando no ano** (sem vazamento futuro):

- `clim_anom_3y_mm`, `clim_anom_5y_mm` — soma das anomalias anuais;
- `clim_anom_3y_frac`, `clim_anom_5y_frac` — média da fração de anomalia;
- `clim_precip_3y_mean_mm`, `clim_precip_5y_mean_mm` — média da chuva anual;
- `clim_dry_anom_3y_mm`, `clim_dry_anom_5y_mm` — soma da anomalia da estação seca;
- `clim_dry_years_3y`, `clim_dry_years_5y` — nº de anos com anomalia < 0;
- `clim_consec_dry_years` — anos secos consecutivos terminando no ano.

Implementação: `datasets/merge.add_multi_year_features`; CLI `merge-multiyear`; cache
`data/reference/climate/merge_features_multiyear.csv` (135 pontos × 26 anos, 17 features climáticas).

## 2. Recalibração (base × anual × multi-ano)

| Conjunto | base | anual | **multi-ano** |
|---|---:|---:|---:|
| Amazon CV R² | −0,329 | −0,385 | **−0,697** |
| Amazon CV RMSE | 86,7 | 88,5 | **98,0** |
| Cerrado CV R² | +0,038 | −0,239 | **−0,563** |
| Cerrado CV RMSE | 7,99 | 9,06 | **10,18** |
| FN (Amazon) viés / RMSE | −6,2 / 67,1 | −1,2 / 66,7 | **−0,4 / 66,2** |
| PAR (Amazon) viés / RMSE | +131,9 / 138,8 | +123,1 / 130,2 | **+120,5 / 127,9** |

## 3. Leitura

1. **Overfit claro na CV:** 42 features (25 base + 17 clima) em 29–35 linhas derrubam o R² da CV.
2. **Externo melhora marginalmente** com multi-ano (viés FN e PAR menores, RMSE ~1–2% menor),
   mas **PAR continua com viés ~+120 Mg/ha**.
3. O clima (anual ou multi-ano) é **regional** (0,1°) e não resolve variação intra-sítio nem
   degradação. O gargalo é **tamanho/diversidade do treino**.
4. **Não promovido**; a base segue como referência. O módulo/cache multi-ano fica pronto para
   quando houver mais sítios.

## 4. Artefatos

- `docs/figuras/recalibracao_clima_multiyear.png` — base × anual × multi-ano (CV e externo);
- `data/reference/climate/recalibracao_clima_multiyear.csv` — métricas;
- `data/reference/climate/merge_features_multiyear.csv` — cache multi-ano reutilizável.

## 5. Próximos passos

1. **Mais sítios** (alta biomassa/degradados) — é o que falta para o clima ter efeito estável.
2. **Validação externa de Cerrado**.
3. Quando houver mais dados, reavaliar o multi-ano (e possivelmente reduzir a dimensionalidade
   climática, ex.: 3–4 features).
4. Escalar o mapa/Produto C para uma área maior.

## 6. Arquivos

- `src/biomass_model/datasets/merge.py` (`add_multi_year_features`), `cli.py` (`merge-multiyear`);
- `tests/test_merge_features.py`;
- `tools/make_climate_multiyear_report.py`;
- caches e CSVs em `data/reference/climate/`.
