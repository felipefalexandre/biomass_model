# 95 — Auditoria P0: cobertura OOF, folds e gate de promoção

**Status:** primeiro bloco da auditoria executado. O CV tinha **cobertura OOF de 34–41%**; foi
corrigido para **100%** com folds espaciais buffered. As métricas de CV mudam de forma importante.

## 1. Achado

Com `block_size=200 km`, `buffer=25 km` e `min_test=3`:

| Dataset | linhas | blocos | folds | OOF antes | cobertura |
|---|---:|---:|---:|---:|---:|
| amazon_maraca | 35 | 22 | 2 | 12 | **34%** |
| cerrado | 29 | 17 | 3 | 12 | **41%** |

Ou seja, as métricas “CV” anteriores eram calculadas em ~1/3 dos dados. Além disso, o fallback
para `GroupKFold` **sem buffer** podia ser acionado sem bloquear promoção.

## 2. Correção

- `validation/spatial.spatial_cv_folds`: folds **buffered** com **cobertura total**; se houver
  mais blocos que `max_folds`, agrupa blocos vizinhos (mantendo o buffer).
- `training/field.train_field_model` usa essa função e registra no bundle/métricas:
  `cv_mode`, `oof_coverage`, `n_oof`, `n_without_fold`, `promotion_ready`,
  `promotion_blockers`.
- `promotion_ready=False` se `oof_coverage < 0.8` ou se o CV for `*_no_buffer`.
- Testes novos: cobertura total e agrupamento quando há muitos blocos.

## 3. Métricas corrigidas (OOF completo)

| Modelo | n OOF | cv_mode | R² | RMSE | viés |
|---|---:|---|---:|---:|---:|
| amazon_baseline | 29 | spatial_group_buffer | **−0,117** | 61,1 | −1,1 |
| **amazon_maraca** | 35 | spatial_group_buffer | **0,022** | 69,3 | −10,1 |
| **cerrado** | 29 | spatial_block_buffer | **0,319** | 14,0 | +0,3 |

**Comparação com os números antigos (n=12):**

| Modelo | R² antes (n=12) | R² agora (n=completo) |
|---|---:|---:|
| amazon_maraca | −0,329 | **0,022** |
| cerrado | +0,038 | **0,319** |

O holdout de Maracá **não muda** (modelo final é o mesmo): viés −2,99; RMSD 63,74; R² −0,27.

## 4. Manifesto de folds

- `data/reference/audit/folds_manifest.csv` — por linha: dataset, row, observation_id, site,
  lon/lat, block_id, fold, is_test, n_train, n_test.
- `data/reference/audit/folds_manifest.json` — resumo: n_rows, n_oof, cobertura, n_folds,
  n_blocks, cv_mode, buffer, promotion_ready.
- Amazon: 35/35 OOF, 20 folds, 22 blocos, `spatial_group_buffer`.
- Cerrado: 29/29 OOF, 17 folds, 17 blocos, `spatial_block_buffer`.

## 5. Consequências

1. **Todas as métricas de CV anteriores com n=12 ficam superadas** (incluem `docs/88–91`,
   incluindo as comparações de clima). Elas precisam ser **recomputadas com os mesmos folds**
   antes de qualquer comparação pareada ou promoção.
2. O modelo base continua o mesmo artefato; apenas as métricas de CV foram corrigidas.
3. Clima (`amazon_clim`, `cerrado_clim`, multiclim) permanece **experimental, fora da produção**.

## 6. Próximos itens da auditoria (P0)

1. **Recomputar os challengers de clima** com os folds congelados (mesmos IDs/folds).
2. **Contrato treino↔mapa**: exigir as features do bundle, falhar em ausência/NaN e documentar
   suporte/ano/política de ausentes.
3. **Matriz de referência/lacunas** (Tier A × B, sítio, bioma, classe, fitofisionomia, condição,
   data, geometria, área, equação, qualidade) e sítios já consultados × confirmatórios.
4. **Gate de promoção** no registro champion/challenger (usar `promotion_ready`).
5. **Tirar clima da rota de produção** (documentado; manter módulos/caches).

## 7. Arquivos

- `src/biomass_model/validation/spatial.py`, `src/biomass_model/training/field.py`;
- `tests/test_validation_spatial.py`, `tests/test_train_field.py`;
- `tools/build_folds_manifest.py`;
- `data/reference/audit/folds_manifest.csv` e `.json`.
