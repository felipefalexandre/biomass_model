# 165 — Lote Passos 33–39: verificação final, baseline e preservados

**Data:** 2026-12-18 · **Base:** commit `d718cde` · **Natureza:** verificação final do lote (guardas de processo, diagnósticos, índice mestre, runbook, G7 v4 pós-commit); nenhum retreino/promoção/champion; `data/` histórico somente leitura.

---

## 1. Comandos e resultados

- **Suíte completa:** `python -m pytest --junitxml=data/processed/junit_lote33_39_final.xml -q --disable-warnings` → **405 passed, 0 failed, 0 errors, 0 skipped** (`sha256=d783cc4ff76060c5d4e29095f0593a123c5c7164ce38d790947cd9d91c29b227`). Era 388 ao fim do lote 28–32; novos testes: `tests/test_process_guards.py` 4, `tests/test_allometric_sensitivity.py` 2, `tests/test_r24_divergence.py` 3, `tests/test_g3_g4_diagnostics.py` 3, `tests/test_master_index.py` 2, `tests/test_operational_runbook.py` 3 (total +17).
- **Guardas de processo (D-T55):** `tests/test_process_guards.py` 4 passed; cobertura G7 0 pendências após v4; hashes em docs/140+ 0 divergências; `docs/135` IDs/seções únicos; baseline consistente com o junit mais recente.
- **Passo 34 (D-T56):** `python tools/run_alometric_sensitivity.py --date 2026-12-18` → `alometric_sensitivity_field_v1.json` (`7d3fb8ab…`, 79.247 B; AFEX 4.809 válidas/83 palmeiras; Maracá 2.937/209; Δ 0,27% e 5,81%; strong false; 3-var/2014 bloqueadas; IFN fora de escopo); 2 testes.
- **Passo 35 (D-T57):** `python tools/r24_divergence.py --date 2026-12-18` → `r24_divergence_v1.json` (`fc7f2652…`, 14.301 B; 5 km TV 0,316 high; map42 0; IBGE oficial mantido, substituto fallback com aviso; R-24 parcial); 3 testes.
- **Passo 36 (D-T58):** `python tools/g3_g4_diagnostics.py --date 2026-12-18` → `g3_g4_diagnostics_v1.json` (`5dbc7c04…`, 34.116 B; AOA 0,811; IC ≥150 coverage 0,224/width ~205; classes sem suporte 21/39/41 = 799,20 ha; 13 classes sem observação; sem número de aceitação); `g3_assessment_v2.json` (`107daa3a…`) e `g4_assessment_v2.json` (`fe2abd2f…`) com nota, status parcial; 3 testes.
- **Passo 37 (D-T59):** `python tools/build_master_index.py --date 2026-12-18` → `master_traceability_index_v1.json` (`3a558061…`, 20.851 B; 24 entradas) + `g7_assessment_v2.json` (`59c7d184…`); G7 v4: índice `g7_traceability_index_v4.json` (`0843db8490003c2b4e331d62147ca46eced8712a6f7dafcdf07791704e1c2f8c`) e auditoria `g7_traceability_v4.json` (`258d09e24d5bd981f3ae09d6cbda4574cfd508169535bd947c6c83a3d2d87395`), pós-commit idempotente, 55 JSONs legados de `data/reference/` fora de `validation/` incorporados como legacy/frozen; total 1.445 legados congelados = 1.390 anteriores + 55; 2 testes.
- **Passo 38 (D-T60):** `python tools/build_runbook.py --date 2026-12-18` → `operational_runbook_v1.json` (`3e51c4f1…`, 13.361 B; 24 key artifacts); `--verify` → `status=ok`, 0 issues; 3 testes; `HANDOFF.md` aponta para o runbook.
- **Passo 39 (contingente):** BLOQUEADO por M1 (sem dado real pós-2017); registro em `docs/164`; nada simulado; `g2_acceptance_current_v1.json` (`c07a49e1…`) blocked, `registry.json` (`99d8ce3c…`) 11 challengers/0 champion.
- **Reconciliação:** `docs/130` atualizado (baseline do junit do lote, statuses G0–G7/R-16/R-24/R-06/backlog/D-T7); `docs/159`–`docs/164` com decisões/evidências; `HANDOFF.md` com seção do lote e próximo prompt.

## 2. Artefatos novos versionados no lote (além dos assessments v1 de Passos 33–38)

| Arquivo | bytes | SHA-256 |
|---|---:|---|
| `data/reference/validation/alometric_sensitivity_field_v1.json` | 79.247 | `7d3fb8abc123853e6749997c95f01fd3b049e65e8b2523920a9b51c32237c513` |
| `data/reference/validation/r24_divergence_v1.json` | 14.301 | `fc7f26526859d4a3ebd7abc1fc4f2702031768ac63c02c0de9c11322ba4eff8d` |
| `data/reference/validation/g3_g4_diagnostics_v1.json` | 34.116 | `5dbc7c0455dc8c09bb5daeb08f43f95bd75e2f10477d2386b8815cf0a8593c64` |
| `data/reference/validation/g3_assessment_v2.json` | 2.855 | `107daa3a60d08a45deebfa2e1791a717ffc612e4da68ddfc022050069ce80666` |
| `data/reference/validation/g4_assessment_v2.json` | 3.323 | `fe2abd2f3ae0b5d2e216bce632eb7a5080344a575ebd6d5c0e5f9c3538cd74be` |
| `data/reference/validation/g7_assessment_v2.json` | 3.146 | `59c7d1840dd761dde3c4344714858f8cd495211952e15d901f2d11c8925d4de1` |
| `data/reference/validation/master_traceability_index_v1.json` | 20.851 | `3a558061a7afe681790a5b5749aa2fa82d15f1c547ee8eb8e77e2d48c80dd3b5` |
| `data/reference/validation/operational_runbook_v1.json` | 13.361 | `3e51c4f165bdf80e9c1f9e9945b0b8893ae61f136c57a74871ae044d35473345` |
| `data/reference/validation/g7_traceability_index_v4.json` | 508.811 | `0843db8490003c2b4e331d62147ca46eced8712a6f7dafcdf07791704e1c2f8c` |
| `data/reference/validation/g7_traceability_v4.json` | 928.837 | `258d09e24d5bd981f3ae09d6cbda4574cfd508169535bd947c6c83a3d2d87395` |

**Preservados:** `g2_acceptance_current_v1.json` (`c07a49e1…`), `registry.json` (`99d8ce3c…`), `ready.csv` (`912ae59b…`), `ready_r04_v3.csv` (`29ed02f2…`) + manifesto (`b4ad7a34…`), `r06_block_ledger_v2.json` (`ef507376…`), `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`), `r06_contact_packets_v2.json` (`eba6db5d…`), `r06_contact_packets_v1.json` (`496488dc…`), `r06_status_v1.json` (`27551cee…`), `r13_r09_dossier_v1.json` (`f7c3562c…`), `r13_r09_acceptance_protocol_v1.json` (`dbbf022a…`), `backlog_feasibility_v1.json` (`363e352c…`), `g6_assessment_v1.json` (`f09b71ba…`), `g0/g1/g3/g4/g5/g7_assessment_v1` preservados, `environment_lock_v1.json` (`374e369f…`), `reproducibility_drill_v2.json` (`1ef90134…`), `g7_traceability_index_v3/v3` (`317e10e5…`/`1929f81b…`), Produto C v1/v2, `r24_*`, model cards, bundles/mapas/rasters/tabelas/brutos AFEX/Maracá históricos.

## 3. Limitações e estado

- **M1 não satisfeito:** Passo 39/27/31 bloqueados; sem G2 final, sem aceite R-13/R-09, sem `d_t7_acceptance_v1`, sem retreino/promoção; D-T17 ativo; 0 champion; nenhum MRV completo.
- **G1 e G5** fechados apenas com exceções documentadas (ready.csv legado; `.joblib` não byte-reprodutível); **G6** fechado com exceções legadas; **G0/G3/G4/G7** parciais; **G2** blocked.
- R-16 `executado_com_limitacoes` (sensibilidade diagnóstica, não validação); R-24 parcial (IBGE oficial, substituto fallback com aviso; não fechado por decreto); R-10/R-17/R-18/R-19 bloqueados/backlog.
- `data/` rastreado limpo após commit; nenhum artefato histórico/bundle/registry/tabela/raster/mapa/bruto alterado; commits e push na `main`.
