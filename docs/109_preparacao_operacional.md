# 109 — Preparação operacional de features (código + CLI)

**Status:** implementado no pacote e exposto no CLI. O comando `features-prepare` prepara
amostras novas de forma **incremental e idempotente** (S2 anual + DEM + MapBiomas → layer
`static`), com `feature_year` registrado. Piloto: `ifn:MA_21` (2018) processado; base `biome`
com **68** observações com features e **7.407** faltando.

## 1. Princípio

O que é **operacional** (parte do modelo) fica no **código do pacote** e no **CLI**, não em
script descartável. Assim, novas amostras podem ser preparadas no futuro com o mesmo pipeline.

- `src/biomass_model/feature_prep.py`:
  - `prepare_static_features(store, ...)` — S2 anual + DEM + MapBiomas → `static`;
  - `build_veg_layer(store, composites)` — índices multi-ano → `veg`;
  - `build_climate_layer(store, nc, cache)` — MERGE/CPTEC → `climate`.
- `cli.py`: comando **`features-prepare`**.
- `tools/batch_features.py`: wrapper fino (a lógica está no pacote).

## 2. Comando

```powershell
python -m biomass_model.cli features-prepare `
  --area biome --root data/processed/feature_store `
  --mapbiomas-dir "C:\...\Mapbiomas_Uso_do_Solo" `
  --biome Amazônia --limit 100 --default-year 2018
```

- `--biome` filtra; `--limit` processa um lote; `--dry-run` lista sem buscar;
- `--default-year` cobre observações sem `reference_date` (o store canônico IFN tem
  `reference_date` vazio em todas as 7.466 → fallback documentado);
- `--force` reprocessa mesmo as já presentes; sem ele, `store.missing()` pula o que já existe;
- cache de composto/DEM por observação em `--work-dir`; interrupção/retomada seguras.

## 3. Piloto

- `ifn:MA_21:AGB_Chave`, ano 2018: `s2_ndvi` 0,709; `s2_evi` 4,19; `s2_swir16` 1.274,8;
  `elev` 12,6 m; `slope` 2,9; `mb_forest_years` 0; `feature_na` False.
- `feature_year = 2018` gravado na camada.
- Store `biome`: `static` 68 linhas; faltando **7.407**.

## 4. Escala e incremental

1. **Novo inventário/região:** `init` registra; `features-prepare` calcula só o que falta.
2. **Novos pontos:** repetir `features-prepare` por bioma/estado em lotes; o store retoma.
3. **Nova feature:** criar `build_*_layer` e ingerir para todos (upsert), sem refazer as antigas.
4. **Reprocessar** (ex.: mudou a coleção MapBiomas): `--force` + `stale` para marcar.

## 5. Limitações e próximos passos

- **Ano de referência:** o store IFN não tem `reference_date`; o `--default-year` é um paliativo
  documentado. O ideal é recuperar o ano da fonte IFN e preencher `reference_date`/`year`.
- Processamento **por ponto** (robusto, mas custoso): agrupar por célula/tile/ano reduz downloads.
- Falhas de nuvem/tile do S2 são capturadas e reportadas (`errors`); podem ser reprocessadas.
- Treinar o modelo por bioma com a base ampliada e recomputar as métricas após cada lote.

## 6. Arquivos

- `src/biomass_model/feature_prep.py`, `src/biomass_model/cli.py` (`features-prepare`),
  `tools/batch_features.py`;
- `tests/test_feature_prep.py`;
- `data/reference/feature_store/biome/manifest.json`;
- `docs/107` (store), `docs/108` (integração do bioma).
