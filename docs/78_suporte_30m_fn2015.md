# 78 — Sensibilidade ao suporte: 1 km vs 50 m vs 30 m (FN 2015)

**Status:** executado. O suporte menor **não resolve** a falta de habilidade de ordenação.
O gargalo está no modelo/features, não no tamanho da janela.

## 1. Objetivo

Testar se avaliar o modelo em suporte ~30 m (onde a parcela de 50×50 m e o pixel conversam
melhor) melhora a validação externa do FN 2015, em relação ao suporte de ~1 km usado no
treino (`docs/77`).

## 2. Método

- Mesmos rasters: S2 (2017, lag 2), DEM e MapBiomas local.
- Mesmas features (22 base + categóricas), mudando só a janela de amostragem:
  - `half_m = 500` → ~1 km (103×103 pixels de 10 m);
  - `half_m = 15` → ~50 m (5×5 pixels, pegada aproximada da parcela);
  - `half_m = 10` → ~30 m (3×3 pixels).
- Modelo `amazon_maraca` (FN fora do treino); domínio = MapBiomas classe 3 (n = 28).

## 3. Resultados (domínio, n = 28)

| Suporte | viés (Mg/ha) | RMSE | MAE | R² | faixa prevista |
|---|---:|---:|---:|---:|---|
| ~1 km | −6,17 | 67,05 | 53,18 | −0,054 | 135–173 |
| ~50 m | −6,51 | 65,11 | 50,48 | +0,006 | 138–169 |
| ~30 m | −5,37 | 65,29 | 50,88 | +0,001 | 139–170 |

(todas as 31 parcelas: RMSE ~76–78, viés +8 a +9, R² ~0.)

## 4. Leitura

1. **Ganho marginal:** 30/50 m reduzem o RMSE em ~2 Mg/ha e levam o R² de −0,05 para ~0.
2. **Sem habilidade de ranking:** as previsões continuam numa faixa estreita (~139–170)
   enquanto o observado vai de 2,8 a 315,8. O modelo **regride à média** e **subestima a
   alta biomassa** em qualquer suporte.
3. **Conclusão:** o tamanho da janela **não é o gargalo principal**. Trocar para 30 m não
   cria skill; o próximo passo é buscar uma **feature que separe a alta biomassa** (item 1
   do plano) e, na falta dela, rever o alvo/estratégia.

## 5. Arquivos

- `data/processed/validation_base/fn_2015_features_30m.csv` + `fn_2015_preds_30m.csv`;
- `data/processed/validation_base/fn_2015_features_50m.csv` + `fn_2015_preds_50m.csv`;
- `data/processed/validation_base/fn_2015_features.csv` + `fn_2015_preds.csv` (~1 km);
- base e interpretação em `docs/77`; artefatos locais (fora do Git).
