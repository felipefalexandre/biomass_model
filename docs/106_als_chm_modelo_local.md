# 106 — CHM do ALS a 30 m integrado ao modelo local (PAR 2018)

**Status:** integrado e testado. O CHM/densidade do ALS **é usado** pelo modelo (importância
7,4% + 5,3%), mas **não melhora** o OOF local (R² −0,252 vs −0,247; RMSE 49,64 vs 49,55). O ALS é
de **2013** e o inventário/mapa de **2018** — o descompasso temporal e o CHM relativamente
uniforme limitam o ganho. É um resultado **nulo/negativo honesto**, não uma falha de integração.

## 1. Objetivo

Usar a **estrutura do ALS como densidade** (CHM 30 m + densidade de vegetação) como feature do
**modelo local por polígono**, sem usar a AGB pronta do LiDAR. A hipótese é que a estrutura
capture o que os índices ópticos saturam.

## 2. Implementação

- `tools/build_als_chm.py`: duas passadas nos 38 tiles LAZ (PAR_A01 2013, UTM 23S):
  1. solo (classe 2) → DTM por célula 30 m (grade do mapa, EPSG:32722);
  2. vegetação (classes 3/4/5) → altura = Z − DTM; **CHM = máxima altura** por célula;
     densidade = pontos de vegetação / área.
  Saída: `als_chm_30m.tif`, `als_veg_density_30m.tif` (alinhados ao mapa).
- `predict_map_30m(..., structure_rasters=...)`: amostra os rasters nos centros das células e
  adiciona `als_chm`/`als_density` às features.
- `local_model.py --structure-rasters name=path,...`: amostra nas parcelas (treino) e repassa ao
  mapa — treino e predição usam a **mesma** feature.
- `FEATURE_PREFIXES` inclui `als_` e `veg_`.

## 3. Resultado

- CHM nas 40 parcelas: p10 **19,0 m**, mediana **30,4 m**, p90 **38,3 m**, máx 44,6 m;
  densidade mediana **49,9 pts/m²**.
- Correlação com AGB 2018: `als_chm` ρ=**0,28**; `als_density` ρ=**0,15** (fraca).
- Modelo local (CV espacial, 40 parcelas):

| Configuração | AGB média | OOF viés | RMSE | R² |
|---|---:|---:|---:|---:|
| sem ALS | 77,7 | +7,8 | 49,55 | −0,247 |
| **com ALS (CHM+densidade)** | 75,6 | +8,7 | 49,64 | −0,252 |

- Importância no RF: `als_chm` **7,4%**, `als_density` **5,3%** (atrás de `elev` 17,7%,
  `s2_swir16` 13,2%, `aspect` 12,1%, `slope` 9,1%). O modelo usa, mas o ganho OOF é nulo.
- Estoque: 109.291 Mg (com ALS) vs 112.278 Mg (sem ALS).

## 4. Leitura

1. **A integração funciona** (feature presente no treino e na predição), mas o **CHM 2013 não
   separa a AGB 2018** — a correlação é fraca (0,28) e a estrutura é relativamente uniforme.
2. **Descompasso temporal** (5 anos) e **saturação/estrutura** são os prováveis limitantes; o
   ALS mede o dossel de 2013, não a condição de 2018.
3. Os índices ópticos e o terreno já capturam a maior parte do sinal local; o ALS adiciona pouco
   **neste** caso.
4. Confirma que **estrutura é densidade do snapshot**, não um preditor de nível por si só.

## 5. Limitações

- ALS 2013 × inventário 2018; uma área (PAR_A01); n=40.
- CHM por máxima altura é sensível a outliers (máx 85,7 m em célula isolada; p98 39,3 m).
- Modelo local in-sample espacial (OOF é a métrica honesta).

## 6. Próximos passos

1. **ALS contemporâneo** (2018/2019) ou **GEDI** (2019–2023) onde houver, para alinhar estrutura
   e inventário.
2. Usar o ALS como **estratificador/densidade** (por fitofisionomia/condição), não como preditor
   de nível.
3. **Feature store** para armazenar as bases (CHM, densidade, índices temporais, clima) prontas e
   reutilizáveis, com atualização incremental.

## 7. Arquivos

- `tools/build_als_chm.py`, `src/biomass_model/inference/map.py` (`structure_rasters`),
  `tools/local_model.py`;
- `data/reference/structure/als_chm_30m.json`, `data/reference/local_model/par2018_local_model_als.json`;
- `data/processed/validation_base/als_chm_30m.tif`, `als_veg_density_30m.tif` (locais).
