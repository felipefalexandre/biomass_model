# 120 — Alinhamento temporal parcela × MapBiomas e alvo de todas as classes

**Status:** diagnóstico e correção de pipeline (2026-12-11). O objetivo passa a ser **todas as
classes de vegetação**, não só 3/4. A auditoria mostra que o `mapbiomas_class` do treino já é o
do **ano da parcela** (232/233 iguais), mas **72 parcelas amazônicas usaram S2 de 1–3 anos
depois** e o histórico MapBiomas ia até o ano do S2, incluindo anos futuros. O código foi
corrigido e as 73 parcelas afetadas estão sendo re-extraídas. A maior parte das parcelas classe
15 (pastagem) **já era pastagem na data da medição**, não uma floresta que virou pastagem
depois.

## 1. O que o pipeline faz hoje

- `mapbiomas_class` é amostrado no **ano da observação** (`_mapbiomas_features` usa
  `years` da tabela, que vem de `reference_date`/`year`), não no ano mais recente.
- O S2 é buscado no ano da parcela; se não há cena, tenta deltas. O código antigo tentava
  `(0, -1, 1, -2, 2, ...)`, então podia aceitar **+1, +2, +3** antes de tentar mais anos
  passados.
- O histórico MapBiomas era calculado com `history_end = used_year - 1`, onde `used_year` é o
  ano do S2. Se o S2 era futuro, o histórico incluía anos **posteriores à parcela**.

## 2. Auditoria (233 IFN Amazônia + 369 Cerrado)

### 2.1 Classe no ano da parcela

- Paridade `mapbiomas_class` (feature) × classe amostrada no ano da parcela: **232/233**.
  A única diferença é um ponto de borda/NoData; não é deslocamento sistemático.
- Portanto, a classe **não** está sendo pega de 2024: ela é a do ano da medição.

### 2.2 S2 futuro

| Bioma | Δ = feature_year − year | n |
|---|---|---:|
| Amazônia | 0 | 161 |
| Amazônia | +1 | 4 |
| Amazônia | +2 | 51 |
| Amazônia | +3 | 17 |
| Cerrado | −1 | 2 |
| Cerrado | 0 | 366 |
| Cerrado | +2 | 1 |

- **73 parcelas** (72 Amazônia + 1 Cerrado) usam S2 futuro; nenhuma usa S2 passado na Amazônia.
- Isso é um problema de **vazamento temporal**: a reflectância de 2017–2020 foi usada para
  prever AGB medida em 2015–2018. Se houve mudança de uso, o modelo aprende o estado futuro.

### 2.3 Histórico MapBiomas

Com `history_end = used_year - 1`, as 73 parcelas acima tiveram 1–3 anos de histórico
**posteriores à medição**, contaminando `mb_changes`, `mb_years_since_change`,
`mb_forest_years` e `mb_savanna_years`.

> **Correção (2026-12-14, ver `docs/122` §1):** `_mapbiomas_features` já aplicava
> `end = min(history_end, year - 1)` desde o commit inicial, então o histórico **não**
> incluía anos futuros. A contaminação temporal real era apenas o S2 de ano futuro. A
> comparação antes/depois da re-extração confirma features `mb_*` idênticas.

### 2.4 Transições reais: classe no ano da parcela × classe em 2024

| Classe no ano | Permanece | Vira 15 (pastagem) | Outras |
|---|---:|---:|---:|
| 3 (floresta), n=78 | 70 | **4** | 4 (9, 21) |
| 15 (pastagem), n=104 | 96 | — | 8 (3, 4, 11, 21, 25, 39) |

- Só **4** parcelas de floresta viraram pastagem até 2024; elas têm AGB baixa (1,5–11,3 Mg/ha),
  ou seja, já eram floresta degradada/baixa na medição.
- **96 das 104** parcelas classe 15 já eram pastagem em 2024; **84 têm 0 anos de floresta** no
  histórico 2007–ano-1. A hipótese “era classe 3 na medição e virou pastagem depois” explica
  apenas uma minoria.
- Há 20 parcelas classe 15 com algum histórico florestal; algumas são transições recentes com
  AGB baixa (ex.: AM_3145, AM_3534, ~12–18 Mg/ha), outras têm AGB alta e mudança antiga
  (RR_321 162, RO_159 96, MT_108 205) — possivelmente erro de classe ou biomassa residual.

### 2.5 Erros de amostragem da classe

- **5 parcelas** têm `mapbiomas_class = 33` (rio/lago/oceano) na Amazônia, mas fitofisionomia de
  floresta e AGB 37–351 Mg/ha (RR_498_N, AC_330, AM_1602, AP_149, MA_24).
- A precisão declarada das coordenadas IFN é **11 km**; amostrar um único pixel de 30 m é
  frágil. Esses casos são provável erro de coordenada/classe, não transição.
- Recomendação: amostrar um **buffer** (ex.: 1 km) e usar maioria/frações de classe, ou usar a
  fitofisionomia IFN como checagem; sinalizar baixa confiança.

## 3. Implicação para o objetivo “todas as classes”

- **Não filtrar pastagem** por causa do objetivo antigo 3/4: com o alvo em todas as classes de
  vegetação, as 104 parcelas classe 15 são observações legítimas de vegetação baixa.
- Mas o alvo precisa ser **definido**: a AGB da IFN é, em geral, **lenhosa acima do solo**
  (equações de árvore). Em pastagem/campo, isso não é a AGB total (gramíneas/raízes); é a
  biomassa lenhosa de árvores esparsas. Se o produto for “AGB de toda a vegetação”, a definição
  tem de ser harmonizada ou o produto rotulado como “AGB lenhosa”.
- A máscara do produto deixa de ser “3/4” e passa a ser uma **máscara de vegetação** (a definir:
  naturais + pastagem + silvicultura; excluir água, urbano, mineração, solo exposto e talvez
  lavouras anuais).
- A classe deve entrar como **covariável** e a avaliação deve ser **por classe/estrato**, não
  uma métrica única misturando pastagem e floresta.

## 4. Correções aplicadas no código

- `feature_prep.S2_YEAR_DELTAS` passou a preferir o passado:
  `(0, -1, -2, -3, -4, -5, 1, 2, 3, 4, 5)`.
- `history_end` passou a ser **ano da parcela − 1** (não `used_year − 1`).
- `_used_year_from_meta` lê o ano efetivo do `*_s2.json` (mesmo com composto em cache).
- Nova coluna de QC **`feature_year_offset`** (`used_year − year`), para auditoria e
  sensibilidade; não entra no modelo.
- Teste novo em `tests/test_feature_prep.py`; testes do módulo passando.
- Re-extração das **73 parcelas** afetadas em andamento
  (`data/processed/temporal_fix_run.log`). Backup do estado anterior:
  `data/processed/features/train_611/ready_before_temporal.csv`.

## 5. Próximos passos

1. Ao fechar a re-extração: reexportar, treinar e comparar por classe (3, 4, 6, 11, 12, 15,
   etc.), não só no agregado.
2. Definir a **máscara de vegetação** e a **definição do alvo** (AGB lenhosa × total) em ADR.
3. Adicionar features de **trajetória no ano da parcela**: classe em t−1..t−5, fração de
   floresta/savana, tempo desde mudança, e séries espectrais (NDVI/EVI/NBR/NDFI) até t; nunca
   t+1 como feature.
4. Corrigir a amostragem de classe para buffer/maioria e sinalizar classes improváveis
   (ex.: água em parcela de floresta).
5. Reavaliar o modelo por classe com blocos espaciais e validação externa; não usar Maracá
   sozinho como árbitro.
