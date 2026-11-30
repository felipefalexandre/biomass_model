# 67 — Segunda rodada: S1, textura, ablação e transferência entre biomas (2026-11-30)

**Status:** experimento executado no piloto de 58 UAs Tier B. Não é validação
operacional; serve para decidir o próximo investimento.

## 1. O que foi adicionado

- **S1 RTC** por sítio (`tools/fetch_target_features.py --s1`): VV, VH, razão VH−VV,
  RVI e número de observações, mediana de até 8 cenas do ano do inventário.
- **Textura GLCM** (`src/biomass_model/texture.py`): contraste, homogeneidade, ASM,
  entropia e correlação em 4 direções, para S2 (NIR) e S1 (VH).
- 58/60 sítios com S1 no mesmo ano do inventário; `MT_295` e `RO_75` continuam sem S2
  em ±2 anos e ficaram fora.
- Features finais: **55 colunas** (S2 13 + textura S2 5 + S1 6 + textura S1 5 +
  terreno 3 + histórico 6 + metadados).

Comando:

```bash
python -m biomass_model.cli features-observations \
  --observations data/processed/features/sample_obs_ready.csv \
  --out data/processed/features/features_ready_s1.csv \
  --optical-dir data/processed/features/rasters/s2 --optical-pattern "{site}.tif" \
  --s1-dir data/processed/features/rasters/s1 --s1-pattern "{site}.tif" \
  --dem-dir data/processed/features/rasters/dem --dem-pattern "{site}.tif" \
  --mapbiomas-dir "<Mapbiomas_Uso_do_Solo>" \
  --half-m 500 --history-start 2007 --history-end 2025 --texture
```

## 2. Ablação (mesmos folds espaciais, 200 km/25 km)

Protocolo: seed 42, 400 árvores, `min_samples_leaf=3`, `min_test=3`, mesmos blocos
espaciais para todos os conjuntos (as coordenadas não mudam).

| Conjunto | Features | n teste | R² | RMSE | viés | baseline RMSE |
|---|---:|---:|---:|---:|---:|---:|
| s2 | 22 | 18 | 0,684 | 50,4 | −3,8 | 73,8 |
| s2_terrain | 25 | 18 | 0,754 | 44,5 | −0,6 | 73,8 |
| s2_history | 28 | 18 | 0,728 | 46,8 | −1,7 | 73,8 |
| **s2_terrain_history** | **31** | **18** | **0,773** | **42,7** | +1,0 | **73,8** |
| s1 | 15 | 18 | 0,579 | 58,2 | −9,8 | 73,8 |
| s2_s1 | 33 | 18 | 0,602 | 56,6 | −5,8 | 73,8 |
| all (S2+S1+terreno+histórico) | 42 | 18 | 0,694 | 49,6 | −0,9 | 73,8 |
| all_nobiome | 40 | 18 | 0,620 | 55,3 | −0,5 | 73,8 |
| s2_nocat | 18 | 18 | 0,648 | 53,2 | −9,3 | 73,8 |

![Ablação](figuras/ablation.png)

**Leitura:** o melhor conjunto é **S2 + terreno + histórico** (R² 0,773; RMSE 42,7).
S1, como processado (mediana anual de uma data, 1 km), **piorou** o modelo: sozinho
R² 0,579; com S2, R² 0,602. Isso não condena o S1 — indica que a forma atual (sem
composição multi-temporal, sem correção de ângulo de incidência e com n=58) adiciona
ruído. Terreno e histórico são os ganhos consistentes sobre S2 puro.

## 3. Transferência entre biomas (sem categórica de bioma)

Treinar em um bioma e testar no outro:

| Direção | n treino | n teste | R² | RMSE | viés | baseline R² | baseline RMSE |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cerrado → Amazônia | 29 | 29 | **−5,46** | 147,0 | −134,9 | −6,84 | 161,9 |
| Amazônia → Cerrado | 29 | 29 | **−61,6** | 134,5 | +132,8 | −27,8 | 91,3 |

![Transferência](figuras/domain_transfer.png)

**Leitura:** não há transferência. O modelo treinado no Cerrado subestima a Amazônia
em ~135 Mg/ha; o treinado na Amazônia superestima o Cerrado em ~133 Mg/ha. Isso
confirma o `ADR-0002` (modelos por bioma) e o `ADR-0017` (calibração local): um modelo
global único não é aceitável para o produto; a estratégia correta é modelo por bioma
com calibração local e validação dentro do domínio.

## 4. Curva de aprendizado (folds espaciais fixos)

A versão anterior misturava modos de CV e não era interpretável. Agora os folds de
teste são fixos e o treino cresce de forma aninhada dentro de cada fold:

| UAs de treino/fold | n teste | R² | RMSE | viés | baseline RMSE |
|---:|---:|---:|---:|---:|---:|
| 10 | 18 | 0,399 | 69,5 | −11,0 | 71,0 |
| 20 | 18 | 0,562 | 59,4 | −6,2 | 70,7 |
| 30 | 18 | 0,702 | 48,9 | −0,6 | 73,6 |
| 40 | 18 | 0,695 | 49,5 | −1,1 | 76,1 |
| 50 | 18 | 0,771 | 43,0 | +0,2 | 73,3 |

![Curva de aprendizado](figuras/learning_curve.png)

**Leitura:** o modelo está em regime **limitado por dados**: RMSE cai de 69,5 (n=10)
para 43,0 (n=50), enquanto o baseline fica ~71–76. Com n=10 o baseline ainda é
levemente melhor; a partir de n=20 o RF domina. Isso justifica expandir a amostra
para as 788 UAs Tier B antes de concluir sobre features.

## 5. Implicações

1. **Modelo por bioma + calibração local** não é preferência; é exigência dos dados
   (transferência falha). O produto deve treinar/validar separadamente Amazônia e
   Cerrado.
2. **S1 fica em standby** até testar composição multi-temporal, ângulo de incidência
   e estratificação por fitofisionomia; não usar a versão atual como ganho garantido.
3. **Terreno e histórico MapBiomas** são os blocos que mais ajudam depois do S2.
4. **Mais dados** devem melhorar: a curva ainda está subindo em n=50.
5. **Validação independente e equações** (docs/66) seguem obrigatórias; o R² de 0,77
   é entre biomas e não substitui validação de campo.

## 6. Limitações

- 58 UAs, 18 pontos de teste; IC90 instável (cobertura 0,72–0,79 na rodada anterior).
- S2 e S1 de uma data; 2 sítios sem ano de S2 registrado.
- Suporte de 1 km; sem Tier A (30 m) nesta rodada.
- Sem clima, solo, fitofisionomia IBGE como feature.
- S1 sem correção de ângulo/órbita e sem composição multi-temporal.
- Nenhuma validação independente; nenhuma execução de equação ainda.

## 7. Arquivos

- Features: `data/processed/features/features_ready_s1_prov.csv` (58 × 62).
- Melhor conjunto: `features_best.csv` (S2+terreno+histórico).
- Ablação: `data/processed/features/ablation/`.
- Transferência: `data/processed/features/domain_transfer/`.
- Curva: `data/processed/features/learning_curve/`.
- Figuras: `docs/figuras/ablation.png`, `domain_transfer.png`, `learning_curve.png`.
- Ferramentas: `tools/ablation.py`, `tools/domain_transfer.py`,
  `tools/learning_curve.py` (reescrito).
