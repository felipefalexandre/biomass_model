# 181 — Passo 54: índice mestre v3 e G7 v6 pós-commit (D-T74)

**Data:** 2026-12-18 · **Base:** commit `d1c6d05` · **Natureza:** índice mestre v3 + G7 v6 idempotente pós-commit; v1/v2 preservados; G7 permanece parcial; decisão D-T74 em `docs/135 §21`.

---

## 1. Índice mestre v3

- `src/biomass_model/master_index.py` + `tools/build_master_index.py --version 3` → `data/reference/validation/master_traceability_index_v3.json` (`sha256=6e178a20465cbe74ab590fbef975233e4f5acb8dbed2fc36397527d1b6002559`, 118.461 B, 55 entradas); v1 `3a558061…` e v2 `f4a7e0a0…` preservados (v2 é snapshot histórico anterior à evolução de `tools/ci_local.py` e `docs/169`; o verificador corrente é o v3).
- Inclui, com hashes calculados dos arquivos: `open_decisions_v2.json` (`4e322311…`), hook local (`pre_commit_hook.py`/`pre_commit_check.py`), drill M1 (`m1_playbook_drill.py`/`m1_playbook_drill.py`), `gate_closure_gaps_v1.json` (`7fbf3a21…`), `data_integrity_monitor_v1.json` (`ddc022e1…`), `dependency_audit_v1.json` (`0201bffa…`), `g7_assessment_v4.json` (`eb20bce9…`, 8.007 B, `status=parcial`, nota D-T74), D-T68–D-T74, D-T7-passo48..55 e docs/175–182; G1/G5/G6 mantidos com exceções; G0/G2/G3/G4/G7 com status honestos (G2 blocked; G7 parcial).
- `tools/build_master_index.py --verify` valida o índice v3 contra hashes das evidências e cobertura do índice G7 mais recente (v6); fixture com hash adulterado/artefato não indexado → falha; teste `tests/test_master_index.py` (2 passed) verifica v3 + v1 preservado + v2 hash preservado + `g7_assessment_v4`.

## 2. G7 v6 (pós-commit, último passo do lote)

- `tools/build_g7_traceability_index.py --version 6 --date 2026-12-18` → `g7_traceability_index_v6.json` (`sha256=0f6a6f9cc4c81ed4f54441ece0c7e96231b4e10b8f30ce88afc701c99da84013`, 521.924 B; `n_artifacts=1.519`, `n_legacy=1.445`, `n_canonical=6`, `n_required_documents=48`); inclui todos os JSONs de `data/reference/**/*.json` + `data/manifests/*.json`; dataset card não-legado; 1.445 legados congelados mantidos; exclui índices/auditorias G7 v1–v6.
- `g7_traceability_v6.json` (`sha256=b820672ef82f77ee186d3d952aae83b068d394f17a4194df5991dff25230cc52`, 958.850 B; pós-commit com `git_state` limpo; `status=ok`, `g7_status=parcial`, todos os checks true; reexecução idempotente com o mesmo SHA-256 e `git status` vazio).
- **G7 permanece parcial:** G2 blocked; auditoria externa e G2 final pendentes; nenhum aceite/champion; assessor G7 v4 com nota mantém `parcial`.

## 3. Testes e limitações

- Testes: `tests/test_master_index.py` (2 passed; v3 atual válido e guarda contra JSON novo não indexado/evidência adulterada), `tests/test_process_guards.py` (4 passed; cobertura G7 v6/hashes/baseline); G7 auditoria `--check-only` ok; reexecução pós-commit idempotente.
- v2 não é reverificado após a evolução de `tools/ci_local.py`/`docs/169`; permanece versionado e imutável como snapshot histórico. Nenhum portão fechado para MRV; G2 blocked; D-T17 ativo; 0 champion.
