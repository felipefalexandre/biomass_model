# 105 — Modelo local por polígono, janela temporal e LiDAR como densidade

**Status:** implementado e executado. O **modelo local** corrige o **nível** (PAR 2018: 77,7 vs
193 do bioma; OOF viés +7,8). A **janela temporal 2018–2025** foi construída (90 features); a
**estrutura ALS** é o que **ordena** (Spearman 0,47) e, combinada aos índices, RMSE 54,9 e
Spearman 0,49. O **estado atual (2025)** foi gerado (91,5 Mg/ha; +13,8 vs 2018), com ressalva de
extrapolação temporal.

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

## 4. Janela temporal de índices de vegetação (2018–2025)

- Compostos anuais S2 **2018–2025** (median_nobs 17–23); `veg_multiyear.py` gera **90 features**
  por ponto (`veg_{indice}_{ano}` + mean/trend/min/max/first/last/change/n_years).
- Correlação com AGB (n=40): `ndvi_mean` 0,05; `ndvi_trend` 0,10; `nbr_trend` 0,07;
  `ndvi_change` 0,14 — **fraca**, consistente com a saturação dos índices em floresta.
- Challenger (CV espacial, n≈39):

| Features | n | viés | RMSE | R² | Spearman |
|---|---:|---:|---:|---:|---:|
| mapa (bioma) | 36 | +117,9 | 128,3 | −9,4 | 0,18 |
| NDFI (local) | 39 | −0,4 | 43,4 | −0,10 | 0,04 |
| **estrutura ALS** | 39 | +7,1 | 61,8 | −1,23 | **0,47** |
| índices temporais | 40 | −2,3 | 49,3 | −0,23 | −0,09 |
| **ALS + índices** | 39 | +2,8 | **54,9** | −0,76 | **0,49** |

- **A estrutura ordena; os índices temporais sozinhos não.** Combinados, reduzem o RMSE
  (61,8 → 54,9) e mantêm o ranking (~0,49). O R² negativo indica problema de **escala/calibração**
  (não de ordenação) — resolver com calibração local/quantílica.

### 4.1 Estado atual (2025)

- Modelo local (treinado nas parcelas de 2018) aplicado ao composto de 2025:

| Ano | AGB média | Área | Estoque |
|---|---:|---:|---:|
| 2018 | 77,7 | 1.445,6 ha | 112.277 Mg |
| **2025** | **91,5** | 1.427,0 ha | **130.571 Mg** |

- Aumento de **+13,8 Mg/ha** em 7 anos (consistente com crescimento/recuperação), mas é
  **extrapolação temporal**: o modelo foi treinado em 2018 e o histórico MapBiomas de 2025 tem
  mais anos (deslocamento de covariáveis). Precisa de validação com inventário recente.

## 4.2 LiDAR como densidade

- O LiDAR entra como **densidade/estrutura do snapshot** (não série): ALS 2013 (PAR_A01) e GEDI
  L2A/L2B (2019–2023). É o que fornece o **ranking** (Spearman ~0,47–0,49) que mapa/NDFI/índices
  não têm.
- O nível vem do **modelo local** (77,7 ≈ observado) e/ou da calibração; a estrutura não define o
  nível absoluto sozinha (descompasso temporal).

## 5. Limitações

- Modelo local exige parcelas na área (ou vizinhança); com poucas parcelas, herda o problema de
  amostra pequena.
- Espacialização in-sample; validação independente exige parcelas retidas/outra área.
- ALS 2013 × inventário 2018; GEDI amostral; índices ópticos saturam.
- Extrapolação temporal (2018 → 2025) precisa ser avaliada; o modelo aprende a relação do ano do
  inventário.

## 6. Próximos passos

1. **Calibração de escala/quantílica**: o ranking (Spearman ~0,5) é bom, mas o R² negativo indica
   escala errada — mapear a distribuição prevista para a observada (local calibra o nível).
2. **Alinhar o histórico MapBiomas** (features relativas ao ano, não contagens absolutas) para
   reduzir o deslocamento de covariáveis entre 2018 e 2025.
3. **Integrar a estrutura ao mapa**: CHM do ALS agregado a 30 m como feature de densidade
   (wall-to-wall) + GEDI onde houver.
4. **Validar** com inventário recente/outra área e parcelas retidas (ADR-0033) antes de promoção.
5. Reconstruir o ciclo completo por polígono: treino local + estrutura + índices temporais →
   estado atual, com relatório de mudança.

## 7. Arquivos

- `tools/local_model.py`, `src/biomass_model/vegetation.py`, `tools/veg_multiyear.py`,
  `src/biomass_model/structure.py` (ALS), `src/biomass_model/datasets/gedi_l2.py`;
- `data/reference/local_model/par2018_local_model.json`;
- `data/reference/structure/par2018_structure_als.csv`/`.json`;
- `data/processed/validation_base/par2018_features_30m.csv`, `local_model_par/` (locais).
