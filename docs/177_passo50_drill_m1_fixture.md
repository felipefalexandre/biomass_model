# 177 — Passo 50: drill end-to-end do playbook M1 em fixture (D-T70)

**Data:** 2026-12-18 · **Base:** commit `d1c6d05` · **Natureza:** drill em diretório temporário `drill_*` (fora de `data/`), limpeza automática; M1 real continua bloqueado; nada vira aceite oficial; decisão D-T70 em `docs/135 §21`.

---

## 1. Implementação

- `src/biomass_model/m1_playbook_drill.py` + `tools/m1_playbook_drill.py`:
  - **Caminho executado:** preflight de fixture (`ready_for_intake=true`) → intake de fixture (`run_intake`, `real_data_confirmed=true` dentro do fixture) → ledger v3 de fixture → LOSO/ceos-check (`n_folds=2`, cobertura OOF) → runner G2 de fixture → dossiê em modo fixture (`fixture_only=true`, `official_acceptance=false`, `signed=false`) → status R-06 de fixture (`fixture_closed_not_official`).
  - **Segurança:** toda escrita passa por `assert_drill_target` (recusa caminho fora do temp `drill_*` e nome sem prefixo `drill_`); `TemporaryDirectory(prefix="drill_")` limpa tudo ao final; nenhum arquivo é criado em `data/reference/`; ledger real e `g2_acceptance_current_v1.json` byte-idênticos antes/depois; nenhum `g2_closed=true` persistido fora do fixture.
  - **Testes:** `tests/test_m1_playbook_drill.py` (2 passed): drill completo com exit 0, `n_eligible=60`, `loso_n_folds=2`, dossiê fixture não assinado, ledger real `ef507376…` e G2 `c07a49e1…` inalterados, nenhum arquivo novo em `data/reference/`, temp limpo (`drill_*` ausente), `assert_drill_target` recusa escrita em `data/reference/`.
- **Execução local:** `python tools/m1_playbook_drill.py --root . --date 2026-12-18` → `status=ok_fixture_only`, `fixture_only=true`, `persisted_outside_fixture=false`, `g2_closed_persisted_outside_fixture=false`, `intake.status=closed` (fixture), `n_eligible=60`, `loso_n_folds=2`, `dossier.status=ready_for_signoff` (fixture, não assinado); `summary_sha256=704e23b03ce523e44122ea26ce92d5fb1a5f5286b8e95e0de8813c27d8cdd95b`; stdout em `data/processed/m1_playbook_drill_run.log` (`sha256=ab171b67cdb5ddd0e7c49ea673bc93bccaac85c54d05394d3ba1eef62d039607`).

## 2. Limitações e estado

- **M1 real continua BLOQUEADO:** nenhum dado/coordenada real pós-2017; Passos 47/55 bloqueados (`docs/174`, `docs/183`); `g2_acceptance_current_v1.json` (`c07a49e1…`) blocked/0 elegível/0–30 por bioma/temporal não avaliado; G2 blocked; D-T17 ativo; D-T7 adiado; 0 champion.
- O drill valida apenas o **caminho** em fixture; não é intake real, não é validação, não gera aceite/ledger oficial e não altera portões/assessments.
