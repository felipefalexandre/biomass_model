# 166 — Passo 40: CI/automação mínima somente leitura (D-T61)

**Data:** 2026-12-18 · **Base:** commit `864505f` · **Natureza:** CI versionado + runner local somente leitura; nenhum intake real, retreino, promoção, download externo, `git push` ou escrita em `data/reference/`; decisão D-T61 em `docs/135 §20` antes do código.

---

## 1. Política e implementação

- `src/biomass_model/ci_policy.py` (`D-T61`): define o plano fail-closed; qualquer stage com escrita em `data/reference/`, chamada de rede, `git push`, comando proibido ou sem etapa geradora de junit é rejeitado por `validate_ci_plan`. O junit/alvo de CI é obrigado a ficar em `data/processed/` (`validate_junit_target`).
- **D-T61b (fallback sem GHA):** o push de `.github/workflows/ci.yml` foi recusado pelo remoto (`OAuth App` sem escopo `workflow`: "refusing to allow an OAuth App to create or update workflow ... without `workflow` scope"); o arquivo não foi versionado. Entrega equivalente: runner local `tools/ci_local.py` com o mesmo escopo read-only, validado por `tests/test_ci_local.py` (plano sem escrita em `data/reference/`, sem rede, sem `git push`, sem reformatar arquivos e com junit em `data/processed/`). Nenhuma execução GHA remota foi possível.
- `tools/ci_local.py`: runner local — lint básico por AST (sem reformatar; BOM legado lido em memória com `utf-8-sig`), `pytest --junitxml=data/processed/junit_ci_local.xml` completo, guardas de processo (`tests/test_process_guards.py`), verificadores `check_environment_lock.py`, `build_master_index.py --verify`, `build_runbook.py --verify`, auditoria G7 em modo `--check-only` (sem regravar), trava opcional `--enforce-clean-data` (`git status --porcelain -- data/`). Qualquer falha retorna exit 1 (fail-closed).
- `tests/test_ci_local.py`: testes fixture-based garantem (a) nenhuma etapa escreve em `data/reference/` (plano mutado falha), (b) sem `git push`, (c) sem chamadas de rede (imports sem requests/urllib/socket/http e sem tokens proibidos), (d) junit é gerado em `data/processed/` (fixture pytest ok/falha) e lint AST não reformata.

## 2. Execução local do runner

- **Comando:** `python tools/ci_local.py --junitxml data/processed/junit_ci_local.xml --summary-json data/processed/ci_local_summary.json` (stdout em `data/processed/ci_local_console.log`; ver docs/173 e `data/processed/ci_local_summary.json`, `sha256=2b3f87dd…`, 5.667 B).
- **Resultado:** `status=ok`, `n_stages=7` (`lint_ast`, `pytest_junit`, `process_guards`, `verify_environment_lock`, `verify_master_index`, `verify_runbook`, `audit_g7_check_only`), `junit_target=data/processed/junit_ci_local.xml` (49.131 B, `sha256=1268f93fd70eccdc85b70fef90b661194d3ccbac599af1d5e9d4db7a2980054e`; **420 passed**).
- **Escopo read-only:** `writes_reference=false`, `network_used=false`, `git_push=false`; artefatos de CI ficam em `data/processed/` (ignorados no Git).
- **Testes:** `python -m pytest tests/test_ci_local.py -q --disable-warnings` → **4 passed**.
- **Limitações:** D-T61b: workflow `.github/workflows/ci.yml` não foi versionado/pushado porque o remoto recusou criação de workflow por OAuth App sem escopo `workflow`; runner local é a evidência executada; lint é AST/básico (não substitui linter externo); CI não executa intake/retreino/promoção por política.
