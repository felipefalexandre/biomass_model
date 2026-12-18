# 153 — Passo 27 (contingente, bloqueado) e verificação do lote 23–27

**Data:** 2026-12-18 · **Base:** commit `270cf54` · **Natureza:** registro de bloqueio externo do Passo 27 (sem execução/simulação) + fechamento/verificação do lote 23–27; nenhum retreino/promoção/champion; `data/` histórico somente leitura; 2 artefatos novos versionados no lote (`g6_assessment_v1.json`, `r13_r09_dossier_v1.json`).

---

## 1. Passo 27 — BLOQUEADO por dado externo (não executado; sem simulação)

**Estado:** **BLOQUEADO** — não chegaram coordenadas/dados reais pós-2017 de nenhuma fonte candidata (`I22` Mendeley/PSM, `I20` AFEX, `I19` ForestPlots, `I23` ForestGEO, `I21` GEO-TREES, `I16` Zimbres, `I17` Costa, `I18` Sano/Bispo, `I10`/`I07`). Evidências: último retry read-only `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`) com `new_coordinates_or_eligible_data=false`; pela regra D-T47 (Passo 24), a data 2026-12-18 coincide com a do retry e não houve reexecução; ledger `r06_block_ledger_v2.json` (`ef507376…`) mantido sem versão v3; pacotes de contato `r06_contact_packets_v1.json` (`496488dc…`) com `data_acquired_claimed=false`.

- **Dono:** `ciencia/dados` (e `ciencia/modelagem` para G2/LOSO). **Prazos:** 2027-01-31 (I22, I20, I19, I23) e 2027-02-10 (I10, I07, I16, I17, I18, I21), conforme ledger v2.
- **Nada foi executado/simulado:** sem download/login/fabricação de coords; sem ingestão real; sem LOSO real; sem `g2_final_v1.json`; sem número de aceitação R-13/R-09; sem `d_t7_acceptance_v1`; sem retreino `*_v2`; sem promoção. `g2_acceptance_current_v1.json` (`c07a49e1…`) permanece `blocked` (`n_eligible=0`, 0/30 por bioma, `temporal_not_evaluated`); registry `99d8ce3c…` (11 challengers, 0 champion).
- **Quando os dados chegarem (checklist do que rodar):**
  1. `python tools/r06_intake.py --source-id <Ixx> --observations <csv> --checklist <csv> --raw <bruto> --map-year <ano> [--tree-metadata <json>]` sem `--dry-run`, com `--real-data-confirmed` **somente após confirmação real**, gerando próxima versão de ledger (`r06_block_ledger_v3.json`/v4 sem sobrescrever v2 `ef507376…`).
  2. `ceos_source_checklist_v1` + SHA-256 dos brutos + `tree_source_v1` (`tree_reproducible=true` só com metadados completos, sem inventar coeficientes) + LOSO real (`validation/source_eval.py`) + `ceos-check` com `map_year` definido (fecha `temporal_not_evaluated`).
  3. `python tools/run_g2_acceptance.py` com dados reais: se D-T25 satisfeito (≥30 parcelas independentes pós-2017 por bioma/estrato, coords ≤30 m, área ≥0,25 ha, H/WD, sem I08, não usadas no ajuste) → `g2_final_v1.json` `closed=true`; caso contrário, `blocked` atualizado com lacunas.
  4. Com G2 fechado: R-13 (validação de estoque/IC do Produto C em sítios independentes) e R-09 (cobertura IC90 85–95% por bioma/estrato) pelo protocolo `r13_r09_acceptance_protocol_v1.json` (`dbbf022a…`) e dossiê `r13_r09_dossier_v1.json` (`f7c3562c…` → `ready_for_signoff`) → registrar fechamento ou pendência em `docs/NNN` com hashes; manter D-T17 ativo até correção validada.
  5. Somente então (M1–M3 concluídos): dono decide `d_t7_acceptance_v1` (M4, escopo/defeitos/prazo/assinatura); se aprovado, retreino cria `*_v2`/challengers preservando 30 CSVs congelados (M5); promoção continua exigindo G2 final + gate R-02.

---

## 2. Verificação do lote 23–27

**Decisões e docs:** `docs/135 §17` registra D-T46–D-T49 e D-T7-passo23..27 antes do código; IDs e seções `§10`–`§17` únicos (verificação de unicidade executada). Documentos: `docs/149` (G6 D-T46 + assess G0–G7), `docs/150` (R-06 monitoramento D-T47), `docs/151` (Produto C D-T48 — não executar), `docs/152` (dossiê D-T49 + marcos D-T7/R-17), `docs/153` (Passo 27 bloqueado + lote).

**Comandos e saídas:**

- `python -m pytest --junitxml=data/processed/junit_lote23_27_final.xml -q --disable-warnings` → **379 passed, 0 failed, 0 errors, 0 skipped** (`sha256=bfbeccfa19e63eea1755e145e8b12380481d9b49d816ad1a35a6ec9299f0f234`, 44,3 s). Era 373 ao fim do Passo 22; **+6** testes novos no lote (`tests/test_g6_assessment.py` +2; `tests/test_r06_intake.py` +1 `r06_monitoring_decision`; `tests/test_r13_r09_dossier.py` +3).
- `python tools/build_g6_assessment.py --date 2026-12-18` → `g6_assessment_v1.json` (`f09b71ba…`; `fechado_com_excecoes_conhecidas`; `blockers=[]`; 2 exceções com ticket; 4 inputs por hash).
- `python tools/build_r13_r09_dossier.py --date 2026-12-18` → `r13_r09_dossier_v1.json` (`f7c3562c…`; `blocked_without_real_data`; 9 pendências; `signed=false`; `no_acceptance_number_produced=true`).
- Testes direcionados: `tests/test_g6_assessment.py` 2 passed; `tests/test_r06_intake.py` 6 passed; `tests/test_r13_r09_dossier.py` 3 passed; `tests/test_qa.py` 7 passed (mantido) e `tests/test_produto_c_flow.py` sem alteração de código (`D-T48` não executar).
- R-06: pela regra D-T47, retry não reexecutado (data 2026-12-18 coincide com `ffa16629…`); **“retry sem mudança”** registrado em `docs/150`; sem ledger novo; pacotes `496488dc…` preservados; nenhum `g2_closed=true` sem dado real.
- Produto C (`D-T48`): **0 templates novos** — decisão de não executar registrada em `docs/151`; Produto C v2 (`2afde345…`), v1 (`66bb9d0d…`), `r24_*` (`4ae02ab3…`, `fbfc05f7…`), model cards e mapas preservados; produto `experimental=true`/`champion=false`.

**Artefatos novos versionados em `data/reference/validation/`:**

| Arquivo | bytes | SHA-256 |
|---|---:|---|
| `g6_assessment_v1.json` | 5.695 | `f09b71ba21eec1f38a39413c9ff4b0c5b4652cf08fd3a894e17f13d6e0360b85` |
| `r13_r09_dossier_v1.json` | 3.970 | `f7c3562c2f0f4a119f89bebb83645cdca6371f7a9b9747ea38106dbbb968cfb2` |

**Código/ferramentas/testes novos/alterados:** `src/biomass_model/assess_g6.py`, `src/biomass_model/validation/r13_r09_dossier.py`, `src/biomass_model/validation/r06_intake.py` (`r06_monitoring_decision`); `tools/build_g6_assessment.py`, `tools/build_r13_r09_dossier.py`; `tests/test_g6_assessment.py`, `tests/test_r13_r09_dossier.py`, `tests/test_r06_intake.py`.

**Preservados (inalterados):** `g2_acceptance_current_v1.json` (`c07a49e1…`), `registry.json` (`99d8ce3c…`, 11 challengers/0 champion), `reissue_v1/v2` (`bb1f8b47…`/`255f7621…`), `ready.csv` (`912ae59b…`), `ready_r04_v3.csv` (`29ed02f2…`), `ready_r04_v3.manifest.json` (`b4ad7a34…`), `r06_block_ledger_v2.json` (`ef507376…`), `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`), `r06_intake_dryrun_v1.json` (`407ddc7e…`), `r06_contact_packets_v1.json` (`496488dc…`), `qa_raster_sweep_v1.json` (`68095418…`), `g6_raster_warn_triage_v1.json` (`be9bfd20…`), `qa_table_sweep_v1.json` (`e7062a32…`), `g6_ready_table_findings_v1.json` (`04e92dea…`), `r13_r09_acceptance_protocol_v1.json` (`dbbf022a…`), `g2_loso_v1.json` (`5e4d68ff…`), `r09_conformal_aoa_v1.json` (`2a49309c…`), Produto C v1/v2, `r24_*`, model cards, `g7_traceability_index_v2.json` (`d2b56396…`), `g7_traceability_v2.json` (`3c1ae53e…`), bundles/mapas/rasters/tabelas históricos.

**Nota G7:** o índice/auditoria v2 (`d2b56396…`/`3c1ae53e…`) é o snapshot pós-commit do Passo 22; os dois artefatos novos do lote (`g6_assessment_v1.json`, `r13_r09_dossier_v1.json`) serão incorporados na próxima revisão do índice G7 (permanece parcial; nenhum artefato histórico alterado).

**Backlog mantido com motivo (não executado):** R-10 (não lenhoso — fonte externa + decisão), R-18 (SITS/temporal — piloto exploratório dependente de cubos/externo), R-19 (embeddings/active learning — exploratório), R-17 (reavaliação de arquiteturas só após M2/G2 final).

**Baseline e ledger:** baseline única atualizada em `docs/130` (**379 passed**, `junit_lote23_27_final.xml`, `bfbeccfa…`); `HANDOFF.md` atualizado (lote 23–27 + próximo prompt); artefatos novos em `data/reference/` versionados/commitados; logs/junit/workdirs em `data/processed/` ignorados; `data/` rastreado limpo após commit; nenhum champion; nenhum artefato histórico/bundle/registry/tabela/mapa/rasters alterado.
