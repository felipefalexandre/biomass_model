# 77 — Primeira validação externa de sítio: FN_A01 2015

**Status:** executada. O modelo Amazônia **não é promovido**. A validação externa revela um
**gap de generalização**: o nível médio está próximo, mas o modelo **não ordena** a variação
de AGB dentro do sítio (R² ≈ 0) e subestima a alta biomassa. Este é o primeiro teste em sítio
que nunca entrou no treino.

## 1. Montagem

- **Sítio:** FN_A01 (Feliz Natal, MT), inventário 2015, 36 parcelas de 50×50 m.
- **Desenho oficial** (Tabela 1 do pacote ORNL, `docs/76`): DBH ≥ 35 cm na parcela de 0,25 ha
  e DBH ≥ 10 cm na **subparcela de 5×50 m = 0,025 ha** (o readme “2×50 m” é erro).
- **Alvo:** AGBD por parcela com Chave 2005 (3 variáveis) + WSD GWDD; **palmeiras/lianas
  excluídas**; alturas `Htot` (fallback `Hcom`). 31 parcelas com árvores vivas e altura;
  AGBD **p50 = 146 Mg ha⁻¹** (mín 2,8; máx 315,8). `1 Mg ha⁻¹ = 1 t ha⁻¹`.
- **Coordenadas:** UTM do FN reconstruído (separador de milhar), validado na parcela 1 contra
  o KMZ (erro 14,9 m); demais por reconstrução. Há **dois agrupamentos** (~−55,10 e −54,19).
- **Features:** S2 (conjunto de 2017, **lag 2**), DEM e histórico MapBiomas 2007–2014,
  `half_m = 500` (~1 km), 22 features base, **0 NA**. O lag 2 é **coerente com o treino**:
  todas as linhas de 2015 em `features_ready_prov.csv` usaram S2 de 2017 (`prov_s2_lag = 2`).
- **Modelo:** `amazon_maraca` (Amazônia; treinado em 35 UAs, inclui 6 células de Maracá).
  **FN nunca entrou no treino.**
- **Domínio:** MapBiomas 2015 → 28 parcelas classe 3 (floresta) e 3 classe 21 (mosaico de
  usos, **fora do domínio 3/4**).

## 2. Resultados

### 2.1 Por parcela

| Conjunto | n | viés (Mg/ha) | RMSE | MAE | R² | AOA dentro |
|---|---:|---:|---:|---:|---:|---:|
| Todas | 31 | +8,2 | 77,7 | 61,8 | −0,044 | 29/31 |
| **Domínio (classe 3)** | 28 | **−6,2** | **67,1** | 53,2 | **−0,054** | 27/28* |
| Fora do domínio (cl. 21) | 3 | +142,4 | 142,7 | 142,4 | — | — |

\* a fração de AOA total é 29/31; 26 parcelas estão simultaneamente no domínio e na AOA.

### 2.2 Agregando parcelas em células de ~1 km (suporte da feature)

| Conjunto | n células | viés | RMSE | MAE | R² |
|---|---:|---:|---:|---:|---:|
| Todas | 9 | +13,9 | 80,5 | 66,0 | −0,064 |
| Domínio (classe 3) | 8 | −2,2 | 69,0 | 56,5 | −0,047 |

A agregação para 1 km **não recupera R²**: o problema não é só o descompasso de suporte.

### 2.3 Por agrupamento espacial

| Cluster | n | viés | RMSE | R² |
|---|---:|---:|---:|---:|
| A (~−55,10) | 15 | +49,9 | 88,3 | −0,273 |
| B (~−54,19) | 16 | −30,9 | 66,1 | −0,304 |

## 3. Interpretação

1. **Nível médio razoável:** no domínio, o viés é pequeno (−6,2 por parcela; −2,2 por célula).
2. **Sem habilidade de ordenação:** R² ≈ 0 (levemente negativo). As previsões ficam numa faixa
   estreita (**135–173 Mg/ha**) enquanto o observado vai de 2,8 a 315,8. O modelo **regride à
   média** e não distingue parcela de 36 de parcela de 270 Mg/ha.
3. **Alta biomassa subestimada:** parcelas observadas de 200–316 Mg/ha recebem previsão de
   ~135–160 (resíduos de −60 a −172); parcelas baixas são superestimadas.
4. **Domínio importa:** as 3 parcelas classe 21 (mosaico, AGBD 2,8/6,9/15) são previstas em
   ~148 → viés +142. A máscara MapBiomas 3/4 é indispensável; a AOA só sinalizou 2 delas.
5. **Não estacionário entre agrupamentos:** A superestima (+50), B subestima (−31). Um único
   modelo Amazônia não captura essa variação.

## 4. Limitações

- **Suporte:** alvo de 0,25 ha vs features de ~1 km; agrava a variância, mas não explica todo o R²≈0.
- **Temporal:** S2 de 2017 para inventário de 2015 (lag 2), igual ao protocolo do treino.
- **Alometria:** Chave 2005 + WSD GWDD, palmeiras/lianas excluídas (viés negativo conhecido).
- **Coordenadas:** só a parcela 1 validada por KMZ; dois agrupamentos; n pequeno (31 parcelas, 9 células).
- **Alvo de campo** também tem incerteza (equação, WSD, altura).

## 5. Decisão

- **Não promover** o modelo a partir deste resultado.
- Manter `amazon_maraca` como challenger/validação; o champion benchmark permanece.
- Registrar o gap: **o modelo é bom em nível médio, mas não em variação/ranking externa** —
  consistente com a subestimação de alta biomassa já observada (`docs/72`, `docs/74`).
- Estágio CEOS: validação externa de sítio **tentada** (não apenas planejada), com métricas
  honestas; o produto **não** está apto a MRV.

## 6. Reprodução

```bash
# 1) observações só do FN (31 parcelas, AGBD a 0,025 ha)
python tools/build_ornl_modern_validation.py \
  --data-dir .../Forest_Inventory_Brazil_2007/data \
  --coords data/reference/ornl_sites_coords.csv \
  --out data/processed/validation_base/ornl_modern_plots.csv

# 2) S2 + DEM por parcela (S2 cai para 2017: lag 2 do protocolo)
python tools/fetch_target_features.py \
  --observations data/processed/validation_base/fn_2015_obs.csv \
  --out-dir data/processed/validation_base/fn_rasters --size 128 --max-cloud 80

# 3) features (MapBiomas Coleção 11 local; janela ~1 km)
python -m biomass_model.cli features-observations \
  --observations data/processed/validation_base/fn_2015_obs.csv \
  --out data/processed/validation_base/fn_2015_features.csv \
  --optical-dir data/processed/validation_base/fn_rasters/s2 --optical-pattern "{site}.tif" \
  --dem-dir data/processed/validation_base/fn_rasters/dem --dem-pattern "{site}.tif" \
  --mapbiomas-dir "C:\Users\FerreiraF1\Documents\Mapbiomas\Mapbiomas_Uso_do_Solo" \
  --half-m 500 --history-start 2007 --history-end 2015

# 4) previsão (FN fora do treino) + métricas/AOA
python -m biomass_model.cli predict-field \
  --model data/processed/features/biome_models/amazon_maraca.joblib \
  --csv data/processed/validation_base/fn_2015_features.csv \
  --out data/processed/validation_base/fn_2015_preds.csv
```

## 7. Arquivos

- `docs/76_ornl_modern_limites_validacao.md` — desenho e desbloqueio do FN;
- `data/processed/validation_base/ornl_modern_plots.csv` + `.summary.json`;
- `data/processed/validation_base/fn_2015_obs.csv`;
- `data/processed/validation_base/fn_2015_features.csv` + `.summary.json`;
- `data/processed/validation_base/fn_2015_preds.csv` + `.json`;
- `data/processed/validation_base/fn_rasters/` (S2/DEM por parcela; artefatos locais, fora do Git).
