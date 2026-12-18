# 156 — Passo 32: Backlog R-18/R-19/R-10 — viabilidade read-only e plano de piloto (D-T54)

**Data:** 2026-12-18 · **Base:** commit `989eb45` · **Natureza:** apenas verificação de viabilidade read-only e plano de piloto; **nenhum download de cubo, nenhum treino, nenhum registro no registry**, nenhum dado externo acessado; `data/` histórico somente leitura; novo artefato versionado `data/reference/validation/backlog_feasibility_v1.json`.

**Decisões (`docs/135 §18`):** D-T54 (R-18/R-19/R-10 permanecem exploratórios/bloqueados; viabilidade read-only; gates de piloto; nunca `ok` por padrão) e D-T7-passo32. Verificação: IDs/seções `§10`–`§18` únicos.

---

## 1. Verificação e resultado — `backlog_feasibility_v1.json`

- Implementação: `src/biomass_model/backlog_feasibility.py` (`probe_environment_readonly` offline; `assess_backlog_feasibility`) + `tools/explore_backlog_feasibility.py`. Sonda **offline** (pacotes Python via `find_spec`, executável `Rscript` e `requireNamespace('sits')` local; `cubes_accessible_without_account="unknown"`; sem rede/credenciais/download).
- Comando: `python tools/explore_backlog_feasibility.py --date 2026-12-18` → `data/reference/validation/backlog_feasibility_v1.json` (`sha256=363e352c447fead8149136eca79fcff2cba5f3890fd4e1f9c1d7ec645ee6bc32`, 6.079 bytes):
  - `status=blocked`; `dependencies`: `g2_closed=false` (`g2_acceptance_current_v1.json` `c07a49e1…`), `owner_decision_registered=false`, `met=false`.
  - `environment_probe`: `checked_offline_only=true`, `network_not_used=true`, `credentials_not_read=true`; `sits_python_available=false`; `rscript_available=true` mas `r_sits_available=false`; `torch_available=false`, `tensorflow_available=false`, `sklearn_available=true`; `embedding_packages_available=false`; `cubes_accessible_without_account="unknown"`.
  - **R-18 (SITS/temporal):** `status=blocked`; viability `sits_runtime=absent`, `cubes_accessible_without_account=unknown`; dependências R-06/G2 (M2) e decisão do dono não satisfeitas; `pilot_allowed=false`.
  - **R-19 (embeddings/active learning):** `status=blocked`; viability `embedding_packages=absent`, `external_partitions=unknown`, `torch/tensorflow=absent`, `sklearn=available`; dependências M2/decisão/partições externas; `pilot_allowed=false`.
  - **R-10 (não lenhoso):** `status=blocked_external_decision`; viability `external_herbaceous_source=unknown`; depende de fonte externa + decisão; `pilot_allowed=false`.
  - `summary`: `n_items=3`, `any_ok_claimed=false`, `any_pilot_allowed=false` (nenhum item `ok` por padrão; viabilidade ausente é `unknown`); `no_external_data_downloaded=true`, `no_training_executed=true`, `registry_changed=false`.
  - `pilot_plan`: `executed=false`; gates versionados: (1) paridade amostra×cubo (mesma timeline/resolução/CRS), (2) sem vazamento temporal (janela anual só com dados até o ano de referência), (3) baseline pareado (mesmo split/seed/features/baseline), (4) decisão registrada em `docs/135` antes de qualquer execução, (5) avaliação em blocos espaciais/validação externa antes de promover; nenhum piloto permitido hoje.

## 2. Testes

- `tests/test_backlog_feasibility.py` (2 passed): sonda ausente/negativa → R-18/R-19 `blocked`, R-10 `blocked_external_decision`, `unknown` nunca vira `ok`, `pilot_allowed=false`; sonda com SITS/torch/cubos disponíveis mas sem M2/decisão → permanece `blocked`; mesmo com M2+decisão simulados, R-18/R-10 ficam `viable_pending_owner_go`, R-19 segue `blocked` (partições externas `unknown`), nenhum `ok`, `pilot_plan.executed=false`.
- `python -m pytest tests/test_backlog_feasibility.py -q --disable-warnings` → **2 passed**.

## 3. Preservados / limites

- Nenhum dado externo baixado; nenhum treino; nenhum registro no registry (`99d8ce3c…`, 11 challengers/0 champion); nenhum artefato de modelo/histórico alterado.
- R-18/R-19/R-10 permanecem **não executados** (backlog com motivo): dependem de M2/G2, decisão do dono, e para R-18 SITS/cubos acessíveis; para R-19 partições externas/pacotes; para R-10 fonte externa de herbáceo. Piloto só após gates e decisão registrada.
