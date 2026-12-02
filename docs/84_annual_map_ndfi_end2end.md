# 84 — `annual-map` ponta a ponta com máscara NDFI (área-teste PAR 2018)

**Status:** executado. O caminho funciona e grava `ndfi`/`degraded_mask`, mas revela que **NDFI
do composto anual (mediana) dilui o sinal de degradação**: mascarou só 2 pixels numa área
degradada. O NDFI de **data única** (usado antes) dava ~0,31 no PAR; o da mediana anual deu ~0,78.

## 1. O que foi gerado

- `s2-annual` para PAR 2018 (`-47.520515, -3.315559`), `size=128` (~1,3 km), 16 observações
  de mediana → `s2_annual_par2018.tif` (bandas blue..swir22, índices, fenologia, valid_fraction);
- `dem` Copernicus GLO-30, `half=0.02` → `dem_par2018.tif`;
- `annual-map` 30 m com `amazon_maraca` (`--ndfi-threshold 0.5`, sem ERA5) →
  `par2018_agb_map.tif`.

## 2. Correções necessárias para rodar (commitadas junto)

- **ERA5 opcional** no `annual-map` (o modelo não usa ERA5; antes o comando exigia `--era5`).
- **Categóricas**: `predict_map`/`predict_map_30m` passaram a criar `cat_*` a partir de
  `categorical_levels`; `fitofisionomia_group` é derivado da classe MapBiomas (3→forest,
  4→savanna) e `biome` usa o único nível do bundle (Amazônia).
- **Histórico MapBiomas** do mapa corrigido para **2007..ano-1** (antes 2004..2018, com arquivos
  2004–2006 inexistentes e histórico incompatível com o treino).
- `add_intervals` preserva todas as bandas (já em `docs/83`).

## 3. Resultado

- 42×42 = **1.764 pixels**; `n_valid = 1.762`; AGB média **187,9 Mg/ha** (166,5–206,9) —
  coerente com a superestimação já vista no PAR.
- Bandas: `agbd_mg_ha`, `domain_mask`, `s2_valid_fraction`, `ndfi`, `degraded_mask`.
- `n_degraded = 2` (limiar 0,5; só classe 3).
- NDFI no composto anual: **p10 0,735; p50 0,781; p90 0,824; mín 0,367**;
  `<0,5: 2`, `<0,6: 6`, `<0,7: 34` pixels.

## 4. Achado: NDFI de mediana anual não serve para mascarar degradação

| Fonte do NDFI | NDFI mediano no PAR | Efeito no limiar 0,5 |
|---|---:|---|
| Data única (janelas S2 por parcela) | **~0,31** | excluiria a maior parte |
| Mediana anual (16 cenas, 2018) | **~0,78** | exclui só 2 pixels |

A mediana multi-data favorece pixels verdes/saudáveis e **apaga dano de dossel** (extração
seletiva, fogo), que é sazonal/transitório. O NDFI do Souza et al. (2005) é pensado para
**datas específicas** (ou séries temporais), não para uma mediana anual.

## 5. Implicações e recomendação

1. O produto **não deve** calcular NDFI do composto anual mediano para mascarar degradação.
2. Opções:
   - **NDFI de data única** (ex.: estação seca, próxima da data de referência) como raster
     separado (`--ndfi-raster`) ou compor NDFI de uma data;
   - **NDFI multi-temporal** (Souza et al. 2019) para robustez;
   - se mantiver o composto anual, **calibrar o limiar na escala anual** (ex.: ~0,75), ciente
     de que a separação é mais fraca.
3. Até resolver, a máscara está implementada e funcional, mas **subestima a degradação** quando
   alimentada com mediana anual.

## 6. Próximo passo

Adicionar `--ndfi-raster` (ou uma opção de data para o NDFI) ao `annual-map`, gerar NDFI de uma
data seca para a área-teste e reexecutar para confirmar que a área degradada é excluída.

## 7. Arquivos

- `data/processed/validation_base/s2_annual_par2018.tif`, `dem_par2018.tif`,
  `par2018_agb_map.tif` (locais, fora do Git);
- `src/biomass_model/inference/map.py`, `src/biomass_model/cli.py`.
