# 184 — Passo 56: drill de reprodutibilidade de rebuild em tmp (D-T75)

**Data:** 2026-12-18 · **Base:** commit `9039626` · **Natureza:** rebuild em temp `rebuild_*` comparado por SHA-256 aos versionados; nenhum arquivo de `data/reference/` sobrescrito; decisão D-T75 em `docs/135 §22` antes do código.

---

## 1. Implementação e resultado

- `src/biomass_model/rebuild_drill.py` + `tools/rebuild_drill.py` → `data/reference/validation/rebuild_drill_v1.json` (`sha256=294e0825f40bc282a0773df874c4643932681dc60c1a48359e2416fcdca53622`, 10.481 B).
- **Resultado por artefato:** 13 artefatos = **4 identical**, **8 divergent**, **1 not_available**; `status=divergent` (registrado honestamente; tool exit 1 sinaliza drift); `preserved` ledger `ef507376…`/G2 `c07a49e1…`/registry `99d8ce3c…` inalterados; `versioned_artifacts_unchanged=true`; temp `rebuild_*` removido.
  - **Identical (4):** `open_decisions_v2.json` (`4e322311…`), `gate_closure_gaps_v1.json` (`7fbf3a21…`), `data_integrity_monitor_v1.json` (`ddc022e1…`), `dataset_card_ready_r04_v3_v1.json` (`ef8d18f4…`).
  - **Divergent (8):** `g0/g1/g3/g4/g5/g6/g7_assessment_v3` (ex.: g0 `5b49e03f…` → rebuilt `fd85e834…`; g7 `8a184ce6…` → `26aadeb4…`) e `master_traceability_index_v3` (`6e178a20…` → `2cfae9ee…`) — motivo: fontes de evidência internas evoluíram após o commit dos assessments v3/índice v3 (`tools/ci_local.py`, `ci_policy.py`, `build_master_index.py`, `build_g7_traceability_index.py`, `docs/169`); `hash_diff` registrado e **artefatos históricos não sobrescritos** (snapshots históricos; próximo ciclo deve gerar nova versão).
  - **Not available (1):** `ready_r04_v3.csv` — `rebuild_not_available`: os 30 CSVs históricos congelados são exports por modelo (targets/features), não insumo canônico de observações; não há pipeline encapsulado que regenere o CSV byte-a-byte (D-T13 documenta congelamento); não foi fingido.
- **Segurança:** toda escrita no temp passa por `assert_rebuild_target` (recusa fora do temp `rebuild_`); testes/guardas não alteram versionados; ledger real/G2/registry byte-idênticos.
- **Testes:** `tests/test_rebuild_drill.py` (2 passed): drill em tmp com 4 identical/8 divergent com `hash_diff`/1 not_available, preserved/versioned unchanged, temp limpo; `compare_rebuilt_file` detecta artefato divergente com diff de hash; `assert_rebuild_target` recusa escrita em `data/reference/`.
