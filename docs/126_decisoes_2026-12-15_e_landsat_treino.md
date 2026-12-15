# 126 — Decisões de 2026-12-15: proximidade, RAINFOR, ORNL 2018 e linha Landsat

**Status:** decisões registradas e execução em andamento (2026-12-15). Continua `docs/125`.
Nenhum modelo é promovido nesta etapa.

## 1. Decisões registradas

1. **Proximidade ao treino — confirmado 25 km como critério principal**, com
   sensibilidade em 5 e 10 km. Implementado em `tools/audit_validation_proximity.py`
   (`--primary-buffer-km 25`, `--buffers-km 5,10,25`), com colunas
   `near_training_primary`/`validation_primary_kept`. Sumários rerodados:
   `data/reference/validation/validation_proximity_summary.json`: 39/185 excluídos a
   ≤25 km, 146 mantidos (os 6/9 Maracá train + 30/77 PLOS + ...); no conjunto congelado
   `frozen_pre2017_proximity_summary.json`: 23/104 excluídos, 81 mantidos (PLOS 23/50
   excluídos; CEDA/FN 0).
2. **RAINFOR — opção (c):** manter **somente AGB total por parcela, sem Mg/ha**, sem
   imputação, até obter área/altura/WD dos metadados. Tabela versionada:
   `data/reference/validation/rainfor_plots_agb_total.csv` (29 parcelas; 9.461,7 Mg totais;
   `agb_mg_ha` vazio/NaN; `evidence_tier=T3`, `fit_for_use=equation`). Cartão de fonte
   atualizado em `data/reference/inventarios_esquema.csv`.
3. **ORNL — excluir 2018 até alturas medidas:** `AND_A01_2018` (maior cobertura de altura,
   75,5%) e os demais site-anos 2018 ficam excluídos; lista em
   `data/reference/validation/ornl_recent_2018_exclusions.csv`. Não há validação recente
   ORNL ORNL 2018 neste ciclo. `data/reference/inventarios_esquema.csv` atualizado.
4. **Landsat — sim, se houver possibilidade de ganho:** foi iniciada a extração Landsat
   C2 L2 para o treino `strict` (517 IFN + 9 Maracá; 526 pontos), com o mesmo protocolo
   da linha congelada pré-2017 (mediana ±45 dias, `qa_pixel`, grade 30 m, janela 3×3;
   data nominal de estação seca 15/08/ano nas IFN com apenas ano; Maracá 15/01/2019,
   censo 4). Protocolo e resultado em `tools/extract_landsat_training.py`,
   `data/processed/landsat_training/` e §2 abaixo.

## 2. Teste de ganho incremental e modelo Landsat de referência

- `tools/extract_landsat_training.py` gera `ls_*` (32 features), terreno e MapBiomas/
  `mb_traj` para os 526 pontos do `strict`.
- `tools/evaluate_landsat_strict.py` monta dois cenários:
  1. **`strict_ls`**: features do baseline strict + `ls_*` (teste de ganho incremental
     contra `models_strict`, mesmos 517 IFN + 9 Maracá, mesmo protocolo de folds).
  2. **`strict_lsref`**: somente `ls_*`, terreno e MapBiomas/`mb_traj` (features comuns
     à tabela congelada), para treinar um **modelo Landsat de referência** e aplicá-lo a
     PLOS/CEDA/FN, filtrando validação dentro de 25 km do treino e reportando por fonte
     e região.
### 2.1 Extração Landsat do treino

- `data/processed/landsat_training/landsat_train_features.csv`: **526 linhas × 64
  colunas** (32 features `ls_*` + terreno + MapBiomas/`mb_traj`), 526/526 requisições
  concluídas; 42 falhas de DEM/3 casos de nuvem recuperados com retry/fallback de data
  nominal. **3 linhas IFN ficaram com `ls_*` NaN** (`ifn:RR_156`, `ifn:MA_30`,
  `ifn:MA_293`; sem pixels válidos no composto Landsat) e foram excluídas do teste
  pareado; restam **523 linhas úteis (514 IFN + 9 Maracá)**.
- Cópia versionada: `data/reference/validation/landsat_train_features.csv` (463 KB),
  `landsat_train_manifest.json`, `landsat_evaluation_summary.json`,
  `landsat_ref_metrics.csv`.

### 2.2 Ganho incremental (mesmas linhas de treino, folds idênticos)

| Cenário | Modelo | n | CV R² | CV RMSD | Maracá viés | Maracá RMSD | Maracá R² |
|---|---|---:|---:|---:|---:|---:|---:|
| baseline strict | amazon_baseline | 151 | 0,251 | 84,1 | −92,2 | 94,3 | −1,79 |
| baseline matched | amazon_baseline | 148 | 0,267 | 83,0 | −84,1 | 86,6 | −1,35 |
| **+ Landsat** | amazon_baseline | 148 | **0,287** | **81,8** | **−75,2** | **78,3** | **−0,92** |
| baseline strict | amazon_maraca | 157 | 0,272 | 87,7 | +15,6 | 43,0 | 0,421 |
| baseline matched | amazon_maraca | 154 | 0,300 | 85,9 | +14,8 | 50,0 | 0,214 |
| **+ Landsat** | amazon_maraca | 154 | **0,330** | **84,0** | **+2,7** | **43,1** | **0,416** |
| baseline strict | cerrado | 361 | 0,160 | 41,4 | — | — | — |
| **+ Landsat** | cerrado | 361 | **0,168** | **41,3** | — | — | — |

- **Leitura:** adicionar `ls_*` traz ganho modesto na CV (Amazon +0,021/+0,030;
  Cerrado +0,008) e melhora o holdout interno Maracá no `amazon_maraca`
  (R² 0,214→0,416; viés +14,8→+2,7), mas **é challenger** — Maracá é holdout interno
  de 3 células, não validação independente; nenhuma promoção. Os 3 pontos sem Landsat
  foram excluídos dos dois lados (baseline matched × +Landsat).

### 2.3 Modelo Landsat de referência na linha pré-2017 (primary_kept ≤25 km)

O modelo `strict_lsref` usa apenas `ls_*`, terreno e MapBiomas/`mb_traj` (sem
S2/clima/ERA5); CV: Amazon baseline 0,207 / amazon_maraca 0,214 / Cerrado **−0,014**
(mais fraco que o baseline S2) — serve só como referência histórica.

| Modelo | Fonte / região | n | R² | RMSE | Viés | AOA |
|---|---|---:|---:|---:|---:|---:|
| cerrado | PLOS2018 (27; BA/DF/GO/MA/MG/MT/PI/TO) | 27 | **−2,97** | 16,3 | +10,3 | 0,19 |
| amazon_baseline | CEDA Manaus-AM 2014 | 23 | **−3,44** | 74,4 | **+50,2** | 1,00 |
| amazon_baseline | ORNL FN2015 (Feliz Natal-MT) | 31 | **0,33** | 62,2 | +10,5 | 0,97 |
| amazon_baseline | Amazonia (CEDA+FN) | 54 | −0,18 | 67,7 | +27,4 | 0,98 |
| amazon_maraca | Amazonia (CEDA+FN) | 54 | −0,25 | 69,6 | +31,8 | 0,98 |

- **Leitura:** o modelo Landsat de referência ordena parcialmente FN (R² 0,33) mas
  superestima CEDA (+50 Mg/ha) e não ordena PLOS (R² −3; faixa de AGB baixa); não é
  produto nem validação pronta. A AOA alta na Amazônia não deve ser lida como acurácia.
- Por região/fonte completos em `data/reference/validation/landsat_ref_metrics.csv`
  (também por BA/DF/GO/MA/MG/MT/PI/TO para PLOS).
- **Sensibilidade ao buffer de proximidade (decisão 1):** PLOS cerrado >5 km n=49
  R² −1,75/RMSE 16,7/viés +8,1; >10 km n=46 R² −1,96/17,0/+8,4; >25 km principal n=27
  R² −2,97/16,3/+10,3. Amazon (CEDA+FN) tem todos os pontos >25 km, então métricas
  idênticas em 5/10/25 km (baseline R² −0,18/RMSE 67,7/viés +27,4; maraca R² −0,25/69,6/+31,8).

## 3. Limitações

- Landsat de treino usa data nominal de estação seca (IFN têm só ano); a linha
  pré-2017 usa datas reais (PLOS/FN) ou fallback de estação seca (CEDA). O descompasso
  de data/sazonalidade é declarado e limita interpretação de ganho fino.
- O modelo Landsat de referência usa apenas features ópticas Landsat + terreno +
  MapBiomas (sem clima/ERA5), porque a tabela congelada não inclui essas camadas.
- PLOS e FN não têm polígono de parcela; a extração usa janela 3×3 (~0,81 ha), não a
  área da parcela. CEDA usa `polygon_mask` (mediana 4 px ≈ 0,36 ha contra 0,60 ha).
- Testes de ganho incremental continuam challenger; promoção exige validação independente
  e ADR-0033.

## 4. Arquivos e decisões atualizadas

- Código/ferramentas: `tools/extract_landsat_training.py`,
  `tools/evaluate_landsat_strict.py`, `tools/audit_validation_proximity.py` (default 25 km);
- Tabelas versionadas: `data/reference/validation/rainfor_plots_agb_total.csv`,
  `ornl_recent_2018_exclusions.csv`, `validation_proximity_summary.json`,
  `frozen_pre2017_proximity_summary.json`, `landsat_train_features.csv`,
  `landsat_train_manifest.json`, `landsat_evaluation_summary.json`,
  `landsat_ref_metrics.csv`;
- Modelos/artefatos locais (fora do Git): `data/processed/features/train_611_temporal/
  {strict_ls,strict_ls_matched,strict_lsref,models_strict_ls,models_strict_ls_matched,
  models_strict_ls_ref,models_landsat_ref}/`;
- `docs/125` §6 atualizado; `data/reference/inventarios_esquema.csv` atualizado;
  `HANDOFF.md` §11.59.
