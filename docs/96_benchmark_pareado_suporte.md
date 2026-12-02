# 96 — Diagnóstico de pareamento e suporte dos benchmarks (EBA × GEDI × modelo)

**Status:** diagnóstico executado. Responde a duas dúvidas metodológicas: (a) estávamos
comparando populações diferentes (pontos com e sem dado)? (b) o suporte incompatível (EBA
~250 m vs mapa 30 m) inflava a diferença? A resposta é: **sim para o GEDI (72,3 vs 186,7 era
maçã com banana), não para o EBA (a comparação já era pareada e o viés resiste ao suporte)**.
Nos mesmos footprints, o modelo superestima EBA e GEDI, mas as duas referências também
discordam entre si.

> **Atualização (`docs/98`):** as comparações foram refeitas no mapa com **estimativa de
> degradação** (ADR-0036, `par2018_agb_5km_degrad.tif`). Com ela, a correlação virou **+0,20**
> (GEDI e EBA). Os números abaixo (mapa mascarado, AGB ~185,8) são a linha de base.

## 1. O que cada script fazia

- **EBA** (`tools/make_global_map_benchmark.py`): reprojeta a janela EBA (~250 m) para a grade
  30 m (bilinear) e compara **apenas onde o mapa do modelo tem valor** (`finite(agbd)`) e
  classe 3/4 — logo, já era **pareado pixel a pixel**, não "todos os pixels do EBA".
- **GEDI** (`tools/make_gedi_benchmark.py`): amostra o mapa **nos footprints** (`sample_raster`
  em lon/lat), compara por footprint — logo, já era "os pontos deles contra o nosso mapa".
  O problema estava no **resumo**: a figura mostrava a média GEDI de **todos** os 1.378
  footprints (72,3) ao lado da média do modelo nos **817 pareados** (186,7).

## 2. GEDI — decomposição de populações (a diferença que você apontou)

| Conjunto | n | GEDI médio | GEDI mediano | Modelo médio |
|---|---:|---:|---:|---:|
| Todos os footprints válidos | 1.378 | **72,3** | — | — |
| **Pareados (mapa + GEDI)** | **817** | **115,6** | — | **186,7** |
| Excluídos pelo mapa | 561 | **9,1** | **0,7** | — |

- Os **561 footprints excluídos** pelo mapa têm GEDI médio **9,1 Mg/ha** (mediana **0,7**) —
  são áreas **desmatadas/degradadas**, corretamente mascaradas.
- Portanto o "72,3 vs 186,7" misturava 561 pontos quase zerados com os 817 de floresta. A
  comparação **justa e pareada** é **115,6 vs 186,7** → viés **+71,1** (não +114).

## 3. EBA — teste de suporte (a diferença que você suspeitou)

| Abordagem | n | EBA médio | Modelo médio | viés | RMSE | R² |
|---|---:|---:|---:|---:|---:|---:|
| Pareado 30 m (pixel a pixel) | 14.702 | 80,0 | 185,9 | **+105,9** | 115,5 | −5,65 |
| EBA em suporte nativo ~250 m (≥50% cobertura) | 216 | 82,3 | 185,9 | **+103,5** | 114,7 | −4,57 |
| EBA em suporte nativo ~250 m (≥80% cobertura) | 179 | 90,7 | 185,3 | **+94,6** | 106,4 | −3,87 |

- Agregar o mapa 30 m ao suporte do EBA **não reconcilia** a diferença: o viés permanece
  **+95 a +106**. Não é artefato de resolução.
- **Cobertura:** o mapa cobre **52,1%** da área válida do EBA (15.055 de 28.220 pixels). A área
  que o mapa exclui é justamente a de menor biomassa: EBA em **toda** a área válida tem média
  51,5 (mediana 34,8), enquanto nos pixels pareados é 80,0.

## 4. Teste definitivo — 3 vias nos mesmos footprints

Nos **794 footprints** em que EBA, GEDI e modelo existem ao mesmo tempo:

| Referência | n | média | viés vs modelo | RMSE vs modelo | R² vs modelo |
|---|---:|---:|---:|---:|---:|
| GEDI L4A | 794 | **115,7** | **+71,0** | 124,9 | −0,53 |
| EBA (~2018) | 794 | **84,8** | **+101,9** | 114,0 | −4,23 |

E as **duas referências entre si**, nos mesmos 794 pontos:

| Comparação | viés | RMSE | R² | Pearson | Spearman |
|---|---:|---:|---:|---:|---:|
| EBA vs GEDI | **−30,8** (EBA menor) | 105,6 | −0,09 | 0,25 | 0,31 |

**Leitura:**
1. O modelo superestima **as duas** referências nos mesmos pontos (+71 vs GEDI; +102 vs EBA) —
   o sinal é robusto.
2. As duas referências **não concordam bem entre si** (EBA ~31 Mg/ha abaixo do GEDI; r=0,25).
   Logo, não se deve esperar que os vieses "+71" e "+102" sejam idênticos.
3. O modelo é quase plano (~186) e **não ordena** nenhuma das duas (R² negativo, correlação ~0
   ou negativa), coerente com a validação de campo em PAR (viés +132).

## 5. Conclusões

- **GEDI:** a comparação correta é pareada (115,6 vs 186,7; +71,1). O número "72,3" é de outra
  população (inclui 561 pontos desmatados, mediana 0,7).
- **EBA:** a comparação já era pareada e o viés **+95 a +106** resiste à agregação ao suporte
  nativo; não é artefato de resolução. A cobertura do mapa é 52,1% da área do EBA.
- **Consistência:** nas mesmas 794 amostras, o modelo supera GEDI (+71) e EBA (+102); as
  referências divergem entre si (~31; r=0,25). O problema central é a **representatividade do
  treino** (sem sítios degradados/baixa AGB) e o **suporte**, não o método de comparação.

## 6. Reprodução

```powershell
python tools/benchmark_support_diagnostic.py
python tools/make_gedi_benchmark.py --map data/processed/validation_base/par2018_agb_5km.tif `
  --gedi data/processed/benchmark/gedi_par_5km.csv `
  --out-png docs/figuras/benchmark_gedi_par5km.png `
  --out-csv data/reference/benchmark/benchmark_gedi_par5km.csv
python tools/make_global_map_benchmark.py --map data/processed/validation_base/par2018_agb_5km.tif `
  --reference data/raw/references/eba/biomass_Mgha_WGS84.tif `
  --out-png docs/figuras/benchmark_eba_par5km.png `
  --out-csv data/reference/benchmark/benchmark_eba_par5km.csv `
  --out-tif data/processed/benchmark/eba_on_mapgrid.tif --label "EBA (2018)"
```

## 7. Artefatos

- `tools/benchmark_support_diagnostic.py`;
- `data/reference/benchmark/diagnostico_suporte.json` (todas as métricas acima);
- `data/reference/benchmark/benchmark_gedi_pareado.csv` (por footprint: GEDI, modelo, EBA,
  classe, degradado);
- figuras `docs/figuras/benchmark_gedi_par5km.png` e `benchmark_eba_par5km.png` (agora com
  médias **pareadas** e decomposição dos excluídos).

## 8. Limitações

- Benchmarks, não validação de campo: GEDI (2019–2023) e EBA (~2018) são produtos de modelo.
- EBA e GEDI têm anos, algoritmos e suportes diferentes; a discordância entre eles é esperada.
- Uma única área (PAR, ~5 km); não generaliza para Amazônia/Cerrado.
- O EBA foi agregado por média de área; comparações por mediana/estrato ficam para etapa
  seguinte.
- **Reprodutibilidade do mapa:** o mapa usado aqui tem AGB média **185,8**. O `docs/97` mostra
  que o código corrigido (contrato + `s2_evi`) gera **190,1** (mesma máscara); o sinal de
  superestimação não muda, mas as magnitudes devem ser recalculadas sobre o mapa regenerado.
