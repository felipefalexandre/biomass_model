# 159 — Passo 33: guardas de processo automatizadas (D-T55)

**Data:** 2026-12-18 · **Base:** commit `d718cde` · **Natureza:** testes de regressão do processo (read-only); nenhum artefato histórico alterado; decisão D-T55 registrada em `docs/135 §19` antes do código.

---

## 1. Implementação

- `src/biomass_model/process_guards.py`:
  - `check_docs135_uniqueness(text)` — unicidade de IDs `D-T*` (linhas de tabela) e de seções `§10`–`§19` em `docs/135`;
  - `check_baseline_consistency(docs130_text, junit_path)` — nº de passed/failed/errors/skipped de `docs/130` deve ser igual ao do último `data/processed/junit_*.xml` e o nome do arquivo deve ser citado;
  - `check_g7_coverage(root, index_path)` — todo JSON em `data/reference/` e `data/manifests/` deve estar no índice G7 mais recente (artefato/canônico/legado ou excluído);
  - `check_documented_hashes(root, min_doc_num=140)` — todo sha256 completo citado em `docs/140+` próximo a arquivo de `data/reference/`/`data/manifests/` confere com o arquivo.
- `tests/test_process_guards.py` (4 testes): guarda positiva no repo + fixtures temporárias negativas (ID/seção duplicada; baseline divergente; JSON novo fora do índice; hash adulterado; docs <140 ignorados).

## 2. Divergências encontradas e correções (guarda não relaxada)

1. **Cobertura G7 (real):** a guarda detectou **55 JSONs** versionados em `data/reference/` fora do índice v3 (`audit/`, `benchmark/`, `feature_store/`, `inventory/`, `local_model/`, `model_registry/metrics/`, `structure/` etc.). Correção: `tools/build_g7_traceability_index.py` v4 (Passo 37) passa a varrer `data/reference/**/*.json` recursivamente e marca os JSONs legados fora de `validation/` como `legacy=true/frozen=true` (`legacy_reference_<dir>`), sem alterar conteúdo; o índice v4 os inclui e a guarda passa (coverage=0). Nenhum artefato foi mudado para “passar”.
2. **Hashes em docs (parser):** a primeira versão da guarda associava hashes a arquivos de linhas vizinhas (17 falsos positivos; ex.: hash de `.gpkg`/`.txt`/junit associado a JSON na linha seguinte). Parser corrigido para: linha de tabela → arquivos da própria linha; prosa → token de arquivo imediatamente próximo do hash na mesma linha; hash sem arquivo de artefato próximo é ignorado. A verificação de hash continua estrita (fixture com hash errado falha). Com o parser corrigido: **0 divergências reais** em `docs/140+`.
3. **Unicidade `docs/135`:** IDs `D-T24`–`D-T60` e seções `§10`–`§19` únicos (1 linha cada).
4. **Baseline:** ao final do lote, `docs/130` atualizado para o junit mais recente (`junit_lote33_39_final.xml`), consistente com a guarda.

## 3. Verificação

- `python -m pytest tests/test_process_guards.py -q --disable-warnings` → **4 passed** (após G7 v4; cobertura 0; hashes documentados 0 divergências).
- `docs/130` reconciliação do lote em `docs/165`; nenhum dado/artefato histórico modificado; guardas permanecem no teste de regressão.
