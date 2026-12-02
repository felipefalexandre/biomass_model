# 86 — NDFI multi-temporal: implementação e escolha da estatística

**Status:** implementado. O **median multi-temporal da estação seca** é o melhor default para a
máscara: exclui degradação (419 px) e quase não afeta floresta íntegra (1 px). O `p10`
super-exclui (falsos positivos por sombra/nuvem) e a mediana anual dilui.

## 1. Implementação

- `ndfi.reduce_ndfi(stack, stat, min_obs)` — reduz uma pilha de NDFI por cena (`p10`, `median`,
  `min`), exigindo `min_obs` observações válidas.
- `datasets/ndfi_multitemporal.py:fetch_ndfi(...)` — busca as cenas do período (por padrão a
  **estação seca**, `{year}-06-01..{year}-10-31`), calcula NDFI por cena (SMA, máscara SCL) e
  reduz; grava um raster NDFI de banda única + JSON.
- CLI `s2-ndfi`:
  ```bash
  python -m biomass_model.cli s2-ndfi --lon ... --lat ... --year 2018 \
    --out ndfi.tif --stat median --min-obs 2
  ```
- O `annual-map --ndfi-raster` usa esse raster (reamostrado para a grade do mapa).

## 2. Comparação das fontes de NDFI (PAR 2018)

`n_degraded` = pixels de floresta (classe 3) abaixo de NDFI 0,5 no mapa; "degradada" = área da
parcela PAR_A01_21 (AGBD 17,7); "íntegra" = centro do sítio.

| Fonte de NDFI | NDFI mediano degradada | NDFI mediano íntegra | n_degraded degradada | n_degraded íntegra |
|---|---:|---:|---:|---:|
| Mediana anual (ano todo) | — | 0,781 | — | 2 |
| Data única (2018-07-22) | ~−0,06 (média) | 0,864 | 472 | 0 |
| Multi-temporal `p10` (seca) | −0,373 | 0,668 | 700 | **505** |
| **Multi-temporal `median` (seca)** | **0,354** | **0,815** | **419** | **1** |

## 3. Leitura

1. **`median` multi-temporal é o melhor**: separa degradado (0,35) de íntegro (0,82) e tem
   **quase nenhum falso positivo** (1 px no centro íntegro).
2. **Mediana anual dilui**: o composto do ano inteiro favorece pixels verdes e mascara só 2 px.
3. **Data única funciona**, mas depende da data escolhida (sensível a nuvem/fenologia).
4. **`p10` é agressivo**: pega o pior pixel da estação e confunde sombra/nuvem residual com
   degradação (505 px no centro íntegro).

Por isso o default do `s2-ndfi` passou a ser **`median`**.

## 4. Protocolo recomendado

- NDFI de **estação seca** (default jun–out; ajustar por região — no Cerrado, definir `--start`
  e `--end`).
- `--stat median` (default), `--min-obs 2` (ou 3 para áreas mais nubladas).
- Limiar de máscara **0,55** (calibrado em FN/PAR; `docs/88`); reportar a sensibilidade e
  recalibrar por bioma (o teste de multi-temporal usou 0,5).
- Ideal: multi-anos/série temporal de NDFI para robustez (Souza et al. 2019).

## 5. Limitações

- Janela seca padrão é amazônica; para outros biomas, ajustar datas.
- Endmembers genéricos do MapBiomas; calibrar/validar para S2.
- Ainda não há referência de campo degradada para validar AGB degradada — a máscara apenas exclui.

## 6. Verificação

- `python -m pytest` → **128 passed** (inclui `reduce_ndfi`).
- Ponta a ponta: `s2-ndfi` (median, 20 cenas) + `annual-map --ndfi-raster` nas áreas degradada
  e íntegra.

## 7. Arquivos

- `src/biomass_model/ndfi.py` (`reduce_ndfi`);
- `src/biomass_model/datasets/ndfi_multitemporal.py` (`fetch_ndfi`);
- `src/biomass_model/cli.py` (`s2-ndfi`);
- `tests/test_ndfi.py`;
- rasters/NDFI e mapas em `data/processed/validation_base/` (locais, fora do Git).
