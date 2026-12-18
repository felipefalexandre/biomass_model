# 192 — Lote Passos 56–64: verificação final, baseline e preservados

**Data:** 2026-12-18 · **Base:** commit `9039626` · **Natureza:** verificação final do lote (rebuild drill, cobertura/guarda, feasibility v2, health check/runbook v2, snapshots, model card v2, pacote M1, índice v4 + G7 v7 pós-commit idempotente); nenhum retreino/promoção/champion; `data/` histórico somente leitura.

---

## 1. Comandos e resultados

- **Rebuild drill (D-T75, Passo 56):** `python tools/rebuild_drill.py --root . --date 2026-12-18` → `rebuild_drill_v1.json` (`294e0825f40bc282a0773df874c4643932681dc60c1a48359e2416fcdca53622`, 10.481 B; status `divergent`: 4 identical [open_decisions_v2, gate_closure_gaps_v1, data_integrity_monitor_v1, dataset card], 1 not_available [ready_r04_v3], 8 divergent [7 assessments v3 + master index v3 com hash_diff por evolução de ci_local/ci_policy/build_master_index/build_g7_traceability_index/docs169]; ledger/G2/registry/versionados inalterados; temp removido); 2 testes.
- **Cobertura (D-T76, Passo 57):** `python tools/coverage_baseline.py --date 2026-12-18` → `coverage_baseline_v1.json` (`4edcef3c048b44a78c37045dad7b79ce86b641b06f32780c75c484c4f623c29d`, 15.772 B; coverage unavailable declarado; fallback counts; guarda de não-regressão; stage opcional `--with-coverage` sem alterar default/integrity); 3 testes.
- **Feasibility R-18/R-19 (D-T77, Passo 58):** `python tools/backlog_feasibility_deep.py --date 2026-12-18` → `backlog_feasibility_v2.json` (`e44a624d64ee7a556e6128b1ccd8b02a0769215c22b672df765934b371f96a22`, 5.720 B; R/Rscript available; sits absent; credenciais MapBiomas/SITS absent; cubos unknown; torch/transformers/sentence_transformers absent; R-18/R-19 blocked; open_decisions_v3 não criado; v1 preservado); 2 testes.
- **Health check + runbook v2 (D-T78, Passo 59):** `python tools/health_check.py --date 2026-12-18` → `health_check_v1.json` (`4caeba0b57530d1bc28cbb99f9e417e2d727f92cf68f0b02255e30e2335ac793`, 2.448 B; status `ok`, 11 checks, elapsed `16.968` s, default sem pytest completo, no_change_no_new_status); `operational_runbook_v2.json` (`1d351f40f61a0222d17114a0c83e35b7190a25553a84188437684cb647cfbe23`, 18.058 B; cadência; v1 `3e51c4f1…` preservado; `--verify` ok); 3 testes.
- **Snapshots (D-T79, Passo 60):** `master_traceability_snapshots_v1.json` (`c7d9d131f2a059d0dda855b0884b4b33b0321c87d3e841ef3629c974bb86a111`, 1.849 B; v1/v2 historical, v3 current) e `master_traceability_snapshots_v2.json` (`ef61118c16f8cf3f8bf37fb7c8762207ac8697c4e139bcb45204b8d41abfb73d`, 2.320 B; v1–v3 historical, v4 current); guarda 33c aceita históricos declarados; v1/v2 não regravados; 2 testes.
- **Model card v2 (D-T80, Passo 61):** `model_card_experimental_v2.json` (`bbc28350a34a592b8b78fc22cc21eb7bd8949d3e72feaa874a51a7c518932efb`, 12.049 B; 9 limitações e 13 evidências por hash; sem approved_by; mrv_ready=false; cards anteriores preservados); 2 testes.
- **Pacote M1 (D-T81, Passo 62):** `m1_data_request_packet_v1.json` (`545a972e1d1ecafda97f9daa9a5d430a05619d185221be420ae385ccdf17447b`, 7.101 B; draft_not_sent; sent_at=null; g2_closed=false; follow_up.not_sent preservado em `eba6db5d…`); 2 testes.
- **Índice mestre v4 + G7 v7 (D-T82, Passo 63):** `master_traceability_index_v4.json` (`968e06a74c7fb1261f976552c6eba5f198341828f198984adc58bce7c6a11e08`, 225.881 B, 72 entradas; v1–v3 preservados); `g7_assessment_v5.json` (`7f72e7c03bb04b1ef50a88904ae423d18c2f2fc38f7b7f6ff94f9c86b4cd5884`, 11.793 B, parcial); `g7_traceability_index_v7.json` (`97c394d53a806e7fca48832937dedc108fd651df62ef53956d83dcf295b851c2`, 531.298 B; 1.530 JSONs/1.445 legados/6 canônicos/58 docs) e `g7_traceability_v7.json` (`373423b5bb64fd3d774b04a8bd4b2c0b1fc4df8cc27652870e97e1a769c39a41`, 981.543 B; pós-commit `git_state` limpo, checks true, reexecução idempotente).
- **Passo 64 (contingente):** BLOQUEADO por M1; nenhum dado real pós-2017; nada simulado (docs/193); `g2_acceptance_current_v1.json` (`c07a49e1…`) blocked; registry `99d8ce3c…` 11 challengers/0 champion.
- **Suíte completa:** `python tools/ci_local.py --junitxml data/processed/junit_ci_local.xml --summary-json data/processed/ci_local_summary.json --with-integrity --with-coverage` (9 stages) → **451 passed, 0 failed, 0 errors, 0 skipped** (`junit_ci_local.xml`, `sha256=3c3d77950a5d492595053f5ce1489b943473055ac7c9c34b18bc5ab190ade5ae`, 53.341 B); summary `sha256=2cbab08a4bfc242c1b5d537043c14ea913b482b3ac58a1b56892f754567fec3f`; baseline em `docs/130` atualizada.
- **Verificação pós-commit:** `python tools/audit_g7_traceability.py --date 2026-12-18` → `g7_traceability_v7.json` `373423b5bb64fd3d774b04a8bd4b2c0b1fc4df8cc27652870e97e1a769c39a41`; reexecução idempotente com mesmo SHA-256 e `git status` vazio; `n_files_checked`/checks true.

## 2. Novos artefatos versionados no lote

| Arquivo | bytes | SHA-256 |
|---|---:|---|
| `data/reference/validation/rebuild_drill_v1.json` | 10.091 | `294e0825f40bc282a0773df874c4643932681dc60c1a48359e2416fcdca53622` |
| `data/reference/validation/coverage_baseline_v1.json` | 15.772 | `4edcef3c048b44a78c37045dad7b79ce86b641b06f32780c75c484c4f623c29d` |
| `data/reference/validation/backlog_feasibility_v2.json` | 5.720 | `e44a624d64ee7a556e6128b1ccd8b02a0769215c22b672df765934b371f96a22` |
| `data/reference/validation/health_check_v1.json` | 2.448 | `4caeba0b57530d1bc28cbb99f9e417e2d727f92cf68f0b02255e30e2335ac793` |
| `data/reference/validation/operational_runbook_v2.json` | 18.058 | `1d351f40f61a0222d17114a0c83e35b7190a25553a84188437684cb647cfbe23` |
| `data/reference/validation/master_traceability_snapshots_v1.json` | 1.849 | `c7d9d131f2a059d0dda855b0884b4b33b0321c87d3e841ef3629c974bb86a111` |
| `data/reference/validation/master_traceability_snapshots_v2.json` | 2.320 | `ef61118c16f8cf3f8bf37fb7c8762207ac8697c4e139bcb45204b8d41abfb73d` |
| `data/reference/model_card_experimental_v2.json` | 12.049 | `bbc28350a34a592b8b78fc22cc21eb7bd8949d3e72feaa874a51a7c518932efb` |
| `data/reference/validation/m1_data_request_packet_v1.json` | 7.101 | `545a972e1d1ecafda97f9daa9a5d430a05619d185221be420ae385ccdf17447b` |
| `data/reference/validation/g7_assessment_v5.json` | 11.793 | `7f72e7c03bb04b1ef50a88904ae423d18c2f2fc38f7b7f6ff94f9c86b4cd5884` |
| `data/reference/validation/master_traceability_index_v4.json` | 225.881 | `968e06a74c7fb1261f976552c6eba5f198341828f198984adc58bce7c6a11e08` |
| `data/reference/validation/g7_traceability_index_v7.json` | 531.298 | `97c394d53a806e7fca48832937dedc108fd651df62ef53956d83dcf295b851c2` |
| `data/reference/validation/g7_traceability_v7.json` | 981.543 | `373423b5bb64fd3d774b04a8bd4b2c0b1fc4df8cc27652870e97e1a769c39a41` |

**Preservados:** `registry.json` (`99d8ce3c…`), `g2_acceptance_current_v1.json` (`c07a49e1…`), `ready.csv` (`912ae59b…`), `ready_r04_v3.csv` (`29ed02f2…`)/manifesto (`b4ad7a34…`), dataset card (`ef8d18f4…`), `r06_block_ledger_v2.json` (`ef507376…`), `r06_contact_packets_v2.json` (`eba6db5d…`, follow_up.not_sent), `r06_status_v1.json` (`27551cee…`), dossiê (`f7c3562c…`), backlog v1 (`363e352c…`), assessments v1–v3, `master_traceability_index_v1/v2/v3` (`3a558061…`/`f4a7e0a0…`/`6e178a20…`), `g7_traceability_index_v5/v6` (`ce2873ae…`/`0f6a6f9c…`), `g7_traceability_v5/v6` (`0cffcc34…`/`b820672e…`), `open_decisions_v1/v2` (`50ed89b1…`/`4e322311…`), `operational_runbook_v1.json` (`3e51c4f1…`), lock (`374e369f…`), drill v2 (`1ef90134…`), model cards v1/reissue, rasters/bundles/brutos históricos.

## 3. Limitações e estado

- Nenhum portão completo para MRV: G0/G3/G4/G7 parciais; G2 blocked; G1/G5 fechados com exceções; G6 fechado com exceções conhecidas; D-T17 ativo; 0 champion.
- M1 não satisfeito: Passos 27/31/39/47/55/64 bloqueados; sem `g2_final`, aceite R-13/R-09, `d_t7_acceptance_v1`, retreino/promoção.
- Rebuild drill: `ready_r04_v3` rebuild_not_available e 7 assessments v3 divergent por evolução de fontes pós-commit (registrados sem sobrescrever históricos; v3 corrente é o índice mestre v4); cobertura usa fallback declarado (coverage.py ausente); R-18/R-19 bloqueados sem download/treino; classe externa não mudou (open_decisions_v3 não criado); CVE permanece externo; health check default sem pytest completo; snapshots históricos não reverificados; `data/` rastreado limpo após commit; nenhum artefato histórico/bundle/registry/tabela/raster/bruto alterado.
