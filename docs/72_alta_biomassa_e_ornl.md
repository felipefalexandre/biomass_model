# 72 — Alta biomassa: transformações, pesos e dados ORNL (2026-12-01)

**Status:** experimento executado; nenhuma transformação de alvo resolveu o viés de
Maracá. O ORNL moderno foi baixado, mas exige WSD/AGB para virar validação.

## 1. O problema

Maracá 2019 (9 células CEOS-full) mostrou que o modelo S2:

- subestima AGBD alta: viés **−96,2 Mg/ha**; nas células ≥300 Mg/ha, **−166 Mg/ha**;
- tem R² **−2,00** e inclinação ~0: ele comprime a predição para ~160 Mg/ha;
- acerta o alerta da AOA: 6/9 células fora.

A pergunta: o problema é a **forma do alvo** (transformação/pesos) ou a **falta de
dados de alta biomassa**?

## 2. Experimento

Treino: 58 UAs IFN, 26 features (S2 + terreno + histórico). Holdout: 9 células de
Maracá, 2019 (nunca usadas no treino). Variantes:

| Variante | O que muda |
|---|---|
| `raw_all` | alvo bruto, todas as UAs |
| `log_all` | `log1p(AGB)` |
| `sqrt_all` | `sqrt(AGB)` |
| `weight_all` | peso = 1 + AGB/100 |
| `raw_amazon` | treina só nas UAs da Amazônia |
| `log_amazon` | Amazônia + log |

Métricas no holdout:

| Variante | Viés | RMSD | MAE | R² | Inclinação |
|---|---:|---:|---:|---:|---:|
| **raw_amazon** | **−65,8** | **95,7** | 80,6 | −0,89 | 0,007 |
| log_amazon | −74,0 | 101,0 | 86,7 | −1,11 | 0,020 |
| raw_all | −96,2 | 120,5 | 109,7 | −2,00 | −0,012 |
| weight_all | −96,5 | 120,5 | 109,2 | −2,00 | −0,013 |
| sqrt_all | −120,4 | 139,4 | 126,2 | −3,01 | 0,009 |
| log_all | −159,9 | 179,2 | 166,9 | −5,63 | 0,012 |

![Experimento de alta biomassa](figuras/high_biomass.png)

## 3. Leitura

1. **Transformar o alvo não resolve.** `log` e `sqrt` pioraram o RMSD; pesos por AGB
   alta não mudaram nada.
2. **Treinar só na Amazônia melhora o viés** de −96 para −66 Mg/ha, mas ainda é um
   erro enorme. O modelo continua subestimando a cauda alta.
3. **O gargalo é dado, não função de perda.** O treino IFN tem máximo de ~303 Mg/ha,
   enquanto Maracá vai a 374; a floresta ecotonal de alta biomassa está sub-representada.
4. **Não promover nenhuma variante.** `raw_amazon` é um diagnóstico, não um modelo
   validado; com 29 UAs e sem CV própria, não há base para promoção.

## 4. ORNL: download resolvido, mas falta AGB/WSD

O 403 não era autorização. O DAAC responde com **303** para uma URL assinada; o
`urllib` não seguia com autenticação. Via `earthaccess`:

- bundle `Forest_Inventory_Brazil_2007.zip` baixado: **13,9 MB, 127 arquivos**;
- CSVs de 31 sítios/anos, incluindo **2015–2018** (ANA, AND, CAU, DUC, FN, PAR,
  SAN, TAC, TAP).

Limitação: os CSVs modernos têm **DBH, H, espécie, UTM**, mas **não têm AGB nem WSD**.
Os sítios antigos (JAM, TAP antigo, SFX, etc.) têm AGB/WSD. Para usar o ORNL moderno:

1. obter WSD por espécie/gênero (GWDD/TRY) ou usar um prior documentado;
2. executar Chave 2005/2014 por árvore;
3. agregar por transecto/parcela e marcar `wsd_prior`/`agb_calculada`;
4. só então entra como T2/T3; sem WSD documentado, não é CEOS-full.

## 5. Próximos passos

1. **WSD por espécie/gênero** para o ORNL moderno; testar sensibilidade a 0,5/0,6/0,7.
2. **Adicionar alta biomassa ao treino** (Maracá, ORNL moderno) e validar
   leave-one-site-out; manter Maracá como holdout até o retreino.
3. **Modelo por bioma + calibração local**, com peso para a cauda alta.
4. **Reavaliar** o challenger só se o viés em Maracá cair e a AOA melhorar.
5. Não usar transformação de alvo como solução isolada.

## 6. Conclusão

O experimento foi útil porque **descartou uma hipótese**: o problema não é o `log`, o
`sqrt` ou o peso. É a **falta de observações de alta biomassa** e a dificuldade de
extrapolar para florestas mais densas. O próximo avanço exige dados, não apenas ajuste
de modelo.
