# 104 — Challenger estrutural no PAR (GEDI como feature, validação espacial)

**Status:** implementado. Com a amostra inicial (n=6 parcelas com GEDI a ≤50 m), a **estrutura**
(GEDI L2B/L2A) reduz o RMSE de **139,6 (mapa)** / **214,3 (NDFI)** para **46,4 Mg/ha**, com viés
~0. **Amostra pequena e exploratória**; o download de mais grânulos está ampliando o n. Não é
validação.

## 1. Pergunta

A calibração local (`docs/102`) corrigiu o **nível**, mas não o **ranking** (R² negativo). A
estrutura LiDAR/GEDI (`docs/101`, `docs/103`) captura o que o NDFI não vê. Pergunta: adicionar
métricas estruturais **melhora a predição** da AGB degradada, sob validação espacial?

## 2. Desenho

- **Pontos:** 40 parcelas do PAR (campo, AGB Chave 2005 + GWDD).
- **Estrutura:** GEDI L2B (`cover`, `pai`, `fhd_normal`) e L2A (`rh98`, `rh95`) agregados num
  raio de 50 m (`tools/extract_structure.py`).
- **Comparações** (leave-one-block-out, KMeans espacial, Ridge padronizado):
  - `mapa`: estimativa atual do mapa (sem ajuste);
  - `ndfi`: regressão `AGB ~ NDFI`;
  - `estrutura`: `AGB ~ cover + pai + fhd + rh98 + rh95`;
  - `combinado`: `NDFI + estrutura`.
- Métricas: viés, RMSE, MAE, R², Pearson, Spearman.
- Ferramenta: `tools/structure_challenger.py`.

## 3. Resultado preliminar (n=6, 2 blocos)

| Modelo | n | viés | RMSE | MAE | R² | Pearson | Spearman |
|---|---:|---:|---:|---:|---:|---:|---:|
| mapa | 5 | +136,8 | 139,6 | 136,8 | −26,6 | −0,04 | 0,10 |
| NDFI | 6 | +73,9 | 214,3 | 108,3 | −43,5 | −0,66 | −0,71 |
| **estrutura** | 6 | **−3,5** | **46,4** | 42,4 | −1,09 | 0,22 | **0,37** |
| combinado | 6 | +5,4 | 49,7 | 48,3 | −1,39 | −0,20 | −0,26 |

- A **estrutura** tem o menor RMSE e viés ~0; o **NDFI** é até anti-correlacionado.
- O R² segue negativo (n=6 e folds instáveis) — não há como concluir ranking com essa amostra.
- `combinado` não supera `estrutura` aqui (n pequeno; NDFI ruidoso).

## 4. Limitações

- **n=6** (footprints GEDI a ≤50 m): exploratório; não é validação.
- GEDI é produto amostral, 2019–2023 vs mapa 2018; suporte footprint ~25 m × parcela 0,25 ha.
- Ridge com 2 blocos e 3–4 pontos de treino por fold é instável.
- Estrutura é auxiliar (ADR-0027); promoção exige amostra maior e validação independente.

## 5. Próximos passos

1. Ampliar o n com mais grânulos GEDI (em andamento: O02209, O23962, O13917, O16387).
2. Reavaliar o challenger com n maior e mais blocos.
3. Se houver ALS/CHM, repetir com cobertura contínua e métricas de indivíduos.

## 6. Arquivos

- `tools/structure_challenger.py`;
- `data/reference/structure/challenger_struct_par.csv`/`.json`;
- `docs/figuras/challenger_struct_par.png`;
- `docs/103` (extrator/aquisição), `docs/102` (calibração local).
