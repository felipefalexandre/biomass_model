# 185 — Passo 57: baseline de cobertura e guarda de não-regressão (D-T76)

**Data:** 2026-12-18 · **Base:** commit `9039626` · **Natureza:** medição offline/fallback declarado; baseline congelada e guarda; decisão D-T76 em `docs/135 §22`.

---

## 1. Implementação e resultado

- `src/biomass_model/coverage_baseline.py` + `tools/coverage_baseline.py` → `data/reference/validation/coverage_baseline_v1.json` (`sha256=4edcef3c048b44a78c37045dad7b79ce86b641b06f32780c75c484c4f623c29d`, 15.772 B).
- **Backend:** `coverage.py` **ausente** neste ambiente → `coverage_status=unavailable`, `fallback_declared=true`, backend `declared_static_fallback` (honesto, não é cobertura de linha executada): contagem de módulos/linhas e funções de teste por arquivo (107 test files, 434 test functions, 123 source modules, 30.150 source code lines).
- **Módulos críticos (fallback counts):** `validation/` (10 módulos, 44 testes referenciando), `ci_policy.py` (16), `process_guards.py` (17), `master_index.py` (11), `audit_g7.py` (11); `coverage_pct=null` para todos (coverage indisponível).
- **Guarda de não-regressão:** `check_coverage_regression` falha para queda >0 p.p. em cobertura medida (`coverage.py` disponível) ou queda nas contagens fallback dos módulos críticos (aqui, cobertura indisponível); sem meta absoluta; baseline em docs/130.
- **CI opcional:** `tools/ci_policy.py` + `tools/ci_local.py` aceitam `--with-coverage` (stage extra `coverage_baseline --verify`); default (7) e `--with-integrity` (8) permanecem inalterados; com ambos = 9 stages.
- **Testes:** `tests/test_coverage_baseline.py` (3 passed): baseline atual válida/coverage unavailable declarado/fallback counts >0/guarda sem regressão; fixture queda de 0,01 p.p. em módulo crítico → falha, melhora não falha, queda fallback → falha; stage opcional não altera stages existentes.
