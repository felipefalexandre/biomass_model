# 89 — Módulo de chuva (MERGE/CPTEC) e recalibração do modelo Amazônia

**Status:** módulo de chuva implementado e cache salvo; challenger `amazon_clim` treinado e
avaliado. Clima melhora levemente o **externo**, mas **piora a CV** e **não resolve** o viés em
floresta degradada. **Não promovido.**

## 1. Dados MERGE/CPTEC

- `MERGE_CPTEC_20000101_20251231.nc`: `prec(time, lat, lon)` diário, **mm**, 0,1°, 2000–2025;
  ~4,5 GB, chunk `[1, 256, 256]` comprimido; `_FillValue=-9999`.
- Leitura eficiente: agrupa os pontos por chunk espacial e lê um bloco por vez (não carrega o
  arquivo inteiro).

## 2. Módulo de features de chuva

`src/biomass_model/datasets/merge.py`:
- `annual_climate_features(serie_diaria, ...)` — agrega uma série diária em features anuais;
- `build_precip_features(nc, pontos, ...)` — lê o MERGE e calcula por (observação, ano);
- `build_precip_cache(nc, pontos, out_csv, ...)` — **idempotente**, salva/reutiliza o cache.

Features (prefixo `clim_`, incluído em `FEATURE_PREFIXES`):
`clim_precip_annual_mm`, `clim_precip_dry_mm` (jun–out), `clim_precip_anom_mm`,
`clim_precip_anom_frac`, `clim_precip_dry_anom_mm`, `clim_dry_months` (<100 mm).

CLI:
```bash
python -m biomass_model.cli merge-features --nc MERGE_CPTEC_20000101_20251231.nc \
  --points pontos.csv --out merge_features.csv --start-year 2000 --end-year 2025
```

**Cache gerado:** 135 pontos (Amazon 35, Cerrado 29, FN 31, PAR 40) × 26 anos = **3.510 linhas**,
salvo em `data/reference/climate/merge_features.csv` para reutilização.

## 3. Recalibração (`amazon_clim`)

- Tabela de treino `amazon_maraca_clim.csv` = `amazon_maraca` + 6 features `clim_` (35 linhas).
- Mesmo protocolo (RF 400, blocos 200 km, buffer 25 km, seed 42); 31 features (25 base + 6 clim).

| Conjunto | Modelo | n | viés | RMSE | MAE | R² |
|---|---|---:|---:|---:|---:|---:|
| CV espacial | base | 12 | −33,5 | 86,7 | 76,4 | **−0,329** |
| CV espacial | **clim** | 12 | −48,4 | 88,5 | 75,5 | **−0,385** |
| FN (classe 3) | base | 28 | −6,2 | 67,1 | 53,2 | −0,054 |
| FN (classe 3) | **clim** | 28 | **−1,2** | 66,7 | 52,9 | −0,043 |
| PAR (classe 3) | base | 40 | +131,9 | 138,8 | 132,3 | −8,79 |
| PAR (classe 3) | **clim** | 40 | **+123,1** | **130,2** | 123,8 | −7,62 |

## 4. Leitura

1. **Clima melhora levemente o externo** (viés FN −6,2 → −1,2; PAR +131,9 → +123,1; RMSE 138,8 →
   130,2), mas **piora a CV** (−0,33 → −0,38).
2. **Não resolve** o problema central: o modelo segue **superestimando fortemente** floresta
   degradada e **regredindo à média** dentro do sítio.
3. Clima em 0,1° (~11 km) é regional: não explica variação intra-sítio nem degradação. O gargalo
   continua sendo **diversidade do treino** (sem sítios degradados) e **suporte**.
4. **Não promovido**; `amazon_clim` fica como challenger.

## 5. Artefatos para abrir

- `docs/figuras/recalibracao_clima.png` — dispersão observado × previsto (FN/PAR, base × clim) e
  barras de viés/RMSE;
- `data/reference/climate/recalibracao_clima.csv` — métricas;
- `data/reference/climate/merge_features.csv` — cache de chuva reutilizável.

## 6. Exemplo de sanidade

- FN 2015: 1.031 mm/ano, anomalia −340 mm (seca do El Niño 2015) — coerente;
- PAR 2018: 1.736 mm/ano.

## 7. Limitações e próximos passos

- Treino pequeno (35 linhas) e sem degradados; clima não substitui dados.
- MERGE 0,1° vs alvo 30 m; clima é covariável regional.
- Recalibrar Cerrado com clima; testar multi-ano (anomalia acumulada, seca consecutiva).
- Quando houver sítios degradados/alta biomassa, reintroduzir clima no challenger.

## 8. Arquivos

- `src/biomass_model/datasets/merge.py`, `tests/test_merge_features.py`;
- `src/biomass_model/observation_features.py` (prefixo `clim_`), `src/biomass_model/cli.py`
  (`merge-features`);
- `data/reference/climate/merge_features.csv`, `recalibracao_clima.csv`;
- `docs/figuras/recalibracao_clima.png`;
- `tools/make_recalibration_report.py`.
