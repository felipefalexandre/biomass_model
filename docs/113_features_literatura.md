# 113 — Features de biomassa na literatura (Amazônia e Cerrado) × o que usamos

**Status:** revisão feita. Usamos o **núcleo** bem citado (bandas S2, NDVI/EVI, SWIR, fenologia,
terreno, histórico MapBiomas), mas **faltam** features muito citadas: **red-edge/chlorophyll**
(NDRE, CIre/RENDVI, IRECI), **índices ajustados ao solo** (SAVI/MSAVI2/OSAVI), **solo/ecorregião**
(Cerrado), **S1 multi-temporal** e **estrutura LiDAR no modelo principal**. Prioridade de ganho
rápido: red-edge + VIs adicionais + solo/ecorregião.

## 1. Fontes consultadas

- **Amazônia/ecótono (2024):** ANN com AFRI, EVI e GNDVI como variáveis selecionadas
  (MDPI *Forests* 15:1599).
- **Revisão (2024):** Sentinel-1/2, Landsat, GEDI e LiDAR; parâmetros = **altura, cobertura e
  índices de vegetação**; Random Forest predominante (MDPI *Forests* 15:1055).
- **Cerrado (2021):** Landsat + ALOS/PALSAR + LiDAR (n=1.858); RF R²=0,53, RMSE rel. 57%
  (ScienceDirect, *For. Ecol. Manage.*).
- **Cerrado (2020):** Landsat-8 + ALOS-2; R²=0,89 com todas as variáveis; **índices SAR** reduzem
  R² em 0,07 quando removidos (MDPI *Remote Sensing* 12:2685).
- **Cerrado (2021, Hyperion):** VIs top no RF = **NDVI, PSSR, EVI, RENDVI, SIPI, PSRI, VARI, VIG,
  NDII** (Taylor & Francis).
- **Cerrado (2018, alometria):** **ecorregião explica 42%** da variação de AGB; **argila/areia**
  11,5%/7,4%; altura melhora; densidade da madeira não significativa (PLOS ONE).
- **Campo/gramíneas (2024):** NDVI, **kNDVI**, **NDPI**, EVI, **VV/VH**, NIRv, RVI, OSAVI, MSAVI,
  SAVI, DVI; top = NDVI/kNDVI/NDPI/EVI (Nature *Sci. Data*).
- **GEDI (2024):** L2A/L4A + SRTM, WorldClim, tipo florestal e textura do solo para calibrar.

## 2. Features mais citadas (síntese)

| Grupo | Features mais citadas | Onde pesa |
|---|---|---|
| S2 bandas | B2–B4, **B5–B7/B8A (red-edge)**, B8, B11, B12 | ambos; red-edge em dossel denso |
| S2 índices | NDVI, EVI, **SAVI/MSAVI2/OSAVI**, **NDRE/RENDVI**, **CIgreen/CIre**, NBR, NDII/NDMI, NIRv, **kNDVI, NDPI, GNDVI, AFRI, VARI, VIG, PSRI, PSSR** | Cerrado (SAVI, RENDVI, NDPI) e Amazônia (NDRE, EVI) |
| Textura | GLCM (contraste, homogeneidade, entropia) | dossel heterogêneo/savana |
| Fenologia | percentis, amplitude, harmônicos | ambos |
| SAR S1 | VV, VH, VH/VV, RVI, textura, **ângulo de incidência**, multi-temporal | estrutura/umidade; complementa nuvem |
| LiDAR/GEDI | **percentis de altura (RH), cobertura, PAI, FHD, diversidade vertical** | reduz saturação óptica |
| Terreno | elevação, declividade, aspecto, **TPI, curvatura, HAND** | gradiente hídrico/topográfico |
| Clima | chuva anual, sazonalidade, temperatura, **VPD/DEF** | interanual |
| Solo | **argila, areia**, CTC, SOC | Cerrado (42% ecorregião; 11,5%/7,4% textura) |
| Histórico | classe MapBiomas, idade desde conversão, estabilidade, **fogo** | ambos |
| Estrato | **ecorregião/fitofisionomia** | Cerrado (forte) |

## 3. O que já usamos

| Feature | Status |
|---|---|
| S2 B2/B3/B4/B8/B11/B12 | **usado** |
| NDVI, EVI, NDMI/NDII, NBR, NIRv | **usado** |
| Fenologia (NDVI p10/p90/amp, nobs) | **usado** |
| Terreno (elev, slope, aspect) | **usado** |
| Histórico MapBiomas (mb_*) + `mapbiomas_class` | **usado** (sem filtro de domínio) |
| Clima (clim_*) | **experimental** (challenger; não promovido) |
| S1 VV/VH/VH-VV/RVI | **testado** (data única; não melhorou) |
| GLCM textura | **testado** (piorou) |
| LiDAR/GEDI (CHM, cobertura, RH, densidade) | **experimental** (challenger/local) |

## 4. Lacunas vs literatura (o que **não** usamos)

1. **Red-edge S2 (B5–B7/B8A)** e índices **NDRE, CIre, RENDVI, IRECI** — entre os mais citados para
   dossel denso/Amazônia; o composto anual **não tem as bandas red-edge**.
2. **SAVI, MSAVI2, OSAVI** — muito citados no **Cerrado** (vegetação esparsa/solo exposto).
3. **GNDVI, VARI, VIG, PSRI, PSSR, NDPI, kNDVI, AFRI** — VIs simples de bandas existentes.
4. **Solo (argila/areia/CTC)** e **ecorregião/fitofisionomia do Cerrado** — fortes no Cerrado
   (ecorregião 42%; textura 11,5%/7,4%).
5. **Fogo (MapBiomas Fire)** e **TPI/curvatura/HAND**.
6. **S1 multi-temporal/ângulo de incidência** — testamos só a mediana anual única.
7. **Estrutura LiDAR no modelo principal** — hoje só no challenger/local.
8. **Frações de mistura espectral (GV/NPV/solo/sombra)** — o NDFI usa SMA, mas as frações não
   entram como features.

## 5. Plano priorizado (ganho rápido → estrutural)

1. **Red-edge**: adicionar B5–B7/B8A ao composto anual (`s2.py`) e calcular NDRE/CIre/RENDVI/IRECI.
   Requer reprocessar o composto (as 58 re-extraídas já podem ser refeitas).
2. **VIs adicionais** de bandas existentes: SAVI, MSAVI2, OSAVI, GNDVI, VARI, VIG, PSRI, PSSR,
   NDPI, kNDVI, AFRI — barato e alinhado ao Cerrado.
3. **Solo + ecorregião** (SoilGrids argila/areia; ecorregião IBGE) — especialmente Cerrado.
4. **Fogo e TPI/HAND** — derivadas do MapBiomas Fire e DEM.
5. **S1 multi-temporal** (média/desvio/percentis, ângulo de incidência) e **LiDAR estrutura** no
   challenger, com CV espacial.
6. Manter o **ranking de importância** e a **CV por bloco/estrato** a cada rodada.

## 6. Recomendação

- O núcleo está coberto; o **maior retorno** provável vem de **red-edge + SAVI/NDPI no Cerrado** e
  de **solo/ecorregião** (a literatura do Cerrado é enfática).
- A **estrutura LiDAR** entra como densidade (challenger) — não como AGB pronta.
- Antes de promover, validar com CV espacial e holdout; o ranking guia a seleção final.

## 7. Arquivos

- `docs/113_features_literatura.md`;
- catálogo: `data/reference/features_biomassa.csv`;
- implementação atual: `src/biomass_model/observation_features.py`,
  `src/biomass_model/datasets/s2.py`, `src/biomass_model/inference/map.py`.
