# 81 — Degradação florestal: NDFI como proxy e o que o MapBiomas local cobre

**Status:** NDFI implementado e testado; separa floresta íntegra de degradada. O diretório
local do MapBiomas **não** tem produto de degradação — tem desmatamento (corte raso), uso do
solo e elegibilidade. A máscara de degradação passa a usar **NDFI** (ADR-0035).

## 1. O diretório `C:\Users\FerreiraF1\Documents\Mapbiomas` cobre o quê?

| Conteúdo | O que é | Serve para |
|---|---|---|
| `Mapbiomas_Uso_do_Solo/mapbiomas_col11_YYYY.tif` (2007–2025) | uso e cobertura anual (Col. 11) | classes 3/4 e histórico/estabilidade |
| `Mapbiomas_Uso_do_Solo/elegibilidade-linha-de-base.tif` | máscara binária de elegibilidade (1/0) | recorte de análises |
| `desmatamento_mascarado/deforestation_YYYY_masked.tif` (2017–2025) | **desmatamento (corte raso)**, classes 1/2/4/5/7 | excluir corte raso recente |
| `desmatamento_por_par/`, `pmfs_vs_estado/`, `selecao_municipios/` | saídas analíticas (CSV/GPKG/figuras) | relatórios, não máscara de degradação |

**Veredito:** é suficiente para **domínio (3/4) e desmatamento**, mas **não para degradação** —
a degradação por extração seletiva/fogo/borda permanece na classe 3. Evidência: 38/40 parcelas
do PAR são classe 3 estáveis e ainda assim degradadas (viés +132; `docs/80`).

## 2. NDFI na literatura (por que é o índice certo)

- **Souza Jr., Roberts & Monteiro (2005)**, *Remote Sensing of Environment* 98:329–343,
  “Combining spectral and spatial information to map canopy damage from selective logging and
  forest fires”. Índice original; **94% de acurácia**; mais sensível ao dano de dossel que as
  frações individuais.
- **Souza Jr. et al. (2013)**, *Remote Sensing* 5(11):5493–5513 — classificação de 10 anos de
  desmatamento e degradação na Amazônia com SMA + NDFI + árvore de decisão.
- **Souza Jr. et al. (2019)**, *RSE* — degradação com SMA e **série temporal** Landsat de NDFI.
- **Imazon** — “Deforestation and forest degradation in the Amazon Biome”: MME + NDFI +
  classificador.
- **MapBiomas** — implementação `mapbiomas-brazil/amazon/modules/SMA_NDFI.py` (endmembers,
  SMA e NDFI, inclusive S2); **openMRV/CODED** — *Continuous Degradation Detection* (SMA+NDFI).
- **DLR / Mato Grosso (Remote Sensing 2022)** — SMA + métricas de paisagem; NDFI **cai** com o
  aumento de NPV/solo em floresta degradada.

**Fórmula** (Souza et al. 2005; frações GV, NPV, solo, sombra):

```
GVshade = GV / (GV + NPV + Solo)
NDFI    = (GVshade − (NPV + Solo)) / (GVshade + NPV + Solo)
NDFI ∈ [−1, 1]  →  íntegra ≈ +1; degradada menor; solo exposto/desmatado baixo/negativo
```

## 3. Teste nos nossos dados

Implementação: `src/biomass_model/ndfi.py` (SMA por mínimos quadrados com endmembers do
MapBiomas, máscara SCL). Calculado nos recortes S2 (FN 2017, PAR 2018), média por parcela:

| Sítio | n | NDFI mediano | p25–p75 | AGBD p50 |
|---|---:|---:|---:|---:|
| FN (íntegro) | 31 | **0,85** | 0,66–0,87 | 146 |
| PAR (degradado) | 40 | **0,31** | 0,20–0,44 | 68 |

Separação clara. Dentro de cada sítio, NDFI × AGBD tem correlação positiva moderada
(Spearman ≈ 0,33–0,35). Um limiar em torno de **0,55–0,60** mantém a maior parte do FN e
exclui a maior parte do PAR — mas **precisa de calibração** por bioma/sensor/estação.

## 4. Máscara de domínio proposta (ADR-0035)

Manter (elegível) = MapBiomas 3/4 **e** AOA dentro **e** NDFI ≥ limiar (não degradado).

Excluir e **reportar a área/motivo**: fora de 3/4; fora da AOA; **NDFI abaixo do limiar**
(degradado). Opcionalmente, excluir corte raso recente com `deforestation_YYYY_masked.tif`.

**O que o NDFI NÃO resolve:** não é medição de degradação nem validação de AGB em área
degradada; não detecta bem extração antiga/sob-dossel; sofre com data única, endmembers e
fenologia. Para AGB em floresta degradada, continuamos sem referência de campo.

## 5. Limitações e próximos passos

> **Implementado no produto:** `inference/map.py` (`predict_map_30m`/`predict_map`) aplica a
> máscara NDFI (classe 3), faz `AGB=NaN` e grava `ndfi`/`degraded_mask`; CLI `annual-map`
> tem `--ndfi-threshold`/`--no-ndfi-mask`. Ver `docs/83`.

> Avaliação de NDFI como **feature** e como **desconto de biomassa**: ver `docs/82`. Resumo:
> como feature não ajuda (treino sem NDFI < 0,5); como desconto é in-sample/circular; fica como
> máscara até haver dados de campo degradados.

1. **Calibrar o limiar** de NDFI (idealmente NDFI multi-temporal) com dados independentes.
2. Integrar o NDFI como camada de máscara no mapa anual e no Produto C, **reportando a área
   excluída**.
3. Seguir buscando **dados de campo de sítios degradados** para modelar/validar AGB degradada
   (hoje improvável no curto prazo).
4. Não promover o modelo para áreas degradadas: o produto v1 vale para **vegetação nativa
   estável e não degradada**.

## 6. Arquivos

- `src/biomass_model/ndfi.py` (SMA + NDFI; endmembers MapBiomas; SCL);
- `tests/test_ndfi.py`;
- `ADR/0035-dominio-vegetacao-estavel.md`;
- recortes S2 por parcela em `data/processed/validation_base/*_rasters/s2/` (locais, fora do Git).
