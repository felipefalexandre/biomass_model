# 76 — Desenho e aptidão dos sítios ORNL modernos (FN 2015 e PAR 2018)

**Status:** desenho resolvido pela Tabela 1 oficial do pacote ORNL. **FN_A01 2015 foi
desbloqueado e validado** (`docs/77`); **PAR_A01 2018 segue bloqueado** (altura em 14%).
A alometria de palmeira foi corrigida.

## 1. Desenho oficial (Tabela 1 de `comp/Forest_Inventory_Brazil.pdf`)

| Sítio | Parcela | n | DBH mín. parcela | Subparcela | DBH mín. subparcela |
|---|---|---:|---:|---|---:|
| **FN_A01_2015** | 50×50 m (0,25 ha) | 36 | 35 cm | **5×50 m (0,025 ha)** | 10 cm |
| PAR_A01_2018 | 50×50 m | 40 | 35 cm | 20×50 m (0,10 ha) | 10 cm |
| SAN_A01_2014_2016 | 50×50 m | 8 | 35 cm | 5×50 m (0,025 ha) | 10 cm |
| TAP_A03_2015_2018 | 50×50 m | 10 | 10 cm | 20×50 m (0,10 ha) | 10 cm |

O readme do FN diz “2 × 50 m”, mas a tabela autoritativa diz **5 × 50 m = 0,025 ha**. A
densidade de 10–35 cm a 0,025 ha fica em **~440 fustes/ha** (p50), coerente com a Amazônia;
em 0,01 ha daria ~1.100/ha (alta) e em 0,10 ha ~110/ha (baixa). O desenho de 0,025 ha é o
consistente com os dados.

## 2. FN 2015: desbloqueado

- UTM com separador de milhar reconstruído (parte inteira E=6, N=7 dígitos), validado na
  parcela 1 contra o KMZ (**erro 14,9 m**); demais por reconstrução UTM.
- AGBD a 0,025 ha (Chave 2005 + WSD GWDD; palmeiras/lianas excluídas): **p50 = 146 Mg/ha**
  (mín 2,8; máx 315,8), 31 parcelas com árvores vivas e altura.
- Dois agrupamentos espaciais (~−55,10/−12,25 e −54,19/−11,85).
- MapBiomas 2015: 28 parcelas classe 3 (floresta) e 3 classe 21 (mosaico, fora do domínio 3/4).
- **S2 do ano de referência é indisponível** (L2A começa em 2017); usa-se S2 2017 (**lag 2**),
  que é exatamente o protocolo do treino (as linhas de 2015 em `features_ready_prov.csv` têm
  `prov_s2_lag = 2`).
- Validação externa executada em `docs/77`.

## 3. PAR 2018: altura parcial → usado como sensibilidade

O desenho é explícito (20×50 m), mas a **altura existe em apenas 221 de 1.556 árvores
(14%)** com DBH ≥ 10 cm. AGB por Chave 3-var não é calculável direto para 86% das árvores.
Para não imputar silenciosamente, foi usada uma **relação H–D explícita** ajustada no PAR 2013
(`H = 2,989·DBH^0,531`, R² 0,50), marcada por parcela (`HD_PAR2013`). O resultado é tratado
como **sensibilidade**, não como alvo de referência; ver `docs/80`.

## 4. Correção da alometria de palmeira

`palm_agb` aplicava o DAP em **cm** numa equação calibrada em **metros** (~100 Mg para uma
palmeira de 22 cm). Corrigido para `DAP/100`; agora 22 cm → **19 kg**. Teste em
`tests/test_allometry_stratification.py` e nota de unidade em `equacoes_alometricas.csv`.
Palmeiras/lianas seguem **excluídas** da AGB (como no adaptador canônico).

## 5. Decisão

- **FN 2015:** apto a validação; usado como primeiro sítio externo (`docs/77`). O modelo
  **não** foi promovido: viés médio pequeno, mas R² ≈ 0 e alta biomassa subestimada.
- **PAR 2018:** não usável até obter alturas.
- Demais sítios modernos: sem altura suficiente ou desenho de transecto; não priorizados.

## 6. Arquivos

- `tools/build_ornl_modern_validation.py` — parser UTM, desenho aninhado, validação por KMZ
  e gate de aptidão;
- `data/processed/validation_base/ornl_modern_plots.csv` + `.summary.json`;
- `data/processed/validation_base/fn_2015_*` (obs, features, preds; ver `docs/77`);
- `src/biomass_model/allometry/__init__.py` — correção da palmeira.
