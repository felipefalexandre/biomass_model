# 85 — `--ndfi-raster` (NDFI de data única) e validação numa parcela degradada

**Status:** implementado e validado. Com NDFI de **data única** numa parcela degradada, a
máscara exclui **472 de 1.764 pixels** (vs 2 com a mediana anual no centro íntegro). Confirma
que o insumo correto é NDFI de data específica (ou multi-temporal), não a mediana anual.

## 1. Implementação

- `inference/map.py`:
  - `_ndfi_on_grid(raster, meta)` — lê um raster com as **6 bandas S2** (calcula NDFI por SMA)
    **ou** um raster de **NDFI pronto** (banda 1) e reamostra para a grade do mapa (média);
  - `predict_map`/`predict_map_30m` aceitam `ndfi_raster`; quando fornecido, ele **sobrepõe**
    o NDFI do composto anual antes da máscara.
- `cli.py` (`annual-map`): `--ndfi-raster <arquivo>`.
- O limiar (`--ndfi-threshold`, padrão 0,5) e a regra (só classe 3) continuam iguais.

## 2. Testes ponta a ponta

| Caso | Entrada de NDFI | n_degraded | Comentário |
|---|---|---:|---|
| Centro do sítio (íntegro) | mediana anual | **2** | mediana dilui (docs/84) |
| Centro do sítio (íntegro) | data única 2018-07-22 (NDFI ~0,86) | **0** | área é floresta íntegra |
| **Parcela degradada PAR_A01_21** (AGBD 17,7; NDFI −0,06) | **`--ndfi-raster`** (janela S2 da parcela) | **472** | máscara funciona |

No caso degradado: 1.764 pixels, `n_valid = 727`, `n_degraded = 472`; os demais excluídos são
fora de classe 3/4 (mosaico/pastagem). AGB média nos pixels válidos ~182 Mg/ha (o modelo segue
superestimando o PAR, por isso a importância de **mascarar**, não de reportar AGB ali).

## 3. Leitura

1. `--ndfi-raster` resolve o problema da mediana anual apontado em `docs/84`.
2. O NDFI precisa vir de uma **data que exponha o dano** (p.ex. estação seca) ou de uma
   **série temporal**; a mediana multi-data apaga o sinal.
3. A máscara **exclui** a área degradada; não tenta estimar AGB degradada (fora de escopo até
   haver dados de campo degradados — ADR-0035).

## 4. Próximos passos — parcialmente feito

1. **NDFI multi-temporal** implementado (`s2-ndfi`, `docs/86`); o default virou **`median`** da
   estação seca, que separa degradado (0,35) de íntegro (0,82) com 1 falso positivo.
2. Definir a **data/estação** de NDFI por bioma (default jun–out; ajustar no Cerrado).
3. Calibrar o limiar por bioma e reportar a área excluída por degradação no Produto C
   (`--degraded-band`).

## 5. Arquivos

- `src/biomass_model/inference/map.py`, `src/biomass_model/cli.py`;
- `tests/test_map_inference.py` (`_ndfi_on_grid`, categóricas);
- `data/processed/validation_base/s2_annual_par21_2018.tif`, `par21_agb_map_ndfi.tif`,
  `s2_par2018_dry.tif` (locais, fora do Git).
