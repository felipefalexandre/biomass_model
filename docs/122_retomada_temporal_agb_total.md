# 122 — Retomada: fechamento temporal e retreino com AGB total

**Status:** execução e diagnóstico (2026-12-14). Retoma a re-extração temporal de `docs/120` e
a harmonização/treino de `docs/121`. Conclusões principais:

1. A re-extração de features **não altera valores de feature** (S2 continua 2017 para as
   parcelas de 2014–2016; o histórico MapBiomas já era limitado ao ano da parcela).
2. O acervo `sentinel-2-l2a` do Earth Search v1 **não tem cenas antes de 2017** nos pontos
   testados; as 73 parcelas com S2 futuro não podem ser corrigidas por essa fonte.
3. O offset temporal foi registrado para todas as 611 linhas (`feature_year_offset`); o
   treino **estrito** (sem S2 futuro) melhora a CV da Amazônia e o holdout Maracá, mas
   remove 73 parcelas (majoritariamente classe 15), então o ganho não isola vazamento.
4. Repetido o treino com AGB total + máscara de vegetação: cenário `all` reproduz
   `total_smoke`; cenário `strict` é o baseline temporalmente defensável. Nada promovido.

## 1. Correção sobre o histórico MapBiomas (`docs/120`)

`docs/120` afirmava que o histórico MapBiomas incluía anos posteriores à parcela quando o
S2 era futuro. No código, `observation_features._mapbiomas_features` já fazia
`end = min(history_end, year - 1)` desde o commit inicial (`d0a3939`), linha 231 de
`src/biomass_model/observation_features.py`. Portanto o histórico **sempre foi causal**; a
única contaminação temporal real era o **S2 de ano futuro**. A mudança de
`history_end = used_year - 1` para `history_end = year - 1` em `feature_prep.py`
(linhas 133 e 306) é uma proteção redundante, sem efeito nos valores atuais.

Verificação empírica: comparando `static_before_temporal.csv` com o `static.csv` após a
re-extração (611 linhas), as colunas de features compartilhadas são idênticas
(`mb_*`, `s2_*`, `elev/slope/aspect`); só mudou a presença de `feature_year_offset`.

## 2. Re-extração e limite do acervo S2

- A re-extração das 73 parcelas foi interrompida por tempo no processamento em 2026-12-14:
  **66/73** já tinham `feature_year_offset` (64 em 2026-12-11 + 2 refeitas agora) e 7
  continuavam sem a coluna. As 7 já tinham features calculadas do mesmo composto S2 2017
  com o mesmo código de histórico; comparar as features recém-calculadas com as antigas
  confirmou igualdade campo a campo. O offset faltante foi derivado de
  `feature_year - year` e gravado na camada `static`.
- `FeatureStore.export` agora deriva `feature_year_offset` quando a camada é antiga e não
  gravou a coluna (`src/biomass_model/feature_store.py`); teste novo
  `tests/test_feature_store.py::test_export_derives_feature_year_offset`.
- Distribuição final em `static` (611 linhas; `ready.csv` reexportado com 103 colunas):

| `feature_year_offset` | n |
|---:|---:|
| −1 (S2 passado, Cerrado) | 2 |
| 0 | 536 |
| +1 | 4 |
| +2 | 52 |
| +3 | 17 |

- **73 parcelas IFN com S2 futuro** (72 Amazônia + 1 Cerrado), exatamente as de `docs/120`.
  Todas sobrevivem à máscara de vegetação (classe 15: 55; classe 3: 13; classe 4: 2;
  classe 6: 2; classe 21: 1). Maracá (9) tem offset 0.
- **Limite da fonte:** consultas ao STAC `https://earth-search.aws.element84.com/v1`
  (`sentinel-2-l2a`, e também `sentinel-2-pre-c1-l2a`, `sentinel-2-l1c`,
  `sentinel-2-c1-l2a`) para 2014, 2015 e 2016 retornaram **0 itens** nos tiles amazônicos
  testados (ex.: `(-59.58, -9.36)`, `(-63.9, -9.72)`); a primeira cena encontrada é de
  **2017-01-03**. Assim, o fallback passado-primeiro (`S2_YEAR_DELTAS`) não encontra S2
  anterior e continua caindo em 2017. Para usar as IFN de 2014–2016 sem vazamento é preciso
  outra fonte (Landsat no pipeline já existe, ou outro acervo S2) ou excluí-las.
- Três linhas de `static` seguem com `s2_ndvi` NaN (`ifn:MT_2268`, `ifn:RR_58`,
  `ifn:MA_303`); o treino as remove no `dropna` das features.

## 3. Harmonização AGB total e treino

Base: `data/processed/features/train_611_temporal/` (`ifn_features.csv` 602 IFN,
`maraca_features.csv` 9), harmonizada por `tools/harmonize_agb_total.py` com máscara de
vegetação (`total/`): **590 IFN** (12 excluídas: 7 água, 3 afloramento, 1 não vegetada,
1 outra) + 9 Maracá. Cenário **strict** (`total_strict/`): filtra
`feature_year_offset <= 0` → **517 IFN** (154 Amazônia + 363 Cerrado) + 9 Maracá.

Comando: `tools/train_biome_models.py --target agb_total_mg_ha --trees 400` (bloco
200 km/buffer 25 km, split L5/L6 de Maracá).

| Cenário | Modelo | n | CV R² | CV RMSD | Maracá viés | Maracá RMSD | Maracá R² |
|---|---|---:|---:|---:|---:|---:|---:|
| all | amazon_baseline | 223 | 0,211 | 81,9 | −90,0 | 91,6 | −1,63 |
| all | amazon_maraca | 229 | 0,211 | 85,7 | +15,5 | 49,6 | 0,23 |
| all | cerrado | 362 | 0,168 | 41,2 | — | — | — |
| strict | amazon_baseline | 151 | 0,251 | 84,1 | −92,2 | 94,3 | −1,79 |
| strict | amazon_maraca | 157 | 0,272 | 87,7 | +15,6 | 43,0 | 0,42 |
| strict | cerrado | 361 | 0,160 | 41,4 | — | — | — |

O cenário `all` reproduz exatamente o `total_smoke` de `docs/121` (mesmos números e
ranking), confirmando que a re-extração não mudou features.

Métricas OOF por classe (R² / RMSE / viés, Mg ha⁻¹):

| Modelo | Classe | all (n, R²) | strict (n, R²) |
|---|---:|---|---|
| amazon_baseline | 3 | 77, +0,208 | 64, +0,170 |
| amazon_baseline | 6 | 17, +0,306 | 15, +0,089 |
| amazon_baseline | 11 | 15, −0,179 | 15, −0,180 |
| amazon_baseline | 12 | 5, −3,019 | 5, −2,549 |
| amazon_baseline | 15 | 104, −0,058 | 49, −0,081 |
| amazon_maraca | 3 | 83, +0,169 | 70, +0,171 |
| amazon_maraca | 6 | 17, +0,436 | 15, +0,165 |
| amazon_maraca | 11 | 15, −0,558 | 15, −0,532 |
| amazon_maraca | 12 | 5, −3,789 | 5, −3,652 |
| amazon_maraca | 15 | 104, −0,082 | 49, −0,116 |
| cerrado | 3 | 110, +0,069 | 110, +0,068 |
| cerrado | 4 | 116, −0,137 | 115, −0,120 |
| cerrado | 11 | 18, +0,136 | 18, +0,122 |
| cerrado | 12 | 14, −8,541 | 14, −8,362 |
| cerrado | 15 | 83, +0,266 | 83, +0,229 |
| cerrado | 21 | 10, −0,971 | 10, −0,970 |
| cerrado | 39 | 8, −0,159 | 8, −0,140 |

**Leitura:** o ganho do `strict` na Amazônia coincide com a remoção de 72 parcelas
amazônicas, 55 delas de pastagem (classe 15) e 13 de floresta; a composição do treino
muda, então a diferença **não isola** o efeito do vazamento. Ainda assim, `strict` é o
desenho temporalmente defensável (nenhuma reflectância posterior à medição). O Cerrado
praticamente não muda (só 1 parcela removida; a pequena variação vem de folds/amostra).
Todas as classes seguem fracas e com viés por classe; **nada promovido** (challengers).

## 4. Próximos passos

1. Decidir em ADR a regra temporal: excluir `feature_year_offset > 0` do treino ou buscar
   Landsat/outro acervo S2 para 2014–2016; registrar a máscara de vegetação e o alvo
   AGB total (pendências de `docs/121` §5).
2. Calibrar o componente não lenhoso por classe/bioma com dados de campo.
3. Avaliar a trajetória passado/futuro (`include_future=False` no mapa) e a amostragem
   de classe em buffer/maioria (as 5 parcelas classe 33 em floresta seguem sinalizadas).
4. Reavaliar por classe com blocos espaciais e validação externa independente.

## 5. Artefatos (locais, ignorados pelo Git)

- `data/processed/features/train_611_temporal/total/`,
  `.../total_strict/`, `.../models_all/`, `.../models_strict/`
  (`biome_models.json`, `.csv`, `.png`, `train.log`, métricas por classe).
- `data/processed/feature_store/biome/ready.csv` (7.475 linhas, 103 colunas; 611 com
  `feature_year`); `layers/static.csv` (611 linhas com `feature_year_offset`).
- `data/processed/temporal_fix_retry.log` (tentativa interrompida de re-extração).
