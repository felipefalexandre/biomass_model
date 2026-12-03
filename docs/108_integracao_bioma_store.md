# 108 — Modelo por bioma a partir do store, estrutura contemporânea e clima

**Status:** executado. O store integra **7.475 observações** (7.466 IFN + 9 Maracá), mas só **67
têm features** (58 IFN + 9 Maracá) — o restante (7.408) é a lacuna de aquisição. O modelo por
bioma treinado a partir do store usa o **AGB canônico** do inventário (algumas parcelas IFN
diferiam até **153 Mg/ha** da tabela antiga). A camada de clima e o *stale check* estão ativos.

## 1. Modelo por bioma a partir do feature store

- Store `biome`: `observations` (7.475) + `static` (67). Export: 7.475 × 51 colunas.
- **Correção de alvo:** o store lê o AGB do store canônico de inventários (`IFN_SFB`); a antiga
  `features_ready_30m.csv` tinha AGB diferente em algumas parcelas IFN (máx **153,4 Mg/ha**).
  O store passa a ser a **fonte única da verdade**.
- Mapeamento por `site` (58/58 sítios) e Maracá com `observation_id = maraca:<site>` (o arquivo
  de 30 m havia perdido o ID).
- Treino (mesmo protocolo, a partir das bases exportadas):

| Modelo | n | CV R² | CV RMSE | Maracá viés | Maracá RMSD | Maracá R² |
|---|---:|---:|---:|---:|---:|---:|
| amazon_baseline | 29 | −0,033 | 87,6 | −13,1 | 52,5 | 0,134 |
| amazon_maraca | 35 | −0,044 | 87,2 | +8,6 | 52,7 | 0,129 |
| cerrado | 29 | 0,177 | 14,4 | — | — | — |

- Comparado ao treino anterior (tabela antiga): o holdout Maracá **melhorou** (RMSD 57,7 → 52,7;
  R² −0,04 → 0,13), mas a CV mudou (72,0 → 87,2) — reflexo do **alvo canônico** diferente.
- **Lacuna:** 7.408 observações sem features. A próxima etapa de robustez é extrair features
  para elas (S2/MapBiomas/DEM por ponto), atualizando só o que falta no store.

## 2. Estrutura contemporânea vs histórica

| Fonte | Período | Cobertura no PAR | Ranking vs AGB |
|---|---|---:|---:|
| **GEDI L2B** (`cover`/`pai`) | 2019–2023 | 8 parcelas a ≤50 m | **Spearman 0,89** |
| GEDI L2A (`rh98`) | 2019–2023 | 6 parcelas | 0,60 |
| ALS (CHM/estrutura) | **2013** | **39–40 parcelas** | 0,47 |

- O **GEDI contemporâneo** ordena melhor onde há footprint, mas é **esparso** (não wall-to-wall).
- O **ALS 2013** cobre todas as parcelas (densidade histórica), com ranking menor e nível fraco
  (descompasso de 5 anos, `docs/106`).
- Conclusão: usar GEDI para **ranking/estratificação** onde houver; ALS 2013 como **densidade
  histórica**; para wall-to-wall contemporâneo, adquirir **ALS 2018/2019**.

## 3. Clima no store e detecção de desatualização

- Camada `climate` (MERGE/CPTEC) via `build-climate`: PAR com **40 linhas** (anual + janelas 3/5
  anos, sem vazamento futuro). O cache é idempotente.
- `stale --expected name=version,...` compara a versão registrada no manifesto com a esperada;
  no PAR retornou `{}` (tudo atualizado). Exemplo: se o MapBiomas mudar de coleção, a camada
  `static` pode ser marcada desatualizada e reprocessada (`--force`).

## 4. Como atualizar a base

```powershell
# novas features -> cobre todos os pontos registrados
python tools/feature_store.py --area biome build-climate --nc MERGE.nc --cache cache.csv
# novo inventário -> registra e calcula só o que falta
python tools/feature_store.py --area biome init --observations novos.csv
python tools/feature_store.py --area biome status
# exportar a tabela pronta para treino
python tools/feature_store.py --area biome export --out ready.csv
```

## 5. Limitações e próximos passos

- **Cobertura de features (67/7.475)** é o gargalo: sem raspar S2/MapBiomas/DEM para os 7.408
  pontos, o modelo por bioma continua com 58 IFN + 9 Maracá.
- O alvo canônico corrigido muda as métricas; recomputar os challengers (clima, S1, etc.) sobre
  a base canônica para comparação pareada.
- Estrutura contemporânea wall-to-wall exige ALS recente; GEDI é amostral.
- O `stale` compara versão declarada; falta ligar automaticamente à coleção/ano dos produtos.

## 6. Arquivos

- `src/biomass_model/feature_store.py`, `tools/feature_store.py`;
- `data/reference/feature_store/biome/manifest.json`,
  `data/reference/feature_store/par2018/manifest.json`;
- `data/reference/biome_models_store/biome_models.json`;
- `docs/107` (store), `docs/106` (CHM), `docs/105` (modelo local/temporal).
