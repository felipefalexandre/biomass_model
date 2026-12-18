# 158 — Passo 31 (contingente, bloqueado) e verificação do lote 28–32

**Data:** 2026-12-18 · **Base:** commit `989eb45` · **Natureza:** registro de bloqueio externo do Passo 31 (sem execução/simulação) + verificação do lote 28–32; nenhum retreino/promoção/champion; `data/` histórico somente leitura.

---

## 1. Passo 31 — BLOQUEADO por M1 (dado real pós-2017 com coordenadas)

**Estado:** **BLOQUEADO** — M1 não satisfeito: nenhuma coordenada/dado real pós-2017 disponível. Último retry read-only `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`) com `new_coordinates_or_eligible_data=false`; retry não reexecutado (mesma data; D-T47/D-T53); ledger `r06_block_ledger_v2.json` (`ef507376…`) preservado; pacotes v2 `r06_contact_packets_v2.json` (`eba6db5d…`) com `follow_up.status=not_sent`; status `r06_status_v1.json` (`27551cee…`) `blocked_waiting_real_data`.

- **Dono / prazos:** `ciencia/dados` (M1) e `ciencia/modelagem` (M2/M3); prazos do ledger: 2027-01-31 (I22,I20,I19,I23) e 2027-02-10 (I07,I10,I16,I17,I18,I21).
- **Nada foi executado/simulado:** sem download/login/coords fabricadas; sem ingestão real; sem LOSO real; sem `g2_final_v1.json`; sem número de aceitação R-13/R-09; sem `d_t7_acceptance_v1`; sem retreino `*_v2`; sem promoção. `g2_acceptance_current_v1.json` (`c07a49e1…`) permanece `blocked` (`n_eligible=0`, 0/30 por bioma, `temporal_not_evaluated`); registry `99d8ce3c…` (11 challengers, 0 champion); marcos M1/M2/M3 bloqueados, M4/M5 não iniciados.
- **Quando M1 chegar (checklist do Passo 31):**
  1. intake real `python tools/r06_intake.py --source-id <Ixx> --observations <csv> --checklist <csv> --raw <bruto> --map-year <ano> [--tree-metadata <json>] --ledger-v2 data/reference/validation/r06_block_ledger_v2.json --ledger-v3 <nova versão> --real-data-confirmed` (sem `--dry-run`; `real_data_confirmed=true` **somente** com dados reais confirmados) → ledger v3/v4 sem sobrescrever v2 `ef507376…`; `ceos_source_checklist_v1` + SHA-256 + `tree_source_v1`/`tree_reproducible=true` quando tree-level;
  2. M2: LOSO real + `ceos-check` com `map_year≠None` → `tools/run_g2_acceptance.py` com dados reais; se D-T25 satisfeito (≥30 pós-2017 por bioma/estrato, coords ≤30 m, área ≥0,25 ha, H/WD, sem I08, não usados no ajuste) → `g2_final_v1.json` `closed=true`; senão `blocked` atualizado;
  3. M3: com `g2_closed=true`, executar R-13/R-09 pelo protocolo `dbbf022a…`/dossiê `f7c3562c…` (estoque/IC Produto C em sítios independentes, Σ densidade×área, componentes D-T10, n≥30; cobertura IC90 85–95% por bioma/estrato, cv_plus/grouped_conformal) → `r13_r09_acceptance_v2`/pendência; D-T17 permanece até correção validada;
  4. M4: dono decide `d_t7_acceptance_v1` (escopo/defeitos/prazo/assinatura); sem assinatura nada muda;
  5. M5: se M4 assinado, retreino em `ready_r04_v3` com novos `*_v2`/challengers (30 CSVs congelados preservados; D-T6/D-T13; lock/record_hash D-T50), sem promoção automática (gate R-02 + G2); R-17 somente após M2.

---

## 2. Verificação do lote 28–32

**Decisões:** `docs/135 §18` registra D-T50–D-T54 e D-T7-passo28..32 antes do código correspondente; IDs e seções `§10`–`§18` únicos.

**Comandos e saídas:**
- `python -m pytest --junitxml=data/processed/junit_lote28_32_final.xml -q --disable-warnings` → **388 passed, 0 failed, 0 errors, 0 skipped** (`sha256=6ff7c761fd827d68e4fd7c545eb02992e1b4c97a792051b0f34943ee5d073933`, 27,8 s). Era 379 ao fim do lote 23–27; **+9** testes: `tests/test_environment_lock.py` +2, `tests/test_gate_assessments.py` +2, `tests/test_r06_status.py` +2, `tests/test_backlog_feasibility.py` +2, `tests/test_g7_traceability.py` +1 (v3).
- Passo 28 (D-T50): `python tools/build_environment_lock.py --date 2026-12-18` → `data/reference/environment_lock_v1.json` (`374e369f…`, 930 B); `python tools/check_environment_lock.py --lock data/reference/environment_lock_v1.json --date 2026-12-18` → `status=ok`, `n_divergences=0`; `python tools/reproducibility_drill.py` → `reproducibility_drill_v2.json` (`1ef90134…`, 16.989 B; lock ok, `record_hash` `910a5d91…` estável, alvos determinísticos true, contratos 11/11, `.joblib` 0/11 byte-idênticos marcado `not_byte_reproducible` com ticket `G5-JOBLIB-BLOB-NAO-DETERMINISTICO`/dono `engenharia/QA`; `g5_policy_ok=true`); `tests/test_environment_lock.py` 2 passed; G5 → `fechado_com_excecoes` (D-T50; registro em docs/154 e adendo docs/149).
- Passo 29 (D-T51/D-T52): `python tools/build_gate_assessments.py --date 2026-12-18 --tests-passed 388 --junit-sha256 6ff7c761… --min-required-tests 379` → 6 assessments: G0 `28007fb8…` parcial; G1 `5f6bd5a6…` **fechado_com_excecoes** (2 exceções legadas com ticket); G3 `cc2354ff…` parcial (D-T17 + R-09/R-13); G4 `fa6ef959…` parcial (AOA não calibrada + 13 classes sem suporte); G5 `6d558f44…` **fechado_com_excecoes** (1 exceção `.joblib`); G7 `4f932709…` parcial (G2/auditoria externa); `tests/test_gate_assessments.py` 2 passed; docs/155 com tabela e reconciliação docs/130; `docs/149` recebe adendo G1/G5.
- Passo 29.3 (G7 v3): `python tools/build_g7_traceability_index.py --version 3 --date 2026-12-18` → `g7_traceability_index_v3.json` (`317e10e5…`, 483.990 B; 1.439 JSONs, 1.390 legados, 6 canônicos, 23 docs); `python tools/audit_g7_traceability.py --date 2026-12-18 --out data/reference/validation/g7_traceability_v3.json` → `g7_traceability_v3.json` (`1929f81b…` pós-commit, 881.328 B; `status=ok`, `g7_status=parcial`, `n_files_checked=1.445`, `git_state` limpo, reexecução idempotente). Índice v3 incorpora todos os artefatos novos do lote e docs/149–158, mantém 1.390 legados `legacy/frozen` e exclui índices/relatórios G7 (v1–v3) para evitar auto-referência.
- Passo 30 (D-T53): `python tools/build_r06_contact_packets.py --date 2026-12-18` → `r06_contact_packets_v2.json` (`eba6db5d…`, 59.009 B; 10 pacotes, `follow_up=not_sent`, v1 `496488dc…` preservado); `python tools/r06_status_report.py --date 2026-12-18` → `r06_status_v1.json` (`27551cee…`, 6.819 B: `blocked_waiting_real_data`, `g2_closed=false`, `data_acquired_claimed=false`, marcos M1–M3 blocked/M4–M5 not_started); reexecução com `--previous-status` → `written=false`/`no_change_no_new_status`; `tests/test_r06_status.py` 2 passed + `test_r06_intake.py` 6 passed.
- Passo 32 (D-T54): `python tools/explore_backlog_feasibility.py --date 2026-12-18` → `backlog_feasibility_v1.json` (`363e352c…`, 6.079 B): `blocked`; R-18 `blocked` (SITS ausente/cubos unknown), R-19 `blocked` (embedding ausente/partições unknown), R-10 `blocked_external_decision`; `any_ok_claimed=false`; `pilot_plan.executed=false`; `no_external_data_downloaded=true`, `no_training_executed=true`, `registry_changed=false`; gates em docs/156; `tests/test_backlog_feasibility.py` 2 passed.

**Artefatos novos versionados no lote:**

| Arquivo | bytes | SHA-256 |
|---|---:|---|
| `data/reference/environment_lock_v1.json` | 930 | `374e369f69c11455b6055842d689de523d97f5a76c886177bd1cfee931b79a15` |
| `data/reference/validation/reproducibility_drill_v2.json` | 16.989 | `1ef90134efce812a86a439219a142b0bd2896f75022848d8dd9277bd684bf70c` |
| `data/reference/validation/r06_contact_packets_v2.json` | 59.009 | `eba6db5d5ce7f782bd93936ee2f4086481fd27629455449572d6732ebced3f67` |
| `data/reference/validation/r06_status_v1.json` | 6.819 | `27551cee0330614af18521b711efecba05936a1db482e767adf84b5bffe58614` |
| `data/reference/validation/backlog_feasibility_v1.json` | 6.079 | `363e352c447fead8149136eca79fcff2cba5f3890fd4e1f9c1d7ec645ee6bc32` |
| `data/reference/validation/g0_assessment_v1.json` | 3.161 | `28007fb848059a7b0d0629c40787887aa86176c7afeeef63770fc4d8540ad9be` |
| `data/reference/validation/g1_assessment_v1.json` | 2.700 | `5f6bd5a6e41fe38131615c1921ff268a00844b4f968bc2f2f1dda2bc2d4d2bea` |
| `data/reference/validation/g3_assessment_v1.json` | 2.152 | `cc2354fff93e87d2814906409d848c230f3cb888826b2293ad24f8e369a3ef56` |
| `data/reference/validation/g4_assessment_v1.json` | 2.620 | `fa6ef95963270c41eabcf3cfec9079bc29680416bcf308b4acca1fc7edccf285` |
| `data/reference/validation/g5_assessment_v1.json` | 2.803 | `6d558f44bf232555c278dd35c31b395532b418a73b41694c0f797f51d1c14c6c` |
| `data/reference/validation/g7_assessment_v1.json` | 2.661 | `4f9327090a67138aeff6ef9e4b37027cf67a886da098751e5ba3e8e130c807be` |
| `g7_traceability_index_v3.json` / `g7_traceability_v3.json` | 483.990 / 881.328 | `317e10e5c7a3ce578bb031e8836bd77f3f8cb019369a66bad5eaf5128e93825a` / `1929f81b30d3e3c7565815f3f87549bc2e30d30cdef2faaaeda210c1cfc1be73` |

**Código/ferramentas/testes novos/alterados:** `src/biomass_model/environment_lock.py`, `src/biomass_model/assess_gates.py`, `src/biomass_model/backlog_feasibility.py`, `src/biomass_model/validation/r06_intake.py` (`follow_up`), `src/biomass_model/validation/r06_status.py`; `tools/build_environment_lock.py`, `tools/check_environment_lock.py`, `tools/reproducibility_drill.py` (v2), `tools/build_gate_assessments.py`, `tools/r06_status_report.py`, `tools/build_r06_contact_packets.py` (v2), `tools/explore_backlog_feasibility.py`, `tools/build_g7_traceability_index.py` (v3), `tools/audit_g7_traceability.py`; testes `test_environment_lock.py`, `test_gate_assessments.py`, `test_r06_status.py`, `test_backlog_feasibility.py`, `test_r06_intake.py`.

**Preservados:** `g2_acceptance_current_v1.json` (`c07a49e1…`), `registry.json` (`99d8ce3c…`, 11 challengers/0 champion), `reproducibility_drill_v1.json` (`7c1bc458…`), `r06_block_ledger_v2.json` (`ef507376…`), `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`), `r06_contact_packets_v1.json` (`496488dc…`), `r06_intake_dryrun_v1.json` (`407ddc7e…`), `g6_assessment_v1.json` (`f09b71ba…`), `r13_r09_dossier_v1.json` (`f7c3562c…`), `g7_traceability_index_v2.json` (`d2b56396…`), `g7_traceability_v2.json` (`3c1ae53e…`), `ready.csv` (`912ae59b…`), `ready_r04_v3.csv` (`29ed02f2…`) + manifesto (`b4ad7a34…`), model cards, Produto C v1/v2 (`66bb9d0d…`/`2afde345…`), `r24_*`, protocolo R-13/R-09 (`dbbf022a…`), mapas/rasters/tabelas/bundles históricos.

**Backlog mantido com motivo (não executado):** R-10 (não lenhoso — fonte externa + decisão), R-17 (reavaliação só após M2), R-18/R-19 (pilotos só com gates do Passo 32 e decisão do dono; feasibility em docs/156).

**Baseline e ledger:** baseline única em `docs/130` (**388 passed**, `junit_lote28_32_final.xml`, `6ff7c761…`); `HANDOFF.md` atualizado com o lote e próximo prompt; artefatos novos versionados/commitados; logs/junit/workdirs em `data/processed/` ignorados; `data/` rastreado limpo após commit; nenhum champion; nenhum artefato histórico/bundle/registry/tabela/raster alterado; nenhum `g2_closed=true` sem dado real.
