# 173 — Lote Passos 40–47: verificação final, baseline e preservados

**Data:** 2026-12-18 · **Base:** commit `864505f` · **Natureza:** verificação final do lote (CI/runner local, dataset card, preflight, índice de docs, assessments v3, decisões abertas, índice mestre v2, G7 v5 pós-commit idempotente); nenhum retreino/promoção/champion; `data/` histórico somente leitura.

---

## 1. Comandos e resultados

- **CI/runner local (D-T61, Passo 40):** `python tools/ci_local.py --junitxml data/processed/junit_ci_local.xml --summary-json data/processed/ci_local_summary.json` → `status=ok`, `n_stages=7`; junit `1268f93fd70eccdc85b70fef90b661194d3ccbac599af1d5e9d4db7a2980054e` (49.131 B, 420 passed); summary `sha256=2b3f87dda1fd28a4a07cc4dd46e73640a2c0898e905b584c503300ae3315cd8a` (5.667 B); `writes_reference=false`, `network_used=false`, `git_push=false`; `tests/test_ci_local.py` 4 passed.
- **Dataset card (D-T62, Passo 41):** `python tools/build_dataset_card.py --date 2026-12-18` → `data/reference/dataset_card_ready_r04_v3_v1.json` (`ef8d18f46dd90d28b522257b743c8654c2419c00bfd686f06d3516665ea149c2`, 12.552 B; 599 linhas/142 colunas; `experimental=true`, `champion=false`, `g2_closed=false`); `--verify` ok; 2 testes.
- **Preflight (D-T63, Passo 42):** `python tools/coords_preflight.py --input tests/fixtures/coords_preflight_invalid_fixture.json --fixture --date 2026-12-18` → `data/reference/validation/coords_preflight_v1.json` (`6ad43c56c2669d8be304e6ffcacbb04d9c7b935be73c9e47e9939abafa25faf3`, 3.645 B; `ready_for_intake=false`; `no_ledger_written=true`; `ingests=false`; `g2_closed=false`); 3 testes.
- **Índice de docs (D-T64, Passo 43):** `python tools/build_docs_index.py --date 2026-12-18` → `docs/169_docs_index_consolidation.md` (`c3a4343fa1fb8ebdeb6909e40ed4e00ec4c17ceddbfcc353ee9d0a3f7afa9682`, 62.040 B; 184 docs indexados, todas as referências `docs/NNN` existem); `--verify` ok; teste fixture (doc fora do índice / citação inexistente → falha).
- **Assessments v3 (D-T65, Passo 44):** `python tools/build_gate_assessments.py --version 3 ...` → 7 assessments v3 (G0/G1/G3/G4/G5/G6/G7), status mantidos (G0/G3/G4/G7 parciais; G1/G5 fechados com exceções; G6 fechado com exceções conhecidas), G2 blocked; todos citam CI, dataset card, preflight e docs/169 com SHA-256; 0 portão completo para MRV; testes positivos/negativos de transição.
- **Decisões abertas (D-T66, Passo 45):** `python tools/open_decisions_review.py --date 2026-12-18` → `data/reference/validation/open_decisions_v1.json` (`50ed89b1e48a00536aba448ac734a7d3138b43d47834d62968b12b3a9352b5cc`, 54.844 B; tickets `G5-JOBLIB-BLOB-NAO-DETERMINISTICO`, `G6-TABLE-READY-FAIXA`, `G6-TABLE-READY-DOMINIO`; R-10/R-17/R-18/R-19 mantidos com motivo; D-T17 ativo); teste item sem dono/ticket inexistente → falha.
- **Índice mestre v2 + G7 v5 (D-T67, Passo 46):** `python tools/build_master_index.py --version 2 --date 2026-12-18` → `master_traceability_index_v2.json` (`f4a7e0a09453ab6a13fd771506af1155c423b9623d62e9d39d46374b35cf9f98`, 47.356 B, 40 entradas; v1 `3a558061…` preservado); `g7_traceability_index_v5.json` (`ce2873ae77c699109d1a8d2ac0468b286e9310ff789392aab85c5356dba1cb4c`, 515.955 B) e `g7_traceability_v5.json` (`0cffcc34fc372c8ab8ac1abf8f09e45f2c7966d28d4acffc43bbd86c8c398d1e`, 944.603 B; pós-commit `git_state` limpo, `status=ok`, `g7_status=parcial`, checks true, reexecução idempotente); `g7_assessment_v3.json` com nota v2/G7 v5 e `parcial`; G7 v4 `0843db84…`/`258d09e2…` preservado.
- **Passo 47 (contingente):** BLOQUEADO por M1; nenhum dado real pós-2017; nada simulado (docs/174); `g2_acceptance_current_v1.json` (`c07a49e1…`) blocked; `registry.json` (`99d8ce3c…`) 11 challengers/0 champion.
- **Suíte completa:** `python tools/ci_local.py --junitxml data/processed/junit_ci_local.xml --summary-json data/processed/ci_local_summary.json` (stage `pytest_junit`, comando equivalente `python -m pytest --junitxml=data/processed/junit_ci_local.xml -q --disable-warnings`) → **420 passed, 0 failed, 0 errors, 0 skipped** (`junit_ci_local.xml`, `sha256=1268f93fd70eccdc85b70fef90b661194d3ccbac599af1d5e9d4db7a2980054e`); +15 testes no lote (ci_local 4, dataset card 2, preflight 3, docs index 2, open decisions 2, assessments v3 2); baseline em `docs/130` atualizada.

## 2. Artefatos novos versionados no lote

| Arquivo | bytes | SHA-256 |
|---|---:|---|
| `data/reference/dataset_card_ready_r04_v3_v1.json` | 12.552 | `ef8d18f46dd90d28b522257b743c8654c2419c00bfd686f06d3516665ea149c2` |
| `data/reference/validation/coords_preflight_v1.json` | 3.645 | `6ad43c56c2669d8be304e6ffcacbb04d9c7b935be73c9e47e9939abafa25faf3` |
| `docs/169_docs_index_consolidation.md` | 62.040 | `c3a4343fa1fb8ebdeb6909e40ed4e00ec4c17ceddbfcc353ee9d0a3f7afa9682` |
| 7 assessments v3 (`g0/g1/g3/g4/g5/g6/g7_assessment_v3.json`) | ver docs/170 | ver docs/170 |
| `data/reference/validation/open_decisions_v1.json` | 54.844 | `50ed89b1e48a00536aba448ac734a7d3138b43d47834d62968b12b3a9352b5cc` |
| `data/reference/validation/master_traceability_index_v2.json` | 47.356 | `f4a7e0a09453ab6a13fd771506af1155c423b9623d62e9d39d46374b35cf9f98` |
| `data/reference/validation/g7_traceability_index_v5.json` | 515.955 | `ce2873ae77c699109d1a8d2ac0468b286e9310ff789392aab85c5356dba1cb4c` |
| `data/reference/validation/g7_traceability_v5.json` | 944.603 | `0cffcc34fc372c8ab8ac1abf8f09e45f2c7966d28d4acffc43bbd86c8c398d1e` |

**Preservados:** `registry.json` (`99d8ce3c…`), `g2_acceptance_current_v1.json` (`c07a49e1…`), `ready.csv` (`912ae59b…`), `ready_r04_v3.csv` (`29ed02f2…`) + manifesto (`b4ad7a34…`), `r06_block_ledger_v2.json` (`ef507376…`), `r06_status_v1.json` (`27551cee…`), `r13_r09_dossier_v1.json` (`f7c3562c…`), `backlog_feasibility_v1.json` (`363e352c…`), `g6_assessment_v1.json` (`f09b71ba…`), `master_traceability_index_v1.json` (`3a558061…`), `g7_traceability_index_v4.json` (`0843db84…`), `g7_traceability_v4.json` (`258d09e2…`), assessments v1/v2, environment lock/drill, buckets/mapas/rasters/brutos históricos.

## 3. Limitações e estado

- Nenhum portão completo para MRV: G0/G3/G4/G7 parciais; G2 blocked; G1/G5 fechados com exceções; G6 fechado com exceções conhecidas; D-T17 ativo; 0 champion.
- M1 não satisfeito: Passos 39/47/27/31 bloqueados; sem `g2_final`, sem aceite R-13/R-09, sem `d_t7_acceptance_v1`, sem retreino/promoção.
- CI: runner local somente leitura é a evidência executada; workflow GHA não foi versionado/pushado (D-T61b: remoto recusou workflow por falta de escopo `workflow` no OAuth App); nenhuma escrita em `data/reference/`, rede ou `git push` no CI.
- `data/` rastreado limpo após commit; nenhum artefato histórico/bundle/registry/tabela/raster/bruto alterado.
