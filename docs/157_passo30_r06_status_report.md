# 157 — Passo 30: R-06 — rotina de status executável e acompanhamento (D-T53)

**Data:** 2026-12-18 · **Base:** commit `989eb45` · **Natureza:** rotina de status/consolidação read-only; sem dado real, sem ledger novo, sem `g2_closed=true`; `data/` histórico somente leitura; novos artefatos versionados `r06_status_v1.json` e `r06_contact_packets_v2.json` (v1 `496488dc…` preservado).

**Decisões (`docs/135 §18`):** D-T53 (rotina de status executável e campos de acompanhamento nos pacotes; geração só com mudança real ou a pedido do dono; D-T47 mantida) e D-T7-passo30. Verificação: IDs/seções `§10`–`§18` únicos.

---

## 1. Pacotes de contato v2 — acompanhamento `not_sent`

- `build_contact_packets` em `src/biomass_model/validation/r06_intake.py` atualizado: cada packet ganha `follow_up={status:"not_sent", sent_at:null, response_at:null, response_hash:null, note}`; topo `tracking_policy` e `previous_version` apontando v1. **Nunca** preenchido com resposta simulada.
- `python tools/build_r06_contact_packets.py --date 2026-12-18` → `data/reference/validation/r06_contact_packets_v2.json` (`sha256=eba6db5d5ce7f782bd93936ee2f4086481fd27629455449572d6732ebced3f67`, 59.009 bytes): `schema_version=r06_contact_packets_v2`, 10 pacotes (I22,I20,I19,I23,I10,I07,I16,I17,I18,I21), ledger `ef507376…`, `data_acquired_claimed=false`, todos `follow_up.status=not_sent`/campos `null`. Tool recusa sobrescrever `r06_contact_packets_v1.json` (`496488dc…`, preservado). Teste `tests/test_r06_intake.py` (6 passed) verifica schema v2 e follow-up nulo/not_sent.

---

## 2. Status executável — `r06_status_v1.json`

- `src/biomass_model/validation/r06_status.py` (`build_r06_status_report`) + `tools/r06_status_report.py`:
  - Consolida por hash: ledger v2 `ef507376…` (10 blocos, prazos 2027-01-31/2027-02-10), último retry `ffa16629…` (2026-12-18, `new_coordinates_or_eligible_data=false`), pacotes v2 `eba6db5d…`, runner `c07a49e1…` (blocked, `n_eligible=0`, `g2_closed=false`), dossiê `f7c3562c…` (`blocked_without_real_data`), marcos M1–M5 e prazos.
  - Regra de mudança: nova versão **somente** com mudança real de estado ou refresh solicitado pelo dono; mesma entrada → `no_change_no_new_status` (não regrava). Fail-closed: `data_acquired_claimed=true` sem hash de bruto em `source_hashes` → `ValueError`.
- Comando: `python tools/r06_status_report.py --date 2026-12-18` → `data/reference/validation/r06_status_v1.json` (`sha256=27551cee0330614af18521b711efecba05936a1db482e767adf84b5bffe58614`, 6.819 bytes):
  - `status=blocked_waiting_real_data`, `g2_closed=false`, `data_acquired_claimed=false`; `change_detection.status_action=initial_status`, `should_write_new_version=true`.
  - `state_snapshot`: ledger `ef507376…`, retry `ffa16629…`, packets `eba6db5d…`, runner `c07a49e1…` (status blocked, n_eligible 0), dossier `f7c3562c…` (blocked_without_real_data).
  - `milestones`: M1 `blocked` (dono `ciencia/dados`, prazos 2027-01-31/2027-02-10), M2 `blocked` (G2 n_eligible=0), M3 `blocked` (dossiê), M4 `not_started`, M5 `not_started`; `deadlines_by_date` com os 10 blocos do ledger.
  - `next_trigger`: data nova com `new_coordinates_or_eligible_data=true` → **Passo 31** (não os demais).
- Teste de não duplicação: `python tools/r06_status_report.py --previous-status data/reference/validation/r06_status_v1.json --out data/processed/r06_status_no_change.json` → `written=false`, `change_detected=false`, `status_action=no_change_no_new_status` (arquivo de saída não criado).
- Testes `tests/test_r06_status.py` (2 passed): fixture inicial bloqueada; mesma entrada → não atualiza; `owner_requested` → `owner_requested_refresh`; mudança real (retry data nova com dados) → `update_status_new_version`, `status=data_arrived_pending_intake_and_g2`, M1 `data_arrived_pending_intake`, `g2_closed=false`; dado adquirido afirmado sem hash → `ValueError`.

---

## 3. Verificação e preservados

- `python -m pytest tests/test_r06_status.py tests/test_r06_intake.py -q --disable-warnings` → **8 passed**; `r06_status_v1.json` + `r06_contact_packets_v2.json` com hashes acima.
- Nenhum `g2_closed=true`; nenhum dado adquirido afirmado sem hash; nenhum ledger novo; nenhuma simulação de acesso/resposta.
- Preservados: `r06_contact_packets_v1.json` (`496488dc…`), `r06_block_ledger_v2.json` (`ef507376…`), `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`), `g2_acceptance_current_v1.json` (`c07a49e1…`), `r13_r09_dossier_v1.json` (`f7c3562c…`), `registry.json` (`99d8ce3c…`, 11 challengers/0 champion).
