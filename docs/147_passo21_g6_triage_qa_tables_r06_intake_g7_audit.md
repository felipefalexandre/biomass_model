# 147 — Passo 21: triagem G6 + QA de tabelas, intake R-06 (dry-run) e auditoria G7

**Data:** 2026-12-18 · **Base:** commit `103ac2f` · **Natureza:** triagem/QA read-only, implementação do orquestrador de intake R-06 (dry-run) e auditoria G7 read-only; nenhum retreino, promoção ou champion; `data/` histórico somente leitura; novos artefatos pequenos em `data/reference/` versionados/commitados.

**Baseline de testes:** **370 passed, 0 failed, 0 errors, 0 skipped** (`junit_p21_final.xml`, 37,4 s; `sha256=cedd7014af1dbc686845865a69f7d9108fdffb341442c0e6964d4e02d8ba269c`). Era **362** ao fim do Passo 20; **+8** testes novos nesta rodada (`tests/test_qa.py` +2, `tests/test_r06_intake.py` +4, `tests/test_g7_traceability.py` +2). Baseline única atualizada em `docs/130`.

**Decisões registradas antes do código:** `docs/135 §15` — D-T39 (política de severidade G6, triagem dos warns e QA de tabelas), D-T40 (orquestrador de intake R-06 dry-run + ledger v3), D-T41 (auditoria read-only G7) e D-T7-passo21. Verificação: `D-T24`–`D-T41` e `D-T7-passo16..21` únicos (1 linha cada); seções `§10`–`§15` únicas.

---

## 1. Passo 21.0 — fechamentos de baixo risco

- `docs/135 §10–§15` conferido sem duplicidade; notas de resultado D-T26/D-T24 presentes.
- `g2_acceptance_current_v1.json` (`c07a49e1…`) **inalterado**: `status=blocked`, `g2_closed=false`, `promotion_eligible=false`, `n_eligible=0`, `temporal_not_evaluated`; Amazônia `n_total=89/n_eligible=0`, Cerrado `50/0`.
- Gate R-02: `pytest tests/test_model_registry.py::test_real_registry_copy_refuses_promotion_of_all_11_challengers -q` → **1 passed**; registry `data/reference/model_registry/registry.json` (`99d8ce3c…`) com **11 challengers e 0 champion**. Nenhum estado de G2 alterado por decreto.

---

## 2. Passo 21 — G6: política de severidade, triagem dos warns e QA de tabelas (D-T39)

### 2.1 Política de severidade (D-T39)

`fail` = anomalia bloqueante. `warn` só é **esperado** quando: (a) a checagem é `valores_finitos`/`bordas`; (b) `n_anomalies=0` (sem `zero_agb`/`acima_faixa`/`raster_sem_crs`/`raster_unreadable`); (c) o padrão de NoData é estrutural de domínio/recorte (fração de NoData ≥0,10 do raster ou todo NoData na faixa externa de 4 células), com borda <0,5 explicada pelo mesmo NoData. Qualquer outro warn vira **anomalia com dono e ticket**. **G6 permanece parcial** enquanto houver qualquer `fail` ou warn não classificado; a triagem não fecha G6 plenamente.

### 2.2 Triagem dos 23 warns — `g6_raster_warn_triage_v1.json`

Comando: `python tools/triage_g6_rasters.py` → `g6_raster_warn_triage_v1.json` (`sha256=be9bfd20107119cb671c0b699a11e79a5101290bb8999d819e382078b1ca117e`, 33.155 bytes; derivado de `qa_raster_sweep_v1.json` `68095418…`). Implementação: `triage_raster_sweep` em `src/biomass_model/qa.py` + teste em `tests/test_qa.py` (sem regravar rasters).

- `n_pass_sweep=1`, `n_warn_or_fail=23`; **`by_classification={expected_domain_or_clip_nodata: 23}`**, `n_anomalies=0`, `anomalies=[]`.
- `by_pattern={mascara_estrutural_dominio_ou_recorte: 16, faixa_externa_recorte: 7}`.
- `by_check`: `valores_finitos` expected 23/anomaly 0; `bordas` expected 11/anomaly 0.
- 16 rasters estruturais: `_regenerated_5km.tif`, `local_map*` (6), `par2018_agb_5km*` (3), `par2018_agb_map_ndfi_mt.tif` (fração 0,286), `par21_agb_map_*` (6; frações 0,558–0,717) — NoData de máscara de domínio/recorte.
- 7 rasters de faixa externa: `par2018_agb_map.tif` (2 NoData na coluna 0), `par2018_agb_map_mt50_v2.tif`, `par2018_agb_map_mt55.tif`, `par2018_agb_map_ndfi_mt50.tif` (1 NoData na coluna 0) e `eba_on_mapgrid*.tif` (3; 680 NoData = 4 colunas finais) — recorte de borda.
- Cada item traz `owner="QA/geoespacial"`, `next_command` e `ticket=null` (esperado); nenhuma anomalia a registrar nesta triagem. `g6_status="parcial"`; `all_warn_classified=true`. **Nenhum raster regravado.**

### 2.3 QA de tabelas históricas — `qa_table_sweep_v1.json`

Comando: `python tools/qa_table_sweep.py` → `qa_table_sweep_v1.json` (`sha256=e7062a328b11fdcf098145a4a1a4ed1482be71375b5536d1df3e2a6902445782`, 29.319 bytes). Implementação: `qa_table_sweep` em `src/biomass_model/qa.py` (+ parâmetros opcionais `check_borders`/`duplicate_cols` em `qa_predictions`, preservando o comportamento default) + teste em `tests/test_qa.py`; nenhuma tabela alterada (SHA-256 antes/depois conferem).

- **7 tabelas** (`n_tables=7`): `ready.csv`, `features_ready.csv`, `total/ifn_features_total.csv`, `total/maraca_features_total.csv`, `ready_r04_v2.csv`, `ready_r04_v3.csv`, `g2_loso_predictions_v1.csv`.
- `status=warn`; `by_status={pass:6, warn:1, fail:0}`; `by_flag={acima_faixa: 10, fora_dominio: 11}`.
- Checks agregados: `valores_finitos` pass 7; `faixa_agbd` warn 1/pass 6; `duplicatas_espaciais_temporais` pass 7 (lon/lat/year; `observation_id` no g2_loso); `bordas` not_available 7 (desativada para tabelas sem grid); `consistencia_temporal_declive` pass 6/not_available 1; `zero_nodata_fora_dominio` pass 7 (detalhe: `fora_dominio=11` em `ready.csv`); `crs` pass 5/not_available 2 (`features_ready.csv`, `g2_loso_predictions_v1.csv`).
- **Achados com dono/ticket (não mascarados; tabelas não alteradas):**
  - `ready.csv` → `acima_faixa` **10 linhas >600 Mg/ha** (máx. 1.944,75 Mg/ha; já documentado em R-04/docs/124): dono `ciencia/dados`, ticket **`G6-TABLE-READY-FAIXA`**, próximo comando revisar filtro de plausibilidade/reexecutar `python tools/qa_table_sweep.py`.
  - `ready.csv` → `fora_dominio` **11 linhas** com `mapbiomas_class` fora do domínio canônico (classe 33: 7; 29: 3; 25: 1 — não vegetação no store legado): dono `ciencia/dados`, ticket **`G6-TABLE-READY-DOMINIO`**, próximo comando revisar filtro/reingestão D-T13 e reexecutar o sweep.
- `unexpected_findings=[]`; `all_anomalies_owned=true`. G6 segue **parcial** (achados com dono/ticket não fecham G6; sweep read-only).

---

## 3. Passo 21 — R-06: orquestrador de intake (dry-run) e ledger v3 (D-T40)

**Implementação:** `src/biomass_model/validation/r06_intake.py` (`run_intake`, `build_ceos_check`, `compute_loso`, `build_ledger_v3`, `build_dryrun_pre_intake_report`) + CLI `tools/r06_intake.py`. Etapas com hash: `raw_sha256` → `ceos_source_checklist_v1` → `canonical_ingestion_tree_source_v1` (valida `tree_source_v1`; `tree_reproducible=true` só com metadados completos, sem inventar coeficientes) → `loso_source_eval` (`evaluate_leave_one_source_out` com pré-processamento ajustado só no treino) → `g2_acceptance_runner_v1` (`evaluate_g2_acceptance`). `--dry-run` não escreve ingestão/ledger e força `real_data_confirmed=false`; sem `real_data_confirmed=true` o runner nunca retorna `closed`. Nenhum login/simulação.

**Execução dry-run (estado atual, sem fonte nova):** `python tools/r06_intake.py --dry-run --date 2026-12-18` → `data/reference/validation/r06_intake_dryrun_v1.json` (`sha256=407ddc7e604e94b80e408e35f17be863ccc8d45ee3eb3594b70b4a4451e9be81`, 2.996 bytes):

- `mode=dry_run_pre_intake_sem_fonte`, `status=blocked`, `g2_closed=false`, `stage_failures=["no_new_source_data_received"]`; `real_data_confirmed_effective=false`.
- Hashes por etapa: `raw_sha256=b6087194…`, `ceos_source_checklist_v1=1fc3468a…`, `canonical_ingestion_tree_source_v1=286da38c…`, `loso_source_eval=5e4d68ff…`, `g2_acceptance_runner_v1=c07a49e1…` (referência atual).
- Ledger: `v2` `ef507376…` (10 blocos) preservado; `v3_written=false` (v3 só ao ingerir fonte real); runner atual `blocked`, `n_eligible=0`, `temporal_not_evaluated`, 0/30 por bioma.

**Mecanismo ledger v3 (testado em tmp):** `build_ledger_v3` atualiza `block["status"]`, `block["intake"]` (checklist SHA-256, brutos, `tree_source`, screening, LOSO, runner com `result_sha256`/`g2_closed`/`n_eligible`/falhas, `stage_hashes`) e `g2_state` a partir do runner, registrando `previous_version` (sha do v2) e **sem sobrescrever v2**. Em dry-run não escreve v3.

**Testes (`tests/test_r06_intake.py`, 4):**
1. fixture bloqueada (6 parcelas pré-2017, sem coords/altura, dry-run com `real_data_confirmed=true`) → `blocked`, `g2_closed=false`, sem v3 escrito, v2 inalterado;
2. fixture que cumpre D-T25 (60 parcelas = 30 Amazônia + 30 Cerrado, coords ≤30 m, 0,5 ha, tree_source_v1 válido concedendo `tree_reproducible=true`, LOSO em 2 fontes) + `real_data_confirmed=true` → `closed`, `n_eligible=60`, v3 escrito atualizando bloco I22 e `g2_state=closed` sem alterar v2;
3. mesma fixture em dry-run → `blocked` (`real_data_not_confirmed`), sem v3;
4. `tree_source_v1` inválido ou `tree_reproducible=true` sem metadados → `blocked` fail-closed (`intake_stage_failure`), G2 não fecha; e dry-run pré-intake referencia ledger/LOSO/runner por hash.

---

## 4. Passo 21 — G7: auditoria read-only de rastreabilidade (D-T41)

**Implementação:** `src/biomass_model/audit_g7.py` (`audit_g7_traceability`), `tools/build_g7_traceability_index.py` (índice versionado) e `tools/audit_g7_traceability.py` (auditoria read-only). Teste `tests/test_g7_traceability.py` (2): índice íntegro → `ok` sem alterar arquivos; índice adulterado/artefato alterado/hash de índice errado/doc sem prefixo/model card sem changelog/JSON não indexado/documento ausente → `divergente`.

**Índice:** `g7_traceability_index_v1.json` indexa **1.425 JSONs** (todos os de `data/reference/validation/` exceto o próprio índice e o relatório, + os 1.384 de `data/manifests/`) + 5 hashes canônicos (`registry`, `reissue_v1`, `reissue_v2`, `ready_r04_v3.csv`, `ready_r04_v3.manifest.json`) + 11 documentos/ADRs obrigatórios + 3 model cards; `excluded` = índice e `g7_traceability_v1.json`. `documented_in` lista docs que contêm o prefixo de 8 hex do SHA-256 (política: sem menção = `undocumented`, informativo, não divergência).

**Auditoria:** `python tools/build_g7_traceability_index.py --date 2026-12-18` e `python tools/audit_g7_traceability.py --date 2026-12-18` → `g7_traceability_index_v1.json` (`sha256=374c389239a21e2ce1444282f923470964207b7dfde7f38925e622b4ae831e9d`) e `g7_traceability_v1.json` (`sha256=95b7ebb5c54bf98e692bd35e3e4382ffc2feeea6a076b3b074cf455e2a394925`):

- `status=ok`, **`g7_status=parcial`** (promoção justificada só com G2 final; não alegar completo).
- Checks: `hashes_match=true` (1.430 arquivos = 1.425 JSONs + 5 canônicos), `documented_hashes_match=true`, `required_documents_exist=true`, `model_cards_changelog_present=true` (3 cards), `no_unindexed_json=true`, `no_historical_artifact_altered=true`, `git_checked=true`.
- `divergences`: `missing=[]`, `hash_mismatches=[]`, `documented_or_card_mismatches=[]`, `unindexed_files=[]`.
- `git_state`: `git status --porcelain -- data/` sem modificações rastreadas (`tracked_modified=[]`, `diff_names=[]`); arquivos `??` são evidência nova (Passo 21), não alteração histórica.
- `undocumented_artifacts`: 1.390 (1.383 manifests sem menção em docs + 7 JSONs antigos de validação anteriores ao padrão de citação; os 3 novos do Passo 21 passam a ter `documented_in` com `docs/147`); inventariados, não são divergência.
- Nenhum artefato/JSON histórico foi alterado para passar na auditoria.

---

## 5. Passo 21 — D-T7, R-13/R-09, R-24/R-12 e backlog

**Matriz D-T7 atualizada (Passo 21):**

| Item D-T7 | Status | Evidência |
|---|---|---|
| 10a.1 alvo misturado resolvido | ✅ fechado | `docs/134 §1.0`; testes de alvo |
| 10b decisões P escritas | ✅ fechado | `docs/135` D-T1–D-T41 + §15 + forma de aceite §6 |
| D-T6 / D-T13 exportação versionada | ✅ fechado | `ready_r04_v2/v3` (599 linhas; `29ed02f2…`; manifesto `b4ad7a34…`); drill `7c1bc458…` confirma CSV/manifesto byte-idênticos |
| R-08 / D-T14 | ✅ fechado (não adotar) | `docs/139 §2`, `calibration_r08_v1.json` |
| R-20 / R-21 / R-22 / R-14 | ✅ fechados | `docs/138 §3`, `docs/140 §3` |
| R-24 / D-T24 | ✅ fechado para fonte/estratificação por mapa | `4ae02ab3…`, `fbfc05f7…`, `2afde345…`; D-T31 inalterado |
| G0/G7 model card experimental | ✅ lacuna de card fechada para status experimental (não MRV completo) | 3 cards `model_card_v1` (`84a477ba…`, `05f6dfe7…`, `d74ce9b7…`); audit G7 confirma changelog nos 3 |
| G6/QA | ⚠️ parcial (triagem + sweep de tabelas) | `g6_raster_warn_triage_v1.json` (`be9bfd20…`: 23 esperados/0 anomalias); `qa_table_sweep_v1.json` (`e7062a32…`: 7 tabelas, 6 pass/1 warn, 2 achados com dono/ticket: `G6-TABLE-READY-FAIXA`, `G6-TABLE-READY-DOMINIO`); G6 não fechado |
| G7 rastreabilidade | ⚠️ parcial (auditoria ok) | `g7_traceability_index_v1.json` (1.425 JSONs + 5 canônicos); `g7_traceability_v1.json` `status=ok`; promoção justificada só com G2 final |
| R-06 / G2 real | ⚠️ parcial/bloqueado | `g2_acceptance_current_v1.json` (`c07a49e1…`): blocked/0 elegível/temporal não avaliado; `r06_intake_dryrun_v1.json` (`407ddc7e…`): blocked, v3 não escrito; ledger v2 `ef507376…`; orquestrador + ledger v3 testados em fixture |
| R-13 | ⚠️ parcial (D-T30/D-T27) | `r13_r09_acceptance_protocol_v1.json` (`dbbf022a…`) `blocked_without_real_data`; 0 sítios independentes vs ≥30 |
| R-09 | ⚠️ parcial (D-T30/D-T27) | protocolo 85–95% IC90 por bioma/estrato; sem número de aceitação antes de dados reais |
| D-T17 | ⚠️ ativo | IC90 Maracá 0,333 em biomassa alta |
| R-12 / D-T26 | ⚠️ bloqueado (avaliado) | `fitofisionomia_paired_v1.json` (`c613670c…`) `avaliado_mantido_bloqueado` |
| R-11 | ✅ fechado | `support_min_n_v1`, `reissue_v2` |
| R-10 | ⏸️ adiado | fonte externa + decisão |
| R-17 | ⚠️ diagnóstico sem vencedor | `architecture_benchmark_v1.json`; nenhuma candidata registrada/promovida |
| R-18 / R-19 | ⏸️ backlog P2/P3 | SITS/temporal e embeddings/active learning; dependentes de G2/partições externas |

**Decisão:** retreino **continua adiado**; nenhum `d_t7_acceptance_v1` assinado; promoção impossível sem G2 final (gate R-02 recusa os 11); 0 champion; nenhuma candidata R-17 registrada; R-13/R-09 sem número de aceitação; R-24/D-T24/D-T31 inalterados; futuros retreinos `*_v2`/challengers. Backlog mantido: R-10 (não lenhoso, fonte externa + decisão), R-18 (SITS/temporal), R-19 (embeddings/active learning), R-17 (só após G2/partições externas).

---

## 6. Verificação, artefatos e ledger

**Comandos e saídas:**

- `python -m pytest --junitxml=data/processed/junit_p21_final.xml -q --disable-warnings` → **370 passed, 0 failed, 0 errors, 0 skipped** (`sha256=cedd7014…`).
- `python tools/triage_g6_rasters.py` → `g6_raster_warn_triage_v1.json` (`be9bfd20…`; 23 warn → 23 esperados, 0 anomalias, patterns 16 estruturais/7 faixa externa).
- `python tools/qa_table_sweep.py` → `qa_table_sweep_v1.json` (`e7062a32…`; 7 tabelas, 6 pass/1 warn/0 fail; flags acima_faixa 10, fora_domínio 11; 2 achados com dono/ticket).
- `python tools/r06_intake.py --dry-run --date 2026-12-18` → `r06_intake_dryrun_v1.json` (`407ddc7e…`; blocked, G2 não fecha, v3 não escrito).
- `python tools/build_g7_traceability_index.py --date 2026-12-18` → `g7_traceability_index_v1.json`; `python tools/audit_g7_traceability.py --date 2026-12-18` → `g7_traceability_v1.json` (`status=ok`, `g7_status=parcial`).

**Artefatos novos versionados em `data/reference/validation/`:**

| Arquivo | bytes | SHA-256 |
|---|---:|---|
| `g6_raster_warn_triage_v1.json` | 33.155 | `be9bfd20107119cb671c0b699a11e79a5101290bb8999d819e382078b1ca117e` |
| `qa_table_sweep_v1.json` | 29.319 | `e7062a328b11fdcf098145a4a1a4ed1482be71375b5536d1df3e2a6902445782` |
| `r06_intake_dryrun_v1.json` | 2.996 | `407ddc7e604e94b80e408e35f17be863ccc8d45ee3eb3594b70b4a4451e9be81` |
| `g7_traceability_index_v1.json` | 316.595 | `374c389239a21e2ce1444282f923470964207b7dfde7f38925e622b4ae831e9d` |
| `g7_traceability_v1.json` | 718.687 | `95b7ebb5c54bf98e692bd35e3e4382ffc2feeea6a076b3b074cf455e2a394925` |

**Código/ferramentas novos/alterados:** `src/biomass_model/qa.py` (`triage_raster_sweep`, `qa_table_sweep`, parâmetros opcionais `check_borders`/`duplicate_cols`), `src/biomass_model/validation/r06_intake.py`, `src/biomass_model/audit_g7.py`; `tools/triage_g6_rasters.py`, `tools/qa_table_sweep.py`, `tools/r06_intake.py`, `tools/build_g7_traceability_index.py`, `tools/audit_g7_traceability.py`; testes `tests/test_qa.py`, `tests/test_r06_intake.py`, `tests/test_g7_traceability.py`.

**Preservados:** `g2_acceptance_current_v1.json` (`c07a49e1…`), `registry.json` (`99d8ce3c…`, 11 challengers/0 champion), `reissue_v1/v2` (`bb1f8b47…`/`255f7621…`), `ready_r04_v3` (`29ed02f2…`/manifesto `b4ad7a34…`), 3 model cards (`84a477ba…`/`05f6dfe7…`/`d74ce9b7…`), `r06_block_ledger_v2.json` (`ef507376…`), `qa_raster_sweep_v1.json` (`68095418…`), `reproducibility_drill_v1.json` (`7c1bc458…`), `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`), Produto C v1/v2 (`66bb9d0d…`/`2afde345…`), `r24_*` (`4ae02ab3…`/`fbfc05f7…`), protocolo R-13/R-09 (`dbbf022a…`), `fitofisionomia_paired_v1.json` (`c613670c…`), bundles/mapas/rasters históricos.

**Ledger `data/`:** 5 artefatos novos em `data/reference/validation/` (tabela acima) versionados; workdirs/logs/junit em `data/processed/` ignorados; `data/` rastreado limpo após commit (somente novos, sem alterar histórico). `docs/130` (baseline 370, linha G6/G7/R-06) e `HANDOFF.md` (seção Passo 21) atualizados.
