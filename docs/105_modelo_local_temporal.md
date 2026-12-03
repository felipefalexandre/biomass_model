# 105 — Modelo local por polígono, janela temporal e LiDAR como densidade

**Status:** primeira versão implementada. O **modelo local** (treinado nas parcelas da área)
corrige o **nível**: mapa do PAR 2018 com AGB média **77,7** (vs **193** do modelo de bioma),
OOF viés **+7,8** e RMSE 49,6. O **ranking** ainda é fraco (R² −0,25). A **janela temporal de
índices de vegetação** (2018–2025) e o **LiDAR como densidade** entram para atacar o ranking e o
estado atual.

## 1. Arquitetura proposta (e implementada)

Em vez de um modelo único por bioma, treinar **por polígono/área** com as parcelas de inventário
disponíveis:

```
polígono -> parcelas dentro/na vizinhança -> modelo local (CV espacial)
         -> features do ano-alvo -> mapa espacializado da área
         -> estado atual (ano mais recente) + estrutura LiDAR (densidade) + tendência dos índices
```

- **Modelo local:** `tools/local_model.py` — seleciona parcelas no polígono, treina
  `train_field_model` (blocos espaciais) e prevê o mapa com `predict_map_30m`, mascarando o
  polígono (reprojetado para a grade).
- **Janela temporal:** `vegetation.py` + `tools/veg_multiyear.py` — índices S2 anuais
  (NDVI/NDMI/NBR/NDII/NIRv/percentis) e estatísticas temporais (média, tendência, min/max,
  mudança), no padrão do multi-ano de clima.
- **LiDAR como densidade:** `structure.als_metrics_at_points` (LAZ → CHM 1 m, cobertura,
  percentis de altura, densidade de pontos, razão de sub-bosque) e GEDI L2A/L2B
  (`gedi_l2.py`). A estrutura é uma **feature de densidade** do snapshot — não usamos a AGB
  pronta do LiDAR.

## 2. Demonstração — modelo local PAR 2018 (5 km)

- 40 parcelas dentro do polígono; features re-extraídas em 30 m com histórico MapBiomas.
- CV espacial: blocos de 1 km, buffer 200 m, 5 folds; cobertura OOF 100%.

| Métrica | Modelo de bioma (`amazon_maraca`) | **Modelo local** |
|---|---:|---:|
| Viés OOF | +115 | **+7,8** |
| RMSE OOF | 126,6 | **49,6** |
| R² OOF | −7,7 | −0,25 |
| AGB média do mapa | 193,2 | **77,7** |
| Área / estoque | — | 1.445,6 ha / 112.277,5 Mg |

- O modelo local **aprende o nível da área** (77,7 ≈ observado 77,6) e elimina a
  superestimação massiva do modelo de bioma.
- O **ranking** continua fraco (R² negativo): o modelo local corrige o nível, mas os índices
  ópticos saturam e não ordenam a degradação — é onde entram estrutura (LiDAR) e temporal.
- **Cautela:** treinar e prever no mesmo polígono é **espacialização in-sample**; o OOF espacial é
  a métrica honesta, não uma validação independente.

## 3. LiDAR como densidade (ALS 2013, PAR_A01)

- 38 tiles LAZ (2,1 GB) → métricas por parcela (CHM 1 m, cobertura, percentis, densidade).
- 40 parcelas (39 válidas): `cover` mediana **0,81**, altura p98 **29,4 m**, densidade **51 pts/m²**.
- Relação com a AGB de 2018: `p50_ratio` ρ=0,40, `p98` ρ=0,35, `cover` ρ=0,15.
- Challenger (n=39): **Spearman 0,41** (ordena), mas **R² −1,64** e RMSE 67,2 (nível fraco) —
  coerente com o **descompasso de 5 anos** (ALS 2013 × inventário 2018).
- Leitura: a estrutura é uma boa **dimensão de densidade/ranking**, mas o nível precisa ser
  alinhado ao período do inventário — o que a janela temporal de índices de vegetação faz.

## 4. Janela temporal de índices de vegetação

- Compostos anuais S2 de **2018–2025** para a janela de 5 km (2018/2019 prontos; 2020–2025 em
  construção).
- `veg_multiyear.py` gera, por ponto: `veg_{indice}_{ano}` e `veg_{indice}_{mean,trend,min,max,
  first,last,change,n_years}`.
- Uso: treinar o modelo local com a **trajetória** (ex.: tendência de NDVI/NBR) e aplicar ao
  **ano-alvo** (mais recente) para estimar o **estado atual** da área.
- O LiDAR entra como densidade do snapshot (não série), complementando os índices que saturam.

## 5. Limitações

- Modelo local exige parcelas na área (ou vizinhança); com poucas parcelas, herda o problema de
  amostra pequena.
- Espacialização in-sample; validação independente exige parcelas retidas/outra área.
- ALS 2013 × inventário 2018; GEDI amostral; índices ópticos saturam.
- Extrapolação temporal (2018 → 2025) precisa ser avaliada; o modelo aprende a relação do ano do
  inventário.

## 6. Próximos passos

1. Concluir os compostos 2020–2025 e calcular as features temporais nas parcelas.
2. Rodar o challenger combinado (estrutura ALS/GEDI + tendência de índices) com CV espacial.
3. Prever o **estado atual** (2025) com o modelo local e reportar a mudança vs 2018.
4. Validar com parcelas retidas/outra área (ADR-0033) antes de qualquer promoção.

## 7. Arquivos

- `tools/local_model.py`, `src/biomass_model/vegetation.py`, `tools/veg_multiyear.py`,
  `src/biomass_model/structure.py` (ALS), `src/biomass_model/datasets/gedi_l2.py`;
- `data/reference/local_model/par2018_local_model.json`;
- `data/reference/structure/par2018_structure_als.csv`/`.json`;
- `data/processed/validation_base/par2018_features_30m.csv`, `local_model_par/` (locais).
