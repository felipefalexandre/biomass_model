# 116 — Plano: temperatura (e clima ERA5) no modelo anual

**Status:** executado em 2026-12-11. Layer `era5` construído para **4.403** amostras de
Amazônia/Cerrado (98,2% das 4.483; cobertura 99,8% entre as que têm ano), com climatologia
**causal**. Challenger final com **408 amostras prontas** (367 Cerrado + 41 Amazônia/Maracá):
o conjunto completo melhora o Cerrado (CV R² **0,122 → 0,142**) mas **piora o holdout Maracá**.
A ablação mostra que **`t2m` isolado** é o melhor compromisso (Cerrado 0,124; Maracá R² 0,559).
**Nada promovido.** **Decisão seguinte (ADR-0037, docs/117):** chuva operacional passa a ser
**somente MERGE/CPTEC**; o ERA5 fica para temperatura, radiação, PET e umidade do solo, e
`era5_tp_mm_day`/`era5_precip_annual_mm` foram removidos do layer/modelo.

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
  alinhamento com `feature_year`, realinhamento quando o S2 chega depois e idempotência.

## 11. Execução real (2026-12-10)

### 11.1 Aquisição

- Credencial CDS validada com um download de teste (Maracá 2019).
- `era5-bbox` para a extensão dos pontos de Amazônia/Cerrado:
  oeste −73,3, leste −41,2, sul −24,5, norte 4,35, **2004–2025**, 8 variáveis mensais.
- Saída: `data/reference/era5/era5land_monthly_2004_2025_amz_cerrado.nc` (**409 MB**,
  264 meses, grade 289×322 em 0,1°). Manifesto e NetCDF ficam fora do Git.

### 11.2 Layer `era5`

- `features-era5 --biome Amaz` + `--biome Cerrado`, `causal`, `clim_years=10`.
- **4.411 linhas** no layer (1.946 Amazônia + 2.460 Cerrado + 5 do teste): **4.403** com
  `era5_t2m_c`; **80 sem clima** = 72 sem ano (IFN Cerrado sem `reference_date` e sem
  `feature_year`) + 8 em células costeiras mascaradas do ERA5-Land.
- Cobertura entre as amostras com ano: **99,8%**. Maracá: **9/9**.
- Topografia do ano: predomina 2017/2018 no Cerrado e 2018 na Amazônia; a climatologia causal
  usa 10 anos anteriores (ex.: 2008–2017 para 2018).

### 11.3 Primeira rodada (provisória, 221 amostras)

Antes de o lote de S2 fechar: Cerrado 180 linhas, Amazônia 41. O clima levou a CV do Cerrado de
−0,137 para −0,069 e piorou o holdout Maracá (R² 0,531 → 0,114 no `amazon_baseline`). Já
indicava o padrão final: ganho no Cerrado, perda na transferência amazônica.

### 11.4 Challenger final (408 amostras prontas)

Após o lote: **190 ok + 10 retentativas ok** (erros de conexão), `static` com **411** linhas e
**408 amostras prontas** (367 Cerrado; 31 IFN Amazônia + 9 Maracá). Comparação no **mesmo
conjunto**, mesmos folds espaciais, com e sem as 13 colunas `era5_*`:

| Modelo | n | CV R² sem → com | CV RMSD sem → com | Maracá viés sem → com | Maracá RMSD sem → com | Maracá R² sem → com |
|---|---:|---:|---:|---:|---:|---:|
| amazon_baseline | 31 | 0,273 → **0,283** | 82,3 → 81,8 | −1,9 → **−38,5** | 38,7 → **53,1** | 0,531 → **0,114** |
| amazon_maraca | 37 | 0,084 → **−0,040** | 90,9 → 96,9 | +24,1 → +35,3 | 55,1 → 58,8 | 0,047 → **−0,085** |
| cerrado | 367 | 0,122 → **0,142** | 42,1 → **41,6** | — | — | — |

Ranking: no `amazon_maraca`, `era5_precip_annual_mm` é a **1ª** feature (0,161); no Cerrado,
`era5_ssrd_mj_m2_day` (0,054), `era5_ssrd_clim` (0,045), `era5_precip_annual_mm` (0,033) e
`era5_swvl1_clim` (0,030) entram no topo, atrás de `cat_fitofisionomia_group_forest` (0,194).

**Leitura:** o ganho no Cerrado é **pequeno e consistente** (+0,020 R², −0,5 Mg/ha RMSE) e o
clima entra no ranking; mas **piora a transferência para Maracá** na Amazônia — o sinal
climático é regional e o holdout é um único sítio. Não há evidência para promoção (ADR-0033);
fica como challenger.

### 11.5 Limitações e próximo passo

- 8 pontos costeiros sem célula ERA5-Land válida; 72 IFN sem ano não entram até ter
  `reference_date`/`feature_year`.
- A base de treino ainda é pequena (408), sobretudo na Amazônia (41); o resultado do Cerrado
  deve ser reavaliado com mais sítios e validação independente.
- Para o mapa, usar `annual-map --era5 <nc> --era5-climatology causal`; sem isso o
  `check_features` falha ou a paridade quebra.
- Artefatos locais: `data/processed/features/clim_check2/{with_clim,no_clim}/biome_models.json`
  e os logs correspondentes (a rodada provisória está em `clim_check/`).

### 11.6 Ablação do clima (408 amostras) — histórica

> **Superada em parte pelo docs/117:** a chuva do ERA5 foi descartada; a chuva operacional é do
> MERGE/CPTEC. A tabela abaixo serve para mostrar por que a chuva do ERA5 saiu.

Para separar o efeito das famílias de variáveis, rodamos subconjuntos com os mesmos folds:

| Cenário | Cerrado CV R² | Amazônia CV R² | Maracá viés | Maracá RMSD | Maracá R² |
|---|---:|---:|---:|---:|---:|
| sem ERA5 | 0,122 | 0,273 | −1,9 | 38,7 | **0,531** |
| ERA5 completo | **0,142** | 0,283 | −38,5 | 53,1 | 0,114 |
| só `t2m` | 0,124 | 0,266 | **−0,7** | **37,5** | **0,559** |
| só radiação (`ssrd`) | **0,166** | 0,312 | −42,7 | 55,1 | 0,047 |
| só água (`tp`/`precip`/`swvl`) | 0,106 | 0,264 | −15,1 | 41,6 | 0,457 |
| sem precipitação | 0,147 | 0,282 | −38,2 | 52,1 | 0,150 |
| só mensais (sem clim/`precip_annual`) | 0,111 | 0,223 | +3,3 | 39,5 | 0,511 |

**Leitura:**

- O **ERA5 completo** melhora o Cerrado mas o dano ao holdout Maracá vem principalmente da
  **precipitação anual/climatologias** (regionais e específicas do sítio).
- **`t2m` isolado** é o melhor compromisso: mantém/levanta o holdout Maracá (R² 0,559) e não
  piora o Cerrado (0,124 vs 0,122 sem clima).
- **Radiação** é a melhor para o Cerrado (0,166), mas o pior no Maracá; só faz sentido se o
  produto for explicitamente por bioma e houver validação independente.
- Recomendação operacional: testar **`t2m` (`era5_t2m_c` + `era5_t2m_clim`)** como challenger
  principal; manter radiação/água como experimentos. Nada promovido.
