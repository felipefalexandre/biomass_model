# 110 — Anos do IFN, classe MapBiomas sem filtro e ranking de features

**Status:** executado. Anos do IFN recuperados (**7.009/7.466 = 93,9%**, 2012–2024). A classe
**MapBiomas virou feature** e o **filtro de domínio 3/4 foi removido** (treino e mapa). O
**ranking de importância** passou a ser impresso em todo treino/teste. O modelo por bioma foi
retreinado a partir do store; o lote de features rodou (3 ok, 2 falhas de acesso/cena).

## 1. Recuperação dos anos do IFN

- Os arquivos `data/raw/inventarios/sfb/ua_por_uf/ua_*.csv` têm a coluna **`data`** (coleta por
  UA); o painel IFN não tem ano.
- `tools/recover_ifn_years.py`: mapeia `ua -> ano` (moda; empate → mais antigo) e preenche
  `year`/`reference_date` em `observations_with_year.csv` (o store original fica intacto).
- Cobertura: **7.009/7.466 (93,9%)**; anos **2012–2024** (2018: 2.149; 2017: 1.270; 2015: 1.014;
  2014: 855; 2013: 287; 2023: 608; …).
- `data/reference/inventory/ifn_years.json` registra cobertura e distribuição.

## 2. MapBiomas como feature, sem filtro de domínio

- `training/field._feature_columns` inclui **`mapbiomas_class`** (numérica) e
  `observation_features._feature_columns` a inclui no `feature_na`.
- `train_field_model(domain_classes=None)` por padrão: **não remove** classes fora de 3/4.
- `predict_map_30m/predict_map`: sem `domain_classes`, **não há máscara** de domínio; o modelo
  prevê todas as classes. A estimativa de degradação (`degradation.py`) ganhou `mask_outside`;
  quando `False`, **não mascara** classes fora de 3/4 — o ajuste de retenção continua só na
  classe 3.
- Consequência: o produto deixa de ser "só 3/4"; a classe entra como preditor e o modelo aprende
  a relação de cada classe com as outras features.

## 3. Ranking de importância (sempre)

- `train_field_model` já devolvia `importance`; agora é **impresso**:
  - `tools/train_biome_models.py` (top 12 por modelo);
  - `tools/local_model.py` (top 12 + no JSON);
  - `tools/structure_challenger.py` (coeficientes do modelo estrutural).
- Modelo por bioma retreinado a partir do store (AGB canônico):

| Modelo | n | CV R² | CV RMSE | Maracá viés | Maracá RMSD | Maracá R² |
|---|---:|---:|---:|---:|---:|---:|
| amazon_baseline | 29 | −0,033 | 87,6 | −13,1 | 51,5 | 0,169 |
| amazon_maraca | 35 | −0,048 | 87,4 | +8,3 | 53,2 | 0,111 |
| cerrado | 29 | 0,178 | 14,4 | — | — | — |

- Top features (amazon_maraca): `elev` 0,258; `s2_evi` 0,082; `s2_nirv` 0,076; `aspect` 0,076;
  `s2_swir22` 0,063; `s2_green` 0,063; `s2_nir` 0,057; `s2_swir16` 0,050; `slope` 0,040.
  `mapbiomas_class` entra, mas com baixa importância neste sample (quase todo 3/4).
- Cerrado: `s2_swir16` 0,220; `s2_evi` 0,122; `aspect` 0,107; `slope` 0,083.

## 4. Lote de features (passo 2)

- `features-prepare` rodou em Amazônia: **3 ok, 2 falhas** — uma observação sem cena S2 em 2016 e
  uma com `InvalidCredentials` ao ler um COG S2 (acesso AWS). As falhas são registradas e o lote
  continua.
- Store `biome`: **71 com features**, 7.404 faltando (após o piloto + lote).
- Observação: o `mapbiomas_class` saiu **NaN** no piloto `ifn:MA_21` (ponto -45,36/-1,8) — provável
  pixel sem classe no MapBiomas; o treino descarta a linha (cobertura ≥90% por feature).

## 5. Limitações e próximos passos

- **Acesso S2:** alguns COGs/anos exigem credencial AWS; padronizar `AWS_NO_SIGN_REQUEST`/S2
  requester-pays e reprocessar as falhas.
- **Sem cena no ano:** usar o composto do ano mais próximo e registrar `feature_year` (já gravado).
- **Consistência das 58 antigas:** foram extraídas de rasters por sítio (sem percentis); o novo
  pipeline usa o composto anual. Selecionamos features com cobertura ≥90% para não misturar; o
  ideal é re-extrair as 58 com o mesmo pipeline.
- Continuar os lotes por bioma/estado; retreinar e acompanhar o ranking a cada rodada.

## 6. Arquivos

- `tools/recover_ifn_years.py`, `data/reference/inventory/ifn_years.json`;
- `src/biomass_model/feature_prep.py`, `cli.py` (`features-prepare`), `tools/batch_features.py`;
- `src/biomass_model/training/field.py`, `degradation.py`, `inference/map.py`,
  `observation_features.py`;
- `tools/train_biome_models.py`, `tools/local_model.py`, `tools/structure_challenger.py`;
- `data/reference/biome_models_store2/biome_models.json`,
  `data/reference/feature_store/biome/manifest.json`;
- `docs/109` (pipeline), `docs/108` (store/bioma).
