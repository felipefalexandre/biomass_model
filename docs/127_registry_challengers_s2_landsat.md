# 127 — Registro de challengers S2/Landsat no model registry (2026-12-15)

**Status:** registro versionado criado. **11 challengers, 0 champions.** Nenhum modelo
promovido; a validação independente (G2) continua bloqueada pelas lacunas de dados de
campo (`docs/124`–`docs/126`).

## 1. O que foi feito

- `data/reference/model_registry/registry.json` versionado no repositório (antes só
  existia o path local citado em `docs/49`, ausente neste ambiente).
- `tools/register_challengers.py` registra de forma idempotente os modelos S2 strict,
  S2 strict pareado (matched), S2+Landsat e Landsat de referência, sempre como
  `challenger` e `family=field_first`.
- Cópias pequenas dos `*.metrics.json` em `data/reference/model_registry/metrics/`
  (consultáveis em qualquer clone); `.joblib`/predições continuam em `data/processed/`
  (fora do Git) com caminho relativo no JSON quando dentro do repositório.
- `model_registry/registry.py`: `_portable_path` grava caminhos relativos ao cwd quando
  possível (evita caminhos absolutos `C:\...` no JSON versionado) e o registro agora
  guarda `oof_coverage`, `promotion_ready` e `promotion_blockers` do `.metrics.json`.
  Teste novo em `tests/test_model_registry.py`.
- Notas de cada registro explicitam: **bloqueio de promoção = G2/validação independente
  CEOS ausente; `promotion_ready` técnico (OOF/buffer) não equivale a promoção**
  (ADR-0024/ADR-0033, `docs/44` §7).

## 2. Modelos registrados (todos `challenger`)

| model_id | n | CV R² | CV RMSE | CV mode | OOF cov |
|---|---:|---:|---:|---|---:|
| `s2_strict_amazon_baseline` | 151 | 0,251 | 84,1 | spatial_group_buffer | 1,00 |
| `s2_strict_amazon_maraca` | 157 | 0,272 | 87,7 | spatial_group_buffer | 1,00 |
| `s2_strict_cerrado` | 361 | 0,160 | 41,4 | spatial_group_buffer | 1,00 |
| `s2_strict_matched_amazon_baseline` | 148 | 0,267 | 83,0 | spatial_group_buffer | 1,00 |
| `s2_strict_matched_amazon_maraca` | 154 | 0,300 | 85,9 | spatial_group_buffer | 1,00 |
| `s2_landsat_amazon_baseline` | 148 | 0,287 | 81,8 | spatial_group_buffer | 1,00 |
| `s2_landsat_amazon_maraca` | 154 | **0,330** | 84,0 | spatial_group_buffer | 1,00 |
| `s2_landsat_cerrado` | 361 | 0,168 | 41,3 | spatial_group_buffer | 1,00 |
| `landsat_ref_amazon_baseline` | 151 | 0,207 | 85,6 | spatial_group_buffer | 1,00 |
| `landsat_ref_amazon_maraca` | 157 | 0,214 | 90,4 | spatial_group_buffer | 1,00 |
| `landsat_ref_cerrado` | 363 | −0,014 | 45,4 | spatial_group_buffer | 1,00 |

- **S2 strict** = baseline temporalmente defensável (`docs/122`), alvo
  `agb_total_mg_ha`, AGB total + máscara de vegetação, sem S2 futuro.
- **S2+Landsat** = strict + 32 features `ls_*` (extração `docs/126`); ganho modesto na
  CV (Amazon +0,02/+0,03; Cerrado +0,008) e melhora no holdout interno Maracá; challenger.
- **matched** = baseline S2 nas mesmas linhas válidas de Landsat (148/154), para
  comparação pareada sem confundir perda de 3 linhas sem pixels Landsat.
- **Landsat ref** = apenas `ls_*` + terreno + MapBiomas/`mb_traj` (sem S2/clima/ERA5);
  referência histórica para PLOS/CEDA/FN (`docs/126` §2.3); mais fraco que S2.
- `promotion_ready` técnico aparece `true` nos `.metrics.json` (OOF 100% e folds com
  buffer), mas **não é critério de promoção**: falta G2 independente, G3 calibrado por
  classe/ano/polígono, G0 model card final e G0–G7 (`docs/44`). Todos permanecem
  `challenger`; nenhum `champion`.

## 3. Comparação pareada (S2 matched vs S2+Landsat)

| Biome/modelo | n | CV R² (matched → +Landsat) | CV RMSE (→) | Maracá R² (→) |
|---|---:|---:|---:|---:|
| Amazon baseline | 148 | 0,267 → **0,287** | 83,0 → 81,8 | −1,35 → −0,92 |
| Amazon + Maracá | 154 | 0,300 → **0,330** | 85,9 → 84,0 | 0,214 → **0,416** |
| Cerrado | 361 | 0,160 → **0,168** | 41,4 → 41,3 | — |

Maracá continua holdout **interno** de 3 células; não substitui validação independente.

## 4. Sensibilidade ao buffer de proximidade na linha Landsat ref

Modelo de referência aplicado à tabela congelada excluindo parcelas dentro de 5, 10 ou
25 km do treino (decisão 2026-12-15; `data/processed/features/train_611_temporal/landsat_ref_eval/`):

| Modelo | Buffer | n | R² | RMSE | Viés |
|---|---:|---:|---:|---:|---:|
| cerrado (PLOS) | 5 km | 49 | −1,75 | 16,7 | +8,1 |
| cerrado (PLOS) | 10 km | 46 | −1,96 | 17,0 | +8,4 |
| cerrado (PLOS) | 25 km (principal) | 27 | −2,97 | 16,3 | +10,3 |
| amazon_baseline (CEDA+FN) | 5/10/25 km | 54 | −0,18 | 67,7 | +27,4 |
| amazon_maraca (CEDA+FN) | 5/10/25 km | 54 | −0,25 | 69,6 | +31,8 |

CEDA/FN estão todos >25 km do treino, então não mudam com o buffer; PLOS piora com a
exclusão (o subconjunto mais distante tem faixa de AGB baixa e nenhum ranking útil).

## 5. Comandos e arquivos

```powershell
python tools/register_challengers.py
python -m biomass_model.cli model-list --registry data/reference/model_registry
python -m biomass_model.cli model-compare --registry data/reference/model_registry --metric r2
```

- Registry: `data/reference/model_registry/registry.json`;
- Métricas versionadas: `data/reference/model_registry/metrics/*.metrics.json`;
- Artefatos locais (fora do Git): `data/processed/features/train_611_temporal/models_*`;
- `HANDOFF.md` §11.60; `docs/49` atualizado; `tests/test_model_registry.py`.
