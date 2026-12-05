# 111 — Re-extração das 58 antigas no pipeline do composto anual

**Status:** executado. As 58 IFN (e 9 Maracá) foram re-extraídas com o pipeline operacional
(S2 anual + DEM + MapBiomas): **66/67 ok** (1 falha de conexão em `MT_1234`). O novo sinal
univariado é **melhor** (NDVI ρ 0,76→0,82; EVI 0,74→0,83), e os percentis entram no topo da
importância. Porém o **holdout Maracá piorou** (RMSD 53→80) — mudança de suporte e amostra pequena.

## 1. Re-extração

- `tools/reextract_old.py` re-extrai IFN 58 + Maracá 9 com `prepare_static_features` (composto
  anual, `half_m=15`, histórico MapBiomas).
- **Falhas corrigidas no caminho:** `AWS_NO_SIGN_REQUEST=YES` (bucket público `sentinel-cogs`)
  resolveu 13 `InvalidCredentials`; **fallback de ano** (mais próximo com cena) resolveu os
  ~8 casos de 2015/2016; `feature_year` registra o ano usado.
- Resultado: **66 ok, 1 falha** (`target:MT_1234`, conexão). `feature_year` (IFN): 2017 (24),
  2018 (17), 2021 (7), 2023 (5), 2022 (4) — o fallback levou pontos de 2015/2016 para 2017.

## 2. Antigo × novo (n=58, mesma AGB)

| Feature | Spearman AGB antigo | **novo** |
|---|---:|---:|
| `s2_ndvi` | 0,760 | **0,823** |
| `s2_evi` | 0,742 | **0,827** |
| `s2_swir16` | −0,754 | **−0,796** |
| `elev` | −0,655 | −0,664 |
| `s2_ndvi_p90` | — | **0,770** |
| `s2_ndvi_p10` | — | **0,663** |
| `s2_ndvi_amp` | — | −0,277 |

- Deltas médios (novo − antigo): `s2_swir16` +72,8 (4,5% rel.), `s2_swir22` +55,5,
  `s2_ndvi` −0,014, `s2_evi` +0,137, `elev` −0,43, `slope` −0,10, `aspect` −9,7; `mb_*` = 0.
- O sinal **melhora** com o composto anual (percentis e índices mais consistentes).

## 3. Retreino com a base uniformizada

| Modelo | n | CV R² | CV RMSE | Maracá viés | Maracá RMSD | Maracá R² |
|---|---:|---:|---:|---:|---:|---:|
| amazon_baseline | 28 | 0,173 | 52,0 | −61,7 | 79,0 | −0,955 |
| amazon_maraca | 34 | −0,143 | 74,3 | −26,9 | 80,2 | −1,016 |
| cerrado | 29 | 0,046 | 16,6 | — | — | — |

- **Top features (amazon_maraca):** `s2_ndvi_p90` 0,171; `s2_evi` 0,110; `elev` 0,082;
  `s2_green` 0,074; `s2_ndvi_amp` 0,054; `mb_years_since_change` 0,048; `s2_nbr` 0,042;
  `s2_ndvi_p10` 0,039; `s2_nobs` 0,036.
- **Cerrado:** `s2_evi` 0,139; `s2_ndvi_p90` 0,135; `s2_green` 0,109; `s2_red` 0,103.
- Os **percentis** passam a ser usados e relevantes — o que não era possível na extração antiga.

## 4. Leitura honesta

1. A re-extração **uniformiza** a base com o pipeline operacional e melhora o sinal univariado.
2. O **holdout Maracá piorou** (RMSD 53→80): o suporte mudou (composto anual × rasters por sítio),
   a amostra é pequena e o holdout tem só 3 células. Não é conclusivo.
3. A CV do `amazon_baseline` **melhorou** (R² −0,03→0,17); a do `amazon_maraca` piorou
   (−0,05→−0,14) — o Maracá re-extraído também mudou de suporte.
4. Os percentis só generalizam com **mais dados**; hoje competem por importância num n pequeno.

## 5. Próximos passos

1. Corrigir a falha `MT_1234` (conexão) e reprocessar.
2. **Conciliar o suporte**: decidir o canônico (composto anual, `half_m=15`) e re-extrair
   *todas* as amostras com ele — o store já suporta.
3. Crescer a base (7.404 faltantes) e reavaliar o holdout com mais células.
4. Acompanhar o ranking a cada rodada; testar se os percentis se mantêm no topo com n maior.

## 6. Arquivos

- `tools/reextract_old.py`, `tools/compare_reextract.py`;
- `data/processed/feature_store/rebuild/` (`features_ready_annual.csv`,
  `maraca_features_annual.csv`, `reextract_summary.json`; locais);
- `data/reference/audit/reextract_compare.json`;
- `data/reference/biome_models_annual/biome_models.json`;
- `src/biomass_model/datasets/s2.py` (AWS anônimo), `feature_prep.py` (fallback/max_cloud).
