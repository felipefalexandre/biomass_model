# 98 — Estimativa experimental de AGB em áreas degradadas (PAR 2018)

**Status:** implementado e executado. Áreas degradadas deixam de ser mascaradas e passam a ter
**AGB estimada** (experimental, sem validação de campo), combinando o potencial de floresta
intacta com a severidade do NDFI e a **trajetória temporal** das classes do MapBiomas. A
ordenação espacial contra GEDI/EBA **melhorou** (correlação de negativa para +0,20); o viés de
nível no intacto continua alto. Decisão: **ADR-0036**.

> **Atualização (`docs/99`/`docs/100`):** as comparações foram refeitas com o modelo de **30 m**
> (alinhamento de suporte). Este documento descreve a primeira versão (10 m); o mapa de 30 m
> tem intacto ~199, degradado ~103,5 e r +0,24/+0,26. A sensibilidade da retenção está em
> `docs/100`.

## 1. Motivação

Não há inventário de campo em áreas degradadas (decisão do usuário). O inventário serve para
equações alométricas de floresta cheia e biomassa por indivíduo/fitofisionomia. Para pixels que o
MapBiomas ainda marca como 3/4 em t-1 e t+1, precisamos de uma estimativa — não de um mascaramento.

## 2. Método

```
agbd_degradada = agbd_intacta_potencial * retencao(severidade, estado_temporal)
```

- **Potencial intacto:** predição do modelo campo-first (`amazon_maraca`, 30 m).
- **Severidade:** `clip((0,55 − NDFI)/0,55, 0, 1)` — NDFI ≥ 0,55 → sem desconto; âncora = limiar
  calibrado (`docs/88`).
- **Retenção:** `1 − (1 − r_min)·severidade^alpha`, `r_min=0,10`, `alpha=1,0`; bônus de +0,10 para
  recuperação (4→3); penalidade de −0,05 para mudança muito recente (≤1 ano).
- **Estado temporal (MapBiomas t-1, t, t+1):**
  `intact` (3/4 e NDFI ≥ 0,55), `degraded` (3/4 e NDFI < 0,55), `recovering` (4→3),
  `deforested_next` (t+1 fora de 3/4 → **excluído por ora**), `outside`.
- **Classe 4:** sem desconto por NDFI (NDFI baixo é natural em savana); mantém o potencial.
- **Premissa, não calibração:** os parâmetros de retenção são documentados e configuráveis
  (`--retention-r-min`, `--retention-alpha`); não há validação de campo.

## 3. Bandas do mapa (`annual-map --resolution 30`)

| # | banda | conteúdo |
|---:|---|---|
| 1 | `agbd_mg_ha` | **AGB final** (intacto = potencial; degradado = potencial × retenção) |
| 2 | `domain_mask` | válido (dentro de 3/4, S2 válido, sem NoData) |
| 3 | `s2_valid_fraction` | fração válida do compósito |
| 4 | `ndfi` | NDFI (proxy de dossel) |
| 5 | `degraded_mask` | 1 se NDFI < 0,55 (flag, **não** exclusão) |
| 6 | `mapbiomas_class` | classe do ano |
| 7 | `nodata_mask` | 1 se feature/NoData |
| 8 | `agbd_intact_mg_ha` | potencial do modelo campo-first |
| 9 | `retention` | razão de retenção [0,1] |
| 10 | `degradation_state` | 0=outside, 1=intact, 2=degraded, 3=recovering, 4=deforested_next |
| 11–12 | `aoa_inside`, `aoa_distance` | AOA do bundle |

As 6 primeiras bandas mantêm a ordem antiga (compatibilidade com Produto C/benchmarks).
`--mask-degraded` restaura o comportamento anterior (excluir).

## 4. Resultado no mapa (PAR 2018, ~5 km)

| Estado | n | AGB média | NDFI p50 | retenção p50 |
|---|---:|---:|---:|---:|
| intact | 15.048 | 190,1 | 0,80 | 1,00 |
| **degraded** | **1.014** | **105,9** | **0,30** | **0,59** |
| deforested_next (excluído) | 404 | — | — | — |
| outside | 12.434 | — | — | — |

- AGB geral 184,8; potencial médio do degradado 203,1 → retenção média ~0,52.
- Área degradada estimada: **1.014 px** (vs 1.411 abaixo do limiar; 404 são desmatamento em t+1).

## 5. Comparações refeitas (pareadas, mesmos pontos)

| Benchmark | n | referência | modelo | viés | Pearson | Spearman |
|---|---:|---:|---:|---:|---:|---:|
| GEDI L4A | 858 | 111,2 | 186,7 | +75,5 | **+0,20** | +0,13 |
| EBA (~2018) | 15.673 | 77,3 | 184,8 | +107,5 | **+0,20** | +0,14 |

Por estado:

| Benchmark | intactos (n, viés) | degradados (n, ref, modelo, viés, r) |
|---|---|---|
| GEDI | 816, +75,4 | 42, **26,6**, 103,6, +77,0, **r=0,51** |
| EBA | 14.695, +110,1 | 978, **36,6**, 104,0, +67,4, r=0,11 |

**Antes (mapa mascarado):** GEDI viés +71,1, r=−0,15; EBA viés +105,9, r=−0,05.
**Depois:** a **correlação virou positiva** (+0,20 nas duas) e os degradados passaram a ter
estimativa; o viés de nível **piorou um pouco** (+75/+107) porque (a) o modelo retreinado é ~+4
mais alto no intacto e (b) os footprints degradados têm GEDI muito baixo (26,6), que o estimador
ainda superestima.

## 6. Leitura

1. **O estimador cumpre o objetivo:** áreas degradadas (classe 3/4 em t e t+1) agora têm AGB, e a
   ordenação espacial melhorou (r positivo).
2. **O viés de nível é outro problema:** o modelo de floresta cheia (~190) segue muito acima das
   referências (~80–116). É representatividade do treino/calibração, não do estimador de
   degradação.
3. **Premissas explícitas:** a curva de retenção não é validada por campo; reportar sensibilidade
   (`r_min`, `alpha`) e não promover a MRV sem validação.

## 7. Limitações

- Sem inventário de campo degradado: estimativa **experimental**, não validada.
- NDFI é proxy de dossel; confunde sombra/nuvem residual e não mede biomassa diretamente.
- GEDI/EBA são produtos de modelo, com anos/suportes distintos.
- Savana (classe 4) sem desconto por NDFI; degradação de Cerrado não capturada nesta versão.
- Uma área (PAR, ~5 km); não generaliza.
- Parâmetros `r_min=0,10`, `alpha=1,0` são premissa; testar `0,05/0,1/0,2` e `0,5/1/2`.

## 8. Reprodução

```powershell
python -m biomass_model.cli annual-map `
  --model data/processed/features/biome_models/amazon_maraca.joblib `
  --s2 data/processed/validation_base/s2_annual_par2018_5km.tif `
  --dem data/processed/validation_base/dem_par2018_5km.tif `
  --mapbiomas-dir "C:\Users\FerreiraF1\Documents\Mapbiomas\Mapbiomas_Uso_do_Solo" `
  --year 2018 --out data/processed/validation_base/par2018_agb_5km_degrad.tif `
  --resolution 30 --ndfi-threshold 0.55 `
  --ndfi-raster data/processed/validation_base/ndfi_par2018_5km.tif
```

## 9. Artefatos

- `src/biomass_model/degradation.py`, `src/biomass_model/inference/map.py`, `cli.py`;
- `docs/figuras/benchmark_gedi_par5km_degrad.png`, `benchmark_eba_par5km_degrad.png`;
- `data/reference/benchmark/benchmark_*_degrad.csv`/`.json`, `diagnostico_suporte.json`;
- `ADR/0036-estimativa-degradacao-temporal.md`.
