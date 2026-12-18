# 162 — Passo 37: índice mestre de rastreabilidade e G7 v4 (D-T59)

**Data:** 2026-12-18 · **Base:** commit `d718cde` · **Natureza:** índice mestre gerado programaticamente (hashes calculados, sem digitação manual) + reconciliação do roadmap + G7 v4 pós-commit; nenhum artefato histórico alterado; decisão D-T59 em `docs/135 §19`.

---

## 1. Índice mestre — `master_traceability_index_v1.json`

- Implementação: `src/biomass_model/master_index.py` (`build_master_index`, `verify_master_index`, `evidence`) + `tools/build_master_index.py` + teste `tests/test_master_index.py` (2 testes: índice atual íntegro após G7 v4; fixture com evidência adulterada falha e JSON novo não indexado falha pela guarda do Passo 33c).
- Comando: `python tools/build_master_index.py --date 2026-12-18` → `data/reference/validation/master_traceability_index_v1.json` (`sha256=3a558061a7afe681790a5b5749aa2fa82d15f1c547ee8eb8e77e2d48c80dd3b5`, 20.851 bytes; **24 entradas**):
  - Gates G0–G7 com status e evidência/hash (`g0_assessment_v1` parcial, `g1` fechado_com_excecoes, `g2_acceptance_current_v1` blocked, `g3_assessment_v2` parcial, `g4_assessment_v2` parcial, `g5` fechado_com_excecoes, `g6` fechado_com_excecoes_conhecidas, `g7_assessment_v2` parcial; docs 130/145/147–149/154/155/160–162).
  - Itens: R-16 `executado_com_limitacoes` (sensibilidade `7d3fb8ab…`), R-24 `parcial` (divergência `fc7f2652…`; IBGE oficial/fallback com aviso; não fechar por decreto), R-06 `blocked_waiting_real_data` (ledger/retry/packets/status/dossier; dono ciência/dados; prazos 2027-01-31/2027-02-10), R-13/R-09 `blocked_without_real_data`, R-10/R-18/R-19 status do `backlog_feasibility_v1.json` (`blocked`/`blocked_external_decision`), D-T7 `deferred_blocked_milestones`, D-T17 `active`, R-17 `blocked_until_M2`, D-T55–D-T60 `executed` com docs.
  - Todos os hashes de evidência são calculados dos arquivos no momento da geração (sem digitação manual); `verify_master_index` confere cada SHA-256 e a cobertura do índice G7 mais recente.
- **`g7_assessment_v2.json`** (`sha256=59c7d1840dd761dde3c4344714858f8cd495211952e15d901f2d11c8925d4de1`, 3.146 bytes): nota de resultado (D-T59) acrescentada sobre v1 (`4f932709…`, preservado); status permanece **parcial** (promoção/auditoria externa dependem de G2 final).

## 2. Reconciliação do roadmap (`docs/130`)

- Baseline atualizada para o junit do lote 33–39 (`docs/165`); tabela de status reconciliada com o índice mestre: G0 parcial experimental, G1 fechado_com_excecoes (D-T52), G2 blocked, G3 parcial (D-T17; diagnóstico `5dbc7c04…`), G4 parcial, G5 fechado_com_excecoes (D-T50), G6 fechado_com_excecoes_conhecidas (D-T46), G7 parcial; R-16 `executado_com_limitacoes`; R-24 parcial (divergência `fc7f2652…`, IBGE oficial/fallback); R-06 blocked (sem dado real); R-13/R-09 blocked; R-10/R-18/R-19 blocked; D-T7 adiado; histórico preservado.
- Nenhum status foi promovido a “completo para MRV”; 0 champion.

## 3. G7 v4 (pós-commit, último passo do lote)

- `tools/build_g7_traceability_index.py --version 4 --date 2026-12-18`: índice v4 varre `data/reference/**/*.json` + `data/manifests/*.json` (corrige a divergência de cobertura detectada pela guarda do Passo 33: 55 JSONs legados em `data/reference/` fora de `validation/` — `audit/`, `benchmark/`, `biome_models*`, `e2a_change_pairs`, `feature_store/`, `inventory/`, `local_model/`, `model_registry/metrics/`, `structure/` — passam a `legacy=true/frozen=true` com categoria `legacy_reference_<dir>`, sem alterar conteúdo); total **1.445 legados congelados** (1.390 anteriores + 55 novos); inclui todos os artefatos do lote 33–38 (lock/drill, assessments, sensibilidade, divergência, diagnóstico, g3/g4/g7 v2, master index, runbook), docs `150`–`165` como documentos obrigatórios; exclui índices/relatórios G7 v1–v4.
- **Saída versionada:** `g7_traceability_index_v4.json` (`0843db8490003c2b4e331d62147ca46eced8712a6f7dafcdf07791704e1c2f8c`, 508.811 bytes; `n_artifacts=1.502`, `n_legacy_artifacts=1.445`, `n_canonical=6`, `n_required_documents=30`) e `g7_traceability_v4.json` (`258d09e24d5bd981f3ae09d6cbda4574cfd508169535bd947c6c83a3d2d87395`, 928.837 bytes; pós-commit com `git_state` limpo; reexecução idempotente com o mesmo SHA-256).
- Auditoria esperada: `status=ok`, `g7_status=parcial`, `schema_version=g7_traceability_v4`, `hashes_match=true`, `legacy_hashes_match=true`, `documented_hashes_match=true`, `required_documents_exist=true`, `model_cards_changelog_present=true`, `no_unindexed_json=true`, `no_historical_artifact_altered=true`.

## 4. Verificação

- `python -m pytest tests/test_master_index.py -q --disable-warnings` → **2 passed** (após G7 v4); `verify_master_index(actual, ROOT) == []`.
- Guarda de processo de cobertura (`tests/test_process_guards.py`, 4 passed) verde após v4; `docs/165` consolida o lote.
- Nenhum artefato histórico alterado; `data/` rastreado limpo após commit; 0 champion.
