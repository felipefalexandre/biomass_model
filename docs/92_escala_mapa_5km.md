# 92 — Escala do mapa/Produto C para ~5 km (PAR 2018)

**Status:** executado. O fluxo `s2-annual → s2-ndfi → annual-map → polygon` rodou numa janela de
**~5,1 km** (size 512), ~16× a área do teste anterior (1,28 km). Produto C com área por motivo,
estoque e IC90.

## 1. Insumos (PAR, centro −47,5205/−3,3156, 2018)

- **S2 anual** `size=512` (~5,1 km), 20 cenas, mediana de 16 observações;
- **NDFI multi-temporal** (median, estação seca, 20 cenas);
- **DEM** Copernicus GLO-30 (`half=0.05`);
- **Modelo** `amazon_maraca` (base), 30 m, `--ndfi-threshold 0.55`.

## 2. Mapa 30 m

- **28.900 pixels**; **15.055 válidos** (52,1%); **1.411 degradados** (NDFI < 0,55, classe 3);
- AGB média **185,8 Mg/ha** (155–217).

## 3. Produto C (polígono = extensão do mapa)

| Métrica | Valor |
|---|---:|
| Área do polígono | **2.601 ha** (26,01 km²) |
| Área analisada | **1.355 ha** (52,1%) |
| Fora de classe 3/4 | 1.119 ha (43,0%) |
| **Degradada (NDFI)** | **127,0 ha** (4,9% do polígono; **8,6% da área de classe 3/4**) |
| AGB média / mediana | 185,8 / 186,5 Mg/ha |
| Estoque total | **251.806,9 Mg** (0,2518 Tg) |
| IC90 do total | 249.313–254.865 Mg |
| n células / n blocos | 15.055 / 35 |

## 4. Leitura

1. **O fluxo escala** de 1,28 km para 5,1 km sem mudança de código.
2. Nesta paisagem de Paragominas, **43% da janela está fora de classe 3/4** (mosaico/pastagem) e
   **8,6% da vegetação elegível é degradada** — coerente com um landscape fragmentado.
3. A AGB média (~186 Mg/ha) segue **alta** para a paisagem; o Produto C **exclui** degradação,
   mas **não corrige** o viés do modelo na floresta remanescente.
4. IC90 é *block bootstrap* espacial (35 blocos de 1 km); não inclui erro de referência/alometria.

## 5. Artefatos para abrir

- `docs/figuras/produto_c_5km.png` — AGB, NDFI, máscara e histograma da área de 5 km;
- `data/reference/produto_c/produto_c_5km_resumo.csv` — resumo do Produto C;
- `data/processed/validation_base/par2018_agb_5km.tif` — mapa 30 m (6 bandas; abrir no QGIS).

## 6. Limitações e próximos passos

- 5,1 km ainda é pequeno frente a um tile S2 (~110×110 km). Para o tile completo, processar em
  **janelas/blocos** (memória e tempo) e agregar por polígono.
- Histórico MapBiomas por ponto é o custo dominante; avaliar amostragem vetorizada/cache.
- Modelo com viés em floresta remanescente/degradada; sem validação de campo degradada.
- Próximo: **processamento por tile/janelas** e Produto C em escala municipal.

## 7. Arquivos

- `tools/make_single_map_report.py`;
- `data/reference/produto_c/produto_c_5km_resumo.csv`;
- `docs/figuras/produto_c_5km.png`;
- mapa e polígono em `data/processed/validation_base/` (locais, fora do Git).
