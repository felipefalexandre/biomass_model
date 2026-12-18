# 179 — Passo 52: monitor de integridade/deriva de dados (D-T72)

**Data:** 2026-12-18 · **Base:** commit `d1c6d05` · **Natureza:** monitor read-only; nenhum dado alterado; decisão D-T72 em `docs/135 §21`.

---

## 1. Implementação e resultado

- `src/biomass_model/integrity_monitor.py` + `tools/integrity_monitor.py` → `data/reference/validation/data_integrity_monitor_v1.json` (`sha256=ddc022e158e73879853f95843780b90a52270fbb9bdfa94a007d6c907d99c486`, 8.429 B; `status=ok`, `state_fingerprint=07a14454…`, 0 divergências).
- **Checks:** `ready_csv_hash` (`29ed02f2…`), `manifest_hash` (`b4ad7a34…`), `dataset_card_hash` (`ef8d18f4…`), `card_counts_match` (599×142, 590 IFN_SFB + 9 MARACA_PPBIO, contagens/faixas do card contra CSV), `manifest_output_matches_csv`, `reference_vs_master_v2` (todos os artefatos `data/reference/` referenciados pelo índice mestre v2 `f4a7e0a0…` com hashes conferidos), `product_rasters` (4 rasters de produto com hashes fixados: `par2018_agb_5km_30m_degrad.tif`, `par2018_agb_map.tif`, `par2018_ibge_legenda2` 5 km/map42) e `registry_ok` (`99d8ce3c…`, 11 challengers/0 champion).
- **No-change:** `run_integrity_monitor` compara `state_fingerprint` + status; mesmo estado → `no_change_no_new_status` e não regrava o JSON (espelho D-T53). `--check-only` nunca escreve.
- **Integração CI opcional:** `tools/ci_policy.py` + `tools/ci_local.py` aceitam `--with-integrity` (stage extra `integrity_monitor` com `--check-only`); os 7 stages default existentes permanecem inalterados.
- **Testes:** `tests/test_integrity_monitor.py` (3 passed): relatório atual ok e fingerprint confere; fixture íntegra ok + no_change não regrava; artefato adulterado → drift com hashes divergentes (`reference_vs_master_v2`); raster adulterado → drift (`product_rasters`); plano default com 7 stages intacto e opcional com 8 stages sem escrita/rede/push.

## 2. Limitações

- Monitor read-only; não corrige drift, não altera dados/registry/rasters; drift exige ação humana/dono; não avalia acurácia/validação; G2 blocked; D-T17 ativo; 0 champion.
