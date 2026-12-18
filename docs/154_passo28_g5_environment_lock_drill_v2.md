# 154 — Passo 28: G5 — trava de ambiente, checker e drill v2 (D-T50)

**Data:** 2026-12-18 · **Base:** commit `989eb45` · **Natureza:** reprodutibilidade G5 (lock/checker/drill); nenhum retreino/promoção; `data/` histórico somente leitura; novos artefatos versionados `data/reference/environment_lock_v1.json` e `data/reference/validation/reproducibility_drill_v2.json`.

**Decisões (`docs/135 §18`):** D-T50 (política G5 — opção (a) hash lógico/autoritativo + trava de ambiente; `.joblib` não byte-reprodutível como exceção documentada) e D-T7-passo28. Verificação: IDs/seções `§10`–`§18` únicos.

---

## 1. D-T50 — política para o `.joblib` não determinístico

**Adotada a opção (a):** o **hash lógico/autoritativo** (`reproducibility.record_hash` + hashes de dados/features + versões de ambiente) e a **trava de ambiente** (lock) são a referência de reprodutibilidade; **não se promete determinismo byte-a-byte de blobs `.joblib`**. A opção (b) (dump determinístico/versões pinadas) não foi adotada nesta rodada. Evidência do drill anterior (`reproducibility_drill_v1.json` `7c1bc458…`): contratos JSON 11/11, `ready_r04_v3.csv`/manifesto e 3 model cards byte-idênticos; `.joblib` 0/11 byte-idênticos (joblib/sklearn). A exceção fica registrada com dono `engenharia/QA` e ticket `G5-JOBLIB-BLOB-NAO-DETERMINISTICO`.

### 1.1 Lock de ambiente — `data/reference/environment_lock_v1.json`

- Implementação: `src/biomass_model/environment_lock.py` (`build_environment_lock`, `check_environment_lock`); `tools/build_environment_lock.py` e `tools/check_environment_lock.py`.
- Gerado a partir de `biomass_model.reproducibility.environment_versions()`: `python tools/build_environment_lock.py --date 2026-12-18` → `data/reference/environment_lock_v1.json` (`sha256=374e369f69c11455b6055842d689de523d97f5a76c886177bd1cfee931b79a15`, 930 bytes):
  - `python=3.12.10`, `platform=Windows-11-10.0.26200-SP0`, pacotes `numpy=2.5.5`, `pandas=3.1.1`, `scikit-learn=1.9.1`, `rasterio=1.5.2`, `scipy=1.18.1`, `joblib=1.6.0`; `policy.blob_joblib_byte_reproducible=false`.
- Checker: `python tools/check_environment_lock.py --lock data/reference/environment_lock_v1.json --date 2026-12-18` → `status=ok`, `n_divergences=0`, `divergences=[]` (runtime idêntico ao lock; hash do lock registrado no relatório).
- Teste `tests/test_environment_lock.py` (2 passed): lock íntegro → `ok` (sem mutar lock); lock adulterado (python/platform/numpy/scikit-learn) → `drift` com 4 divergências `{field, expected, actual}`.

### 1.2 Drill v2 — `reproducibility_drill_v2.json`

- `tools/reproducibility_drill.py` atualizado (D-T50): mesma regeneração em `data/processed/reproducibility_drill/work` (ignorado; nada histórico sobrescrito), acrescentando: checagem do lock de ambiente; `record_hash` estável; hash por artefato com blobs `.joblib` reportados como `not_byte_reproducible` com motivo.
- Comando: `python tools/reproducibility_drill.py` → `data/reference/validation/reproducibility_drill_v2.json` (`sha256=1ef90134efce812a86a439219a142b0bd2896f75022848d8dd9277bd684bf70c`, 16.989 bytes; `reproducibility_drill_v1.json` `7c1bc458…` preservado):
  - `matches`: `reissue_v2_report_raw=false` (difere só em `reissued_bundle.sha256`; `reissue_v2_report_matches_except_joblib_hashes=true`), `ready_r04_v3_csv=true`, `ready_r04_v3_manifest=true`, 3 model cards=true; `all_contracts_match=true` (11/11); `n_bundles_byte_identical=0/11`.
  - `environment_lock`: `status=ok`, `n_divergences=0`, lock `sha256=374e369f…`; `record_hash_stability`: `record_hash=910a5d919507edcbb757ddbe26bbcc383c172cf2016287c958596d7768a0ab6d`, `stable=true`, `data_sha256_matches_expected=true`, `features_sha256` canônico, `environment_matches_lock=true`.
  - `artifact_hash_report`: contratos `deterministic` 11/11; `ready_r04_v3.csv`/manifesto/3 cards `deterministic`; `reissue_v2_report_raw` `not_byte_reproducible` (só hashes `.joblib`; `matches_except_joblib_hashes=true`); `joblib_bundles` `not_byte_reproducible` (`ticket=G5-JOBLIB-BLOB-NAO-DETERMINISTICO`, `owner=engenharia/QA`, 0/11 byte-idênticos).
  - `g5_policy_checks`: todos `true` (`environment_lock_ok`, `record_hash_stable`, `record_data_hash_matches`, `fixed_timestamp_targets_match`, `contracts_match`, `report_matches_except_joblib`, `joblib_blob_exception_documented`); `g5_policy_ok=true`.

---

## 2. G5 — status honesto com exceção documentada

Conforme D-T50 e critério do Passo 28 (“G5 permanece parcial ou fecha com exceção documentada”), **G5 passa a `fechado_com_excecoes`** no assessor do Passo 29 (`g5_assessment_v1.json` (`6d558f44…`: status `fechado_com_excecoes`, 0 blockers, 1 exceção `G5-JOBLIB-BLOB-NAO-DETERMINISTICO`, checks `lock_ok`, `record_hash_stable`, `fixed_targets_match`, `contracts_match`, `joblib_exception_documented`, `tests_green` todos true). Justificativa: commit + suíte verde (388 passed, `junit_lote28_32_final.xml` `6ff7c761…`) + manifestos/hashes + lock + `record_hash` estável + drill v2; única exceção documentada é o blob `.joblib` não byte-reprodutível. Qualquer drift de ambiente, `record_hash` instável, alvo determinístico divergente ou suíte não verde **reverte para `parcial`** (fail-closed, testado). Registro também no adendo de `docs/149` e em `docs/155`.

---

## 3. Verificação e preservados

- `python -m pytest tests/test_environment_lock.py -q --disable-warnings` → **2 passed**; drill v2 executado com returncodes 0 (reissue_v2/ready_r04_v3/model_cards).
- Preservados: `reproducibility_drill_v1.json` (`7c1bc458…`), `registry.json` (`99d8ce3c…`, 11 challengers/0 champion), `g2_acceptance_current_v1.json` (`c07a49e1…`), `ready_r04_v3.csv` (`29ed02f2…`), manifesto (`b4ad7a34…`), bundles/mapas/rasters históricos; workdir do drill ignorado. Nenhum artefato histórico alterado; nenhum retreino/promoção.
