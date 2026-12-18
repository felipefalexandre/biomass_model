# 186 — Passo 58: viabilidade local profunda R-18/R-19 (D-T77)

**Data:** 2026-12-18 · **Base:** commit `9039626` · **Natureza:** probe offline read-only, sem download/conta/treino; decisão D-T77 em `docs/135 §22`.

---

## 1. Implementação e resultado

- `src/biomass_model/backlog_feasibility_deep.py` + `tools/backlog_feasibility_deep.py` → `data/reference/validation/backlog_feasibility_v2.json` (`sha256=e44a624d64ee7a556e6128b1ccd8b02a0769215c22b672df765934b371f96a22`, 5.720 B); `backlog_feasibility_v1.json` (`363e352c…`) preservado.
- **Probe local (sem rede):** `R` available (path), `Rscript` available (path); `sits_package` **absent** (comando `Rscript -e "cat(requireNamespace('sits', quietly=TRUE))"` → `FALSE`); `cube_credentials_config` **absent** (apenas nomes de env/chaves e existência de caminhos de config MapBiomas/SITS; valores nunca lidos); `cubes_accessible_without_account` **unknown** (não testável offline, nunca ok por padrão); `embedding_torch`, `embedding_transformers`, `embedding_sentence_transformers` **absent**.
- **Itens:** `R-18` blocked (sits absent, cubos unknown, R-06/G2/M2 e decisão do dono pendentes) e `R-19` blocked (embeddings ausentes, partições externas unknown, R-06/G2/M2 e decisão pendentes); `pilot_allowed=false`, `pilot_executed=false`, `dependencies_met=false`; `any_ok_claimed=false`; `no_network_used=true`, `no_download_executed=true`, `no_training_executed=true`, `registry_changed=false`.
- **open_decisions:** classes de R-18/R-19 permanecem `external` (nenhuma mudança de fato: continuam bloqueados); `open_decisions_v3` **não criado** (registrado em `open_decisions_v3_created=false`); `open_decisions_v2` `4e322311…` preservado. CVE-SCAN permanece externo.
- **Testes:** `tests/test_backlog_feasibility_deep.py` (2 passed): relatório atual blocked/validator ok/v1 preservado/available sempre com `evidence_commands`; probe ausente → absent/unknown e sits sem Rscript → unknown; fixture `available` sem comando de evidência → falha; item não blocked/pilot_allowed=true → falha.
