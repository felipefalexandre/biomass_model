# 168 — Passo 42: pré-validador read-only de coordenadas/dados pós-M1 (D-T63)

**Data:** 2026-12-18 · **Base:** commit `864505f` · **Natureza:** pré-validador fail-closed que prepara M1 sem executá-lo; nunca grava ledger nem ingere dados; nenhum `g2_closed=true`; decisão D-T63 em `docs/135 §20` antes do código.

---

## 1. Implementação

- `src/biomass_model/validation/coordinates_preflight.py`: `run_preflight`/`validate_records` checam por registro: coordenadas presentes e dentro da caixa envolvente da Amazônia Legal registrada em D-T63 (lat `[-18.5, 5.5]`, lon `[-74.5, -43.0]`), área `>= 0.25 ha`, ano `> 2017` (`>=2018`), H e WD presentes (`height_m`, `wd_g_cm3` > 0), SHA-256 de cada arquivo bruto e `real_data_confirmed` somente via flag explícita `--real-data-confirmed`. `ready_for_intake=true|false` com falhas fail-closed; `fixture_mode=true` nunca fica ready; campos `no_ledger_written=true`, `ingests=false`, `g2_closed=false`.
- `tools/coords_preflight.py`: lê lote JSON read-only, emite `data/reference/validation/coords_preflight_v1.json`; com dado real executar somente no Passo 47 (M1).
- **Execução versionada com fixture declarada:** `python tools/coords_preflight.py --input tests/fixtures/coords_preflight_invalid_fixture.json --fixture --date 2026-12-18` → `coords_preflight_v1.json` (`sha256=6ad43c56c2669d8be304e6ffcacbb04d9c7b935be73c9e47e9939abafa25faf3`, 3.645 bytes): `fixture_mode=true`, `real_data_confirmed=false`, `ready_for_intake=false`, falhas `missing_coordinates`, `coordinates_out_of_bounds`, `area_below_min_ha`, `year_not_post_2017`, `height_missing_or_invalid`, `wd_missing_or_invalid`, `fixture_mode_not_real_data`, `real_data_not_confirmed`; `no_ledger_written=true`, `ingests=false`, `g2_closed=false`.
- **Testes:** `tests/test_coords_preflight.py` (3 passed): relatório versionado; fixture inválida com flag → `false` e motivos; fixture válida com flag explícita → `true` sem `g2_closed`/ingestão, sem flag → `false`; arquivo bruto ausente → `false`; `fixture_mode` → `false`.
- **Limitações:** faixa é plausibilidade geográfica, não valida bioma/limite oficial; H/WD ausentes são fail-closed (D-T25); nenhum dado real foi recebido (M1 pendente); nenhum ledger novo; 0 champion.
