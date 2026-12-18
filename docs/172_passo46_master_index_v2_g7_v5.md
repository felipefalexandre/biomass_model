# 172 — Passo 46: índice mestre v2 e G7 v5 pós-commit (D-T67)

**Data:** 2026-12-18 · **Base:** commit `864505f` · **Natureza:** índice mestre v2 + G7 v5 idempotente pós-commit; preserva v1 e legados; G7 permanece parcial; decisão D-T67 em `docs/135 §20` antes do código.

---

## 1. Índice mestre v2

- `src/biomass_model/master_index.py` + `tools/build_master_index.py --version 2` → `data/reference/validation/master_traceability_index_v2.json` (`sha256=f4a7e0a09453ab6a13fd771506af1155c423b9623d62e9d39d46374b35cf9f98`, 47.356 bytes, 40 entradas); v1 `3a558061…` preservado.
- Inclui, com hashes calculados dos arquivos (sem digitação manual), além dos itens do v1: CI via runner local (fallback D-T61b, sem workflow GHA: `tools/ci_local.py`, `src/biomass_model/ci_policy.py`, `tests/test_ci_local.py`), dataset card (`ef8d18f4…`), preflight (`6ad43c56…`), índice de docs (`docs/169_docs_index_consolidation.md`), os 7 assessments v3 (`g0..g7_assessment_v3.json`) e `open_decisions_v1.json`; o `g7_assessment_v3` cita o par G7 v4 anterior (`0843db84…`/`258d09e2…`) para evitar auto-referência com o índice v5.
- `tools/build_master_index.py --verify` confere hashes das evidências e cobertura do índice G7 mais recente (guarda do Passo 33c atualizada para o índice mais novo); fixture com hash adulterado ou JSON não indexado → falha.

## 2. G7 v5 (pós-commit, último passo do lote)

- `tools/build_g7_traceability_index.py --version 5 --date 2026-12-18` → `g7_traceability_index_v5.json` (`sha256=ce2873ae77c699109d1a8d2ac0468b286e9310ff789392aab85c5356dba1cb4c`, 515.955 bytes; `n_artifacts=1.513`, `n_legacy=1.445`, `n_canonical=6`, `n_required_documents=39`); inclui todos os JSONs de `data/reference/**/*.json` + `data/manifests/*.json`, marcando novos artefatos como não legados (dataset card em `data/reference/dataset_card_ready_r04_v3_v1.json` não é legado), mantendo 1.445 legados congelados; exclui índices/relatórios G7 v1–v5.
- `g7_traceability_v5.json` (`sha256=0cffcc34fc372c8ab8ac1abf8f09e45f2c7966d28d4acffc43bbd86c8c398d1e`, 944.603 bytes; pós-commit com `git_state` limpo; `status=ok`, `g7_status=parcial`, todos os checks true; reexecução idempotente com o mesmo SHA-256 e `git status` vazio).
- `g7_assessment_v3.json` ganha `result_note` do índice mestre v2/G7 v5 e permanece `parcial` (hash final em §1/§2 e docs/173).
