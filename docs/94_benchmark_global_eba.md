# 94 — Benchmark contra mapa global EBA (~2018) — PAR, 5 km

**Status:** benchmark executado. O mapa do modelo (~186 Mg/ha) está **muito acima** do EBA
(~80 Mg/ha) na mesma área e **não correlaciona** com ele. Coerente com o GEDI (docs/93).

> **Verificação de suporte (docs/96):** a comparação já é **pareada pixel a pixel** (só onde o
> mapa tem valor e classe 3/4). Agregar o mapa ao suporte nativo do EBA (~250 m) mantém o viés
> em **+95 a +106** — não é artefato de resolução. O mapa cobre **52,1%** da área válida do EBA;
> em toda a área do EBA a média é 51,5 (mediana 34,8), e nos pixels pareados é 80,0.

## 1. Dados

- **EBA** — Zenodo `10.5281/zenodo.7647491`, `biomass_Mgha_WGS84.tif`, mapa de AGB da Amazônia
  brasileira com incerteza. **Resolução real ~250 m** (0,002245°), não 30 m como no catálogo.
- **Mapa do modelo:** `par2018_agb_5km.tif` (30 m, PAR 2018, `amazon_maraca`).
- **Método:** recorte da janela de ~5 km do EBA, reprojeção para a grade do mapa (bilinear) e
  comparação apenas nos pixels de floresta (classe 3/4) com AGB do modelo.

## 2. Resultados

| Conjunto | n pixels | referência (média / mediana) | modelo (média / mediana) | viés | RMSE | MAE | R² | Spearman |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Floresta (classe 3/4) | 14.702 | **80,0 / 70,5** | **185,9 / 186,5** | **+105,9** | 115,5 | 105,9 | **−5,65** | −0,04 |

- EBA no PAR é **escuro** (baixa AGB), enquanto o modelo fica numa faixa ~180–200.
- 14.702 pixels comparáveis; o restante do mapa é NoData/fora de classe.

## 3. Comparação com GEDI (docs/93)

| Benchmark | referência média | modelo médio | viés | R² | Spearman |
|---|---:|---:|---:|---:|---:|
| GEDI L4A (footprints) | 72,3 (todos) / 115,6 (casados) | 186,7 | +71,1 | −0,53 | −0,16 |
| **EBA (~250 m, pixels)** | **80,0** | **185,9** | **+105,9** | **−5,65** | −0,04 |

**Os dois benchmarks independentes apontam o mesmo problema**: o modelo **superestima
fortemente** a biomassa na paisagem de Paragominas e **não ordena** a variação espacial. Isso é
consistente com a validação de campo em PAR (viés +131,9; R² −8,79).

## 4. Leitura

1. O modelo parece ter aprendido o **nível de floresta íntegra** (IFN/Maracá) e aplica ~186 Mg/ha
   a uma paisagem muito mais degradada.
2. NDFI/máscara remove parte da área, mas os pixels considerados “floresta” ainda estão altos.
3. O gargalo é **representatividade do treino** (sem sítios degradados/baixa AGB) e **suporte**,
   não a falta de um benchmark.

## 5. Limitações

- EBA é produto de benchmark (~250 m, ano ~2018), não campo; resolução diferente do mapa.
- Comparação em grade reprojetada (bilinear) e restrita à classe 3/4.
- GEDI é outro produto de modelo (2019–2023); os dois não são verdade de campo.
- Uma única área (PAR); não generaliza para Amazônia/Cerrado.

## 6. Artefatos para abrir

- `docs/figuras/benchmark_eba_par5km.png` — EBA, modelo, dispersão e resumo;
- `docs/figuras/benchmark_gedi_par5km.png` — benchmark GEDI;
- `data/reference/benchmark/benchmark_eba_par5km.csv` e `.json`;
- `data/processed/benchmark/eba_on_mapgrid.tif` (EBA reprojetado, QGIS).

## 7. Próximos passos

1. Benchmarks adicionais: **CCI Biomass 2018** (100 m) e **Spawn 2020** (1 km).
2. **Auditoria P0** (conforme o documento do usuário): folds/OOF, contrato treino↔mapa,
   matriz de referência/lacunas, clima fora da produção.

## 8. Arquivos

- `tools/make_global_map_benchmark.py`;
- `docs/figuras/benchmark_eba_par5km.png`;
- `data/reference/benchmark/benchmark_eba_par5km.csv` e `.json`;
- EBA bruto em `data/raw/references/eba/` (local, fora do Git).
