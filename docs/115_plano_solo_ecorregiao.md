# 115 — Plano: solo (textura) e ecorregião/fitofisionomia como preditores

**Status:** plano (não implementado). O solo já estava no escopo de features do projeto
(`docs/05_catalogo_de_dados.md` D19, `docs/09_modelagem_agb_cerrado.md`), mas **não** está no
conjunto de treino atual. A fitofisionomia IBGE existe como amostragem
(`stratification/sampling.py`), porém **não está ligada** ao `features-prepare`/layer `static`.

## 1. Objetivo

Incorropor **textura do solo** (argila/areia/silte) e **estrato** (ecorregião/fitofisionomia)
como preditores, priorizando o Cerrado, onde a literatura mostra efeito forte:

- **ecorregião explica ~42%** da variação de AGB;
- **argila/areia** explicam ~11,5%/7,4% (PLOS ONE, estudo de alometria do Cerrado).

Meta: reduzir a CV negativa do Cerrado (hoje ≈ −0,07 com os índices de docs/114) e melhorar a
transferência espacial, **sem** vazar informação e sem presumir que ajudam (validar por CV).

## 2. Estado atual (o que já existe)

- `stratification/sampling.py::sample_fitofisionomia_vector` amostra a camada vetorial IBGE e
  devolve `ibge_fitofisionomia`, `ibge_group`, `ibge_mapbiomas_class`, `ibge_area_km2`.
- `observation_features.build_observation_features` já aceita `fitofisionomia_vector` e preenche
  essas colunas — **mas** `feature_prep.prepare_static_features` não repassa o vetor, então o
  layer `static` do store não tem essas colunas.
- Catálogo de dados: `docs/05_catalogo_de_dados.md` D19 (SoilGrids 250 m, ISRIC, CC BY).
- SOC/carbono do solo está **fora de escopo** (`docs/01_escopo_e_estimandos.md`); aqui só textura
  e atributos químicos como preditores de AGB.

## 3. Features propostas

### 3.1 Contínuas (layer `soil`)

| Coluna | Fonte | Unidade | Amostragem |
|---|---|---|---|
| `soil_clay_pct` | SoilGrids `clay_0-5cm_mean` (ou 0–30) | % | média em janela / ponto |
| `soil_sand_pct` | SoilGrids `sand_*` | % | idem |
| `soil_silt_pct` | SoilGrids `silt_*` | % | idem |
| `soil_soc_g_kg` | SoilGrids `soc_*` (opcional; só preditor) | g/kg | idem |
| `soil_ph` | SoilGrids `phh2o_*` | pH | idem |
| `soil_cec` | SoilGrids `cec_*` (opcional) | mmol(c)/kg | idem |

- Declarar **suporte 250 m** (difere dos 30 m do mapa) e a **profundidade** usada (fixar 0–30 cm).
- Guardar versão do SoilGrids no manifesto do layer.

### 3.2 Categóricas (layer `stratum`)

| Coluna | Fonte | Uso |
|---|---|---|
| `ibge_fitofisionomia` | IBGE (atributo `legenda_2`) | estrato / avaliação |
| `ibge_group` | crosswalk `classify_fitofisionomia` | estrato |
| `ecoregion` | IBGE Ecorregiões do Brasil (ou WWF) | estrato |
| `ecoregion_group` | agrupamento | estrato |

- Preservar **crosswalk, classes sem correspondência e conflitos** já documentados em
  `docs/...`/`classify_fitofisionomia`.
- Categóricas entram como `cat_*` via `_encode_categoricals` (mesmo caminho de `mapbiomas_class`).

## 4. Integração no pipeline

1. **Novos builders** em `feature_prep.py`:
   - `build_soil_layer(store, soilgrids_dir)` → layer `soil`, idempotente via `store.missing`;
   - `build_stratum_layer(store, fitofisionomia_vector, ecoregion_vector)` → layer `stratum`.
2. **CLI** (`cli.py`): `features-prepare --soil-dir ... --fitofisionomia ... --ecoregion ...`
   (ou subcomandos `features-soil`/`features-stratum`), seguindo o padrão de `build-veg`/
   `build-climate`.
3. **Export**: `FeatureStore.export` já faz merge de layers; as colunas novas entram sem mudar o
   contrato. Recalcular `feature_na`/cobertura e reportar colunas <90% preenchidas.
4. **Paridade com o mapa**: `inference/map.py` precisa amostrar os rasters de solo e consultar a
   ecorregião no centróide da célula; adicionar `soil_dir`/`ecoregion_vector` a
   `predict_map`/`predict_map_30m` e incluir as features no `check_features`.

## 5. Validação (obrigatória antes de qualquer promoção)

- **CV espacial por blocos com buffer** (já usado) e, quando houver n, por fonte/região/período.
- Comparar **com × sem** solo/estrato sob o **mesmo protocolo**; reportar MAE/RMSE/R², viés,
  cobertura de intervalos e AOA, **por estrato** quando houver suporte.
- Checar **leakage**: solo e ecorregião são estáticos (seguros); a fitofisionomia deve ser a do
  IBGE (estática), não a classe MapBiomas do ano (evitar circularidade com o alvo/uso).
- Reportar o ranking de importância a cada rodada e se o ganho persiste fora da amostra.
- Promoção só com comando explícito + justificativa + validação independente (ADR-0033).

## 6. Critérios de aceite

1. `layer soil` e `layer stratum` presentes para ≥95% das IFN (por bioma).
2. Export inclui as colunas e `check_features` passa no mapa 30 m.
3. CV espacial do Cerrado **melhora** de forma reprodutível (meta inicial: R² > 0) ou, no mínimo,
   reduz RMSE/viés com ganho documentado por estrato.
4. Crosswalk e classes sem correspondência documentados; nenhuma classe vira 0 silenciosamente.
5. Testes cobrindo: amostragem de solo (ponto/janela), lookup categórico, idempotência do layer e
   paridade treino↔mapa.

## 7. Riscos e limitações

- **Resolução 250 m** do SoilGrids ≠ 30 m do mapa: declarar descompasso de suporte; não
  reamostrar contínuos com nearest sem justificar.
- Incerteza do SoilGrids (modelo global) e **versão** (fixar e registrar).
- Ecorregião pode ser **proxy da região** e inflar a CV se mal particionada; usar em blocos e
  avaliar por estrato, não como atalho.
- Estratos pequenos → overfitting; exigir n mínimo por estrato.
- Não confundir com SOC/carbono (fora de escopo).

## 8. Passos sugeridos

1. Baixar/validar SoilGrids (clay/sand/silt) e a camada IBGE de ecorregião; versionar.
2. Implementar `build_soil_layer` + `build_stratum_layer` + testes com fixtures.
3. Ligar fitofisionomia no `prepare_static_features` (passar o vetor).
4. Exportar, treinar challenger, imprimir ranking e métricas por estrato.
5. Se o Cerrado melhorar, avaliar promoção; senão, registrar o resultado negativo.
