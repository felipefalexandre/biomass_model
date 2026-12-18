# 151 — Passo 25: Produto C experimental — decisão de não expandir templates (D-T48)

**Data:** 2026-12-18 · **Base:** commit `270cf54` · **Natureza:** decisão registrada (sem código novo, sem artefatos novos, sem tocar mapas/produto); `data/` histórico somente leitura.

**Decisão (`docs/135 §17`):** **D-T48 — não executar expansão de templates nesta janela.** `docs/135 §17` verificada (IDs/seções únicos). `D-T7-passo25`: retreino adiado; Produto C permanece `experimental=true`, `champion=false`.

---

## 1. Decisão e motivação

- **D-T31** (reabrir generalização do Produto C para novos mapas-template somente com necessidade real de estratificação) **não foi acionada**: não houve pedido/uso real novo, não há dados novos de validação e o G2 segue `blocked` (`g2_acceptance_current_v1.json` `c07a49e1…`, `n_eligible=0`).
- A evidência atual já cobre o escopo experimental: Produto C v2 de Paragominas 2018 com `by_fitofisionomia` real (`produto_c_paragominas_2018_v2_ibge_fitofisionomia.json` `2afde345…`, `fitofisionomia_source=ibge_raster`) e auditoria IBGE/R-24 de 2 templates (`r24_ibge_fitofisionomia_v1.json` `4ae02ab3…`; `r24_ibge_par2018_map42_v1.json` `fbfc05f7…`).
- Expandir para N templates nesta janela geraria mapas/produtos **experimentais** sem demanda de estratificação e consumiria esforço que pertence ao Passo 27 (dados reais/G2) — portanto **0 templates novos** nesta rodada.

---

## 2. Inventário de candidatos avaliados (read-only; nenhum executado)

| Template | Estado | Observação |
|---|---|---|
| `data/processed/validation_base/par2018_agb_5km_30m_degrad.tif` (`4c03cebd…`) | **já coberto** | Produto C v2 (`2afde345…`) + R-24 (`4ae02ab3…`), `fitofisionomia_source=ibge_raster` |
| `data/processed/validation_base/par2018_agb_map.tif` (`df2f4056…`) | **já coberto** | Auditoria R-24 template map42 (`fbfc05f7…`); sem Produto C dedicado |
| `local_model_par/local_map.tif`, `local_map_masked.tif`; `local_model_par_2025/...`; `local_model_par_als/...` (6 rasters) | candidato | Não executar (D-T48); exigiria rasterizar IBGE por template + Produto C `*_v2` + card novos |
| `par2018_agb_5km.tif`, `par2018_agb_5km_degrad.tif`, `_regenerated_5km.tif` | candidato | Não executar (D-T48); mesmos requisitos por template |
| `par2018_agb_map_mt50_v2.tif`, `par2018_agb_map_mt55.tif`, `par2018_agb_map_ndfi.tif`, `par2018_agb_map_ndfi_mt.tif`, `par2018_agb_map_ndfi_mt50.tif` | candidato | Não executar (D-T48) |
| `par21_agb_map_mt50_v2.tif`, `par21_agb_map_mt55.tif`, `par21_agb_map_ndfi.tif`, `par21_agb_map_ndfi_mt.tif`, `par21_agb_map_ndfi_mt50.tif` | candidato | Não executar (D-T48) |
| `local_model_par_2025` (mapa local 2025) | candidato | Não executar (D-T48); sem pedido de estratificação |

Nenhum mapa foi regenerado; nenhum raster/GeoJSON/Produto C/card foi criado ou sobrescrito.

---

## 3. Regras se reaberto no futuro (mantidas para quando houver necessidade real)

1. Entradas **read-only**; saídas novas versionadas (`produto_c_*_v2_ibge_fitofisionomia.json` / cards novos), **nunca** sobrescrever v1 (`66bb9d0d…`), v2 (`2afde345…`), `r24_*` (`4ae02ab3…`, `fbfc05f7…`) ou model cards (`84a477ba…`, `05f6dfe7…`, `d74ce9b7…`).
2. Por template: `tools/run_produto_c_product.py` + rasterização IBGE na grade do template (`audit_r24_ibge.py --template ...`) + `tools/build_model_card.py`; checklist: CRS/transform/shape, SHA-256 do raster IBGE, classes, `Σ densidade×área = estoque` (`stock_sum_check.matches=true`), QA, `fitofisionomia_source=ibge_raster`.
3. Testes: reuso do fluxo fixture→real (`tests/test_produto_c_flow.py`) + asserções por template; se houver parametrização nova, teste negativo de template inexistente/desalinhado.
4. Produto permanece `experimental=true`, `champion=false`, `mrv_ready=false`; nenhuma promoção sem G2 final + gate R-02.
5. Cada artefato novo entra em `data/reference/validation/` com hash em `docs/NNN` e é incorporado à revisão seguinte do índice G7 (hoje v2 `d2b56396…` é snapshot do Passo 22).

---

## 4. Verificação e preservados

- Nenhum código/artefato novo neste passo (`0` templates); `tests/test_produto_c_flow.py` e suíte permanecem verdes (baseline única atualizada na entrega do lote em `docs/130`).
- Preservados: `produto_c_paragominas_2018_v1.json` (`66bb9d0d…`), `produto_c_paragominas_2018_v2_ibge_fitofisionomia.json` (`2afde345…`, `by_fitofisionomia` real, `fitofisionomia_source=ibge_raster`), `r24_ibge_fitofisionomia_v1.json` (`4ae02ab3…`), `r24_ibge_par2018_map42_v1.json` (`fbfc05f7…`), model cards (`84a477ba…`/`05f6dfe7…`/`d74ce9b7…`), camada IBGE e `mapbiomas_groups_temporary_v1`, mapas/rasters históricos.
- Produto continua **experimental**, `champion=false`; nenhum champion; nenhum artefato histórico tocado.
