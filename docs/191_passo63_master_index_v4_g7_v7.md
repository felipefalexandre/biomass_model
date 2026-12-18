# 191 — Passo 63: índice mestre v4 e G7 v7 pós-commit (D-T82)

**Data:** 2026-12-18 · **Base:** commit `9039626` · **Natureza:** índice mestre v4 + snapshots v2 + G7 v7 idempotente pós-commit; v1–v3 preservados; G7 permanece parcial; decisão D-T82 em `docs/135 §22`.

---

## 1. Índice mestre v4 e snapshots v2

- `src/biomass_model/master_index.py` + `tools/build_master_index.py --version 4` → `data/reference/validation/master_traceability_index_v4.json` (`sha256=968e06a74c7fb1261f976552c6eba5f198341828f198984adc58bce7c6a11e08`, 225.881 B, 72 entradas); v1 `3a558061…`, v2 `f4a7e0a0…` e v3 `6e178a20…` preservados.
- Inclui, com hashes calculados: `rebuild_drill_v1.json` (`294e0825…`), `coverage_baseline_v1.json` (`4edcef3c…`), `backlog_feasibility_v2.json` (`e44a624d…`), `health_check_v1.json`, `master_traceability_snapshots_v1.json` (`c7d9d131…`), `model_card_experimental_v2.json` (`bbc28350…`), `m1_data_request_packet_v1.json` (`545a972e…`), `operational_runbook_v2.json` (`1d351f40…`), `g7_assessment_v4.json` e `D-T75..D-T82`, além de evidências dos Passos 56–62 em G0–G7/R-itens.
- **`master_traceability_snapshots_v2.json`** (`sha256=ef61118c16f8cf3f8bf37fb7c8762207ac8697c4e139bcb45204b8d41abfb73d`, 2.320 B): v1–v3 `historical_not_reverified` com `superseded_by=master_traceability_index_v4.json`; v4 `current`; `master_traceability_snapshots_v1.json` (`c7d9d131…`) preservado.
- **`g7_assessment_v5.json`** (`sha256=7f72e7c03bb04b1ef50a88904ae423d18c2f2fc38f7b7f6ff94f9c86b4cd5884`, 11.793 B): `schema_version=gate_assessment_v5`, status `parcial`, nota D-T82, `g7_assessment_v4` (`eb20bce9…`) preservado; `model_card` e G7 permanecem parciais.
- **Testes:** `tests/test_master_index.py` atualizado para verificar o v4 (v1 preservado/verificável; v2/v3 históricos em snapshots v2), guarda contra JSON novo não indexado, `g7_assessment_v5`; `tests/test_master_snapshots.py` valida v1 e v2 (históricos v1–v3; current v4) e cobertura.

## 2. G7 v7 (pós-commit, último passo do lote)

- `tools/build_g7_traceability_index.py --version 7 --date 2026-12-18` → `g7_traceability_index_v7.json` (`sha256=97c394d53a806e7fca48832937dedc108fd651df62ef53956d83dcf295b851c2`, 531.298 B; `n_artifacts=1.530`, `n_legacy=1.445`, `n_canonical=6`, `n_required_documents=58`); inclui todos os JSONs de `data/reference/**/*.json` + `data/manifests/*.json`; dataset card não-legado; 1.445 legados congelados mantidos; exclui índices/auditorias G7 v1–v7.
- `g7_traceability_v7.json` (`sha256=373423b5bb64fd3d774b04a8bd4b2c0b1fc4df8cc27652870e97e1a769c39a41`, 981.543 B; pós-commit com `git_state` limpo; `status=ok`, `g7_status=parcial`, todos os checks true; reexecução idempotente com o mesmo SHA-256 e `git status` vazio).
- **G7 permanece parcial:** G2 blocked; auditoria externa e G2 final pendentes; g7_assessment_v5 com nota e status parcial; nenhum aceite/champion; nenhum portão fechado para MRV.
