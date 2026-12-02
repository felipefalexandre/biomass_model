# 83 — NDFI como máscara no produto (implementação)

**Status:** implementado no mapa de AGB (30 m e 1 km). A máscara de degradação por NDFI é
aplicada **apenas em floresta (classe 3)**; a AGB desses pixels vira NoData e o Produto C os
exclui automaticamente. Degradação validada com campo segue adiada (ADR-0035).

## 1. O que foi implementado

- `src/biomass_model/ndfi.py`:
  - `ndfi_from_band_stack(bands)`: NDFI por pixel a partir das 6 bandas S2 (SMA);
  - `degradation_mask(classes, ndfi, threshold, forest_classes=(3,))`: máscara booleana.
- `src/biomass_model/inference/map.py`:
  - `build_features_30m` e `build_cell_features` calculam o **NDFI** do composto anual;
  - `predict_map_30m` e `predict_map` aplicam a máscara, fazem `AGB = NaN` nos degradados e
    gravam as bandas **`ndfi`** e **`degraded_mask`**;
  - campo `ndfi_threshold`, `ndfi_forest_classes` e `n_degraded` no JSON de saída.
- `src/biomass_model/cli.py` (`annual-map`):
  - `--ndfi-threshold` (padrão **0,5**) e `--no-ndfi-mask`.

## 2. Regra da máscara

```
degradado = (MapBiomas classe 3)  E  (NDFI < limiar)
AGB = NaN onde AGB fora do domínio  OU  degradado
```

- **Só classe 3 (floresta).** A classe 4 (savana/Cerrado) **não** usa o limiar de NDFI, porque
  NDFI baixo é natural em savana (solo/NPV); aplicá-lo excluiria o Cerrado inteiro.
- Pixels sem NDFI válido não são marcados como degradados (já caem pela fração válida do S2).
- Limiar padrão **0,55** (calibrado em FN/PAR; `docs/88`); referências observadas: FN (íntegro)
  p25 ≈ 0,66; PAR (degradado) p75 ≈ 0,44. **Calibrar por bioma/sensor/estação** e, idealmente,
  usar NDFI multi-temporal.

## 3. Bandas de saída do mapa

| Banda | Conteúdo |
|---|---|
| 1 `agbd_mg_ha` | AGB; NaN fora do domínio ou degradado |
| 2 `domain_mask` | 1 = elegível (classe 3/4, válido, não degradado) |
| 3 `s2_valid_fraction` | fração válida do S2 |
| 4 `ndfi` | NDFI do composto anual |
| 5 `degraded_mask` | 1 = floresta classe 3 abaixo do limiar |
| 6 `mapbiomas_class` | classe MapBiomas do ano (para o Produto C: `--class-band 6`) |
| + | `aoa_inside`/`aoa_distance` e `agbd_lo90`/`agbd_hi90` quando solicitados |

O Produto C (`polygon_raster_stats`) usa `isfinite(agbd)` como critério de área elegível, então
os pixels degradados (NaN) **não entram** no estoque/área analisada.

### 3.1 Produto C: área excluída por motivo

`polygon_raster_stats` ganhou `--degraded-band` (ex.: 5 = `degraded_mask`) e passou a reportar:

- `raster_inside_area_ha` — área do polígono dentro da extensão do raster;
- `excluded_by_reason_ha` — `{outside_domain_class, degraded_ndfi, outside_aoa, nodata_or_cloud}`.

A contagem é **aproximada por centro de célula**; os motivos podem se sobrepor e não somam
necessariamente `area_excluded_ha`.

### 3.2 `add_intervals` preserva as bandas

`add_intervals` antes assumia 3 bandas e sobrescrevia as bandas 4–5. Agora lê todas as bandas
existentes, **preserva** `ndfi`/`degraded_mask` e anexa `agbd_lo90`/`agbd_hi90` ao final.

## 4. Limitações

- NDFI vem do **composto anual** (mediana), o que reduz nuvem, mas **dilui a degradação**:
  na área-teste PAR 2018 o NDFI mediano anual foi ~0,78 e mascará só 2 pixels, contra ~0,31 em
  data única (`docs/84`). Preferir NDFI de **data única** (estação seca) ou **multi-temporal**.
- Endmembers do MapBiomas são genéricos; calibrar/validar para S2.
- Limiar único é simplificação; extração seletiva antiga/sob-dossel pode escapar e a recuperação
  reduz o sinal de NDFI.
- A máscara **não valida** AGB degradada (não há referência de campo degradada).

## 5. Verificação

- `python -m pytest` → **121 passed** (inclui `tests/test_ndfi.py`: NDFI puro GV/solo, range,
  band-stack e máscara só-floresta).
- Import de `inference.map` OK.
- Execução ponta a ponta do `annual-map` depende de composto anual, DEM, ERA5, MapBiomas e
  modelo treinado (insumos grandes, fora do Git).

## 6. Próximos passos

1. Rodar `annual-map` com composto 2015/2018 nos sítios e conferir a área excluída por NDFI.
2. Calibrar o limiar com dados independentes e avaliar NDFI multi-temporal.
3. Reportar no Produto C a **área excluída por degradação** (além de fora de 3/4 e fora de AOA).

## 7. Arquivos

- `src/biomass_model/ndfi.py`, `src/biomass_model/inference/map.py`, `src/biomass_model/cli.py`;
- `tests/test_ndfi.py`;
- `ADR/0035-dominio-vegetacao-estavel.md`, `docs/81`.
