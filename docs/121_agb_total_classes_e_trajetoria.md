# 121 — AGB total, máscara de vegetação, avaliação por classe e trajetória

**Status:** implementação inicial (2026-12-11). O escopo passa a ser **todas as classes de
vegetação** (naturais, pastagem e agricultura), com **AGB total** e **avaliação por classe**.
A harmonização para AGB total é uma **primeira ordem**, explícita e configurável; não é
calibração local. A re-extração temporal das 73 parcelas afetadas ainda estava em andamento
quando este documento foi escrito.

> **Atualização (2026-12-14):** a re-extração temporal foi fechada e o treino repetido com
> dados corrigidos, incluindo o cenário `strict` sem S2 futuro; ver `docs/122`.

## 1. Máscara de vegetação

`src/biomass_model/vegetation_mask.py` centraliza os códigos da Coleção 11:

| Grupo | Códigos |
|---|---|
| Natural | 3 (floresta), 4 (savana), 5 (mangue), 6 (floresta alagável), 11 (campo alagado), 12 (campo), 32 (apicum), 49/50 (restinga) |
| Pastagem | 15 |
| Agricultura | 9 (silvicultura), 39 (soja), 40 (arroz), 41 (outras temporárias), 46 (café), 47 (citrus), 48 (outras perenes) |
| Mosaico | 21 |
| Excluído | 24 (urbano), 25 (não vegetado), 29 (afloramento), 30 (mineração), 33 (água), 34 (glaciar) |

Funções: `class_group`, `class_name`, `is_vegetation`, `vegetation_mask`, `group_table`.
Códigos desconhecidos ficam fora da máscara e são reportados.

## 2. AGB total

`src/biomass_model/agb_total.py` implementa:

```
AGB_total = AGB_lenhosa + componente_não_lenhosa(classe)
```

- `agb_mg_ha` (IFN/PLOS/etc.) é preservada como **AGB lenhosa**; o alvo novo é
  `agb_total_mg_ha`.
- `agb_nonwoody_mg_ha` é o componente não lenhoso central; `agb_total_mg_ha_low/high` dão a
  faixa; `agb_total_method`, `agb_total_quality` e `agb_total_source` documentam a linha.
- Incerteza: a meia-faixa do componente não lenhoso é combinada em quadratura com
  `agb_uncertainty_mg_ha` quando essa coluna existe.

Defaults (low, central, high; Mg/ha):

| Grupo | Low | Central | High | Base |
|---|---:|---:|---:|---|
| Floresta | 1,0 | 2,0 | 4,0 | componente herbáceo pequeno; primeira ordem |
| Mangue | 1,0 | 3,0 | 5,0 | primeira ordem |
| Savana | 2,5 | 6,0 | 10,4 | Castro & Kauffman 1998; estrato rasteiro 2,5–10,4 |
| Campo | 2,5 | 6,0 | 10,4 | idem |
| Área alagada | 3,0 | 8,0 | 15,0 | primeira ordem |
| Pastagem | 3,0 | 8,0 | 15,0 | Santos et al. 2022 (~4 MgC/ha) |
| Agricultura | 3,0 | 8,0 | 20,0 | soja ~7,5; milho ~17,6 |
| Mosaico | 3,0 | 8,0 | 15,0 | primeira ordem |

**Limitações:** são valores de literatura, não calibrados por sítio; em agricultura a variação
por cultura é grande; a AGB lenhosa da IFN pode não incluir palmeiras/lianas em todas as fontes;
a incerteza do componente não lenhoso é epistemicamente grande. O produto deve ser rotulado
como “AGB total estimada” e a versão lenhosa continua disponível para comparação.

Ferramenta: `tools/harmonize_agb_total.py` gera `ifn_features_total.csv`,
`maraca_features_total.csv` e `summary.json`, aplicando a máscara de vegetação por default.

## 3. Avaliação por classe

`training/field.py` passou a gravar `by_class` no `.metrics.json`, e
`tools/train_biome_models.py` imprime R²/RMSE/viés por classe. A métrica agregada deixa de ser
a única leitura; o produto é avaliado por grupo/classe.

Resultado preliminar (dados **antes** da correção temporal; alvo AGB total; máscara de
vegetação; 590 IFN + 9 Maracá):

| Modelo | n | CV R² | CV RMSD | Maracá viés | Maracá R² |
|---|---:|---:|---:|---:|---:|
| amazon_baseline | 223 | 0,211 | 81,9 | −90,0 | −1,63 |
| amazon_maraca | 229 | 0,211 | 85,7 | +15,5 | 0,23 |
| cerrado | 362 | 0,168 | 41,2 | — | — |

Amazon por classe (amazon_maraca): classe 3 R² 0,169/RMSE 106,5; classe 6 0,436/55,1;
classe 11 −0,558/71,5; classe 12 −3,789/57,4; classe 15 −0,082/75,1.
Cerrado: classe 3 0,069/35,9; classe 4 −0,137/34,8; classe 15 0,266/46,6; classe 39
−0,159/114,6.

**Leitura:** o modelo ainda é fraco em várias classes; a métrica agregada esconde isso. Não
promover. Esses números serão recalculados após a re-extração temporal.

## 4. Trajetória passado/futuro

`vegetation.trajectory_features(annual, year, past=5, future=3, include_future=True)` separa:

- **passado** (inclui o ano): `veg_*_past_mean/std/min/max/first/last/change/trend/n_years`;
- **futuro**: os mesmos resumos em `veg_*_future_*` e `veg_*_future_minus_past`.

Regra: o passado é feature causal; o futuro serve para **diagnóstico de transição e modelos
retrospectivos**. Para o mapa anual operacional, usar `include_future=False`. O futuro não
entra como preditor do mapa causal.

## 5. Próximos passos

1. Fechar a re-extração temporal e repetir a harmonização/treino com os dados corrigidos.
2. Calibrar os defaults de AGB não lenhosa com dados de campo por classe/bioma; enquanto isso,
   manter a faixa e a qualidade “estimada”.
3. Rodar a trajetória passado/futuro para as parcelas com compostos anuais disponíveis e testar
   como feature causal (passado) e como diagnóstico (futuro).
4. Reavaliar por classe com blocos espaciais e validação externa; não usar Maracá sozinho.
5. Registrar em ADR a máscara de vegetação, a definição de AGB total e a regra
   passado-causal/futuro-diagnóstico.
