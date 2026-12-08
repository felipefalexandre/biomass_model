# 112 — Lote de Cerrado (100 pontos) e retreino com a base ampliada

**Status:** executado. O lote de 100 pontos do Cerrado teve **93 ok, 7 falhas** (4 conexões
resetadas, 3 sem cena S2 em 2018±3). O store `biome` passou a ter **154 IFN** (33 Amazônia + 121
Cerrado) + 9 Maracá com features. O Amazon **melhorou muito** (Maracá R² 0,77 no baseline); o
Cerrado, com 121 amostras, tem **CV R² −0,12** — mais honesto que o 0,18 com 29 pontos.

## 1. Lote

- `features-prepare --area biome --biome Cerrado --limit 100`: 93 ok, 7 falhas.
- Falhas: 4 `CURL error: Recv failure` (conexão) e 3 `nenhuma cena S2 em 2018+-3` (`MS_301`,
  `MS_393`, `MS_195`) — reprocessáveis.
- `feature_year` gravado por ponto; acesso S2 anônimo (`AWS_NO_SIGN_REQUEST`) e fallback de ano.

## 2. Base

- As 58+9 re-extraídas (composto anual) foram integradas ao store do bioma (mapeadas por `site`),
  substituindo as features antigas por sítio.
- Export: **154 IFN** (Amazônia 33, Cerrado 121) + **9 Maracá**, com os percentis do composto
  anual (`ndvi_p10/p90/amp/nobs`).

## 3. Retreino (base ampliada)

| Modelo | n | CV R² | CV RMSE | Maracá viés | Maracá RMSD | Maracá R² |
|---|---:|---:|---:|---:|---:|---:|
| amazon_baseline | 32 | 0,204 | 88,9 | −4,7 | **26,9** | **0,773** |
| amazon_maraca | 38 | 0,175 | 89,1 | +29,6 | 52,4 | 0,139 |
| cerrado | 121 | **−0,119** | 25,6 | — | — | — |

- **Amazon:** grande ganho — o `amazon_baseline` (só IFN) chega a R² 0,77 e RMSD 26,9 no holdout
  Maracá; o `amazon_maraca` melhora (R² 0,14).
- **Cerrado:** com 121 amostras a CV fica **negativa** (−0,12), contra 0,18 com 29 pontos. O
  número anterior era **otimista** (amostra pequena); com mais blocos, a heterogeneidade do
  Cerrado aparece. O modelo ainda não transfere bem entre blocos.

## 4. Ranking de importância

**amazon_maraca:** `s2_nbr` 0,143; `s2_green` 0,103; `s2_blue` 0,075; `elev` 0,070;
`s2_nir` 0,065; `s2_swir22` 0,058; `s2_ndvi_amp` 0,050; `s2_nobs` 0,048; `mb_forest_years` 0,036.

**cerrado:** `s2_green` 0,121; `s2_ndvi_p10` 0,091; `elev` 0,078; `aspect` 0,075; `slope` 0,075;
`s2_swir16` 0,068; `s2_blue` 0,064; `s2_nirv` 0,048; `s2_nbr` 0,047; `s2_ndvi_p90` 0,038.

- Os **percentis temporais** entram no topo no Cerrado (`ndvi_p10` 0,091, `ndvi_p90` 0,038) e no
  Amazon (`ndvi_amp` 0,050, `nobs` 0,048) — o composto anual agrega sinal.

## 5. Leitura

1. **Mais dados ajudam o Amazon** de forma clara (holdout R² 0,77) e tornam o Cerrado **mais
   honesto** (revela a dificuldade de transferência).
2. O Cerrado precisa de **estratificação/mais sítios** (fitofisionomias, blocos) e talvez de um
   modelo específico por estrato.
3. Os percentis e a classe MapBiomas entram como features; o ranking guia a seleção.

## 6. Próximos passos

1. Reprocessar as 7 falhas (conexão/sem cena).
2. Continuar o lote (mais Cerrado e depois Amazônia), monitorando a CV por bloco e o ranking.
3. Para o Cerrado, avaliar **estratos fitofisionômicos** e um modelo por estrato.
4. Reavaliar o holdout com mais células e, quando estável, migrar para o estado atual.

## 7. Arquivos

- `docs/112_lote_cerrado.md`;
- `data/reference/biome_models_cerrado/biome_models.json`;
- `data/reference/feature_store/cerrado_batch_summary.json`,
  `data/reference/feature_store/biome/manifest.json`.
