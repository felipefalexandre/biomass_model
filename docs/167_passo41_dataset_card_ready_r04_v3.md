# 167 — Passo 41: dataset card experimental de `ready_r04_v3` (D-T62)

**Data:** 2026-12-18 · **Base:** commit `864505f` · **Natureza:** card de dataset experimental (não de produto MRV), gerado read-only; nenhum dado alterado; decisão D-T62 em `docs/135 §20` antes do código.

---

## 1. Implementação e execução

- `src/biomass_model/dataset_card.py`: `build_dataset_card` lê `data/processed/feature_store/biome/ready_r04_v3.csv` e `data/reference/validation/ready_r04_v3.manifest.json` (read-only) e calcula SHA-256; `verify_dataset_card` confere SHA-256 exatos do CSV e do manifesto, linhas/colunas, coerência com `manifest.output` e declarações `experimental=true`, `champion=false`, `mrv_ready=false`, `g2_closed=false`.
- `tools/build_dataset_card.py`: gera `data/reference/dataset_card_ready_r04_v3_v1.json` e suporta `--verify` (status ok/divergente; exit 1 se falhar).
- **Comando:** `python tools/build_dataset_card.py --date 2026-12-18` → `data/reference/dataset_card_ready_r04_v3_v1.json` (`sha256=ef8d18f46dd90d28b522257b743c8654c2419c00bfd686f06d3516665ea149c2`, 12.552 bytes).
- **Teste:** `tests/test_dataset_card.py` (2 passed): card atual verifica contra hashes reais; fixture com CSV adulterado → falha de hash/divergência com manifesto; fixture com manifesto adulterado → falha.

## 2. Conteúdo declarado no card

- **Escopo experimental:** 599 linhas × 142 colunas; alvo `agb_total_mg_ha`; fontes 590 `IFN_SFB` + 9 `MARACA_PPBIO`; biomas 364 Cerrado / 235 Amazônia; **não é produto MRV**.
- **Arquivos citados:** CSV (`29ed02f2…`, 1.073.077 bytes, 599 linhas, 142 colunas) e manifesto (`b4ad7a34…`); `verify_dataset_card` falha se qualquer hash divergir.
- **Origem:** 30 CSVs históricos congelados (D-T6/D-T13), política e `population_decision_d_t13` do manifesto; `ready.csv` legado intocado.
- **Domínio de colunas:** lista completa das 142 colunas e grupos (alvo/partições, clima, Sentinel-2, MapBiomas, estáticas, proveniência).
- **Cobertura declarada:** temporal derivada de `year` no CSV (2014–2023, distribuição por ano); espacial derivada de `lat/lon` do CSV (faixa e linhas com coordenadas); manifesto não traz faixa explícita — declarado `manifest_has_explicit_*_coverage=false` sem inventar cobertura oficial de bioma. Metadados do manifesto (`plausibility`, `consistency`, `features_csv`, `class_provenance`, `output`) citados.
- **Licenças/atribuição:** `CC BY` 590 (IFN_SFB), `CC BY 4.0` 9 (MARACA_PPBIO) observadas no CSV.
- **Usos permitidos:** treino interno sob gates/CI, diagnósticos read-only e comparação com baseline sob protocolo.
- **Usos proibidos:** aceite G2/G3/G4, produto MRV/REDD+, publicação externa como produto validado e retreino/promoção sem `d_t7_acceptance_v1`/G2 final.
- **Limitações:** D-T17 ativo; G2 blocked (0 elegível pós-2017); I08 excluído; `tree_source_v1`/R-16; `ready.csv` legado; 13 classes sem observação no treino.
- **Status:** `experimental=true`, `champion=false`, `product_mrv=false`, `mrv_ready=false`, `g2_closed=false`; 0 champion.
