# 116 — Plano: temperatura (e clima ERA5) no modelo anual

**Status:** infraestrutura implementada (2026-12-10): climatologia causal e layer `era5`
(`features-era5`), com testes de fixture. **Ainda não entrou no treino**: falta o NetCDF ERA5
nesta máquina (sem `~/.cdsapirc`) para rodar a extração real e o challenger. **Temperatura já
existe** no código (`features.py`, via ERA5). O `climate` do CPTEC/MERGE é **só chuva**.

## 1. Diagnóstico (o que está e o que falta)

- **ERA5 (já implementado em `features.py`):**
  - `ERA5_VARS = {t2m, tp, pev, ssrd, swvl1, swvl2, swvl3, swvl4}`;
  - `era5_features(...)` produz `era5_t2m_c`, `era5_tp_mm_day`, `era5_pev_mm_day`,
    `era5_ssrd_mj_m2_day`, `era5_swvl1..4`, além de `era5_t2m_clim`,
    `era5_precip_annual_mm`, `era5_ssrd_clim`, `era5_swvl1_clim`.
  - **Temperatura:** `era5_t2m_c` (mês da observação) e `era5_t2m_clim` (climatologia).
- **CPTEC/MERGE (`datasets/merge.py` + `feature_prep.build_climate_layer`):** entrega apenas
  **precipitação** (`clim_precip_annual_mm`, `clim_precip_dry_mm`, anomalias, médias 3/5 anos).
  **Não** há temperatura no MERGE usado aqui.
- **Treino anual (`feature_store`):** o export atual **não tem** colunas `clim_` nem `era5_`
  (0 colunas). Ou seja, chuva e temperatura **não estão no modelo** que treinamos hoje.
- **Mapa (`inference/map.py`):** já calcula `era5_features` no centróide da célula quando
  `era5_nc` é fornecido (`build_cell_features` e `build_features_30m`). A paridade é viável,
  mas o treino precisa passar a incluir as mesmas colunas.

## 2. Objetivo

Levar temperatura (e, opcionalmente, radiação/umidade do solo) do ERA5 para o conjunto de
features do modelo anual, avaliando como **challenger** com CV espacial. Não promover sem ganho
comprovado (ADR-0033).

## 3. Features candidatas

| Coluna | Descrição | Causalidade |
|---|---|---|
| `era5_t2m_c` | temperatura média do mês da observação (°C) | usa o ano da observação |
| `era5_tp_mm_day` | precipitação média diária do mês | idem |
| `era5_pev_mm_day` | evapotranspiração potencial | idem |
| `era5_ssrd_mj_m2_day` | radiação solar | idem |
| `era5_swvl1` | umidade do solo (0–7 cm) | idem |
| `era5_t2m_clim` | climatologia de temperatura | **ver correção de causalidade** |
| `era5_precip_annual_mm` | precipitação anual climatológica | idem |
| `era5_ssrd_clim` / `era5_swvl1_clim` | climatologias | idem |

- Escolher um subconjunto pequeno (evitar multicolinearidade com S2, chuva e entre si);
  testar por blocos e reportar o ranking.

## 4. Correção necessária antes de usar climatologia (leakage)

No código atual, a climatologia do ERA5 usa a janela fixa **2019–2024**:

```
span = (era5["times"].year >= 2019) & (era5["times"].year <= 2024)
```

Para observações de 2012–2018 (IFN), isso usa **anos futuros** → **vazamento temporal**. Antes de
usar `era5_*_clim` no treino, escolher uma das opções:

1. **Janela causal móvel:** climatologia = média dos N anos **anteriores** ao ano da observação
   (ex.: 10 anos, terminando em `ano−1`); ou
2. **Normal fixa anterior ao período de estudo** (ex.: 1981–2000), desde que anterior a todas as
   observações; ou
3. **Excluir** as climatologias do treino e manter só os valores do mês/ano da observação.

Registrar a escolha no manifesto do layer e nos metadados do modelo.

## 5. Integração no pipeline

1. **Builder** `build_era5_layer(store, era5_nc)` em `feature_prep.py` (layer `climate`/`era5`),
   idempotente via `store.missing`; extrair no ano da observação (`year-07-01`, como já feito).
2. **CLI:** `features-prepare --era5 <nc>` (ou `climate-build --era5`).
3. **Alinhamento temporal:** usar o mesmo `feature_year` do S2 (fallback incluído) para não
   descasar clima × óptico.
4. **Mapa:** garantir `era5_nc` em `predict_map`/`predict_map_30m`; o `check_features` valida que
   as colunas de treino existem na inferência. O mapa usa `f"{year}-07-01"` no centróide —
   documentar o descompasso de suporte (ERA5 ~9–11 km vs 30 m).
5. **Export/treino:** incluir as colunas; recalcular cobertura (`>=90%`) e `feature_na`.

## 6. Validação

- CV espacial por blocos com buffer, comparando **com × sem** clima sob o mesmo protocolo.
- Reportar MAE/RMSE/R², viés, cobertura de intervalos e AOA; por bioma/estrato quando houver n.
- Checar multicolinearidade (t2m × swvl × ssrd) e se o ranking faz sentido físico.
- Nenhuma promoção automática: challenger + comando explícito + validação independente (ADR-0033).

## 7. Critérios de aceite

1. Layer `climate`/`era5` presente para ≥95% das IFN por bioma, no `feature_year` correto.
2. Climatologia **causal** (sem anos futuros) ou explicitamente excluída do treino.
3. Paridade treino↔mapa validada por `check_features` no mapa 30 m.
4. Ganho documentado (ou resultado negativo registrado) em CV espacial, com ranking.
5. Testes cobrindo extração, causalidade da janela e idempotência.

## 8. Riscos e limitações

- **Suporte** ERA5 (~0,1° ≈ 9–11 km) muito maior que 30 m; é contexto climático, não detalhe local.
- **Proxy de data:** `ano-07-01` representa o mês no composto anual; declarar a aproximação.
- **Vazamento temporal** se a climatologia fixa for mantida (seção 4).
- **Multicolinearidade** com chuva/umidade/S2; testar subconjuntos.
- O MERGE/CPTEC aqui **não** tem temperatura; se for exigência usar CPTEC, seria outro produto,
  não o atual.

## 9. Passos sugeridos

1. Corrigir a janela de climatologia (causal) em `features.py` ou parametrizá-la.
2. Implementar `build_era5_layer` + CLI + testes com NetCDF fixture pequeno.
3. Exportar, treinar challenger, imprimir ranking e comparar com o benchmark.
4. Se houver ganho, avaliar promoção; senão, manter como experimental e documentar.

## 10. Implementação (2026-12-10)

- `features.era5_features(..., climatology="causal", clim_years=10)`:
  - `causal` usa os N anos **anteriores** ao ano da observação (`ano-N .. ano-1`);
  - `fixed` preserva a janela do protótipo (`CLIM_FIXED_WINDOW = (2019, 2024)`);
  - mês/ano ausente no NetCDF vira `NaN` (não derruba o lote).
- `feature_prep.build_era5_layer(store, nc)`:
  - layer `era5`, idempotente via `store.missing`;
  - alinha o ano ao `feature_year` do layer `static` (fallback de S2), depois
    `reference_date`/`year`; registra `year_used_era5` (nome fora dos prefixos de
    feature para não virar preditor);
  - reprocessa automaticamente linhas cujo `year_used_era5` ficou diferente do
    `feature_year` atual (ex.: lote de S2 chegou depois); `--force` refaz tudo;
  - manifesto grava `climatology`, `clim_years` e `reference_month`.
- CLI `features-era5 --area biome --era5 <nc> [--climatology causal|fixed] [--clim-years 10]`.
- **Paridade treino↔mapa:** `annual-map --era5 <nc> --era5-climatology causal` usa a mesma
  janela do layer de treino (default causal). Quem treinar com `fixed` precisa passar
  `--era5-climatology fixed` no mapa.
- Testes `tests/test_era5.py`: janela causal (sem ano futuro), janela fixa legada, mês ausente → NaN,
  alinhamento com `feature_year` e idempotência. **Sem execução real** por falta do NetCDF/credencial
  CDS nesta máquina; o challenger (passo 3) depende desse insumo.
