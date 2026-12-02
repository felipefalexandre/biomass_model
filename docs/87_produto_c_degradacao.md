# 87 — Produto C com máscara de degradação (NDFI) numa área real

**Status:** executado. O Produto C reporta **área analisada, área excluída por motivo**
(incluindo **degradação por NDFI**) e estoque/IC, numa área degradada e numa íntegra.

## 1. Como foi montado

- Mapas de AGB 30 m com **6 bandas** (`agbd_mg_ha`, `domain_mask`, `s2_valid_fraction`, `ndfi`,
  `degraded_mask`, `mapbiomas_class`), produzidos pelo `annual-map` com
  `--ndfi-raster` = NDFI multi-temporal (`--stat median`, estação seca) e limiar 0,5.
- Polígonos = extensão do raster (EPSG:32722), passados ao comando `polygon` com
  `--class-band 6 --degraded-band 5 --domain-classes 3,4 --block-size-m 300`.

## 2. Resultados

| Área | polígono | analisada | fora de classe 3/4 | **degradada (NDFI)** | fora de AOA | nodata/nuvem |
|---|---:|---:|---:|---:|---:|---:|
| **Degradada (PAR_A01_21)** | 158,8 ha | 70,2 ha | 50,85 ha | **37,71 ha** | 0 | 0 |
| **Íntegra (centro do sítio)** | 158,8 ha | 158,7 ha | 0 | 0,09 ha | 0 | 0 |

| Área | AGB média | AGB mediana | total | IC90 do total | n_células | n_blocos |
|---|---:|---:|---:|---|---:|---:|
| Degradada | 182,0 Mg/ha | 181,7 | 12.776,6 Mg (0,0128 Tg) | 12.661–12.915 Mg | 780 | 20 |
| Íntegra | 188,0 Mg/ha | 187,8 | 29.822,2 Mg (0,0298 Tg) | 29.669–29.990 Mg | 1.763 | 25 |

O JSON agora também traz as frações: na área degradada, **degradada 23,8%** e **analisada
44,0%**; na íntegra, degradada 0,1% e analisada ~100% (`degraded_area_ha`,
`degraded_fraction`, `analyzed_fraction`).

## 3. Leitura

1. **A máscara funciona no produto:** na área degradada, **37,7 ha (24%)** foram excluídos por
   NDFI; outros **50,9 ha (32%)** por estarem fora de classe 3/4 (mosaico/pastagem); a AGB só é
   reportada nos **70,2 ha** de floresta não degradada.
2. **Na área íntegra**, praticamente tudo entra (158,7 ha) e só 1 pixel é marcado como degradado.
3. **IC90** agora é estimado por *block bootstrap* (blocos de 300 m; 20–25 blocos). Ele cobre a
   variabilidade espacial das predições — **não** erro de referência/alometria/calibração.
4. **Cautela de viés:** a AGB reportada (~182–188 Mg/ha) é alta para uma paisagem degradada; a
   máscara exclui a degradação, mas o modelo ainda superestima a floresta remanescente (limite
   conhecido). O Produto C não corrige esse viés — apenas restringe a área e reporta o estoque.

## 4. Conclusão

- O fluxo **`s2-ndfi` (median) → `annual-map --ndfi-raster` → `polygon --class-band 6
  --degraded-band 5`** está fechado de ponta a ponta e produz o laudo do Produto C com:
  área total, analisada, excluída **por motivo**, AGB (média/mediana), estoque (Mg/Tg) e IC90.
- Degradação fica **excluída** do produto, não estimada (ADR-0035).

## 5. Limitações

- Área-teste pequena (1,28 km); IC com 20–25 blocos de 300 m.
- NDFI de estação seca com endmembers genéricos; limiar 0,5 calibrable.
- AGB remanescente ainda superestimada (viés do modelo), não corrigida pelo produto.
- Sem validação de campo degradada.

## 6. Arquivos

- `data/processed/validation_base/par21_agb_map_mt50_v2.tif`, `par2018_agb_map_mt50_v2.tif`;
- `poly_par21.geojson`, `poly_par2018.geojson`;
- `par21_produtoC.json`, `par2018_produtoC.json` (locais, fora do Git);
- `src/biomass_model/inference/map.py` (banda `mapbiomas_class`), `aggregation/polygon.py`.
