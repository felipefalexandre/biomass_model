# 80 — Segundo sítio externo: PAR_A01 2018 (altura H–D explícita)

**Status:** executado como **sensibilidade**. O PAR 2018 não tem altura medida para ~86%
das árvores; usamos uma relação altura–diâmetro (H–D) explícita do PAR 2013, marcada em cada
parcela. O modelo **superestima fortemente** uma floresta degradada do leste amazônico.

## 1. Método

- **Altura:** H–D ajustada no PAR_A01 2013 (transectos): `H = 2,989 · DBH^0,531`
  (n = 687; R² = 0,50; RMSE = 6,0 m). Aplicada aos DAP de 2018 quando `Htot` ausente.
  Fração de altura **medida** por parcela: média **0,15**; o restante é `HD_PAR2013`
  (registrado em `quality_flags`).
- **Desenho** (Tabela 1 oficial): DBH ≥ 35 cm em 0,25 ha; DBH 10–35 cm em subparcela
  20×50 m (0,10 ha). Palmeiras/lianas excluídas.
- **Alvo:** AGBD Chave 2005 + WSD GWDD; 40 parcelas; p50 **68,4 Mg/ha** (5,3–210,2).
- **Features:** S2 **2018** (ano de referência), DEM e MapBiomas (histórico 2007–2017),
  `half_m = 500`; 0 NA. Todas as 40 parcelas são MapBiomas classe 3.
- **Modelo:** `amazon_maraca`, **PAR fora do treino**.

## 2. Resultado (40 parcelas, domínio classe 3)

| Métrica | Valor |
|---|---:|
| Observado p50 | 68,4 Mg/ha |
| Previsto p50 | 203,6 Mg/ha |
| Viés | **+131,9** |
| RMSE | 138,8 |
| MAE | 132,3 |
| R² | **−8,79** |
| R² após remover viés | +0,05 |
| AOA | 38/40 |

A previsão fica numa faixa estreita (**194–217**), independentemente do observado (5–210).

## 3. Interpretação

1. **Superestimação massiva** de uma floresta degradada: o modelo, treinado majoritariamente
   em florestas íntegras (IFN), atribui ~205 Mg/ha a um sítio com ~68 Mg/ha observado.
2. **Sem ranking:** R² ≈ −8,8; após remover o viés, +0,05. A faixa prevista quase não varia.
3. **Contraste com o FN:** FN (íntegro) teve viés −6; PAR (degradado) tem viés +132. O erro
   é dominado pela **condição da floresta/degradação**, não só pelo sítio.
4. **Cautela de imputação:** 86% das alturas são H–D (R² 0,50), o que adiciona incerteza ao
   alvo; ainda assim, o viés é muito maior do que essa incerteza.

## 4. Decisão

- **Não promover.** O segundo sítio externo confirma **falha de generalização em florestas
  degradadas/logadas**.
- Para corrigir, o treino precisa de **sítios degradados** (e/ou feature de distúrbio), não
  apenas de uma feature estrutural (item 1 deu negativo, `docs/79`).
- A validação do PAR é **sensibilidade com H–D explícita**; obter alturas reais continua
  sendo o caminho ideal.

## 5. Arquivos

- `tools/build_par2018_hd_validation.py` — H–D + AGBD aninhada + observações;
- `data/processed/validation_base/par_2018_obs.csv` + `.summary.json`;
- `data/processed/validation_base/par_2018_features.csv` + `par_2018_preds.csv`;
- `data/processed/validation_base/par_rasters/` (S2/DEM por parcela; local, fora do Git).
