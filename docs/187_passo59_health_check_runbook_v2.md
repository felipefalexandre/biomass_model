# 187 — Passo 59: health check único e cadência operacional (D-T78)

**Data:** 2026-12-18 · **Base:** commit `9039626` · **Natureza:** comando único read-only + runbook v2 (v1 preservado); decisão D-T78 em `docs/135 §22`.

---

## 1. Implementação

- `src/biomass_model/health_check.py` + `tools/health_check.py` consolidam 11 checks em modo check-only: `ci_local_plan` (default sem pytest completo; `--full` opcional executa CI local), `pre_commit_hook` (11 guardas), `integrity_monitor`, `environment_lock`, `dependency_audit`, `master_index`, `runbook`, `g7_audit`, `dataset_card`, `open_decisions`, `gate_closure_gaps`.
- Saída `data/reference/validation/health_check_v1.json` (`4caeba0b57530d1bc28cbb99f9e417e2d727f92cf68f0b02255e30e2335ac793`, 2.448 B): `status=ok`, `n_checks=11`, `full=false`, `failed_checks=[]`, `status_action=initial_status`; `state_fingerprint` estável; mesma entrada → `no_change_no_new_status` (não regrava; `wrote=false`); `--check-only` nunca grava. O tempo decorrido é medido no stdout e não é persistido no relatório (determinismo).
- **Runbook v2:** `src/biomass_model/runbook.py` + `tools/build_runbook.py` suportam `--version 2`; `operational_runbook_v2.json` (`1d351f40f61a0222d17114a0c83e35b7190a25553a84188437684cb647cfbe23`, 18.058 B, `schema_version=operational_runbook_v2`, 35 key artifacts) inclui cadência operacional (`health_check` default <2 min sem suite, `--full` opcional, `ci_local --with-integrity --with-coverage`, `coverage_baseline --verify`, `rebuild_drill`, antes de retomada `health_check + build_runbook --verify`, sem frequência automática agendada) e preserva o v1 `3e51c4f1…` via `previous_version`; `--verify` (default último runbook = v2) → `status=ok`.
- **Testes:** `tests/test_health_check.py` (3 passed): fixture com 11 checks ok → status ok e segunda execução `no_change_no_new_status` sem regravar; falha injetada em `integrity_monitor` → status failed + `failed_checks=["integrity_monitor"]`; runbook v2 cadence/verify e v1 preservado.

## 2. Execução local

- **Comando:** `python tools/health_check.py --date 2026-12-18` → `status=ok`, 11 checks, `elapsed_seconds=16.968` (<2 min, sem `--full`), `wrote=false` (`no_change_no_new_status`; primeira gravação `initial_status`); stdout em `data/processed/health_check_run.log` (versão determinística sem elapsed persistido).
- **Limitações:** health check não substitui CI local completo (`--full`) nem validação independente; default sem pytest completo por desenho; nenhum dado/portão alterado; G2 blocked; D-T17 ativo; 0 champion.
