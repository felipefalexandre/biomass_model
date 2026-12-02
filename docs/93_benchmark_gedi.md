# 93 — Benchmark do mapa contra GEDI L4A (PAR, 5 km)

**Status:** benchmark executado. O mapa de 2018 está **muito acima** do GEDI L4A (2019–2023) na
área de Paragominas e **não ordena** os footprints. É um **benchmark**, não validação de campo.

> **Correção (docs/96):** a comparação válida é **pareada por footprint**: GEDI **115,6** vs
> modelo **186,7** (viés **+71,1**). O valor **72,3** é a média de *todos* os 1.378 footprints e
> inclui **561 pontos desmatados/degradados** (GEDI médio 9,1; mediana 0,7) que o mapa exclui —
> não deve ser comparado com o modelo nos 817 pareados.

## 1. Dados

- **Mapa do modelo:** `par2018_agb_5km.tif` (30 m, PAR 2018, `amazon_maraca`), área ~5,1 km.
- **GEDI L4A** (V2.1, 2019–2023) no mesmo bbox: **1.378 footprints** válidos (7 granulos),
  filtro padrão (l2/l4=1, sensibilidade ≥0,9); `degrade_flag` reportado, não filtrado (ADR-0012).
- Amostragem do mapa nos footprints; comparação por footprint.

## 2. Resultados

| Conjunto | n | GEDI médio | Modelo médio | viés (modelo−GEDI) | RMSE | MAE | R² | Spearman |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Todos (com AGB do modelo) | 817 | 115,6 | 186,7 | **+71,1** | 124,9 | 105,8 | **−0,53** | −0,16 |
| Classe 3/4 | 817 | 115,6 | 186,7 | +71,1 | 124,9 | 105,8 | −0,53 | −0,16 |
| `degrade_flag=0` | 703 | 119,2 | 186,5 | +67,3 | 125,7 | 105,6 | −0,45 | −0,17 |

- **1.378 footprints** válidos; **817** têm AGB do modelo; **561 (41%)** foram **excluídos** pelo
  modelo (fora de classe 3/4 ou degradados). GEDI médio: **72,3** em todos, **115,6** nos 817
  pareados e **9,1** (mediana 0,7) nos 561 excluídos. Ver `docs/96` para a decomposição e o
  teste de 3 vias (EBA × GEDI × modelo nos mesmos footprints).
- O modelo fica numa faixa estreita (~180–200) enquanto o GEDI vai de 0 a ~650.

## 3. Leitura

1. **Superestimação forte**: viés +71 Mg/ha na área com AGB do modelo; coerente com a validação
   de campo em PAR (viés +131,9) e com o GEDI médio baixo (paisagem degradada).
2. **Sem ordenação**: R² −0,53 e Spearman −0,16 — o modelo não acompanha a variação do GEDI.
3. **41% dos footprints sem AGB do modelo** (degradado/fora de classe): a máscara remove muita
   área, e a comparação fica restrita à floresta elegível.
4. O GEDI L4A é **produto de modelo** (não campo) e há **descompasso temporal** (mapa 2018 vs
   GEDI 2019–2023) e de suporte (30 m vs ~25 m footprint). Ainda assim, o contraste é grande.

## 4. Artefatos para abrir

- `docs/figuras/benchmark_gedi_par5km.png` — mapa + GEDI, dispersão, histograma e resumo;
- `data/reference/benchmark/benchmark_gedi_par5km.csv` — por footprint (GEDI, modelo, classe,
  degradado, NDFI);
- `data/reference/benchmark/benchmark_gedi_par5km.json` — resumo.

## 5. Limitações

- Benchmark, não validação: GEDI é produto de modelo e o ano não coincide.
- 41% de exclusão pelo modelo; a comparação não cobre áreas degradadas/fora de classe.
- Sem análise por fitofisionomia/condição além de classe 3/4.
- Uma única área (PAR); não generaliza para Amazônia/Cerrado.

## 6. Próximos benchmarks e auditoria

1. Comparar com **mapas globais** (D30 CCI 2010, D31 Spawn 2020, D42 EBA 30 m ~2018) na mesma
   área, como benchmark adicional.
2. Executar a **auditoria P0** do documento: matriz de referência/lacunas, manifesto de folds e
   cobertura OOF, e paridade treino↔mapa.
3. Repetir o benchmark em **FN** (floresta íntegra) para contraste.

## 7. Arquivos

- `tools/make_gedi_benchmark.py`;
- `data/reference/benchmark/benchmark_gedi_par5km.csv` e `.json`;
- `docs/figuras/benchmark_gedi_par5km.png`;
- GEDI baixado em `data/processed/benchmark/` (local, fora do Git).
