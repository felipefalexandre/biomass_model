# 148 — Passo 22: achados G6 de tabela, legado G7 v2, pacotes R-06 e D-T7

**Data:** 2026-12-18 · **Base:** commit `311449c` · **Natureza:** diagnóstico/auditoria read-only, pacotes de contato (dry-run) e política de legado; nenhum retreino, promoção ou champion; `data/` histórico somente leitura; novos artefatos pequenos em `data/reference/` versionados/commitados.

**Baseline de testes:** **373 passed, 0 failed, 0 errors, 0 skipped** (`junit_p22_final.xml`, 31,4 s; `sha256=9440d6c01fb8da09c21639f5459d9966ae9f131d34ea67c93dc3b3608d5281cb`). Era **370** ao fim do Passo 21; **+3** testes nesta rodada (`qa_table_finding_rows` em `tests/test_qa.py`, auditoria G7 v2/legado em `tests/test_g7_traceability.py`, pacotes de contato em `tests/test_r06_intake.py`). Baseline única atualizada em `docs/130`.

**Decisões registradas antes do código:** `docs/135 §16` — D-T43 (achados de `ready.csv` como exceção conhecida legada + diagnóstico read-only), D-T44 (política de legado G7 + índice/auditoria v2 pós-commit), D-T45 (pacotes de contato R-06 por fonte, dry-run) e D-T7-passo22. Verificação: `D-T24`–`D-T41` e `D-T7-passo16..22` únicos (1 linha cada); seções `§10`–`§16` únicas; notas de resultado D-T26/D-T24 presentes.

---

## 1. Passo 22.0 — fechamentos de baixo risco

- `docs/135 §10–§16` sem duplicidade.
- `g2_acceptance_current_v1.json` (`c07a49e1…`) **inalterado**: `blocked`, `g2_closed=false`, `promotion_eligible=false`, `n_eligible=0`, `temporal_not_evaluated`; 0/30 por bioma. Gate R-02: `pytest tests/test_model_registry.py::test_real_registry_copy_refuses_promotion_of_all_11_challengers -q` → 1 passed; registry `99d8ce3c…` com 11 challengers e 0 champion.
- Hashes preservados: `reissue_v1.json` `bb1f8b47…`; `reissue_v2.json` `255f7621…`; `ready.csv` `912ae59b…`; `ready_r04_v2.csv`/`ready_r04_v3.csv` ambos `29ed02f2…` (mesmos bytes, 599 linhas); rasters do sweep de QA inalterados (ex.: `par2018_agb_map_ndfi_mt.tif` `c89403a4…`; `qa_raster_sweep_v1.json` `68095418…`).

---

## 2. Passo 22 — G6: diagnóstico dos achados de tabela (D-T43)

**Política:** `ready.csv` legado (7.475 linhas; `912ae59b…`) permanece **intocado**. Os 21 achados — 10 linhas >600 Mg/ha (`G6-TABLE-READY-FAIXA`) e 11 linhas com `mapbiomas_class` 25/29/33 fora do domínio (`G6-TABLE-READY-DOMINIO`) — são **exceção conhecida legada** com dono `ciencia/dados` e ticket; exports futuros excluem/flagam com motivo (v2/v3 já fazem); a política de severidade do `qa_table_sweep` mantém G6 **parcial** (a exceção conhecida não fecha G6 por decreto).

**Implementação:** `qa_table_finding_rows` em `src/biomass_model/qa.py` (detalhe read-only por linha com `flags`+`reason` e metadados id/fonte/ano/UA/classe/unidade/equação/definição) + teste em `tests/test_qa.py` (fixture com >600 e classes 25/29/33; prova flag+motivo e hash da tabela inalterado). Tool `tools/diagnose_g6_ready_findings.py` → `g6_ready_table_findings_v1.json` (`sha256=04e92deafa6bdb9dce844454949c4330ef8fcc73a182e35842183ba49963566e`, 18.050 bytes).

**Resultado (`g6_ready_table_findings_v1.json`):**

- `n_findings=21`; `by_flag={fora_dominio: 11, acima_faixa: 10}`; `by_ticket={G6-TABLE-READY-DOMINIO: 11, G6-TABLE-READY-FAIXA: 10}`; `by_class={NaN: 10, 25: 1, 29: 3, 33: 7}`; todos `IFN_SFB` (anos 2014–2023).
- **Destino em v2/v3:** `finding_ids_in_v2=0`, `finding_ids_in_v3=0`; `exclusion_reason_counts_v3={unknown_class: 11, mapbiomas_class_missing: 10}`; `all_findings_excluded_with_reason_v3=true`. As 11 classes fora do domínio (25/29/33) saem por `unknown_class`; as 10 linhas >600 (todas com `mapbiomas_class` ausente; maior 1.944,75 Mg/ha, `RO_168`, 2014) saem por `mapbiomas_class_missing`.
- **v3 sem outliers:** `v3_rows=599`, `v3_max_agb_mg_ha=456,2081336`, `v3_n_above_600=0`, `v3_n_outside_domain=0`; v2 também `0` >600 e `0` fora do domínio; plausibilidade v3 `min=0,1`, `max=500`, `n_flagged=0`, `n=599`.
- `tables_unchanged=true` (hashes de `ready.csv`, `ready_r04_v2/v3` e manifestos antes/depois conferem). **G6 permanece parcial.**

---

## 3. Passo 22 — G7: política de legado e auditoria v2 pós-commit (D-T44)

**Política:** os 1.383 manifests de camadas do feature store (`data/manifests/`) e 7 validações antigas sem menção em docs (`frozen_pre2017_manifest.json`, `frozen_pre2017_proximity_summary.json`, `landsat_evaluation_summary.json`, `landsat_train_manifest.json`, `ornl_inventory_audit.json`, `rainfor_audit.json`, `validation_proximity_summary.json`) são **legado congelado**, indexados no índice v2 como `legacy=true`/`frozen=true` (categorias `legacy_manifest_feature_store`/`legacy_validation`) e conferidos por hash, sem reprocessamento e sem exigir menção em docs. O índice v2 exclui a si próprio, o índice v1 e os relatórios de auditoria gerados (`g7_traceability_v1.json`/`g7_traceability_v2.json`) para evitar auto-referência.

**Implementação:** `build_g7_traceability_index.py --version 2` (legacy/exclude_self; default v2) e `audit_g7.py`/`audit_g7_traceability.py` com suporte a índice v2 e saída `g7_traceability_v2.json`; testes em `tests/test_g7_traceability.py` (v1 preservado + v2: índice íntegro ok, legado marcado `legacy` não vira divergência, arquivo legado alterado → `legacy_hashes_match=false`/divergente, arquivo normal alterado → divergente, arquivos excluídos não aparecem como não indexados).

**Saída versionada:** `g7_traceability_index_v2.json` (`sha256=d2b5639628d6c3659459f68f5c4a673d5f47a82f4eca1bc6ada9594c3030fbab`, `n_artifacts=1.427`, `n_legacy_artifacts=1.390`) e `g7_traceability_v2.json` (`sha256=8ab9fb27cca3a8ff85b25a58445d877cef790d9b4a50d0c6073cc6331dd7f672` pré-commit; hash pós-commit atualizado na tabela §6), gerados com `python tools/build_g7_traceability_index.py --version 2 --date 2026-12-18` e `python tools/audit_g7_traceability.py --date 2026-12-18 --out data/reference/validation/g7_traceability_v2.json`.

- `status=ok`, **`g7_status=parcial`**; `schema_version=g7_traceability_v2`; `n_files_checked` cobre os JSONs indexados + 5 canônicos + legado; `checks.hashes_match=true`, `checks.legacy_hashes_match=true`, `checks.documented_hashes_match=true`, `checks.required_documents_exist=true` (inclui `docs/147` e `docs/148`), `checks.model_cards_changelog_present=true`, `checks.no_unindexed_json=true`, `checks.no_historical_artifact_altered=true`.
- `legacy_undocumented_count` = 1.390 (1.383 manifests + 7 validações antigas), reportado separadamente de `undocumented_artifacts` (não-legado) — legado congelado não é divergência.
- **Auditoria pós-commit:** após o commit desta rodada, `tools/audit_g7_traceability.py` é reexecutado com a árvore limpa e `g7_traceability_v2.json` registra `git_state.tracked_modified=[]`, `diff_names=[]`, `untracked_new_files=[]` (estado limpo) — hash final atualizado em `docs/148` e `docs/130`/`HANDOFF.md`. Nenhum artefato histórico é alterado para passar; G7 segue parcial (promoção justificada só com G2 final).

---

## 4. Passo 22 — R-06: pacotes de contato por fonte (D-T45, dry-run)

**Implementação:** `build_contact_packets` em `src/biomass_model/validation/r06_intake.py` + `tools/build_r06_contact_packets.py` → `r06_contact_packets_v1.json` (`sha256=496488dc2735b6c1cf355e45ca5d7651221dad34566ce3a4ba353c9f30e327b5`, 55.913 bytes). Deriva tudo do `r06_block_ledger_v2.json` (`ef507376…`, 10 blocos; hash registrado em `source_ledger.sha256`), sem simular resposta/acesso.

- **10 fontes** (`I22, I20, I19, I23, I10, I07, I16, I17, I18, I21`), um pacote por bloco; `data_acquired_claimed=false`, `blocked_status=true`, `status=blocked_aguardando_dados`, `data_acquired=false` em cada pacote.
- Por bloco: `prefilled_ceos_checklist`, `required_fields`/`missing_fields` (7 dimensões: `coords` ≤30 m ou 4–6 casas; `area_ha` ≥0,25 ha; `height`; `wood_density`; `period` pós-2017/`map_year`; `license`; `independent`), `owner`, `deadline` (2027-01-31/2027-02-10 do ledger), `license`, `request_template`, `next_command`, `ingestion_pipeline` e `ingestion_command` (`python tools/r06_intake.py --source-id <Ixx> ... --ledger-v3 ...`; `real_data_confirmed_required_for_close=true`).
- Teste em `tests/test_r06_intake.py`: todos os blocos do ledger presentes, campos obrigatórios por bloco, hash do ledger de origem, nenhum dado adquirido afirmado, ledger inalterado.
- **Retry read-only:** não reexecutado nesta rodada (data do ambiente coincide com o retry de referência 2026-12-18); o último retry `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`) permanece a referência e nenhum ledger novo (v3) foi gerado. Se reexecutado com data nova sem mudança, registrar como “retry sem mudança” sem gerar ledger novo.

---

## 5. Passo 22 — D-T7, R-13/R-09, R-24/R-12 e backlog

| Item D-T7 | Status | Evidência |
|---|---|---|
| 10a.1 alvo misturado resolvido | ✅ fechado | `docs/134 §1.0`; testes de alvo |
| 10b decisões P escritas | ✅ fechado | `docs/135` D-T1–D-T45 + §16 + forma de aceite §6 |
| D-T6 / D-T13 exportação versionada | ✅ fechado | `ready_r04_v2/v3` (599 linhas; `29ed02f2…`; manifesto `b4ad7a34…`); drill `7c1bc458…` |
| R-08 / D-T14 | ✅ fechado (não adotar) | `docs/139 §2`, `calibration_r08_v1.json` |
| R-20 / R-21 / R-22 / R-14 | ✅ fechados | `docs/138 §3`, `docs/140 §3` |
| R-24 / D-T24 | ✅ fechado para fonte/estratificação por mapa | `4ae02ab3…`, `fbfc05f7…`, `2afde345…`; D-T24/D-T31 inalterados |
| G0/G7 model card experimental | ✅ lacuna de card fechada para status experimental (não MRV completo) | 3 cards `model_card_v1` (`84a477ba…`, `05f6dfe7…`, `d74ce9b7…`); audit G7 v2 confirma changelog |
| G6/QA | ⚠️ parcial (achados diagnosticados) | `g6_raster_warn_triage_v1.json` (`be9bfd20…`: 23 esperados/0 anomalias); `qa_table_sweep_v1.json` (`e7062a32…`); `g6_ready_table_findings_v1.json` (`04e92dea…`: 21 achados legados → 10 `mapbiomas_class_missing` + 11 `unknown_class`; v3 599 linhas, max 456,21, 0 >600, 0 fora do domínio; exceção conhecida com dono/ticket; G6 não fechado) |
| G7 rastreabilidade | ⚠️ parcial (auditoria v2 pós-commit ok) | `g7_traceability_index_v2.json` (legado congelado 1.383 manifests + 7 validações; exclui self/relatórios); `g7_traceability_v2.json` `status=ok`, `g7_status=parcial`; promoção só com G2 final |
| R-06 / G2 real | ⚠️ parcial/bloqueado | `g2_acceptance_current_v1.json` (`c07a49e1…`): blocked/0 elegível/temporal não avaliado; `r06_intake_dryrun_v1.json` (`407ddc7e…`); ledger v2 `ef507376…`; `r06_contact_packets_v1.json` (`496488dc…`: 10 pacotes, `data_acquired_claimed=false`) |
| R-13 | ⚠️ parcial (D-T30/D-T27) | `r13_r09_acceptance_protocol_v1.json` (`dbbf022a…`) `blocked_without_real_data`; 0 sítios independentes vs ≥30 |
| R-09 | ⚠️ parcial (D-T30/D-T27) | protocolo 85–95% IC90 por bioma/estrato; sem número de aceitação antes de dados reais |
| D-T17 | ⚠️ ativo | IC90 Maracá 0,333 em biomassa alta |
| R-12 / D-T26 | ⚠️ bloqueado (avaliado) | `fitofisionomia_paired_v1.json` (`c613670c…`) `avaliado_mantido_bloqueado` |
| R-11 | ✅ fechado | `support_min_n_v1`, `reissue_v2` |
| R-10 | ⏸️ adiado | fonte externa + decisão |
| R-17 | ⚠️ diagnóstico sem vencedor | `architecture_benchmark_v1.json`; nenhuma candidata registrada/promovida |
| R-18 / R-19 | ⏸️ backlog P2/P3 | SITS/temporal e embeddings/active learning; dependentes de G2/partições externas |

**Decisão:** retreino **continua adiado**; nenhum `d_t7_acceptance_v1` assinado; promoção impossível sem G2 final (gate R-02 recusa os 11); 0 champion; R-17 sem registro/promoção; R-13/R-09 sem número de aceitação (D-T17 ativo); R-24/D-T24/D-T31 inalterados; futuros retreinos `*_v2`/challengers. Backlog R-10/R-18/R-19/R-17 mantido com motivo.

---

## 6. Verificação, artefatos e ledger

**Comandos e saídas:**

- `python -m pytest --junitxml=data/processed/junit_p22_final.xml -q --disable-warnings` → **373 passed, 0 failed, 0 errors, 0 skipped** (`sha256=9440d6c0…`).
- `python tools/diagnose_g6_ready_findings.py --date 2026-12-18` → `g6_ready_table_findings_v1.json` (`04e92dea…`: 21 achados; v3 max 456,21; v3 0 >600/0 fora do domínio; `unknown_class` 11, `mapbiomas_class_missing` 10; `tables_unchanged=true`).
- `python tools/build_r06_contact_packets.py --date 2026-12-18` → `r06_contact_packets_v1.json` (`496488dc…`: 10 pacotes; ledger `ef507376…`; `data_acquired_claimed=false`).
- `python tools/build_g7_traceability_index.py --version 2 --date 2026-12-18` → `g7_traceability_index_v2.json` (`d2b56396…`); `python tools/audit_g7_traceability.py --date 2026-12-18 --out data/reference/validation/g7_traceability_v2.json` → `g7_traceability_v2.json` (`8ab9fb27…` pré-commit; hash pós-commit com estado limpo em §3 e na tabela abaixo).

**Artefatos novos versionados em `data/reference/validation/`:**

| Arquivo | bytes | SHA-256 |
|---|---:|---|
| `g6_ready_table_findings_v1.json` | 18.050 | `04e92deafa6bdb9dce844454949c4330ef8fcc73a182e35842183ba49963566e` |
| `r06_contact_packets_v1.json` | 55.913 | `496488dc2735b6c1cf355e45ca5d7651221dad34566ce3a4ba353c9f30e327b5` |
| `g7_traceability_index_v2.json` | 468.419 | `d2b5639628d6c3659459f68f5c4a673d5f47a82f4eca1bc6ada9594c3030fbab` |
| `g7_traceability_v2.json` | 842.514 | `8ab9fb27cca3a8ff85b25a58445d877cef790d9b4a50d0c6073cc6331dd7f672` |

**Código/ferramentas novos/alterados:** `src/biomass_model/qa.py` (`qa_table_finding_rows`), `src/biomass_model/audit_g7.py` (v2/legado), `src/biomass_model/validation/r06_intake.py` (`build_contact_packets`); `tools/diagnose_g6_ready_findings.py`, `tools/build_r06_contact_packets.py`, `tools/build_g7_traceability_index.py` (v2/legado/exclude_self), `tools/audit_g7_traceability.py`; testes `tests/test_qa.py`, `tests/test_g7_traceability.py`, `tests/test_r06_intake.py`.

**Preservados:** `g2_acceptance_current_v1.json` (`c07a49e1…`), `registry.json` (`99d8ce3c…`), `reissue_v1/v2` (`bb1f8b47…`/`255f7621…`), `ready.csv` (`912ae59b…`), `ready_r04_v2/v3` (`29ed02f2…`), `r06_block_ledger_v2.json` (`ef507376…`), `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`), `qa_raster_sweep_v1.json` (`68095418…`), `g6_raster_warn_triage_v1.json` (`be9bfd20…`), `qa_table_sweep_v1.json` (`e7062a32…`), `r06_intake_dryrun_v1.json` (`407ddc7e…`), `g7_traceability_index_v1.json` (`374c3892…`), `g7_traceability_v1.json` (`95b7ebb5…`), model cards, Produto C v1/v2, `r24_*`, protocolo R-13/R-09, `fitofisionomia_paired_v1.json`, bundles/mapas/rasters/tabelas históricos.

**Ledger `data/`:** artefatos novos pequenos em `data/reference/validation/` versionados/commitados; logs/junit em `data/processed/` ignorados; `data/` rastreado limpo após commit; nenhum artefato histórico alterado. `docs/130` (baseline 373, linha G6/G7/R-06) e `HANDOFF.md` (seção Passo 22) atualizados.
