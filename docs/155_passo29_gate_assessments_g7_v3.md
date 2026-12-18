# 155 — Passo 29: assessores G0/G1/G3/G4/G5/G7, índice/auditoria G7 v3 e reconciliação

**Data:** 2026-12-18 · **Base:** commit `989eb45` · **Natureza:** assessments versionados read-only + índice/auditoria G7 v3 (pós-commit); nenhum retreino/promoção; `data/` histórico somente leitura; novos artefatos em `data/reference/validation/`.

**Decisões (`docs/135 §18`):** D-T51 (padrão de assess por portão, fail-closed), D-T52 (critério de fechamento G1) e D-T7-passo29. Verificação: IDs/seções `§10`–`§18` únicos; `D-T50`/`D-T53`/`D-T54` registradas antes do código correspondente.

---

## 1. Assessores — implementação e testes

- `src/biomass_model/assess_gates.py`: `build_gate_assessment` (status ∈ `{fechado, fechado_com_excecoes, parcial, blocked}`; blockers exigem `blocker`+`owner`; exceptions exigem `ticket`+`owner`; evidence com `ref`/`sha256`; status fechado com blocker é **rebaixado para parcial** — fail-closed; status inválido/blocker sem dono/exception sem ticket/`sha256` inválido → `ValueError`) + assessores `assess_g0`, `assess_g1`, `assess_g3`, `assess_g4`, `assess_g5`, `assess_g7`.
- `tools/build_gate_assessments.py`: lê artefatos versionados read-only, calcula hashes e grava os 6 assessments (nada histórico alterado). `python tools/build_gate_assessments.py --date 2026-12-18 --tests-passed 388 --junit-sha256 6ff7c761fd827d68e4fd7c545eb02992e1b4c97a792051b0f34943ee5d073933 --min-required-tests 379`.
- Teste `tests/test_gate_assessments.py` (2 passed): negativos do builder (status inválido, blocker sem dono, exception sem ticket/owner, evidence sha inválido, fechado com blocker → parcial) e agregação por assessor (G0–G7 incluindo G1/G5 válidos vs inválidos, G3/G4 reais parciais, G7 parcial sem G2/auditoria externa e fechado quando ambos presentes).

## 2. Assessments versionados (estado atual, 2026-12-18)

| Portão | Arquivo | bytes | SHA-256 | Status | Bloqueios / exceções |
|---|---|---:|---|---|---|
| G0 | `g0_assessment_v1.json` | 3.161 | `28007fb848059a7b0d0629c40787887aa86176c7afeeef63770fc4d8540ad9be` | `parcial` | 1 blocker (dono produto+ciência): cards experimentais; MRV exige G2/G3/G4 e cards de novas versões; 3 cards `experimental=true/champion=false/mrv_ready=false`, changelog/limitações presentes |
| G1 | `g1_assessment_v1.json` | 2.700 | `5f6bd5a6e41fe38131615c1921ff268a00844b4f968bc2f2f1dda2bc2d4d2bea` | **`fechado_com_excecoes`** (D-T52) | 0 blockers; 2 exceções = `G6-TABLE-READY-FAIXA` (10) e `G6-TABLE-READY-DOMINIO` (11), dono `ciencia/dados` (ready.csv legado lenhoso intocado); checks: export `ready_r04_v3.csv` 599 linhas `29ed02f2…` + manifesto `b4ad7a34…`, metadados/licenças reais, plausibilidade `n_flagged=0` e `agb_total` em [0.1, 500] (obs. min 2,119 / max 458,208), `tree_source_v1` + `record_hash_stable`, G6 fechado com exceções |
| G3 | `g3_assessment_v1.json` | 2.152 | `cc2354fff93e87d2814906409d848c230f3cb888826b2293ad24f8e369a3ef56` | `parcial` | 2 blockers (ciência/modelagem): D-T17 ativo (IC90 Maracá 0,333 em biomassa alta) e aceite R-09/R-13 bloqueado (dossiê `f7c3562c…` `blocked_without_real_data`); conformal OOF `2a49309c…` presente (n=599, cv_plus 0,9015) |
| G4 | `g4_assessment_v1.json` | 2.620 | `fa6ef95963270c41eabcf3cfec9079bc29680416bcf308b4acca1fc7edccf285` | `parcial` | 2 blockers (geoespacial/ciência): AOA apenas sinaliza (sem taxa de erro calibrada/validação independente) e 13/24 classes sem suporte no treino (declaradas `sem_calculo`); checks ok: domínio canônico 24 classes/reissue_v2 fail-closed, `support_min_n_v1` (n≥3), IBGE 2 templates `4ae02ab3…`/`fbfc05f7…` + `fitofisionomia_source=ibge_raster` |
| G5 | `g5_assessment_v1.json` | 2.803 | `6d558f44bf232555c278dd35c31b395532b418a73b41694c0f797f51d1c14c6c` | **`fechado_com_excecoes`** (D-T50) | 0 blockers; 1 exceção `G5-JOBLIB-BLOB-NAO-DETERMINISTICO` (dono `engenharia/QA`; `.joblib` 0/11 byte-idênticos); checks: lock `374e369f…` `ok` (0 divergências), `record_hash` `910a5d91…` estável, alvos determinísticos/contratos 11/11/relatório exceto joblib ok, suíte `388 passed` (`6ff7c761…`) |
| G7 | `g7_assessment_v1.json` | 2.661 | `4f9327090a67138aeff6ef9e4b37027cf67a886da098751e5ba3e8e130c807be` | `parcial` | 2 blockers (dono produto+ciência): G7 parcial (promoção/auditoria justificada só com G2 final, G2 blocked) e auditoria externa independente pendente; índice/auditoria v2 `d2b56396…`/`3c1ae53e…` `ok`/`parcial`, 3 cards com changelog |

**G2 e G6 (artefatos próprios, inalterados):** G2 `g2_acceptance_current_v1.json` `c07a49e1…` `blocked` (`n_eligible=0`, 0/30 por bioma, `temporal_not_evaluated`); G6 `g6_assessment_v1.json` `f09b71ba…` `fechado_com_excecoes_conhecidas` (D-T46, 2 exceções legadas). **Nenhum portão é declarado completo para MRV**; produto experimental, 0 champion; retreino/promoção adiados (D-T7-passo29).

## 3. Índice e auditoria G7 v3 (pós-commit)

- `tools/build_g7_traceability_index.py --version 3` estende o builder para `g7_traceability_index_v3` (legado/frozen 1.390 mantido; exclui índices/relatórios v1–v3 para evitar auto-referência; inclui todos os artefatos novos do lote: `g6_assessment_v1.json`, `r13_r09_dossier_v1.json`, `environment_lock_v1.json` como canônico, `reproducibility_drill_v2.json`, `r06_status_v1.json`, `r06_contact_packets_v2.json`, `backlog_feasibility_v1.json`, os 6 assessments e `docs/149`–`docs/158` como documentos obrigatórios).
- `src/biomass_model/audit_g7.py` aceita índice v3 e emite `schema_version=g7_traceability_v3`; mesma política de legado/frozen, sem hashes de docs no relatório (evita ciclo) e `git_state` pós-commit limpo.
- **Saída versionada:** `g7_traceability_index_v3.json` (`sha256=317e10e5c7a3ce578bb031e8836bd77f3f8cb019369a66bad5eaf5128e93825a`, 483.990 bytes; `n_artifacts=1.439`, `n_legacy_artifacts=1.390`, `n_canonical=6` inclui `environment_lock_v1`, `n_documented=49`, `n_required_documents=23`) e `g7_traceability_v3.json` (`sha256=1929f81b30d3e3c7565815f3f87549bc2e30d30cdef2faaaeda210c1cfc1be73` pós-commit, 881.328 bytes; pré-commit era `f7937f72…`), auditoria reexecutada pós-commit com `git_state.tracked_modified=[]`, `diff_names=[]`, `untracked_new_files=[]`.
- Resultado: `status=ok`, **`g7_status=parcial`**, `schema_version=g7_traceability_v3`, `n_files_checked=1.445` (1.439 JSONs/canônicos + 6 canonical? 1439 artifacts + 6 canonical = 1445), `n_legacy_checked=1.390`, `hashes_match=true`, `legacy_hashes_match=true`, `documented_hashes_match=true`, `required_documents_exist=true`, `model_cards_changelog_present=true`, `no_unindexed_json=true`, `no_historical_artifact_altered=true`, `n_missing=0`, `n_hash_mismatches=0`, `n_documented_mismatches=0`, `n_unindexed_files=0`, `undocumented_artifacts=[]`, `legacy_undocumented_count=1.390` (legado congelado, não divergência). G7 permanece **parcial** (promoção justificada só com G2 final; auditoria externa pendente).

## 4. Reconciliação do roadmap e mudanças de status

- `docs/130`: baseline atualizada para **388 passed** (`junit_lote28_32_final.xml`, `6ff7c761…`); cabeçalho após lote 28–32; linhas R-06/R-13/G0/G1/G3/G4/G5/G6/G7/assess atualizadas: **G1** e **G5** passam a `fechado_com_excecoes` (exceções documentadas D-T52/D-T50), **G6** `fechado_com_excecoes_conhecidas` (D-T46), **G0/G3/G4/G7** seguem parciais, **G2** blocked; nenhum completo para MRV.
- Adendo em `docs/149` registra a revisão de G1/G5 após Passos 28–29 (D-T50/D-T52), com hashes do lock, drill v2 e assessments.
- `docs/154` (Passo 28), `docs/155` (este), `docs/156` (Passo 32), `docs/157` (Passo 30), `docs/158` (Passo 31 bloqueado) com comandos/saídas/hashes.

## 5. Verificação

- `python -m pytest tests/test_gate_assessments.py -q --disable-warnings` → **2 passed**; suíte completa **388 passed** (`junit_lote28_32_final.xml`, `sha256=6ff7c761fd827d68e4fd7c545eb02992e1b4c97a792051b0f34943ee5d073933`).
- Artefatos preservados: `g2_acceptance_current_v1.json` (`c07a49e1…`), `registry.json` (`99d8ce3c…`, 11 challengers/0 champion), `g6_assessment_v1.json` (`f09b71ba…`), `r13_r09_dossier_v1.json` (`f7c3562c…`), `g7_traceability_index_v2.json` (`d2b56396…`), `g7_traceability_v2.json` (`3c1ae53e…`), model cards, Produto C, `r24_*`, mapas/rasters/tabelas/bundles históricos.
- **G7 v3 pós-commit/idempotência:** `g7_traceability_v3.json` (`1929f81b30d3e3c7565815f3f87549bc2e30d30cdef2faaaeda210c1cfc1be73`, 881.328 B): `schema_version=g7_traceability_v3`, `status=ok`, `g7_status=parcial`, `git_state` limpo (`tracked_modified=[]`, `diff_names=[]`, `untracked_new_files=[]`), `n_files_checked=1.445`/`n_legacy_checked=1.390`; reexecução pós-commit reproduz o mesmo SHA-256 sem alterar `git status`.
