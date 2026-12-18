# 150 — Passo 24: R-06 — monitoramento read-only e recepção (D-T47)

**Data:** 2026-12-18 · **Base:** commit `270cf54` · **Natureza:** política/regra de monitoramento e revalidação do caminho de recepção (dry-run); nenhum dado real novo, nenhum ledger novo, nenhum `g2_closed=true`; `data/` histórico somente leitura.

**Decisões (`docs/135 §17`):** D-T47 (janela/frequência do retry read-only e regra de atualização do ledger) e D-T7-passo24 (retreino adiado). Verificação: IDs e seções do lote únicos (`§17`).

---

## 1. D-T47 — política de retry e ledger

- **Retry read-only somente em data nova** (`current_date > last_retry_date`); na mesma data (ou anterior) não reexecuta e não gera artefato. Quando executado em data nova, gera novo arquivo versionado com data e SHA-256, **nunca sobrescrevendo** `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`).
- **Ledger:** nova versão (`r06_block_ledger_v3.json`/v4…) **somente** quando `new_coordinates_or_eligible_data=true`; se nada mudou, registrar “retry sem mudança” em `docs/150` e manter `r06_block_ledger_v2.json` (`ef507376…`) — **sem ledger novo**.
- **Dados novos** seguem para o **Passo 27** (intake real via `tools/r06_intake.py`, `ceos_source_checklist_v1` + SHA-256 + `tree_source_v1` quando tree-level + LOSO real + `g2_acceptance_runner_v1`), nunca para o Passo 25; `real_data_confirmed=true` só com dados reais.
- **Pacotes de contato:** só regenerar em nova versão se o ledger mudar; `r06_contact_packets_v1.json` (`496488dc…`) permanece o corrente.

**Implementação testada:** `r06_monitoring_decision(current_date, last_retry_date, new_coordinates_or_eligible_data)` em `src/biomass_model/validation/r06_intake.py`; teste `tests/test_r06_intake.py::test_r06_monitoring_decision_rules_for_dates_and_new_data`:
- mesma data/`new_data=true` → `skip_not_new_date` (não roda retry, não escreve ledger nem pacotes);
- data anterior → `skip_not_new_date`;
- data nova sem dado → `run_retry_no_change` (`retry_sem_mudanca`, sem ledger novo);
- data nova com dado → `run_retry_and_intake_new_source` (ledger v3+ sem sobrescrever v2, atualiza pacotes, encaminha Passo 27).

`python -m pytest tests/test_r06_intake.py -q --disable-warnings` → **6 passed**.

---

## 2. Execução desta rodada: “retry sem mudança” (data não nova)

- Data do ambiente/rodada: **2026-12-18**, idêntica à data do último retry (`r06_retry_readonly_2026_12_18_v1.json`, `ffa16629…`, 17 checagens/10 fontes, `new_coordinates_or_eligible_data=false`). Pela regra D-T47, o retry **não é reexecutado** (mesma data) e nada é sobrescrito.
- Registro: **“retry sem mudança”** — último retry `ffa16629…` permanece a referência; `new_coordinates_or_eligible_data=false`; **nenhum ledger novo**; `r06_block_ledger_v2.json` (`ef507376…`, 10 blocos, prazos 2027-01-31/2027-02-10) preservado; nenhum pacote de contato regenerado (`r06_contact_packets_v1.json` `496488dc…` inalterado).
- Nenhuma coordenação/dado elegível obtido de Mendeley/EIDC/Figshare/GEO-TREES/Crossref; G2 segue `draft`/`blocked` (`g2_acceptance_current_v1.json` `c07a49e1…`: `n_eligible=0`, 0/30 por bioma, `temporal_not_evaluated`) e **nenhum `g2_closed=true` sem dado real**.

---

## 3. Validação do caminho de recepção de ponta a ponta (fixtures)

Caminho checklist → hash dos brutos → ingestão canônica/`tree_source_v1` → LOSO real (`source_eval.py`) → `g2_acceptance_runner_v1`, coberto em `tests/test_r06_intake.py` (6 passed):

1. fixture bloqueada (pré-2017, sem coords/altura) em dry-run com `real_data_confirmed=true` → `blocked`, `n_eligible=0`, `g2_closed=false`, `real_data_confirmed_effective=false`, sem v3 escrito, ledger v2 intacto;
2. fixture que cumpre D-T25 (30 Amazônia + 30 Cerrado, coords ≤30 m, 0,5 ha, `tree_source_v1` válido, LOSO 2 fontes) com `real_data_confirmed=true` → `closed`, `n_eligible=60`, v3 escrito atualizando bloco I22 e `g2_state=closed`, v2 preservado;
3. a mesma fixture em dry-run → `blocked` (`real_data_not_confirmed`), sem v3;
4. `tree_source_v1` inválido ou `tree_reproducible=true` sem metadados → `blocked` fail-closed (`intake_stage_failure`), G2 não fecha;
5. dry-run pré-intake (`r06_intake_dryrun_v1.json`, `407ddc7e…`) referencia ledger/LOSO/runner por hash e mantém `status=blocked`;
6. pacotes de contato (10 blocos, `data_acquired_claimed=false`) derivados do ledger v2 (`496488dc…`).

**Confirmação:** `g2_acceptance_runner_v1` só retorna `closed`/`g2_closed=true` com `real_data_confirmed=true` explícito; no estado atual (sem dado real) o runner permanece `blocked` (`c07a49e1…`).

---

## 4. Verificação e preservados

- `python -m pytest tests/test_r06_intake.py -q --disable-warnings` → **6 passed**.
- Preservados: `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`), `r06_block_ledger_v2.json` (`ef507376…`), `r06_block_ledger_v1.json` (`8bd79eb9…`), `r06_intake_dryrun_v1.json` (`407ddc7e…`), `r06_contact_packets_v1.json` (`496488dc…`), `g2_acceptance_current_v1.json` (`c07a49e1…`), `registry.json` (`99d8ce3c…`, 11 challengers/0 champion).
- Nenhum artefato histórico alterado; nenhuma simulação de acesso/login; G2 permanece `draft`/`blocked`.
