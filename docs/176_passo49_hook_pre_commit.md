# 176 — Passo 49: hook local opcional de pré-commit (D-T69)

**Data:** 2026-12-18 · **Base:** commit `d1c6d05` · **Natureza:** hook local opcional (contraponto ao GHA bloqueado D-T61b); `tools/ci_local.py` não foi alterado neste passo; decisão D-T69 em `docs/135 §21`.

---

## 1. Implementação

- `src/biomass_model/pre_commit_hook.py` + `tools/pre_commit_check.py`:
  - **Guardas diretas rápidas:** unicidade `D-T*`/`§10–§19` em `docs/135`, cobertura G7 (`check_g7_coverage`), hashes documentados (`check_documented_hashes`), índice de docs (`validate_docs_index`), baseline (`check_baseline_consistency` quando há junit/docs130).
  - **Verificadores padrão (subprocesso, fail-closed):** `pytest tests/test_process_guards.py`, `build_docs_index.py --verify`, `check_environment_lock.py`, `build_master_index.py --verify`, `build_runbook.py --verify`, `audit_g7_traceability.py --check-only`.
  - **Não roda a suíte completa** (isso é do CI local `tools/ci_local.py`); sem rede, sem escrita em `data/reference/`.
  - **Instalação nunca forçada:** `python tools/pre_commit_check.py --install` cria `.git/hooks/pre-commit` somente se ausente; se existir hook pré-existente retorna `exists_not_overwritten` (exit 2) e não sobrescreve.
  - Uso: `python tools/pre_commit_check.py` (rápido, default) ou `--direct-only` (guardas diretas sem subprocessos; usado nos testes de fixture).
- `tests/test_pre_commit_hook.py` (3 passed): fixture limpa → exit 0; artefato novo não indexado → exit≠0 com issue; instalação detecta hook pré-existente (inclusive via CLI, exit 2) e não sobrescreve; ausente instala; plano não contém suíte completa/rede/pip.

## 2. Execução no repositório

- **Comando:** `python tools/pre_commit_check.py` (execução local registrada após o G7 v6; ver docs/182).
- **Resultado:** `status=ok`, `elapsed_seconds=4.11`, `n_checks=11`, `full_suite_executed=false`, `network_used=false`, `writes_reference=false`; os 11 checks passaram (`docs135_uniqueness`, `g7_coverage`, `documented_hashes`, `docs_index`, `baseline_consistency`, `process_guards`, `docs_index_verify`, `environment_lock`, `master_index_verify`, `runbook_verify`, `g7_audit_check_only`); stdout em `data/processed/pre_commit_hook_run.log` (`sha256=ef108ad242c736196189697ce1934a16e3f87496cc7862dcda84f661733b4251`).
- **Limitações:** hook é opcional e local (não substitui CI/GHA); não executado automaticamente por este agente; nenhum hook de usuário instalado/alterado; verificação de fixture usa `--direct-only` para não depender de subprocessos do repositório.
