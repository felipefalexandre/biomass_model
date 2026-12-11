# 117 — Chuva do MERGE/CPTEC e ERA5 para as demais variáveis

**Status:** implementado e executado em 2026-12-11. A chuva operacional passa a vir **somente**
do MERGE/CPTEC; o ERA5 fica para temperatura, radiação, evapotranspiração e umidade do solo.
O layer `climate` (MERGE) tem **4.411** amostras; o layer `era5` foi reconstruído **sem chuva**.
O challenger (423 amostras prontas) mostra ganho no Cerrado, mas ainda **não** no holdout Maracá.
Nada promovido (ADR-0033).

## 1. Decisão (ADR-0037)

- **Chuva:** MERGE/CPTEC (`clim_*`), inclusive anomalias e janelas multi-ano.
- **ERA5:** `era5_t2m_*`, `era5_ssrd_*`, `era5_pev_mm_day`, `era5_swvl*`.
- **Fora:** `era5_tp_mm_day` e `era5_precip_annual_mm`; `include_precip=False` é o default.
- **Alinhamento:** os dois layers usam o `feature_year` do S2 (fallback `reference_date`/`year`).
- **Sem vazamento:** anomalia do MERGE com baseline causal de 10 anos anteriores
  (`causal_years=10`), não a janela fixa 2000–2020.

## 2. MERGE/CPTEC

- Arquivo: `MERGE_CPTEC_20000101_20251231.nc` (4,6 GB, diário, 0,1°, 9.497 dias, `prec` em mm).
- Cache: `data/reference/climate/merge_features_biome_causal.csv`.
- Comando:

```powershell
python -m biomass_model.cli features-climate --area biome `
  --nc <MERGE_CPTEC_20000101_20251231.nc> `
  --cache data/reference/climate/merge_features_biome_causal.csv `
  --causal-years 10
```

- Resultado: **4.411 linhas** (Cerrado 2.465 + Amazônia 1.946); **0** sem precipitação anual;
  **72** IFN do Cerrado sem ano (não entram). Maracá 9/9.
- Features: `clim_precip_annual_mm`, `clim_precip_dry_mm`, anomalias (mm/frac),
  `clim_dry_months`, janelas 3/5 anos e `clim_consec_dry_years`.

## 3. ERA5 sem chuva

- `era5_features(..., include_precip=False)` omite chuva.
- Layer reconstruído: **4.411 linhas**, colunas `era5_t2m_c`, `era5_pev_mm_day`,
  `era5_ssrd_mj_m2_day`, `era5_swvl1..4`, `era5_t2m_clim`, `era5_ssrd_clim`,
  `era5_swvl1_clim`; **sem** `era5_tp_mm_day`/`era5_precip_annual_mm`.
- 8 pontos costeiros seguem sem `t2m` (célula ERA5-Land mascarada); 7 na Amazônia, 1 no Cerrado.
- Backup do layer antigo (com chuva): `data/processed/feature_store/biome/era5_with_precip_backup.csv`
  (local, fora do Git).

## 4. Challenger (423 amostras prontas; 367 Cerrado, 46 IFN Amazônia + 9 Maracá)

Mesmos folds espaciais; subconjuntos de clima:

| Cenário | Cerrado CV R² | Amazônia CV R² | Maracá viés | Maracá RMSD | Maracá R² |
|---|---:|---:|---:|---:|---:|
| sem clima | 0,122 | **0,469** | +3,5 | 36,2 | **0,589** |
| só MERGE (chuva) | **0,150** | 0,375 | −7,8 | 38,8 | 0,528 |
| MERGE + `t2m` | 0,149 | 0,372 | −10,9 | 38,8 | 0,528 |
| MERGE + `t2m` + radiação | **0,174** | 0,480 | −81,1 | 92,0 | **−1,652** |
| MERGE + `t2m` + água | 0,139 | 0,376 | −18,9 | 40,6 | 0,484 |
| MERGE + todo ERA5 (sem chuva) | 0,157 | 0,463 | −82,6 | 93,0 | **−1,712** |
| só `t2m` | 0,124 | 0,460 | **+0,2** | **35,3** | **0,609** |

**Leitura:**

- A **chuva do MERGE melhora o Cerrado** (CV 0,122 → 0,150; +0,174 com radiação), mas **não
  melhora a Amazônia/Maracá** — o sinal de chuva é regional e o holdout é um único sítio.
- **Radiação** (`ssrd`) é a variável que mais destabiliza o Maracá (R² negativo), apesar de
  melhorar o Cerrado.
- **`t2m` isolado** continua o melhor compromisso para a Amazônia (Maracá R² 0,609).
- **Ressalva Maracá (docs/118):** é um único sítio ecotonal, com clima quase constante dentro
  dele (2 valores únicos nas features climáticas) e holdout de 3 células intercaladas. Ele é
  **stress test**, não um holdout independente; não deve decidir sozinho a escolha de clima.
- Como os modelos já são **por bioma**, o próximo passo natural é permitir **conjuntos de clima
  por bioma**: Cerrado com MERGE (+ radiação) e Amazônia com `t2m` (ou sem clima), sob o mesmo
  protocolo de validação. Ainda não é promoção.

## 5. Paridade treino ↔ mapa

- `inference/map.py` ganhou `merge_features_for_points`: agrupa os pixels por célula de 0,1°,
  calcula `clim_*` no MERGE e mapeia de volta para cada pixel.
- `annual-map` aceita `--merge-nc` e `--merge-causal-years` (default 10). Para um modelo com
  `clim_*`, usar:

```powershell
annual-map ... --era5 <ERA5.nc> --era5-climatology causal `
  --merge-nc <MERGE_CPTEC_20000101_20251231.nc> --merge-causal-years 10
```

- O mapa e o treino usam o mesmo `build_precip_features`/`add_multi_year_features`; o
  `check_features` falha se `clim_*` estiver ausente.
- Custo: o MERGE é lido por células únicas de 0,1°; para janelas grandes, o número de células
  cresce e a extração pode ficar lenta (documentar/limitar por tile).

## 6. Artefatos

- `src/biomass_model/features.py` (`include_precip`), `feature_prep.py`
  (`build_era5_layer`, `build_climate_layer`), `datasets/merge.py` (baseline causal),
  `cli.py` (`features-era5`, `features-climate`), `inference/map.py`.
- `tests/test_era5.py`, `tests/test_merge_features.py`, `tests/test_climate_layer.py`.
- `data/processed/features/merge_check/ablation.csv` e `{cenário}/biome_models.json`.
- `data/reference/climate/merge_features_biome_causal.csv` (cache local).

## 7. Limitações

- Base de treino pequena, sobretudo Amazônia (46 IFN); lote +200 Amazônia em andamento.
- MERGE 0,1° vs alvo 30 m: covariável regional, não detalhe local.
- 72 IFN sem ano e 8 pontos costeiros continuam fora.
- Nenhuma validação independente nova; Maracá é holdout espacial interno.
