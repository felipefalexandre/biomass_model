# 102 — Calibração local no PAR 2018 (campo, split espacial)

**Status:** executado. A calibração local **remove o viés de nível** do modelo na paisagem do PAR
(OOF: +115 → ~0; RMSE 126,6 → ~48; EBA +115,9 → ~0), mas **não corrige o ranking** (R² negativo).
É uma correção **regional**, que consome as 40 parcelas (validação externa do PAR); o OOF por
bloco é a métrica honesta. Decisão segue ADR-0017.

## 1. Problema

O modelo campo-first (floresta cheia) superestima a paisagem degradada do PAR. Nas 37 parcelas
válidas no mapa de 30 m: observado **77,6** (p50 69,2; faixa 5–210), mapa **192,7** → viés
**+115,1**. O NDFI nessas parcelas é **alto** (p50 0,81), então a máscara/estimativa de degradação
não as alcança — evidência de que o proxy óptico não vê essa degradação (`docs/101`).

## 2. Desenho

- **Dados:** `par_2018_obs.csv` (40 parcelas ORNL_MODERN, AGB Chave 2005 + GWDD; 86% das alturas
  por H–D explícita — incerteza de alvo). 37 válidas no mapa, classe 3/4.
- **Split espacial:** 5 blocos por KMeans (lon/lat); **leave-one-block-out** (OOF).
- **Métodos** (fit nos blocos de treino, aplicados ao bloco retido):
  - **aditivo**: `pred + mean(obs − pred)`;
  - **razão**: `pred × mean(obs)/mean(pred)`;
  - **linear**: `a + b·pred` (OLS);
  - **IDW**: resíduo espacial por distância inversa (`pred − IDW(resíduo)`).

## 3. Resultado OOF (37 parcelas, 5 blocos)

| Método | viés | RMSE | MAE | R² | Pearson |
|---|---:|---:|---:|---:|---:|
| bruto | **+115,1** | 126,6 | 120,2 | −7,75 | −0,11 |
| aditivo | **−0,0** | 55,2 | 38,3 | −0,66 | −0,21 |
| **razão** | **+0,1** | **47,9** | **34,3** | −0,25 | −0,31 |
| linear | −0,2 | 48,4 | 34,5 | −0,28 | −0,41 |
| IDW | +3,0 | 58,9 | 43,2 | −0,89 | −0,35 |

- **O viés de nível some** (aditivo/razão ≈ 0) e o RMSE cai ~60%.
- **O ranking não melhora:** R² continua negativo e a correlação fica em ~0/−0,3 — o modelo é
  quase plano; a calibração desloca o nível, não ordena.
- **Linear é instável** (inclinação negativa; ver §5): não usar.

## 4. Efeito no mapa (ajuste global aplicado ao mapa 30 m)

| Calibração | GEDI viés / RMSE / r | EBA viés / RMSE / r |
|---|---|---|
| bruto | **+83,7** / 128,3 / 0,30 | **+115,9** / 125,5 / 0,20 |
| aditivo | **−31,4** / 102,2 / 0,30 | **+3,3** / **43,9** / 0,30 |
| razão | **−32,7** / 103,6 / 0,30 | **+0,5** / **43,5** / 0,20 |
| linear | −34,0 / 107,7 / −0,30 | +0,2 / 46,6 / −0,20 |

- A calibração **aproxima muito do EBA** (viés ~0; RMSE 125,5 → 43,5) e **supercorrige o GEDI**
  (−32), porque as parcelas PAR (média 78) são mais baixas que os footprints GEDI (média 111).
- O **ranking** não melhora (r ~0,2–0,3), e o linear **inverte** a correlação (r negativo).
- É uma correção **regional**: aplicar a uma área íntegra vizinha poderia subestimar.

## 5. Por que o linear falha

As previsões nos 37 pontos são quase constantes (~192–217). Com preditor de variância baixa e
alvo ruidoso, a inclinação OLS sai **negativa** (−0,186), o que **inverte** a relação ao aplicar
no mapa (maior AGB bruta → menor calibrada). Portanto: **não usar linear**; preferir **razão** ou
**aditivo**.

## 6. Leitura e recomendação

1. **Calibração local resolve o nível:** o viés de +115 cai para ~0 (OOF e EBA), com RMSE ~48.
2. **Não resolve o ranking:** o modelo continua sem ordenar a variação — é o que o LiDAR
   estrutural (docs/101) tende a atacar.
3. **Razão** teve o melhor OOF (RMSE 47,9) e EBA ~0; **aditivo** é equivalente e mais simples.
   Aplicar como **fator regional** (`ratio ≈ 0,40`) ou **offset** (`−115`) por região.
4. **Cautelas:** (i) as 40 parcelas são a validação externa do PAR — ao calibrar, deixam de ser
   independentes; (ii) 86% das alturas são H–D, com incerteza; (iii) GEDI e EBA discordam entre
   si; (iv) promoção só com validação independente (ADR-0033) e portões de `docs/44`.

## 7. Artefatos

- `tools/local_calibration_par.py`;
- `data/reference/benchmark/calibracao_local_par.csv`/`.json`;
- `docs/figuras/calibracao_local_par.png`.
