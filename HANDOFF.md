# HANDOFF — estado do projeto e como retomar

**Atualizado:** 2026-12-18 - **Ultimo commit:** consulte git log -1 - **Branch:** main
**Repo:** https://github.com/felipefalexandre/biomass_model · **Clone local:** ajuste ao seu caminho
**Testes:** `python -m pytest` → 451 passed (2026-12-18; `junit_ci_local.xml` `3c3d7795…` via CI local somente leitura com `--with-integrity --with-coverage`).

Leia este arquivo antes de qualquer ação. Ele resume o que foi feito, onde estão os dados, o
que está validado e qual é o próximo passo. Não reinicie o projeto nem sobrescreva resultados.

> **Runbook operacional de retomada (D-T78, Passo 59; base D-T60):** `data/reference/validation/operational_runbook_v2.json`
> (`sha256=1d351f40…`; docs/187; v1 `3e51c4f1…` preservado). Execute `python tools/build_runbook.py --verify` antes de retomar;
> comandos condicionados a estado/data, marcos M1–M5, prazos 2027-01-31/2027-02-10 e proibições
> (sem `g2_closed=true` sem dado real, sem retreino sem `d_t7_acceptance_v1` assinado, sem promoção
> sem G2 final + gate R-02).

> **Atualização 2026-11-24 — revisão de escopo e reimplementação:** auditoria de aderência em
> [`docs/46_auditoria_aderencia_escopo.md`](docs/46_auditoria_aderencia_escopo.md). Decisões
> aprovadas: campo é referência primária (ADR-0027); produto por polígono é de primeira classe
> (ADR-0028); fitofisionomia IBGE (ADR-0029); 30 m oficial e 1 km experimental (ADR-0030); foco em
> AGB e inventários 2000+ (ADR-0031); ingestão canônica (ADR-0032). O estado anterior é **baseline
> A0 experimental**, não produto de AGB real. Foram adicionados `inventory/`, `allometry/`,
> `stratification/` e `aggregation/`, além dos comandos `inventory` e `polygon`. As recomendações
> antigas de expandir mapas/features ficam subordinadas à base observacional e à validação.

---

## 1. Objetivo atual (escopo fechado)

- **Produto:** mapa raster anual de **AGB (Mg ha⁻¹) por pixel**, a partir de dados abertos do
  próprio ano. O usuário soma/poligoniza depois; **não** é produto separado.
- **GEDI:** usado apenas como referência de calibração/avaliação. **Nunca** como feature/prior no
  inference (ADR-0022).
- **Desmatamento/reflorestamento:** **fora do escopo**. Mapas/modelos de atividade são externos;
  a biomassa é insumo. Não estimar, prever ou detectar desmatamento (ADR-0021 revisado).
- **MRV:** requisitos **do produto de biomassa** são obrigatórios (G0–G7 em `docs/44`):
  escopo, proveniência, validação, incerteza, estratificação, reprodutibilidade, QA/QC, auditoria.
  Atividade, adicionalidade, leakage e permanência continuam externas.
- **Escala:** 30 m oficial; 1 km experimental/diagnóstico (ADR-0030, 2026-11-24). O domínio é a máscara de
  vegetação (ADR-0038): **todas as classes de vegetação** de `VEGETATION_CLASSES` em
  `src/biomass_model/vegetation_mask.py` (naturais, pastagem, agricultura e mosaico); não vegetação (água,
  urbano, mineração, solo exposto, afloramento rochoso e demais excluídas explícitas + desconhecidas) fica
  fora. Fitofisionomia é camada separada (ADR-0025).
- **Decisão do usuário (2026-12-15):** o critério é vegetação × não vegetação; classes de vegetação sem
  suporte amostral podem ser excluídas/declaradas "sem cálculo" com área e motivo. Não há "classe 2" na
  legenda da Coleção 11; a classe 6 (Floresta Alagável) integra as naturais desde o adendo do ADR-0038.
  **Pendência de implementação:** a máscara ainda não está ligada ao contrato/mapa (bundles com
  `domain_classes=None`; defaults antigos 3/4 no código) — ver `docs/128`/`docs/130` (R-01).

---

## 2. Ambiente

- Python: `C:\Python315\python.exe` (3.15). Executar com `$env:PYTHONPATH="src"` no repo.
- Libs: rasterio, geopandas, numpy, pandas, scikit-learn, scipy, pyproj, netCDF4, pystac-client,
  planetary-computer, cdsapi, earthaccess. `h5py` **não** instala (GEDI é lido via rasterio HDF5).
- Credenciais (fora do repo; **não** imprimir):
  - CDS: `C:\Users\Felipe\.cdsapirc` (funciona).
  - Earthdata: `C:\Users\Felipe\.config\biomass_model\earthdata_token` (funciona).
- Dados: `E:\Mapbiomas\biomass` (~800 GB livres). Insumos: `E:\Mapbiomas\mapbiomas_col11_2004..2025.tif`,
  `E:\Mapbiomas\Biomas_250mil\lm_bioma_250.shp`.

Estrutura de dados:
```
E:\Mapbiomas\biomass\
  gedi\                 CSVs de footprints + HDF5
  pilots\               composites S2/S1/DEM/ERA5 dos boxes
  pilots\annual\        S2 anual + fenologia (2019-2022 para 2 boxes)
  derived\              tabelas, modelos .joblib, métricas, predições
  derived\maps\         GeoTIFFs do produto por pixel
  fields\plos2018\      janelas S2/DEM/Landsat dos sítios PLOS
  fields\ornl_brazil\   CSVs/KMZ do ORNL
  era5\                 ERA5 regional
```

---

## 3. Código e comandos

Módulos principais:
- `src/biomass_model/datasets/`: `s2` (inclui `fetch_annual`), `s1`, `landsat`, `dem`, `era5`,
  `sites`, `gedi`, `ornl`.
- `src/biomass_model/features.py`: tabelas de treino/campo, histórico MapBiomas, features.
- `src/biomass_model/modeling.py`: `run_baseline`, `run_region_cv` (calibração),
  `run_region_conformal`, `run_region_aoa`, `run_region_residual_calibration`.
- `src/biomass_model/polygon.py`: estatística por polígono (QA opcional).
- `src/biomass_model/mrv.py`: `mrv-check` (G3/G4/G6 automáticos).
- `src/biomass_model/inference/map.py`: `predict_map` (1 km), `predict_map_30m` (30 m + AOA/IC),
  `add_intervals`.
- `src/biomass_model/cli.py`: todos os subcomandos.

Comandos úteis:
```powershell
$env:PYTHONPATH="src"; python -m pytest
python -m biomass_model.cli list
python -m biomass_model.cli annual-map --help
python -m biomass_model.cli s2-annual --lon -47.70 --lat -13.95 --year 2021 --out <tif>
python -m biomass_model.cli annual-map --model <joblib> --s2 <tif> --dem <tif> --era5 <nc> `
  --mapbiomas-dir E:\Mapbiomas --year 2021 --resolution 30 `
  --training-csv <csv> --residuals <pred.csv> --out <tif>
python -m biomass_model.cli mrv-check --csv <pred.csv> --out <json>
```

---

## 4. Dados de treino/referência (estado atual)

11 boxes (~17,8 km), GEDI L4A V2.1 2019–2024:
- Amazônia (5): central, leste (Tapajós), oeste (Acre), norte (Manaus), sul (PA/MT) — 86.135
  footprints no domínio.
- Cerrado (6): central, nordeste (MG), oeste (MT), sul (SP), noroeste (BA), floresta (MT) —
  72.426 footprints.

Features: S2 (compósito anual ou multi-ano) + S1 opcional + DEM + ERA5 + histórico MapBiomas
2004–2018 (9 features). Treino em 1 km: média das features/alvo dos footprints (≥3).

Tabelas prontas em `E:\Mapbiomas\biomass\derived\`:
- `amazonia_multi5_hist_training.csv`, `cerrado_multi6_hist_training.csv` (com histórico).
- `e1_<bioma>_annual_merged.csv` (features anuais 2019–2022, 2 boxes) e `e1_<bioma>_static_merged.csv`.
- `e1_<box>_<ano>_annual.csv` / `_static.csv` (por box/ano).
- Modelo do protótipo: `e1_cerrado_central_annual_model.joblib` (RF, 40 features, treinado
  2019–2022 do box central).

---

## 5. Resultados-chave (não reinterpretar como validação de campo)

- Baseline estático (1 km, dentro do box): Amazônia R² 0,285; Cerrado ~0,29; S1/S2 composto não
  melhoram.
- Leave-one-box-out (LOO): sem transferência; com histórico: Amazônia 1 km R² 0,083; Cerrado
  footprint −0,017, 1 km 0,290 (agregado enganoso; folds ruins).
- Calibração local 10% (retreinar): Amazônia 0,393 (5 boxes); Cerrado 0,727 (6 boxes).
- Conformal: cobertura IC90 ~0,89; larguras 119 (Amazônia) e 58 (Cerrado) Mg ha⁻¹.
- AOA: 1 km 86% (Amazônia) / 84% (Cerrado); 30 m no box central 87,5% dos válidos.
- E1 (S2 anual vs compósito): neutro/negativo; não promovido (`docs/42`).
- E2a (pares GEDI): ruído domina; não valida mudança (`docs/43`).
- PLOS 2018: 42 sítios no domínio; R² 0,288 / RMSE 8,9 com Landsat na data.
- ORNL: fator 10 confirmado (`w=DBH/10`); densidades: JAM_A01 254,7; JAM_A02 308,3;
  TAP_A01 329,8/323,0/321,4 Mg ha⁻¹; coordenadas em `data/reference/ornl_sites_coords.csv`.
- Mapa 30 m (Cerrado central 2021): 284.089 pixels, 225.414 válidos, média 21,3, IC90 ±53,3,
  AOA 87,5% (dentro 19,7; fora 32,6). 1 km: 256 células, média 15,9 (sem calibração).

Tabelas versionadas: `data/reference/baselines.csv`, `matriz_boxes.csv`,
`plos2018_auditoria.csv`, `ornl_agb_sites.csv`, `ornl_sites_coords.csv`,
`fitofisionomias_crosswalk.csv`, `polygon_feasibility.csv`.

---

## 6. Decisões registradas (ADRs)

- 0012 filtro GEDI; 0013 grade; 0014 escala; 0015 campo no Cerrado; 0016 LOO entre regiões;
  0017 calibração local; 0018 histórico MapBiomas; 0019 AOA; **0020** duas linhas + temporal;
  **0021** produto anual de biomassa (sem modelar desmatamento); **0022** GEDI só calibração;
  **0023** taxonomia fitofisionômica; **0024** critérios de aceite; **0025** domínio 3/4 é
  filtro, fitofisionomia é estrato; **0026** produto é mapa por pixel (soma do usuário).

Docs-chave: `docs/35` auditoria, `36` base científica, `37` plano, `38` validação/incerteza,
`39` arquitetura, `40` síntese, `41` mapa vs estrato, `42` E1, `43` estabilidade, `44` MRV/REDD+,
`45` protótipo do mapa.

---

## 7. O que está pronto vs. o que falta

> **Nota:** esta seção é o plano de 2026-11-18. A prioridade atual está na seção 10
> (reimplementação 2026-11-24: campo, inventários, fitofisionomia, validação).

**Pronto:**
- Aquisição e tabelas dos 11 boxes; histórico; validação LOO; calibração local; conformal; AOA;
  mapa 1 km e 30 m (protótipo) com IC/AOA; ORNL recuperado (3 sítios); PLOS validado; MRV-check.

**Falta (em ordem):**
1. **Features anuais para todos os boxes e anos** (hoje só 2 boxes, 2019–2022). Incluir 2023/2024
   e eventualmente S1 anual.
2. **Mapas 30 m/1 km para todos os boxes/anos**; rodar `annual-map` com `--training-csv` e
   `--residuals`; conferir AOA/IC.
3. **Calibração local por região** e retreino; curvas de aprendizado (5–200 células).
4. **Validação de campo (G2):**
   - PLOS: comparar predições (Landsat/S2 do ano) nos 42 sítios; reservar 1/3 por bloco espacial.
   - ORNL: aplicar a todos os sítios (readmes para comprimento de transecto; palmeiras/lianas
     com alometria própria); parear com Landsat/S2/GEDI do ano; gerar tabela de validação.
5. **Fechar G0–G7** e model card por versão anual; `mrv-check` em cada produto.
6. Decidir classes 2/6; manter 1 km oficial/30 m diagnóstico até evidência contrária.

---

## 8. Pegadinhas e correções já feitas

- `aggregate_cells` agora agrupa por **célula e ano** (antes colapsava anos).
- S2 é 10 m: para 1 km usar `--block 100`; para 30 m usar `--resolution 30`.
- `predict_map` reamostra S2 para a grade alvo; AOA/IC são opcionais e via CSV.
- PowerShell: evitar heredocs/backticks; preferir scripts .py via write tool; `Set-Content`
  gera BOM (usar UTF8Encoding($false)); console mostra mojibake mas bytes UTF-8 estão certos.
- GEDI: `agbd_se`/PI existem mas não são usados como peso/incerteza (gap).
- Modelo de mapa atual foi treinado em features de footprints; há descasamento de suporte com
  médias de 1 km/30 m — documentar e testar.
- Não usar GEDI no inference; não usar mapas de AGB de terceiros.

---

## 9. Como retomar em 5 minutos

> **Nota:** o passo 5 abaixo é o plano anterior. Use a seção 10 para a prioridade vigente.

1. `cd C:\Users\Felipe\Documents\biomass_model` e `git pull`.
2. `$env:PYTHONPATH="src"; python -m pytest` (deve dar 30 passed).
3. Ler este arquivo + `docs/37`, `docs/44`, `docs/45`.
4. Conferir dados em `E:\Mapbiomas\biomass` e credenciais.
5. Próximo passo recomendado: expandir features anuais para todos os boxes/anos (item 7.1) e
   rodar mapas com AOA/IC (7.2); em paralelo, validação PLOS/ORNL (7.4).

**Nada foi commitado com credenciais.** Último estado: árvore limpa, `main` sincronizado.

---

## 10. Reimplementação 2026-11-24 — estado atual

### 10.1 Código novo

- `inventory/`: esquema canônico, adaptadores PLOS/IFN/ORNL/CEDA/GEDI, validação e store
  idempotente.
- `inventory/store.py`: `E:\Mapbiomas\biomass\inventory_store` com lock e manifesto.
- `observation_features.py`: features Landsat/S2, DEM, ERA5 e histórico MapBiomas.
- `training/field.py` e `training/inference.py`: RF campo-first, blocos+buffer, IC conformal,
  AOA e baseline por estrato.
- `validation/spatial.py`: blocos espaciais com buffer.
- `uncertainty/conformal.py`: cross-conformal por fold.
- `applicability/aoa.py`: AOA e distância ao treino.
- `model_registry/`: registro e champion/challenger.
- `stratification/`: crosswalk, rasterização, amostragem pontual e reconciliação IBGE–MapBiomas.
- `aggregation/polygon.py`: Produto C com geometria real, área de interseção, IC, AOA e
  fitofisionomia.
- `datasets/ibge.py`, `datasets/ceda.py`, `datasets/ornl.py`: aquisição e coordenadas.

### 10.2 Dados canônicos

Store: `E:\Mapbiomas\biomass\inventory_store\observations.csv` → **7.576 observações**:

| Fonte | Linhas |
|---|---:|
| IFN/SFB | 7.466 |
| PLOS 2018 | 77 |
| CEDA Manaus 2014 | 23 |
| ORNL SLB | 10 |

- ORNL: **25 sítios geolocalizados** a partir de 30 zips de transectos; os 10 sítios-ano com AGB
  têm geometria. `data/reference/ornl_sites_coords.csv`.
- CEDA: 23 parcelas 100×60 m, OGL.
- IBGE 1:250k 2026 baixado em `E:\Mapbiomas\ibge\versao_2026`.
- Fitofisionomia `legenda_2` rasterizada para os boxes centrais 2021 (Amazônia e Cerrado).

### 10.3 Resultados principais

- **F0 PLOS 2018 (Cerrado)** — bloco 200 km/buffer 25 km: n=16, R²=0,262, RMSE=10,81,
  viés=−3,59; baseline R²=−0,130; IC90 cobertura 0,813.
- **Sensibilidade LOO 100 km**: n=40, R²=0,197, RMSE=9,54; cobertura 0,900.
- **Fitofisionomia IBGE como feature**: sem ganho consistente; H1 não suportada (`docs/48`).
- **Validação CEDA Manaus 2014** (`docs/51`): F0 Cerrado aplicado à Amazônia; n=21,
  observado 132,3 vs predito 28,1; R²=−8,2; viés=−104,2; AOA 0/21.
- **Validação ORNL** (`docs/56`): n=10; observado 209,9 vs predito 29,0; R²=−1,52;
  RMSE=233,7; viés=−180,9; AOA 0/10.
- **Produto C** (`docs/53`): polígono 5×5 km no mapa A0 30 m; 2.217,7 ha analisados,
  AGB média 14,02, total 31.089 Mg, AOA 84,1%. Com filtro de grupos vegetacionais:
  1.348,6 ha, AGB 15,43, total 20.805 Mg, AOA 90,2%.
- **Reconciliação IBGE–MapBiomas** (`docs/54`): no Cerrado central 2021, 20.287,53 ha em 3/4;
  87,73% savanna e 12,27% pastagem IBGE. Correspondência não é direta.

### 10.4 Infra e governança

- Model registry: `E:\Mapbiomas\biomass\model_registry`; F0 block200 e LOO como
  **challengers**, nenhum champion.
- `docs/57_setup_nova_maquina.md`: instalação, credenciais, dados, reconstrução e testes do zero.
- Testes: `python -m pytest` → **100 passed** (2026-12-01).
- Nenhuma credencial ou dado bruto foi commitado.

### 10.5 Próximos passos

1. Modelo amazônico com CEDA + ORNL e validação leave-one-source/region-out.
2. Buscar mais inventários amazônicos independentes (RAINFOR, novos campos).
3. Alinhar features Landsat/S2 antes de gerar mapa 30 m campo-first.
4. Definir regra explícita de elegibilidade fitofisionômica.
5. Completar validação temporal e portões G0–G7; nada é MRV ainda.

---

## 11. Target consolidado e catálogo de features (2026-11-27)

**Decisão de arquitetura:** `ADR/0034` — evolução incremental, sem reestruturação integral
(princípio já registrado em `docs/46` §8.1).

### 11.1 Código novo

- `src/biomass_model/targets.py`: consolida **1 linha por UA** (Tier A pixel 30 m tem
  precedência sobre Tier B célula ~1,1 km), com `agb_min/agb_mg_ha/agb_max`,
  `n_repeticoes`, suporte, flags e plausibilidade (≤500 Mg/ha). Exporta CSV, GeoPackage
  e manifesto com SHA-256.
- `src/biomass_model/feature_catalog.py`: valida `data/reference/features_biomassa.csv`,
  seleciona por grupo/prioridade, exclui sempre GEDI/LiDAR/ICESat-2/lon-lat e calcula
  `feature_set_hash` estável (ADR-0033).
- `src/biomass_model/target_observations.py`: converte o target em observações canônicas,
  amostra estratificada reproduzível e manifesto; comando `target-observations`.
- `tools/fetch_target_features.py`: baixa janelas S2/DEM por sítio, com fallback temporal
  e status durável.
- `tools/gca_index_overlap.py`: mede sobreposição do Global Canopy Atlas (INV12) com as
  pegadas IFN; GCA é validação estrutural, nunca feature (`docs/64`).
- CLI: `target-consolidate`, `features-catalog` e `target-observations`.
- Testes novos: `tests/test_targets.py`, `tests/test_feature_catalog.py`,
  `tests/test_target_observations.py`, `tests/test_texture.py`,
  `tests/test_support.py`, `tests/test_evidence.py`,
  `tests/test_evidence_schema.py`, `tests/test_field_validation.py`,
  `tests/test_harmonization.py`, `tests/test_ceos.py`,
  `tests/test_validation_base.py`.

### 11.2 Execução real

| Artefato | Conteúdo |
|---|---|
| `data/processed/target/target_uas.csv` | 1.184 UAs (96 A + 1.088 B), todos os biomas; SHA-256 `9bb951…` |
| `data/processed/target/target_uas_amazonia_cerrado.csv` | 824 UAs (36 A + 788 B); SHA-256 `349279…` |
| `data/processed/target/target_uas.gpkg` | pontos do target (EPSG:4326); SHA-256 `0ccec5…` |
| `features-catalog --max-priority 1` | 27 features; hash `205c859…` |

**Achado:** o Tier A no escopo é **36 UAs** (não 96); 60 pixels confirmados estão em
Caatinga/Mata Atlântica. O downscaling para 30 m depende de validação independente e AOA,
não de pseudo-réplicas. Detalhes e limitações: `docs/63`.

### 11.3 Próximos passos

1. Cubo de features no suporte do target (30 m e ~1,1 km), amostra de UAs, prioridade 1.
2. E3 (baseline por estrato vs RF) com blocos espaciais + buffer e curva de aprendizado.
3. E4 (ablação SAR/textura/fenologia) e E5 (dois estágios 1 km→30 m).
4. Ingestão de Maracá (dataset de biomassa `10.17632/2j354jtddx.2`) e RAINFOR (após área).

### 11.4 Global Canopy Atlas (2026-11-27)

- **INV12**, LiDAR aerotransportado (CHM 1 m); 3.458 aquisições, 56.554 km².
- Índice extraído sem baixar 2,6 GB: 1.240 aquisições no Brasil (9.181 km²).
- Sobreposição: **4 UAs do target** e **6 UAs IFN**; insuficiente para calibrar.
- Papel: validação estrutural/referência secundária; **nunca feature** (ADR-0022/0027).
- Avaliação completa: `docs/64`; ferramenta: `tools/gca_index_overlap.py`.

### 11.5 Piloto de features e E3 (2026-11-27)

- `target-observations`: 60 UAs Tier B; **58 usáveis** (2 sem S2 em ±2 anos).
- Features: S2 de uma data (6 bandas + 7 índices), terreno e histórico MapBiomas;
  **26 colunas**, hash `d85879e…`; S1, clima, solo e textura ficam para a próxima rodada.
- E3 (200 km/25 km): **R² 0,774, RMSE 42,6, viés −1,6** contra baseline
  R² 0,323/RMSE 73,8; n teste 18; cobertura IC90 0,78 (nominal 0,90).
- **Leitura:** o ganho é sobretudo entre biomas; R² within-bioma negativo. Sem a
  categórica de bioma, R² 0,721 e as features espectrais (NBR/NDII/NDMI/EVI) assumem.
- Limitações: S2 de uma data, suporte de 1 km, sem validação independente.
- Detalhes: `docs/65`; figura `docs/figuras/e3_piloto_58.png`.

### 11.6 Segunda rodada: S1, ablação e domínio (2026-11-30)

- S1 RTC e textura GLCM implementados e extraídos para 58 UAs (S2 13 + textura 5 +
  S1 11 + textura 5 + terreno 3 + histórico 6).
- Ablação (200/25): melhor é **S2+terreno+histórico** (R² 0,773; RMSE 42,7);
  S1 piora (R² 0,579 sozinho; 0,602 com S2); `all` 0,694.
- Transferência entre biomas falha: Cerrado→Amazônia R² −5,46 (viés −134,9);
  Amazônia→Cerrado R² −61,6 (viés +132,8). Modelo por bioma + calibração local.
- Curva com folds fixos: RMSE 69,5 (n=10) → 43,0 (n=50); baseline ~71–76.
  Regime limitado por dados.
- **Evidência observada e equações:** `docs/66`; registro com 230 equações
  (`data/reference/equacoes_alometricas.csv`) e variáveis faltantes
  (`data/reference/variaveis_faltantes.csv`).
- Detalhes: `docs/67`; figuras `ablation.png`, `domain_transfer.png`,
  `learning_curve.png`.

### 11.7 Evidência, suporte e validação de campo (2026-12-01)

- Esquema canônico ganhou `evidence_tier`, `fit_for_use`, `support_type` e
  `spatial_use`; `support.py` classifica o uso em 30 m e 1 km (point/buffer/
  aggregate/distribution/no_location).
- `field-validation`: executa equações vetadas em árvores, agrega por parcela e
  **não copia coordenada de parcela para árvore**; sem área não calcula Mg/ha.
- RAINFOR executado: 8.729 árvores, 7.959 válidas, 770 abaixo de 5 cm; 29 parcelas;
  9.461,7 Mg no total; **sem densidade** (área desconhecida); T3, equação apenas.
- Registro de equações: **230** (222 SFB + 8 padrão/auxiliares), incluindo
  Chave 2005 3var, palmeira e liana do adaptador ORNL; `field-validation` só executa
  equações vetadas.
- Cartões de fonte: `data/reference/inventarios_esquema.csv` (14 fontes/produtos);
  comando `harmonization-audit` reporta tiers, status e lacunas.
- Princípios de harmonização e não-promoção de suporte: `docs/68`.
- **CEOS/Duncanson et al. (2021):** `docs/69`; comando `ceos-check` (triagem de
  parcelas, métricas de desvio sistemático/RMSD por classe e orçamento de incerteza).
  Triagem das 60 UAs do target: 0 `full`, 60 `conditional` (permitindo dependência);
  0/60 independentes, 0/60 com coordenada de 4-6 casas. **Estágio CEOS 0/1**.
- Testes: 115 passed.

### 11.8 Base de validação independente (2026-12-01)

- `validation-base`: PLOS 77 + CEDA 23 + ORNL 5 + **Maracá 9 células** = **114**;
  **9 full (Maracá 2019), 103 conditional, 2 fail**; estágio CEOS 1.
- Motivos: área ausente (PLOS/ORNL) e alometria não documentada (CEDA/PLOS).
- **Maracá 2019** (129 parcelas de 0,05 ha agregadas em 9 células de 1 km) é a primeira
  base moderna CEOS-full. Validação independente do modelo S2: viés **−96,2 Mg/ha**,
  RMSD 120,5, R² **−2,00**, AOA 3/9; subestima fortemente a biomassa alta (`docs/71`).
- ORNL: o 403 era redirect (303) para URL assinada; via `earthaccess` o bundle
  (13,9 MB, 127 arquivos) foi baixado. CSVs modernos 2015–2018 têm DBH/H/espécie/UTM,
  mas não AGB/WSD; precisam de WSD por espécie/gênero (`docs/72`).
- Vourlitis baixado, mas sem coordenadas.
- `ceos-check --predictions` calcula desvio sistemático/RMSD por classe.
- Detalhes: `docs/70` e `docs/71`.

### 11.9 Alta biomassa: transformações e ORNL (2026-12-01)

- Experimento com Maracá como holdout: `raw_amazon` reduz viés para −65,8 Mg/ha
  (RMSD 95,7), mas ainda é ruim; `log`, `sqrt` e pesos pioram ou não mudam.
- Conclusão: o gargalo é **falta de dados de alta biomassa**, não transformação do alvo.
- ORNL moderno exige WSD/AGB por árvore; próximo passo é WSD por espécie/gênero.
- Detalhes: `docs/72`; Maracá continua holdout.

### 11.10 E8/E9: bioma, classe e partial pooling (2026-12-01)

- `per_biome` é o melhor: CV R² 0,796/RMSD 40,6; holdout Maracá viés **−65,8**,
  RMSD **95,7**, R² −0,89.
- `per_stratum` empata; `per_class` e prior hierárquico não melhoram; global sem
  categórica de bioma colapsa (viés −190).
- Dentro da Amazônia, todos os cenários têm CV R² negativo; o ganho global vem do
  contraste entre biomas.
- **Decisão:** adotar modelo por bioma; não separar por classe/fitofisionomia agora.
- O próximo ganho é dado de alta biomassa (ORNL com WSD, RAINFOR, Maracá), não mais
  estratificação.
- Detalhes: `docs/73`; figura `docs/figuras/e8_e9.png`.

### 11.11 Modelo por bioma com Maracá no treino (2026-12-01)

- Split de Maracá por trilha: L1–L4 (6 células) treino; L5–L6 (3 células) holdout
  espacial interno.
- `amazon_maraca` (IFN Amazônia + 6 células) vs `amazon_baseline` (só IFN), no mesmo
  holdout: viés **−3,0 vs −59,8 Mg/ha**; RMSD **63,7 vs 84,0**; R² −0,27 vs −1,21.
- Mas a CV da Amazônia piora (−0,10 → −0,33): Maracá é um cluster pequeno; o holdout é
  interno, não independente de sítio. **Não promovido.**
- `cerrado` (IFN) segue fraco: CV R² 0,04/RMSD 8,0.
- Conclusão: high-biomass ajuda, mas faltam sítios externos e CV estável.
- Detalhes: `docs/74`; figura `docs/figuras/biome_models.png`.

### 11.12 `--biome` e WSD (2026-12-01)

- `train-field --biome` implementado (filtro + `biome_filter` no bundle/métricas).
- GWDD processado: `data/reference/wood_density.csv` (8.224 espécies, 1.673 gêneros,
  média global 0,613 g/cm³) e `allometry/wood_density.py` (espécie→gênero→global).
- ORNL moderno: bundle baixado; CSVs 2015–2018 têm layouts heterogêneos e Htot
  incompleto em vários sítios. Próximo passo: parser por arquivo com WSD e
  `wsd_rank`/`agb_calculada`; ainda não entrou no treino.
- Testes: 115 passed.

### 11.13 QC do ORNL moderno (2026-12-01)

- `tools/audit_ornl_modern.py` calcula AGBD por parcela com WSD e Chave 2005.
- **FN 2015** (31 parcelas; p50 70,7; máx 485,8) e **PAR 2018** (40; p50 13,7;
  máx 324,8) passam em plausibilidade.
- ANA/TAP_A01 limítrofes (máx ~610/503); **DUC/TAP_A03/SAN_A01b** com AGBD impossível
  (>3.000 Mg/ha); TAC com layout não reconhecido.
- Nenhum sítio ORNL entrou no treino ainda; FN/PAR são candidatos a **validação
  externa** após extração de features e split por sítio.
- Detalhes: `docs/75`; QC em `data/processed/validation_base/ornl_modern_qc.csv`.

### 11.14 Limites da validação externa ORNL (2026-12-01)

- `tools/build_ornl_modern_validation.py` reconstroi o UTM do FN (separador de milhar),
  aplica desenho aninhado, exclui palmeiras/lianas, valida por KMZ e faz sensibilidade.
- **FN 2015**: UTM reconstruído valida na parcela 1 (erro 14,9 m vs KMZ); mas a **área da
  subparcela é ambígua** (“2×50 m” no readme) e a AGBD p50 varia **77 → 282 Mg/ha** com a
  suposição (0,25 → 0,01 ha). FN aparece em dois agrupamentos (~100 km). **Não usável.**
- **PAR 2018**: desenho 20×50 m claro, mas **altura em apenas 14%** das árvores
  (221/1.556). AGB por Chave 3-var não calculável sem imputação. **Não usável.**
- **Bug corrigido**: `palm_agb` usava DAP em cm numa equação calibrada em metros (palmeira
  de 22 cm rendia ~100 Mg; agora 19 kg). Teste novo; registro de equações atualizado.
- 71 parcelas geradas com `fit_for_use=excluded`; nenhuma predição/métrica CEOS calculada.
- Detalhes: `docs/76`; resumo em `data/processed/validation_base/ornl_modern_plots.summary.json`.

### 11.15 Primeira validação externa (FN 2015) (2026-12-01)

- **Desenho resolvido** pela Tabela 1 oficial: FN usa subparcela **5×50 m = 0,025 ha**
  (readme “2×50 m” é erro). Densidade de 10–35 cm ≈ 440 fustes/ha confirma.
- FN AGBD (Chave 2005 + WSD, sem palmeiras/lianas): p50 **146 Mg/ha** (31 parcelas).
- Features: S2 **2017 (lag 2)** — mesmo protocolo do treino para inventários de 2015 —,
  DEM e MapBiomas local; `half_m=500`. Modelo `amazon_maraca`, **FN fora do treino**.
- **Resultado externo (domínio classe 3):** viés **−6,2 Mg/ha**, RMSE 67,1, R² **−0,05**;
  AOA 29/31. Por célula de 1 km: viés −2,2, RMSE 69,0, R² −0,05.
- Previsões estreitas (135–173) vs observado 2,8–315,8 → modelo **regride à média** e
  **subestima alta biomassa**; 3 parcelas classe 21 (fora do domínio) com viés +142.
- Agrupamentos com viés oposto (A +50, B −31). **Modelo não promovido.**
- Detalhes: `docs/77`; reprodução no próprio doc.

### 11.16 Sensibilidade ao suporte 1 km × 50 m × 30 m (2026-12-01)

- Mesmas features/rasters, mudando só a janela: `half_m` 500/15/10 (~1 km/~50 m/~30 m).
- Domínio (classe 3, n=28): R² **−0,054 → +0,006 → +0,001**; RMSE **67,0 → 65,1 → 65,3**;
  previsão segue estreita (139–170) vs observado 2,8–315,8.
- Conclusão: suporte **não** é o gargalo; o modelo regride à média. Próximo: feature
  estrutural que separe alta biomassa (`docs/78`).

### 11.17 Feature estrutural (S1 + GLCM) na alta biomassa (2026-12-01)

- Sinal univariado (30 m, classe 3, n=28): SWIR16 −0,54; S1 VV −0,46; S1 VH −0,45; textura
  de contraste S1 +0,35; **nada sobrevive a Bonferroni** e SWIR/NIR já estão no modelo.
- Challenger `amazon_s1tex` (35 linhas, +16 features S1/textura, mesmo protocolo):
  CV **−0,37** (base ~−0,33); FN domínio viés −9,7, RMSE 70,5, R² **−0,17**, AOA 19/28
  (base: −6,2 / 67,1 / −0,05 / 26/28). **Piora em tudo; não promovido.**
- Conclusão: alta biomassa não se resolve com uma feature estrutural; é tamanho/diversidade
  do treino + mudança de domínio (`docs/79`).
- Item (3): PAR 2018 sem alturas; alternativa é imputação H–D explícita (PAR 2013, 690
  pares), a decidir.

### 11.18 Segundo sítio externo: PAR 2018 (H–D explícita) (2026-12-01)

- PAR 2018 sem altura em 86% das árvores; H–D explícita do PAR 2013
  (`H = 2,989·DBH^0,531`, R² 0,50, n=687), marcada por parcela (`HD_PAR2013`).
- AGBD observada: p50 **68,4 Mg/ha** (5,3–210,2), 40 parcelas, todas MapBiomas classe 3.
- Features S2 **2018** + DEM + MapBiomas; modelo `amazon_maraca`, PAR fora do treino.
- **Resultado:** previsto p50 203,6; viés **+131,9**; RMSE 138,8; R² **−8,79**; AOA 38/40.
- Contraste: FN íntegro viés −6; PAR degradado viés +132 → erro dominado pela degradação.
- **Não promovido.** Próximo: incluir sítios degradados no treino (e/ou distúrbio).
- Detalhes: `docs/80`.

### 11.19 NDFI como máscara no produto (2026-12-01)

- `ndfi.py`: `ndfi_from_band_stack` (6 bandas S2) e `degradation_mask` (só classe 3).
- `inference/map.py`: `build_features_30m`/`build_cell_features` calculam NDFI;
  `predict_map_30m`/`predict_map` aplicam a máscara, fazem `AGB=NaN` nos degradados e gravam
  as bandas `ndfi` e `degraded_mask`; JSON inclui `ndfi_threshold`/`n_degraded`.
- CLI `annual-map`: `--ndfi-threshold` (default 0,5) e `--no-ndfi-mask`.
- Classe 4 (Cerrado) **não** usa o limiar (NDFI baixo é natural em savana).
- Produto C exclui os degradados via `isfinite(AGB)`.
- Testes: 121 passed. Detalhes: `docs/83`; ADR-0035 atualizado.

### 11.20 Produto C: área excluída por motivo (2026-12-01)

- `polygon_raster_stats`: novo `degraded_band` e `excluded_by_reason_ha`
  (`outside_domain_class`, `degraded_ndfi`, `outside_aoa`, `nodata_or_cloud`) +
  `raster_inside_area_ha`; CLI `polygon --degraded-band`.
- `add_intervals`: preserva todas as bandas (não perde `ndfi`/`degraded_mask`) e anexa
  `agbd_lo90`/`agbd_hi90`.
- Testes: **123 passed** (novos testes de motivo e de preservação de bandas).

### 11.21 `annual-map` ponta a ponta com NDFI (2026-12-02)

- Rodou `s2-annual` (PAR 2018, 16 cenas) + `dem` + `annual-map` 30 m com `amazon_maraca`;
  mapa com 5 bandas (`agbd`, `domain_mask`, `s2_valid_fraction`, `ndfi`, `degraded_mask`).
- Correções: ERA5 opcional; categóricas no mapa (`cat_*`, grupo derivado da classe, bioma do
  bundle); histórico MapBiomas do mapa = 2007..ano-1 (alinha ao treino).
- **Achado:** NDFI da **mediana anual** dilui degradação — p50 0,78 e só **2 pixels** excluídos
  no PAR, contra NDFI ~0,31 em data única. A máscara funciona, mas precisa de NDFI de **data
  única (seca)** ou **multi-temporal** (`docs/84`).
- Testes: **125 passed**. Próximo: `--ndfi-raster` (NDFI de data específica) no `annual-map`.

### 11.22 `--ndfi-raster` e máscara numa parcela degradada (2026-12-02)

- `annual-map --ndfi-raster <raster>`: aceita 6 bandas S2 (calcula NDFI por SMA) ou NDFI
  pronto (banda 1), reamostrado para a grade do mapa; sobrepõe o NDFI da mediana anual.
- Teste por parcela degradada **PAR_A01_21** (AGBD 17,7; NDFI −0,06): `n_degraded = 472/1764`
  (vs 2 no centro íntegro com mediana anual). Máscara valida.
- Conclusão: usar NDFI de **data única (estação seca)** ou multi-temporal; mediana anual dilui.
- Testes: **127 passed**. Detalhes: `docs/85`.

### 11.23 NDFI multi-temporal (2026-12-02)

- `ndfi.reduce_ndfi` + `datasets/ndfi_multitemporal.py:fetch_ndfi` + CLI `s2-ndfi`
  (estação seca, default jun–out; `--stat` p10/median/min; `--min-obs`).
- Comparação (PAR 2018): multi-temporal **median** → NDFI 0,35 degradado vs 0,82 íntegro;
  `n_degraded` = 419 (degradada) e **1** (íntegra). `p10` super-exclui (505 no íntegro);
  mediana anual dilui (2).
- Default do `s2-ndfi` = **`median`**. Testes: **128 passed**. Detalhes: `docs/86`.

### 11.24 Produto C com máscara de degradação (2026-12-02)

- Mapa 30 m passou a gravar a banda **`mapbiomas_class`** (banda 6); fluxo
  `s2-ndfi (median) → annual-map --ndfi-raster → polygon --class-band 6 --degraded-band 5`.
- Área degradada (PAR_A01_21, 158,8 ha): analisada 70,2 ha; **degradada 37,71 ha**; fora de
  classe 50,85 ha; AGB 182,0 Mg/ha; total 12.776,6 Mg; IC90 12.661–12.915 (20 blocos).
- Área íntegra (centro): analisada 158,7 ha; degradada 0,09 ha; AGB 188,0; total 29.822,2 Mg.
- Detalhes: `docs/87`. Produto C reporta área excluída **por motivo**.

### 11.25 Produto C: fração degradada/analisada (2026-12-02)

- `polygon_raster_stats` agora reporta `degraded_area_ha`, `degraded_fraction` e
  `analyzed_fraction` além de `excluded_by_reason_ha`.
- Área degradada PAR_A01_21: degradada 23,8%, analisada 44,0%; íntegra: 0,1% e ~100%.
- Testes: **128 passed**. Detalhes: `docs/87`.

### 11.26 Calibração do limiar de NDFI (2026-12-02)

- `ndfi_calibration.best_threshold`: limiar que maximiza acurácia balanceada (FN intacto × PAR
  degradado; NDFI por parcela, data única).
- Ótimo **0,551** (adoção **0,55**): balanced acc 0,894; recall degradado 0,95; especificidade
  íntegro 0,84 (TP 38, FP 5, TN 26, FN 2).
- Default do `annual-map --ndfi-threshold` = **0,55**. Recalibrar com multi-temporal e Cerrado.
- Recalibração multi-temporal (5 FN mais íntegras × 5 PAR mais degradadas): separação perfeita
  (FN 0,91; PAR média 0,13 / mediana 0,63), mas limiar ótimo **enviesado** pela seleção extrema
  (0,17 na média, 0,72 na mediana); default mantido em 0,55.
- Testes: **130 passed**. Detalhes: `docs/88`.

### 11.27 MERGE/CPTEC: módulo de chuva e recalibração (2026-12-02)

- `datasets/merge.py`: `annual_climate_features`, `build_precip_features`, `build_precip_cache`
  (idempotente); CLI `merge-features`; prefixo `clim_` em `FEATURE_PREFIXES`.
- Cache: 135 pontos × 26 anos = 3.510 linhas em `data/reference/climate/merge_features.csv`.
- Challenger `amazon_clim` (6 features `clim_`): CV R² **−0,385** (base −0,329); externo
  melhora leve — FN viés −1,2 (base −6,2), PAR viés +123,1 (base +131,9), RMSE 130,2 (base
  138,8). **Não promovido.**
- Clima é regional (0,1°) e não resolve intra-sítio/degradacao; gargalo segue o treino.
- Artefatos: `docs/figuras/recalibracao_clima.png`, `data/reference/climate/recalibracao_clima.csv`.
- Testes: **132 passed**. Detalhes: `docs/89`.

### 11.28 Clima no Cerrado e síntese (2026-12-02)

- `cerrado_clim` (29 linhas, +6 features de chuva): CV R² **−0,239** vs base **+0,038**;
  RMSE 9,06 vs 7,99. Clima **piora** a CV (overfit com 29 linhas). Não promovido.
- Síntese: clima não melhora CV em nenhum bioma; no Amazonas externo há ganho marginal
  (FN viés −1,2; PAR +123,1; RMSE 130,2). Gargalo segue treino (sem degradados).
- Artefatos: `docs/figuras/recalibracao_clima_biomas.png`,
  `data/reference/climate/recalibracao_clima_biomas.csv`.
- Detalhes: `docs/90`.

### 11.29 Clima multi-ano (2026-12-02)

- `add_multi_year_features` (janelas finais no ano, sem vazamento) + CLI `merge-multiyear`;
  cache `data/reference/climate/merge_features_multiyear.csv` (17 features climáticas).
- `amazon_multiclim`: CV R² **−0,697** (base −0,329); externo FN viés −0,4, PAR viés +120,5,
  RMSE 127,9 (base 138,8). `cerrado_multiclim`: CV −0,56 (base +0,04).
- Multi-ano **melhora marginalmente o externo** e **piora muito a CV** (overfit 42 features em
  29–35 linhas). **Não promovido.**
- Artefatos: `docs/figuras/recalibracao_clima_multiyear.png`,
  `data/reference/climate/recalibracao_clima_multiyear.csv`.
- Testes: **133 passed**. Detalhes: `docs/91`.

### 11.30 Mapa/Produto C em ~5 km (2026-12-02)

- `s2-annual` size=512 (~5,1 km) + `s2-ndfi` (median) + DEM + `annual-map` 30 m (PAR 2018,
  modelo base, limiar 0,55): 28.900 pixels, 15.055 válidos, 1.411 degradados.
- Produto C: polígono 2.601 ha; analisada 1.355 ha (52,1%); **degradada 127 ha (4,9%;
  8,6% da classe 3/4)**; fora de classe 1.119 ha; AGB 185,8; total 251.806,9 Mg;
  IC90 249.313–254.865 (35 blocos).
- Artefatos: `docs/figuras/produto_c_5km.png`, `data/reference/produto_c/produto_c_5km_resumo.csv`.
- Detalhes: `docs/92`. Próximo: processar por tile/janelas e Produto C em escala municipal.

### 11.31 Benchmark contra GEDI L4A (PAR, 5 km) (2026-12-02)

- GEDI L4A 2019–2023 no bbox de 5 km: **1.378 footprints** (7 granulos); mapa 2018 (`amazon_maraca`).
- 817 footprints com AGB do modelo; **561 (41%) excluídos** (degradado/fora de classe).
- GEDI médio 72,3 vs modelo 186,7 → **viés +71,1 Mg/ha**; RMSE 124,9; **R² −0,53**; Spearman −0,16.
- `degrade_flag=0` (703): viés +67,3; R² −0,45. Benchmark, **não** validação (GEDI é modelo; 2018×2019–2023).
- Artefatos: `docs/figuras/benchmark_gedi_par5km.png`, `data/reference/benchmark/benchmark_gedi_par5km.csv`.
- Detalhes: `docs/93`. Próximo: benchmarks com CCI/Spawn/EBA e auditoria P0 (folds/OOF/paridade).

### 11.32 Benchmark contra mapa global EBA (PAR, 5 km) (2026-12-02)

- EBA (Zenodo 7647491) `biomass_Mgha_WGS84.tif`: **~250 m** (não 30 m), janela de 5 km reprojetada.
- 14.702 pixels de floresta: EBA médio **80,0** vs modelo **185,9** → viés **+105,9**;
  RMSE 115,5; R² **−5,65**; Spearman −0,04.
- Coerente com GEDI (docs/93): dois benchmarks independentes mostram superestimação forte e sem
  ordenação. Não é validação de campo.
- Artefatos: `docs/figuras/benchmark_eba_par5km.png`,
  `data/reference/benchmark/benchmark_eba_par5km.csv`.
- Detalhes: `docs/94`. Próximo: auditoria P0 (folds/OOF, contrato treino↔mapa, referência/lacunas).

### 11.33 Auditoria P0: cobertura OOF e folds (2026-12-02)

- CV anterior tinha cobertura OOF **34% (Amazon)** e **41% (Cerrado)**; corrigido com
  `validation/spatial.spatial_cv_folds` (buffered, cobertura total; agrupa blocos se > max_folds).
- `train_field_model` registra `oof_coverage`, `n_oof`, `n_without_fold`, `promotion_ready`,
  `promotion_blockers`; promoção bloqueada se cobertura < 0,8 ou CV sem buffer.
- Métricas corrigidas (OOF completo): **amazon_maraca R² 0,022/RMSE 69,3** (antes −0,329/86,7);
  **cerrado R² 0,319/14,0** (antes 0,038/7,99); amazon_baseline −0,117/61,1.
- Holdout Maracá inalterado (viés −2,99; RMSD 63,74; R² −0,27).
- Manifesto: `data/reference/audit/folds_manifest.csv`/json (35/35 e 29/29 OOF).
- **Métricas de clima com n=12 (docs/88–91) ficam superadas**; recomputar com os folds congelados.
- Testes: **135 passed**. Detalhes: `docs/95`.

### 11.34 Benchmarks pareados e teste de suporte (2026-12-02)

- **GEDI:** comparação válida é pareada por footprint — **115,6 vs 186,7** (viés **+71,1**).
  O antigo "72,3 vs 186,7" misturava populações: os **561 footprints excluídos** pelo mapa têm
  GEDI médio **9,1** (mediana 0,7) — são áreas desmatadas/degradadas.
- **EBA:** já era pareado pixel a pixel; agregar o mapa ao suporte nativo (~250 m) mantém viés
  **+95 a +106** (não é artefato de resolução). Cobertura do mapa sobre o EBA: **52,1%**; EBA em
  toda a área 51,5 (mediana 34,8) vs 80,0 nos pixels pareados.
- **3 vias nos mesmos 794 footprints:** GEDI 115,7; EBA 84,8; modelo 186,7. Viés modelo: **+71
  (GEDI)** e **+102 (EBA)**. As duas referências divergem entre si (**−30,8**; r=0,25).
- Sinal robusto: o modelo superestima e não ordena; o gargalo é representatividade/suporte do
  treino, não o método de comparação.
- Artefatos: `tools/benchmark_support_diagnostic.py`,
  `data/reference/benchmark/diagnostico_suporte.json`, `benchmark_gedi_pareado.csv`; figuras
  atualizadas com médias pareadas. Detalhes: `docs/96`.

### 11.35 Contrato treino↔mapa e paridade real (2026-12-02)

- `contract.py`: fonte/unidade/grupo/política de ausentes por feature; bundle com suporte, janela,
  domínio, clipping e AOA. `check_features` falha alto em coluna ausente; inferência tabular e
  raster separam NoData × fora do domínio × extrapolação; mapa grava `nodata_mask` (7ª banda).
- **Paridade (PAR 2018)** achou duas features do modelo ausentes no raster: **`s2_evi`** (maior
  importância, 29,4%) e **`mb_history_years`**. Corrigido em `inference/map.py` (`_add_evi` com a
  mesma fórmula do tabular; `mb_history_years` no `_mb_history`). Agora `s2_evi` 2,903 vs 2,908 e
  `mb_history_years` 11 vs 11; **nenhuma feature do modelo ausente**.
- **Descompasso de suporte restante:** treino em janela 10 m × mapa em média 30 m →
  `slope` −34%, `aspect` fora de fase, `s2_valid_fraction` 1,00 vs 0,77, `ndvi_amp` +36%.
  Bandas/índices diferem 1–6% (shift de covariáveis).
- **Mapa de 5 km não reprodutível:** antigo 185,8 vs regenerado **190,1** (média +4,3; máx 50,4),
  mesma máscara (15.055). Benchmarks de `docs/93/94/96` usam 185,8; sinal não muda, magnitudes a
  recalcular.
- Testes: **141 passed**. Detalhes: `docs/97`.

### 11.36 AGB degradada experimental (NDFI + trajetória temporal) (2026-12-02)

- **Decisão (ADR-0036, substitui parcialmente ADR-0035):** não mascarar degradação; estimar
  `agbd = agbd_intacta * retencao(severidade_ndfi, estado_temporal)`.
- `degradation.py`: severidade ancorada no limiar 0,55; estado por MapBiomas t-1/t/t+1
  (intact/degraded/recovering/deforested_next/outside); `r_min=0,10`, `alpha=1,0` (premissa,
  configurável); classes 4 sem desconto NDFI; `deforested_next` excluído por ora.
- Mapa novo `par2018_agb_5km_degrad.tif` (12 bandas; 1-6 antigas): **15.048 intactos**,
  **1.014 degradados estimados**, 404 desmatados em t+1, 12.434 fora. Intacto ~190, degradado
  **105,9** (potencial 203 × retenção ~0,52).
- **Comparações refeitas (docs/98):** GEDI n=858 viés **+75,5**, r **+0,20**; EBA n=15.673 viés
  **+107,5**, r **+0,20**. Antes (mascarado): GEDI +71,1 (r −0,15), EBA +105,9 (r −0,05).
  **Ordenação melhorou** (r positivo); viés de nível no intacto continua alto (treino de floresta
  cheia numa paisagem degradada).
- Testes: **147 passed**. Detalhes: `docs/98`, `docs/97`.

### 11.37 Alinhamento de suporte em 30 m (2026-12-03)

- `_terrain_features` passou a usar `terrain_features` (ponto), igual ao mapa; IFN e Maracá
  re-extraídos com `--half-m 15` (`features_ready_30m.csv`, `maraca_features_30m.csv`).
- MS_232 preservado com valores originais (raster S2 local zerado).
- **Holdout Maracá melhorou:** RMSD 63,7 → **57,7**; viés −3,0 → **+0,5**; R² −0,27 → **−0,04**.
  CV oscilou (amazon_maraca −0,055; cerrado 0,177; baseline 0,060).
- Resíduo de paridade: bandas 1–5%, `elev` 0,28 m; `slope` −42% e `aspect` seguem sensíveis ao
  sub-pixel (ponto × centro da célula) — documentado.
- Mapa `par2018_agb_5km_30m_degrad.tif`: intacto **199,2**, degradado **103,5**, geral **193,2**.
- Comparações: GEDI viés **+83,7** (r **+0,26**); EBA **+115,9** (r **+0,24**). Ordenação melhorou,
  viés de nível piorou (intacto mais alto). Detalhes: `docs/99`.

### 11.38 Sensibilidade da retenção (2026-12-03)

- Grid `r_min ∈ {0,05;0,10;0,20}` × `alpha ∈ {0,5;1;2}`; avalia contra GEDI/EBA.
- Viés **degradado**: EBA +37,6 a +91,5; GEDI +45,9 a +102,9. Default (0,10;1,0): +66,3/+76,1.
- Viés **geral** ~+114..118 (EBA) e ~+82..85 (GEDI), dominado pelo intacto; insensível à retenção.
- Mais desconto (0,05;0,5) aproxima dos benchmarks, mas seria calibração circular; manter default
  como premissa. Detalhes: `docs/100`, `docs/figuras/sensibilidade_retencao.png`.

### 11.39 LiDAR/indivíduos como feature? (2026-12-03)

- **Análise (docs/101):** estrutura LiDAR (altura, cobertura, lacunas, ITD) é o melhor sinal para
  degradação; no PAR, 37 parcelas têm NDFI p50 **0,81** mas AGB média **77,6** → o óptico não vê
  essa degradação.
- **Ressalvas:** (i) não há ALS no projeto (RF02); só GEDI (amostral, auxiliar); (ii) AGB-LiDAR
  como feature é circular — usar **métricas estruturais brutas**; AGB-LiDAR só como referência
  secundária/avaliação (ADR-0027); (iii) suporte indivíduo→pixel.
- **Recomendação:** adquirir ALS (ou GEDI L2A onde houver) e testar métricas estruturais como
  challenger, com folds espaciais, por estado de degradação. Sem dados, GEDI fica auxiliar.

### 11.40 Calibração local no PAR (campo, split espacial) (2026-12-03)

- 37 parcelas válidas no mapa 30 m; observado 77,6, mapa 192,7 (viés +115,1). KMeans 5 blocos,
  leave-one-block-out.
- **OOF:** bruto +115,1/RMSE 126,6 → **razão +0,1/RMSE 47,9**, aditivo −0,0/55,2, IDW +3,0/58,9;
  **linear instável** (inclinação −0,19; inverte o ranking).
- **No mapa:** razão leva EBA +115,9 → **+0,5** (RMSE 125,5 → 43,5) e GEDI +83,7 → **−32,7**;
  aditivo semelhante. **Nível corrigido; ranking não** (R² negativo).
- **Cautela:** consome a validação externa do PAR; OOF por bloco é a métrica honesta; correção
  regional. Detalhes: `docs/102`, `docs/figuras/calibracao_local_par.png`.
- Testes: **147 passed**.

### 11.41 Extrator de estrutura e aquisição GEDI L2A/L2B (2026-12-03)

- `structure.py` + `tools/extract_structure.py`: métricas de CHM (cobertura, lacunas, percentis de
  altura) e agregação de footprints GEDI; `clean_gedi_l2` (fill −9999, cm→m).
- `datasets/gedi_l2.py`: busca/download/extração **GEDI L2A/L2B** (campos corretos
  `geolocation/…`, `cover`, `pai`, `fhd_normal`, `rh*`), com manifesto.
- **Adquirido:** L2B `O05468` (203 MB, 2.624 footprints; 561 na janela 5 km) e L2A `O05468`
  (803 MB, 2.586 footprints). Sem ALS no projeto (RF02); extrator aceita CHM GeoTIFF.
- **PAR (40 parcelas, 50 m, n=6):** **AGB×cover ρ=0,89** (L2B), **AGB×rh98 ρ=0,60** (L2A) e
  **AGB×NDFI ρ=0,03**; em 100/200 m ρ cai para ~0,3–0,4 (descasamento de suporte). Exploratório.
- Detalhes: `docs/103`. Testes: `tests/test_structure.py`.

### 11.42 Challenger estrutural ampliado (2026-12-03)

- Baixados 5 grânulos L2B (`O02209`, `O05468`, `O13917`, `O16387`, `O23962`): **10.522**
  footprints; L2A `O05468` (2.586).
- **50 m (suporte consistente, n=8):** estrutura (`cover`/`pai`/`fhd`) **R² +0,22**, RMSE
  **32,1**, viés −2,5; mapa RMSE 132,5 (R² −17,8); NDFI RMSE 133,4 (ρ −0,48). **Único R²
  positivo** — a estrutura ordena a AGB degradada.
- **100 m (n=21):** o descasamento de suporte dilui; estrutura RMSE 50,2 vs NDFI 44,1.
- **L2A `rh98` (n=6):** RMSE 49,5 vs mapa 139,6 / NDFI 214,3.
- Exploratório (n pequeno); o ganho depende de a footprint estar dentro da parcela. Detalhes:
  `docs/104`. Testes: **151 passed**.

### 11.43 Consolidação 2026-12-09: feature store, base anual e literatura

- **Feature store** por área + pipeline `features-prepare` incremental (docs/107-109); retry
  direcionado `--ids`, fallback de ano ±5, acesso anônimo S2 (`AWS_NO_SIGN_REQUEST=YES`).
- **Base anual:** 154 IFN (33 Amazônia + 121 Cerrado) + 9 Maracá, composto anual (`half_m=15`).
- **Re-extração 58+9** (docs/111) e **lote Cerrado 100** com retreino (docs/112).
- **Revisão de literatura** de features Amazônia/Cerrado × uso atual (docs/113).
- Retreino base ampliada: `amazon_baseline` Maracá R² 0,77/RMSD 26,9; `amazon_maraca` R² 0,14;
  `cerrado` n=121 CV R² −0,12 (honesto; heterogeneidade espacial). Testes: **162 passed**.

### 11.44 Índices espectrais de baixo custo (2026-12-09)

- `spectral_indices.py`: SAVI/OSAVI/MSAVI2/GNDVI/VARI/VIG/PSRI/PSSR/NDPI/kNDVI/AFRI, derivados das
  bandas S2; integrado em extração, export e inferência (paridade treino↔mapa).
- Sinal: `s2_ndpi` ρ=0,52 (Amazônia), `s2_afri2100` ρ=0,50, `s2_gndvi` ρ=0,34 (Cerrado).
- Retreino (154+9): Cerrado CV R² −0,12 → **−0,07**; `afri2100`/`ndpi`/`vari`/`pssr`/`gndvi`
  entram no ranking. **Ressalva:** SAVI/OSAVI/MSAVI2/kNDVI são monotônicos em NDVI (redundantes
  para árvores). Detalhes: docs/114.

### 11.45 Planos: solo/ecorregião e temperatura (2026-12-09)

- docs/115: plano de solo (SoilGrids argila/areia/silte) + ecorregião/fitofisionomia (IBGE);
  ligar `sample_fitofisionomia_vector` ao `features-prepare`, camadas `soil`/`stratum`, paridade
  com o mapa, validação por estrato.
- docs/116: **temperatura já existe no ERA5** (`era5_t2m_c`/`era5_t2m_clim`), mas **não** está no
  treino anual; CPTEC/MERGE é só chuva. Plano inclui **corrigir a climatologia 2019-2024**
  (vazamento temporal para IFN 2012-2018) antes de usar.
- Pendente: lote de +200 Cerrado em andamento; reavaliar CV/ranking ao fechar.

### 11.46 Retomada pós-restart: paralelismo `--jobs` (2026-12-10)

- **Lote `batch_features_cerrado2` parado de propósito** (restart da máquina). Store `biome`
  em **211** com `static` (40 `*_features.csv` no work-dir; 10 rasters parciais de um ponto
  interrompido foram limpos). Nada perdido: o pipeline é idempotente.
- **`features-prepare --jobs N`** implementado: pool de processos (`_process_observation`) e
  `upsert` serial no processo pai (sem escrita concorrente no CSV do layer). Se houver fetchers
  injetados (closures não picklables, ex.: testes), cai no sequencial. CLI e
  `tools/batch_features.py` atualizados. **170 passed**.
- **Retomar com** (após religar a máquina):
  ```powershell
  $env:AWS_NO_SIGN_REQUEST='YES'
  .\.venv\Scripts\python.exe -m biomass_model.cli features-prepare `
    --area biome `
    --mapbiomas-dir "C:\Users\FerreiraF1\Documents\Mapbiomas\Mapbiomas_Uso_do_Solo" `
    --biome Cerrado --limit 200 --jobs 4 `
    --work-dir data\processed\batch_features_cerrado2
  ```
- **Depois do lote:** reprocessar falhas com `--ids`; exportar
  (`python tools/feature_store.py --area biome export --out data\processed\feature_store\biome\ready.csv`);
  separar IFN/Maracá; treinar (`tools/train_biome_models.py`) e **imprimir o ranking**.
- **Pendências dos planos:** docs/115 (solo/ecorregião) e docs/116 (temperatura ERA5; corrigir a
  climatologia causal 2019-2024 antes de usar).

### 11.47 Retomada 2026-12-10 (pós-restart) e clima causal

- **Lote `batch_features_cerrado2` retomado** com `--jobs 4` (limite 200). O store `biome`
  estava em **211** linhas em `static`; a execução anterior tinha parado em 37–40 pontos.
  Nada é reprocessado: `prepare_static_features` usa `store.missing("static")`.
- **Na retomada, o log fica em** `data/processed/batch_features_cerrado2_run.log`; o
  `batch_summary.json` só é gravado no fim do lote.
- **docs/116 implementado (fixtures):**
  - `features.era5_features(..., climatology="causal", clim_years=10)` usa os N anos anteriores
    (sem ano futuro); `fixed` mantém a janela legada 2019–2024;
  - `feature_prep.build_era5_layer` + CLI **`features-era5`** criam o layer `era5`, alinhado ao
    `feature_year` do `static` e idempotente;
  - testes novos em `tests/test_era5.py`; a execução real com ERA5 está em 11.48.
- **Testes:** `python -m pytest` → **174 passed**.
- **Próximo:** ao fechar o lote, reprocessar falhas com `--ids`, exportar, treinar
  (`tools/train_biome_models.py`) e imprimir o ranking; depois avaliar o challenger de clima
  quando houver ERA5.

### 11.48 Clima ERA5 executado (2026-12-10)

- **CDS configurado** nesta máquina (`C:\Users\FerreiraF1\.cdsapirc`); download de teste ok.
- **ERA5-Land mensal** 2004–2025 para a extensão Amazônia/Cerrado (oeste −73,3, leste −41,2,
  sul −24,5, norte 4,35): 409 MB, 264 meses, 289×322 em 0,1°.
  Arquivo e manifesto ficam fora do Git (`data/reference/era5/`).
- **Layer `era5`:** 4.411 linhas (Amazônia 1.946 + Cerrado 2.460 + teste); **4.403 com clima**;
  80 sem = 72 IFN sem ano + 8 células costeiras mascaradas. Cobertura 99,8% entre as com ano;
  Maracá 9/9. Climatologia **causal** (10 anos anteriores).
- **Lote `batch_features_cerrado2` fechado:** 200 pontos, **190 ok + 10 falhas de conexão**;
  as 10 foram reprocessadas com `--ids` e ficaram **10/10 ok**. `static` passou a **411** linhas.
- **Challenger final (408 amostras prontas; 367 Cerrado, 31 IFN Amazônia + 9 Maracá; mesmos folds):**
  - `amazon_baseline`: CV R² 0,273→**0,283**; Maracá R² 0,531→**0,114**, RMSD 38,7→53,1.
  - `amazon_maraca`: CV 0,084→**−0,040**; Maracá R² 0,047→**−0,085**.
  - `cerrado` (n=367): CV R² 0,122→**0,142**, RMSD 42,1→41,6; clima no topo
    (`ssrd`, `ssrd_clim`, `precip_annual`, `swvl1_clim`).
  - **Leitura:** ganho pequeno e consistente no Cerrado, mas **piora** a transferência para
    Maracá; não promovido (challenger). Primeira rodada (221) em `clim_check/`.
- Testes: `python -m pytest` → **175 passed**.
- Detalhes: `docs/116` §11; artefatos locais em
  `data/processed/features/clim_check2/{with_clim,no_clim}/biome_models.json`.
- **Ablação (408 amostras):** sem ERA5 / completo / só `t2m` / só radiação / só água / sem
  precip / só mensais. **`t2m` isolado** é o melhor compromisso: Cerrado CV 0,124 (vs 0,122 sem
  clima) e Maracá R² **0,559** (vs 0,531 sem; 0,114 com tudo). Radiação dá o melhor Cerrado
  (0,166) mas derruba o Maracá (0,047). Artefatos: `clim_check2/ablation/ablation.csv`.
- **Próximo:** lote **+200 Amazônia** rodando (iniciado 2026-12-11, `batch_features_amazon`);
  ao fechar, repetir ablação/treino. **72 IFN do Cerrado sem ano** continuam bloqueadas: não há
  `data` de coleta para essas UAs em `data/raw/inventarios/sfb/ua_por_uf` (457 IFN no total sem
  ano: BA 253, PI 161, DF 43). Consulta ao CKAN em 2026-12-11 confirma que o dataset
  `unidades-amostrais-por-uf-ifn` continua **disp-mai2024** (recursos de 2024-05-20); não há
  fonte nova para esses anos. Não preencher por suposição. O layer `era5` já cobre todas as
  amostras com ano e se realinha sozinho.

### 11.49 Chuva: MERGE/CPTEC; ERA5 sem chuva (ADR-0037, 2026-12-11)

- **Decisão:** chuva operacional **somente MERGE/CPTEC** (`clim_*`); ERA5 para temperatura,
  radiação, PET e umidade do solo. `era5_tp_mm_day` e `era5_precip_annual_mm` foram removidos
  (`include_precip=False`). ADR-0037 e `docs/117`.
- **MERGE:** `MERGE_CPTEC_20000101_20251231.nc` (4,6 GB, diário 0,1°) lido por chunks;
  cache `data/reference/climate/merge_features_biome_causal.csv`. Layer `climate` com
  **4.411** linhas (Cerrado 2.465 + Amazônia 1.946), **0** sem precipitação anual; 72 IFN sem
  ano. Baseline de anomalia **causal** (10 anos anteriores), ano alinhado ao `feature_year`.
- **ERA5 reconstruído sem chuva:** 4.411 linhas; colunas `t2m`, `pev`, `ssrd`, `swvl1..4` e
  climatologias; 8 pontos costeiros sem `t2m`.
- **Challenger (423 prontas; 367 Cerrado, 46 IFN Amazônia + 9 Maracá):** sem clima Cerrado
  0,122 / Amazônia 0,469 / Maracá R² 0,589; só MERGE 0,150 / 0,375 / 0,528; MERGE+t2m 0,149 /
  0,372 / 0,528; MERGE+t2m+radiação 0,174 / 0,480 / **−1,652**; só t2m 0,124 / 0,460 / **0,609**.
  **Leitura:** MERGE ajuda o Cerrado, mas ainda não a Amazônia/Maracá; radiação derruba o Maracá.
  Próximo: **conjunto de clima por bioma** (Cerrado MERGE[+rad]; Amazônia t2m/sem clima) e mais
  dados amazônicos. Nada promovido.
- **Mapa:** `annual-map --merge-nc <MERGE.nc> --merge-causal-years 10` calcula `clim_*` por
  célula de 0,1° e mapeia para os pixels (paridade com o treino). `--era5-include-precip` fica
  só para modelos legados.
- Testes: `python -m pytest` → **179 passed**. Artefatos:
  `data/processed/features/merge_check/ablation.csv`; backup do ERA5 antigo em
  `data/processed/feature_store/biome/era5_with_precip_backup.csv` (local).

### 11.50 Maracá: consistência e compatibilidade (2026-12-11)

- **Parcela a parcela:** consistente (129 parcelas, censo 4/2019, Chave 2014 + Goodman 2013,
  6 casas decimais, AGB média 283,8 Mg/ha).
- **Agregação em 9 células (reproduzível — correção de 2026-12-11):** `maraca_cells.csv` usa
  **52 parcelas** (2,6 ha), não 129 (6,45 ha): 7 são descartadas por plausibilidade (>500 Mg/ha)
  e 70 caem em células com <5 parcelas. A regra estava em `validation_base._maraca` (grade 0,01°
  por **floor**, filtro de 500, mínimo de 5/célula, split L5/L6) e foi promovida a
  `maraca_cell_table` + `tools/build_maraca_cells.py` (`--check` reproduz AGB/trilhas/split).
  A primeira versão de `docs/118` dizia "não reproduzível" por engano.
- **Metadados do store restaurados:** `tools/repair_maraca_metadata.py` preencheu os 22 campos
  (source, suporte, precisão, equação, licença, incerteza) a partir de `maraca_canonical.csv`;
  `tools/reextract_old.py` agora aplica `attach_maraca_metadata`.
- **Incompatibilidade com as IFN:** sítio único; chuva da estação seca 822 vs 254 mm (todas as
  233 IFN; +2,7 DP) ou 269 mm (3/4/6; +3,0 DP); AGB 259 vs 76,5 (todas; +1,9 DP) ou 110,6
  (3/4/6; +1,4 DP); coordenadas 0,056 m vs 11 km; suporte 0,25–0,35 ha em 5–7 parcelas
  separadas; validação de 3 células a 1,0–2,2 km do treino (intercalada, sem buffer).
- **Features "confundem":** as climáticas têm só **2 valores únicos** dentro de Maracá
  (`clim_precip_annual_mm` DP 2,4 vs 318,0 nas IFN; `era5_t2m_c` DP 0,07 vs 1,25). Elas
  funcionam como **identificador de sítio**, não como ordenador de AGB intra-sítio. AOA 9/9 não
  detecta (concept shift).
- **Decisão:** Maracá é **stress test**, não holdout principal; seleção de clima deve usar
  leave-one-site-out entre sítios IFN com buffer. Detalhes: `docs/118`.

### 11.51 Retomada 2026-12-11 (pós-crash) — Maracá e lote Amazônia

- **Crash da máquina** interrompeu o lote **+200 Amazônia** (`batch_features_amazon`) em
  **55 concluídas** (08:59–10:58), com `static` em 466. As 3 cenas em voo foram validadas
  (rasterio abre sem erro); nada corrompido. O lote foi retomado com `--limit 145` para
  completar as 200 planejadas (idempotente: `store.missing("static")`).
- **Maracá (§11.50) corrigido:** a agregação em 9 células **é reproduzível** — a regra estava
  em `_maraca` e virou `maraca_cell_table`; `tools/build_maraca_cells.py --check` reproduz as
  9 células/52 parcelas/split. `docs/118` §3.1–3.2 e `docs/71` §1 corrigidos.
- **Metadados de Maracá restaurados no store** (22 campos; AGB/coordenadas intactas) com
  `tools/repair_maraca_metadata.py`; `tools/reextract_old.py` passou a preservá-los.
- **Testes:** `python -m pytest` → **181 passed** (2 novos: tabela de células e metadados).
- **Ao fechar o lote:** exportar, treinar (`tools/train_biome_models.py`) e imprimir o ranking;
  só então repetir a ablação de clima e a comparação de compatibilidade com as IFN ampliadas.

### 11.52 Lote Amazônia fechado (611 amostras) e retreino (2026-12-11)

- **Lote +200 fechado:** 145/145 após retry das 9 falhas de conexão; `static` = **611**
  (233 IFN Amazônia + 369 IFN Cerrado + 9 Maracá). Export `ready.csv`: 7.475 linhas, 102
  colunas; **611 com `feature_year`**.
- **Achado:** as 233 IFN Amazônia são muito mais heterogêneas que as 46 anteriores. AGB média
  **76,5** / mediana **37,2**; **104/233 são MapBiomas classe 15 (pastagem)**, com AGB baixa.
  Por UF: MA 21,4; PA 57,9; RO 72,9; AM 157,2 (médias).
- **Retreino (400 árvores, folds espaciais com buffer, split Maracá L5/L6):**

  | cenário | n Amaz. | CV R² | CV RMSD | Maracá viés | Maracá R² |
  |---|---:|---:|---:|---:|---:|
  | amazon_baseline (233) | 228 | 0,181 | 86,4 | −92,0 | −1,94 |
  | amazon_maraca (233+6) | 234 | 0,186 | 89,7 | +13,3 | 0,16 |
  | baseline sem classe 15 | 124 | 0,247 | 92,5 | −84,9 | −1,49 |
  | amazon_maraca sem classe 15 | 130 | 0,249 | 96,1 | +9,2 | 0,18 |
  | baseline só 3/4/6 | 95 | 0,265 | 93,1 | −95,1 | −1,98 |
  | amazon_maraca só 3/4/6 | 101 | 0,242 | 98,2 | +15,6 | **0,27** |
  | cerrado | 367 | 0,157 | 41,3 | — | — |

- **Leitura:** a CV de ~0,47 com 46 sítios não é comparável; a base nova inclui pastagem e
  vegetação aberta. Filtrar domínio melhora a CV, mas não resolve a transferência para Maracá.
  O holdout de Maracá continua interno/intercalado (docs/118). Nada promovido.
- **Decisão pendente:** treinar com todas as IFN ou restringir ao domínio mapeado (3/4, talvez
  6). No mesmo conjunto 3/4/6 (n=95), a diferença é 0,206 → 0,265 de R², mas o bootstrap
  pareado cruza zero (ΔR² IC95 −0,03 a +0,14). Decisão de escopo, não de ganho comprovado;
  não mudar o filtro sem ADR e sem revalidar Cerrado/curva de aprendizado.
- **Maracá (docs/118 §4) atualizado para as 233 IFN:** mesmo contra o subconjunto 3/4/6, Maracá
  é +1,4 DP em AGB e +3,0 DP em chuva da estação seca. A conclusão (stress test, não holdout
  principal) não muda.
- Artefatos: `data/processed/features/train_611/` (`models/`, `diag_no_pasture/`,
  `diag_domain_346/`). Detalhes: `docs/119`. Testes: **181 passed**.

### 11.53 Objetivo: todas as classes de vegetação + alinhamento temporal (2026-12-11)

- **Escopo atualizado:** o alvo passa a ser **todas as classes de vegetação**, não só 3/4. A
  decisão “filtrar 3/4/6” de §11.52 fica **substituída**: as parcelas classe 15 (pastagem) são
  vegetação legítima para o novo alvo. O que falta decidir é a **máscara de vegetação** e a
  **definição do alvo** (AGB lenhosa × AGB total), não o filtro 3/4.
- **Auditoria temporal:** o `mapbiomas_class` já é o do **ano da parcela** (232/233 de paridade).
  Mas **72 parcelas amazônicas** usavam S2 de **+1 a +3 anos** (51 em +2, 17 em +3, 4 em +1) e o
  histórico ia até `used_year-1`, incluindo anos futuros. No Cerrado, só 1 parcela em +2.
- **Transições:** 96/104 parcelas classe 15 já eram pastagem em 2024 e **84/104 têm 0 anos de
  floresta** no histórico; só **4** parcelas classe 3 viraram pastagem até 2024 (AGB 1,5–11,3).
  A hipótese “floresta na medição → pastagem depois” explica pouco.
- **Erro de classe:** 5 parcelas amazônicas têm MapBiomas 33 (água) com AGB 37–351 e
  fitofisionomia florestal; provável erro de coordenada (IFN declara 11 km) ou de amostragem
  de pixel. Sinalizar/amostrar buffer.
- **Correções de código:** fallback S2 passa a preferir o passado
  `(0,-1,-2,-3,-4,-5,1,2,3,4,5)`; `history_end = ano da parcela - 1`; `_used_year_from_meta`
  lê o ano real do `*_s2.json`; nova coluna de QC `feature_year_offset`. Teste novo em
  `tests/test_feature_prep.py`.
- **Re-extração em andamento** das 73 parcelas afetadas (`data/processed/temporal_fix_run.log`);
  backup em `data/processed/features/train_611/ready_before_temporal.csv`.
- **Próximo:** ao fechar, reexportar, retreinar e avaliar **por classe**; definir máscara de
  vegetação/alvo em ADR; adicionar trajetória de classe e séries espectrais até o ano da
  parcela (sem t+1). Detalhes: `docs/120`.

### 11.54 AGB total, máscara de vegetação, por classe e trajetória (2026-12-11)

- **Decisão de escopo:** todas as classes de vegetação; excluir água, urbano, mineração, solo
  exposto e não vegetado. Implementado em `vegetation_mask.py` (natural, pastagem, agricultura,
  mosaico; códigos MapBiomas Col. 11).
- **AGB total:** `agb_total.py` faz `AGB lenhosa + componente não lenhosa` por grupo, com faixa
  low/central/high, método, qualidade e fonte; a AGB lenhosa é preservada. É uma harmonização
  de **primeira ordem** (defaults de literatura), não calibração local. Ferramenta:
  `tools/harmonize_agb_total.py`; alvo `agb_total_mg_ha`.
- **Por classe:** `training/field.py` grava `by_class` e `tools/train_biome_models.py` imprime
  R²/RMSE/viés por classe. O `--target` permite treinar com AGB total.
- **Trajetória:** `vegetation.trajectory_features` separa passado (causal) e futuro
  (diagnóstico/retrospectivo); `include_future=False` para o mapa operacional.
- **Resultado preliminar (dados pré-correção temporal, AGB total, máscara de vegetação):**
  amazon_baseline CV R² 0,211/Maracá R² −1,63; amazon_maraca 0,211/Maracá R² 0,23; cerrado
  0,168. Amazon por classe (amazon_maraca): 3 R² 0,169; 6 0,436; 11 −0,558; 12 −3,789;
  15 −0,082. Cerrado: 3 0,069; 4 −0,137; 15 0,266; 39 −0,159. Ainda fraco; não promover.
- **Re-extração temporal** das 73 parcelas em andamento; ao fechar, repetir
  harmonização/treino com os dados corrigidos. Detalhes: `docs/121`; testes: **190 passed**
  (novos: máscara, AGB total, trajetória e por classe).

### 11.55 Retomada 2026-12-14: fechamento temporal e AGB total (strict)

- **Re-extração fechada:** 66/73 parcelas reprocessadas tinham `feature_year_offset`; as 7
  restantes (interrompidas por timeout) já tinham features idênticas ao recálculo (mesmo S2
  2017, mesmo histórico), e o offset foi derivado de `feature_year - year` e gravado no
  layer `static`. `FeatureStore.export` agora deriva o offset quando ausente (teste novo;
  **191 passed**). `ready.csv` reexportado: 7.475 linhas, 103 colunas, 611 com
  `feature_year`; offsets: −1:2, 0:536, +1:4, +2:52, +3:17.
- **Correção de `docs/120`:** `_mapbiomas_features` já fazia `min(history_end, year - 1)`
  desde o commit inicial; o histórico nunca incluiu anos futuros. A única contaminação era
  o S2 futuro (73 parcelas: 72 Amazônia + 1 Cerrado).
- **Limite da fonte S2:** o STAC `earth-search` v1 (`sentinel-2-l2a` e outras coleções) não
  retorna cenas antes de 2017 nos tiles amazônicos testados (primeira cena 2017-01-03).
  O fallback passado-primeiro não consegue S2 anterior para 2014–2016; é preciso outra
  fonte (Landsat/outro acervo) ou excluir as parcelas.
- **Retreino AGB total** (`tools/harmonize_agb_total.py` → 590 IFN + 9 Maracá; cenário
  `strict` com `feature_year_offset <= 0` → 517 IFN):
  - `all`: amazon_baseline CV 0,211/RMSD 81,9; amazon_maraca CV 0,211/RMSD 85,7, Maracá
    viés +15,5/RMSD 49,6/R² 0,23; cerrado CV 0,168 (reproduz `total_smoke`).
  - `strict`: amazon_baseline n=151 CV 0,251/RMSD 84,1, Maracá R² −1,79; amazon_maraca
    n=157 CV 0,272/RMSD 87,7, Maracá viés +15,6/RMSD 43,0/R² 0,42; cerrado n=361 CV 0,160.
  - O ganho do `strict` coincide com a remoção de 72 parcelas amazônicas (55 classe 15,
    13 classe 3), então não isola o vazamento; `strict` é o desenho temporalmente
    defensável. Por classe segue fraco; nada promovido.
- Artefatos locais: `data/processed/features/train_611_temporal/{total,total_strict,models_all,models_strict}/`.
- **Próximo:** decidir em ADR a regra temporal e o alvo AGB total/máscara de vegetação;
  calibrar componente não lenhoso; avaliar trajetória causal e buffer de classe;
  validação externa independente. Detalhes: `docs/122`.

### 11.56 ADR-0038, trajetória MapBiomas, buffer e sensibilidade não lenhosa

- **ADR-0038** criado (`ADR/0038-regra-temporal-vegetacao-agb-total.md`; índice em
  `ADR/README.md` e `docs/26`): AGB total de primeira ordem; máscara = todas as classes de
  vegetação explícitas; regra temporal causal (treino canônico sem S2 futuro; histórico
  MapBiomas até t−1; futuro só diagnóstico). Substitui parcialmente ADR-0010 e ADR-0035.
- **Trajetória causal (`mb_traj`):** `src/biomass_model/land_context.py` +
  `feature_prep.build_mb_traj_layer` + CLI **`features-mbtraj`**; 10 novas features
  (`mb_forest_frac`, `mb_savanna_frac`, `mb_pasture_frac`, `mb_natural_frac`,
  `mb_vegetation_frac`, `mb_domain_frac`, `mb_class_tm1/2/3/5`), janela 2007..ano-1,
  paridade em `inference/map.py::_mb_history`. Layer com **7.018** observações; cobertura
  total nas 611 com features; `ready.csv` = 7.475 × 113.
- **Challenger `mb_traj` (strict, mesmas 517 IFN + 9 Maracá):** sem ganho agregado —
  amazon_baseline CV 0,251→0,250 (Maracá R² −1,79→−1,84); amazon_maraca 0,272→0,273
  (Maracá R² 0,42→0,38); cerrado 0,160→0,157 (`mb_class_tm5` #3 no ranking e melhora em
  classes 4/11/12/21, piora 3/39). Não promovido.
- **Buffer ponto × ~1 km** (`tools/audit_class_buffer.py`; 611 parcelas): maioria igual ao
  ponto em 450/611 (**73,6%**); divergência **161 (26,4%)** (Cerrado 117, Amazônia 44);
  baixa confiança **203 (33,2%)**; 5 das 7 classes 33 (água) têm maioria florestal/savânica.
  **Achado:** classe **20** (cana) aparece em buffer e falta no crosswalk/`vegetation_mask`
  — precisa decisão. Artifatos em `data/processed/class_buffer_audit/`.
- **Sensibilidade não lenhosa (low/central/high, strict):** CV R² varia ≤0,02; Maracá R²
  0,42–0,43; estável. `tools/train_biome_models.py` agora preserva colunas de faixa/metadados
  no `_select`. Componente segue não calibrado.
- Testes: **197 passed** (6 novos em `tests/test_land_context.py`). Detalhes: `docs/123`.

### 11.57 Crosswalk Col. 11, QC de classe persistente e classes recentes categóricas

- **Crosswalk oficial:** legenda Col. 11 salva em
  `data/reference/mapbiomas/legend_code_mapbiomas_brazil_collection_11.csv`;
  `vegetation_mask.py` atualizado: naturais +7/77/84; agricultura +20/35/62; excluídas
  +23/31/75/91; nomes oficiais. 611 pontos de treino inalterados.
- **Layer `class_qc`** (`features-classqc`; `build_class_qc_layer`): 611 linhas com
  `qc_low_confidence` (203/611 = 33,2%) e frações de buffer; prefixo `qc_` não entra no
  modelo. Em `strict`, baixa confiança em 33/154 Amazônia e 148/363 Cerrado; Maracá 0/9.
  Erro OOF é pior no estrato de baixa confiança (R² 0,09 Amazon baseline vs 0,24 nos
  confiantes; viés +14 vs +4). **Excluir** low-confidence piora o retreino (`strict_clean`
  336 IFN: CV Amazon 0,209, Maracá R² 0,24; Cerrado CV 0,119) → usar como flag/report,
  não descartar. `ready.csv` = 7.475 × 129.
- **Classes recentes one-hot:** substituir `mb_class_tm1/2/3/5` por 28 indicadores de grupo
  não traz ganho consistente (Amazon CV 0,277 mas Maracá R² 0,386 vs 0,42 na base; Cerrado
  0,160). Não promovido.
- **Calibração não lenhosa (lacuna):** nenhuma fonte atual mede herbáceo/rasteiro; manter
  defaults + faixa low/central/high e buscar novos dados de clipagem/serrapilheira.
- **G2 externo:** PLOS/CEDA/FN são pré-2017 (sem S2 no Earth Search); PAR é degradado;
  Maracá é holdout interno; ORNL moderno/RAINFOR têm lacunas. Nenhuma validação G2 nova
  executada; caminhos em `docs/124` §5.
- Testes: **199 passed**. Detalhes: `docs/124`.

### 11.58 Auditoria RAINFOR/ORNL, linha congelada pré-2017 e proximidade ao treino

- **RAINFOR:** auditoria já existente (`docs/61`, `field-validation`) confirmada e
  reproduzida em `tools/audit_rainfor.py` →
  `data/reference/validation/rainfor_audit.json`/`rainfor_plots_audit.csv`: 8.729 árvores,
  29 parcelas, 6 colunas (`Plot_number, Tree_ID, Tag_No, DBH, Latitude, Longitude`);
  **sem área, altura, WSD, espécie, condição ou data**; 770 DBH≤0; 7.959 válidas;
  coordenadas 2 casas (~556 m); OGL. Sem AGB/ha (T3; 9.461,7 Mg totais por DAP). Bloqueio
  de decisão (§6 docs/125).
- **ORNL 2009–2018 unificado** (`tools/audit_ornl_inventories.py`; artefatos em
  `data/reference/validation/ornl_inventory_audit.*`): 31 arquivos, **47 arquivos-ano**,
  26 sítios, anos 2009–2016 e 2018 (sem 2017). **8 site-anos 2018**; só `AND_A01_2018`
  tem altura ≥50% (75,5%; 20 parcelas 50×50; recrutas em subparcela 20×50; 621 espécies);
  demais 2018 com 0% (PAR 14%). Nenhum 2018 tem área explícita no CSV (só JAM 2011 tem
  `area_sampled`), AGB ou WSD; 8 arquivos pré-2017 têm `AGB`, 13 têm `WSD`. 31 KMZ, 30
  zips de shapefile; `CAU_A01` falta em `ornl_sites_coords.csv`; `DUC_A01_2016` tem
  lon/lat dentro das colunas UTM. ORNL segue referência complementar, não validação
  temporal recente sozinho sem decisão sobre `AND_A01_2018`.
- **Proximidade ao treino** (`tools/audit_validation_proximity.py`; treino = 517 IFN
  strict + 6 células Maracá train = 523 pontos; `validation_proximity_summary.json`):
  **Maracá 6/9 células de `validation_base_all` são de treino (distância 0)**; PLOS
  30/77 ≤25 km (6 ≤10 km; 1 ≤5 km; mínimo 3,57 km); CEDA min 26,96 km; ORNL moderno
  min 92,7 km; ORNL histórico min 178 km. No conjunto congelado (104): PLOS 23/50 ≤25 km
  (4 ≤10 km; 1 ≤5 km), CEDA/FN todos >25 km. Limiar de exclusão ainda é decisão (§6).
- **Linha congelada Landsat pré-2017** (`src/biomass_model/frozen_validation.py`,
  `tools/extract_frozen_pre2017.py`): protocolo único mediana ±45 dias, `qa_pixel`,
  grade 30 m; **104/104 parcelas** extraídas (PLOS 50 [2007–2014], CEDA 23 [2014,
  polígono], FN 31 [2015, ponto]); 32 features `ls_*` sem NA; features também com terreno,
  MapBiomas/histórico causal e `mb_traj`. Suporte: CEDA `polygon_mask` (mediana 4 px =
  0,36 ha; parcela 0,60 ha), PLOS/FN `point_window_3x3` (~0,81 ha). Datas: PLOS data do
  sítio; FN datas reais 11–20/08/2015 do CSV bruto; CEDA ano 2014 com referência de
  extração 15/08/2014 (estação seca, premissa declarada). Cópia versionada:
  `data/reference/validation/frozen_pre2017_*.{csv,json}` (features 104×90; metadados,
  AGB/regra/incerteza/geometria; 148 KB).
- **Decisões pedidas (não bloqueiam o código):** (1) limiar de proximidade (sugestão 25 km
  como principal, sensibilidade 5/10); (2) RAINFOR: buscar metadados de área/altura/WD ou
  usar premissas alométricas derivadas explícitas; (3) ORNL `AND_A01_2018`: imputar altura
  faltante (24,5%)/tratar subparcela de recrutas ou excluir; (4) linha Landsat: extrair
  Landsat do treino e treinar modelo de referência Landsat ou manter congelada para uso
  futuro.
- Testes: **202 passed** (novos: `tests/test_frozen_validation.py` e distância em
  `test_validation_spatial.py`). Detalhes: `docs/125`.

### 11.59 Decisões 2026-12-15: proximidade, RAINFOR, ORNL 2018 e Landsat

- **Proximidade:** confirmado **25 km** principal + sensibilidade 5/10 km
  (`audit_validation_proximity.py` default `--primary-buffer-km 25 --buffers-km 5,10,25`;
  `near_training_primary`). Sumários: 39/185 excluídos a ≤25 km (validation_base_all +
  ornl_modern); 23/104 excluídos no frozen pré-2017 (PLOS 23/50; CEDA/FN 0).
- **RAINFOR:** opção (c) — manter somente AGB total por parcela, sem Mg/ha, sem
  imputação (`data/reference/validation/rainfor_plots_agb_total.csv`, 29 parcelas,
  `agb_mg_ha` NaN; card atualizado em `inventarios_esquema.csv`).
- **ORNL 2018:** excluir todos os site-anos 2018 (inclui `AND_A01_2018`, altura 75,5%)
  até obter alturas medidas (`ornl_recent_2018_exclusions.csv`); sem validação recente
  ORNL neste ciclo.
- **Landsat treino:** extração strict 526/526 (32 `ls_*`; 3 IFN sem pixels válidos
  excluídas do teste pareado). `strict_ls` vs baseline matched: Amazon_baseline CV
  0,267→0,287 (RMSD 83,0→81,8); amazon_maraca CV 0,300→**0,330**, Maracá R²
  0,214→**0,416** (viés +14,8→+2,7); Cerrado CV 0,160→0,168. Ganho modesto/challenger,
  sem promoção. Modelo Landsat de referência (só `ls_*`+terreno+MapBiomas): CV Amazon
  0,207/0,214; Cerrado −0,014; na linha pré-2017 (≤25 km): PLOS R² −2,97/RMSE 16,3,
  CEDA R² −3,44/viés +50,2, FN R² 0,33/RMSE 62,2 — não é produto/validação pronta.
  Artefatos versionados em `data/reference/validation/landsat_*`; modelos/caches locais em
  `data/processed/`.
- **Próximo:** validação independente real (G2), calibrar não lenhoso, testar Landsat em
  folds externos/por fonte e registros challenger; STILL nenhum champion.
- Testes: **202 passed**. Detalhes: `docs/126`; `docs/125` §6 atualizado.

### 11.60 Model registry: 11 challengers S2/Landsat (2026-12-15)

- Registry versionado em `data/reference/model_registry/registry.json` (cópias das
  métricas em `data/reference/model_registry/metrics/`); antes só existia caminho externo
  ausente. `tools/register_challengers.py` registra de forma idempotente **11 challengers**
  (S2 strict, S2 strict matched, S2+Landsat, Landsat ref) com `family=field_first`; **0
  champions**. `registry.py` ganhou `_portable_path` (caminhos relativos quando dentro do
  repo), campos `oof_coverage`/`promotion_ready`/`promotion_blockers` e teste novo.
- Notas de todos os registros deixam explícito que `promotion_ready` técnico (OOF/buffer)
  não substitui **G2/validação independente CEOS** nem G0–G7 (`docs/44`); todos seguem
  challengers. Comparação pareada S2 matched × +Landsat em `docs/127`.
- Sensibilidade da linha Landsat ref a 5/10/25 km documentada em `docs/127` (PLOS cerrado
  R² −1,75/−1,96/−2,97; Amazon CEDA+FN inalterada por todos >25 km).
- `docs/49` §5 atualizado; `docs/127_registry_challengers_s2_landsat.md` criado;
  `model-list`/`model-compare` CLI validados sobre o registry versionado.
- Testes: **203 passed**. Próximo bloqueio: dados independentes G2 (RAINFOR/ORNL 2018
  seguem bloqueados por decisões de área/altura; `docs/125` §6).

### 11.61 Auditoria científica e plano de desbloqueio (2026-12-15, somente leitura)

- **Entregáveis criados:** `docs/128_scientific_unblock_audit.md` (estado científico e achados),
  `docs/129_gates_evidence_matrix.md` (matriz G0–G7), `docs/130_development_unblock_roadmap.md`
  (P0–P3 com critérios), `docs/131_model_architecture_assessment.md` (arquiteturas candidatas,
  sem declarar vencedor) e `data/reference/validation/independent_inventory_eligibility.csv`
  (23 fontes, existentes e candidatas por busca web; nada baixado). `README.md:6` e `HANDOFF.md` §1
  corrigidos para o domínio de todas as classes de vegetação (ADR-0038). Nenhum código, modelo,
  dataset ou challenger foi alterado/promovido nesta entrega; testes de código não reexecutados
  (último registro: 203 passed).
- **Bloqueios P0/P1 identificados (detalhes em `docs/128`/`docs/129`):**
  1. **Máscara de vegetação não ligada ao mapa/Produto C:** `inference/map.py:282,290-291,481,493-494`
     usa só `contract["domain_classes"]`; os 11 challengers e bundles têm `domain_classes=None`
     (`dropped_outside_domain=0`), então o mapa não exclui água/urbano; defaults antigos `(3,4)`
     persistem em `contract.py:70`, `mrv.py:23`, `aggregation/polygon.py:195`, `cli.py:1413,1467,1486`,
     `features.py`, `land_context.py`, `observation_features.py`; `tools/train_biome_models.py` não
     passa domínio (R-01/R-05).
  2. **Registry permite promoção indevida:** `promote_model` (`registry.py:162-189`) não verifica
     `promotion_ready`/blockers/G2; `register_model` aceita `champion`; 11 challengers, 0 champions
     (R-02).
  3. **G2 é o bloqueio científico crítico:** 0 sítios independentes pós-2017; 104→81 parcelas
     pré-2017 condicionais (PLOS 27, CEDA 23, ORNL-FN 31); Maracá é holdout interno (3 células);
     sem leave-one-source-out reutilizável; CEOS estágio 0/1 (R-06/R-07). Critérios CEOS e do
     projeto estão misturados (≥50% altura em `docs/125`, 25 km, ≥30 parcelas; "80–90%" não existe);
     `mrv-check` G3 espera `agbd` e a inferência grava `observed`; G4 usa `(3,4)` (R-03).
  4. **Alvo e cadeia alométrica:** catálogo tem 230 equações (222 `SFB_painel` só em catálogo,
     sem coeficientes); execução vetada tem 5 equações; alvo IFN é mediana entre 222 equações não
     reprodutível a partir de árvore; `target_observations.py:127-130` fixa definição lenhosa e
     `AGB_Chave (SFB)`; `ready.csv` tem 7.475 linhas sem `agb_total_*` e AGB 0,081–1.944,75, enquanto
     `total/` tem 599 linhas (590 IFN + 9 Maracá) e 12 IFN não vegetadas removidas (7 classe 33,
     3 classe 29, 1 classe 25). Componente não lenhoso é default de literatura sem campo de
     calibração (`docs/124:84-99`) (R-04/R-10/R-16).
  5. **Regressão à média severa (OOF `models_strict_ls_matched`):** slope pred~obs 0,294/0,293/0,219;
     sd_ratio 0,564/0,534/0,525; r 0,521/0,548/0,417 (baseline 0,289/0,310/0,381); viés
     +451%/+454%/+189% em `<20 Mg ha⁻¹` e −47%/−48%/−67% em `>150`; OOF R² 0,267/0,300/0,160
     (todos os modelos 0,16–0,33) (R-08).
  6. **Suporte amostral final:** 11/24 classes de vegetação com observação (3=198, 15=187, 4=118,
     11=34, 12=20, 6=17, 21=12, 39=8, 9=2, 41=2, 32=1); 13 sem nenhuma (5,7,20,35,40,46,47,48,49,50,62,77,84)
     → declarar "sem cálculo" com área/motivo (decisão do usuário 2026-12-15; R-11).
  7. **Incerteza:** conformal simétrico OOF (cobertura global ~0,90; largura 283,5/291,2/117,7 Mg ha⁻¹;
     mín. por fold 0,429; Maracá 0,333; exclui erro de referência/alometria); AOA só sinaliza (R-09).
- **Próxima ordem recomendada:** R-01/R-05/R-03/R-04/R-02 (P0) → R-06/R-07/R-08 (G2 e regressão à
  média) → R-10/R-11/R-12/R-09/R-13 → R-14/R-15/R-16/R-17 → R-18/R-19 (SITS/exploratório).
- **Decisões pendentes:** critério explícito do projeto para cobertura de altura em parcela (não
  atribuir a CEOS); escolha/registro das fontes a adquirir (ForestPlots.net, Beltrán-Alemán 2017/2018,
  AFEX 2017–2020, GEO-TREES, ForestGEO, Sano 2020, Zimbres condicional); protocolo de calibração do
  componente não lenhoso; definição de suporte mínimo por estrato/classe; arquitetura vencedora só
  após benchmark com validação independente. Produto segue **experimental** (não MRV).

## Passo 14 concluído — ponto de retomada (2026-12-15)

- **Plano executado:** Passos 6–14 concluídos; evidências em `docs/132`–`docs/140`; decisões
  D-T1–D-T20 em `docs/135`; contrato canônico `reissue_v2` em `data/reference/model_registry/`;
  insumo de treino novo `ready_r04_v3.csv` (599 linhas, `29ed02f2…`, manifesto `b4ad7a34…`).
- **Estado validado:** suíte **330 passed** (`junit_p14_final.xml`); registry
  `99d8ce3c…` com 11 challengers e 0 champion; nenhum retreino/promoção; artefatos históricos
  (`ready.csv`, `features_ready.csv`, bundles/métricas originais, reissue_v1/v2) preservados.
- **Produto C real:** `produto_c_paragominas_2018_v1.json` (mapa `par2018_agb_5km_30m_degrad.tif`
  + polígono Paragominas/IBGE 2025, contrato reissue_v2 s2_strict_amazon_baseline, experimental/sem
  champion; soma Σ densidade×área confere; 0 sítios independentes no polígono vs mínimo ≥30 do
  projeto; R-13 parcial nessa metade; D-T17 bloqueia IC calibrado em biomassa alta).
- **R-14 fechado:** `validate_feature_columns` bloqueia `als_/GEDI/LiDAR/ICESat/lon-lat` e
  famílias fora do catálogo; metrics/registry registram `data_sha256`, `features_sha256`,
  `environment`, `seed`, `commit`, `command`, `reproducibility.record_hash`.
- **R-17:** benchmark diagnóstico de 5 arquiteturas (dados em
  `data/reference/validation/architecture_benchmark_v1.json`), sem vencedor; G2/R-06 ainda ausente.
- **Evidências versionadas em `data/reference/validation/`:** `calibration_r08_v1.json`,
  `r09_conformal_aoa_v1.json`, `ready_r04_v2/v3.manifest.json`,
  `architecture_benchmark_v1.json`, `produto_c_paragominas_2018_v1.json` (hashes em `docs/140`).
- **Pendências para amanhã:** R-06/R-07 execução do plano de aquisição (`docs/137 §5`), G2 real e
  validação de campo R-13; R-24/R-12 camada IBGE de fitofisionomia; D-T17/R-09 aceite 85–95% em
  sítios independentes; D-T7 retreino continua adiado até aceite `d_t7_acceptance_v1` assinado
  (R-24 bloqueado) e decisão explícita do dono; backlog R-10/R-18/R-19 mantido.

## Passo 15 concluído — ponto de retomada (2026-12-16)

- **R-06/R-07 (G2 draft):** 3 fontes reais congeladas processadas (PLOS2018, CEDA_MANAUS,
  ORNL_MODERN_FN2015): `g2_source_checklist_v1.json` (checklist CEOS + SHA-256), LOSO real
  (`validation/source_eval.py`, RF baseline vs média, OOF 1,0) e `g2_draft_v1.json`
  (`status=draft`, `g2_closed=false`, `promotion_eligible=false`); primary kept n=81 RF
  R² 0,317/RMSE 60,70; 0 sítios pós-2017; blocos por fonte com dono/prazo (I19/I22/I23/I10/
  I07/I16–I21; I03–I05 condicionais). Nenhuma promoção.
- **R-24/R-12 reaberto:** IBGE 1:250.000 v2026 baixado (`data/raw/ibge/versao_2026`,
  `vege_area.zip` sha256 `bcacc740…`, manifesto `7538092e…`), rasterizado na grade do mapa
  de Paragominas 2018 (`legenda_2`, 3 classes, CRS/grade iguais), reconciliado com MapBiomas
  e Produto C v2 `produto_c_paragominas_2018_v2_ibge_fitofisionomia.json`
  (`fitofisionomia_source=ibge_raster`, status `ok`, hash `2afde345…`); v1 preservado;
  alternativa `mapbiomas_groups_temporary_v1` (`is_ibge=false`) mantida para mapas sem IBGE.
- **R-13/R-09:** decisão D-T22 — permanecem parciais/pendentes; revisão 2027-01-31 após R-06;
  D-T17 continua (nenhum IC calibrado em biomassa alta).
- **D-T7:** matriz atualizada em `docs/141 §3`; retreino continua adiado; nenhum aceite
  `d_t7_acceptance_v1` assinado; promoção impossível sem G2 real; registry `99d8ce3c…`
  (11 challengers, 0 champion). Suíte **334 passed** (`junit_p15_final.xml`,
  sha256 `d476ebe4…`); evidências/hashes em `docs/141`; `data/reference/` novo commitado.
- **Próximo:** executar aquisição das fontes bloqueadas (ForestPlots/Beltrán-Alemán/ForestGEO
  e dados plot-level), obter G2 real pós-2017 e então reavaliar R-13/R-09/D-T7; rasterizar
  fitofisionomia IBGE para outros mapas/anos sob demanda; backlog R-10/R-18/R-19 mantido.

## Passo 16 concluído — ponto de retomada (2026-12-17)

- **Decisões antes do código:** `docs/135 §10` D-T24 (escopo do raster IBGE: fonte oficial
  per-map para estratificação/reporte, não preditor), D-T25 (critério G2 final: ≥30 parcelas
  independentes pós-2017 por bioma/estrato; pré-2017 condicional não conta; Maracá I08 não
  é validação externa), D-T26 (fitofisionomia preditor bloqueada sem teste pareado), D-T27
  (R-13/R-09 parciais até G2 final).
- **G2 draft coverage:** `g2_draft_coverage_v1.json` (`222b5eef…`): 104 = 54 full/50
  conditional (critério falho: área PLOS 50; buffer 23); primary kept 81 = 54 full/27
  conditional (área PLOS 27); lacuna D-T25: 0/30 pós-2017 na Amazônia e 0/30 no Cerrado
  (referência condicional pré-2017 não conta: Amazônia 54, Cerrado 27).
- **R-06 fonte pós-2017 adquirida/ingerida (I22 Beltrán-Alemán 2021):** Mendeley Data
  doi:10.17632/x7nrbr98yt.1, CC BY 4.0, `serra_da_mocidade_v1.xlsx`
  `sha256=e6a5fb96…` confere; 722 indivíduos (660 árvores+62 palmeiras), 3 parcelas
  PSM-01/02/03 (0,530/0,334/0,192 ha), censo 3 em 2018-05-23/24; AGB primária Chave 2005
  moist (árvores) + palmeira ORNL = **391,35 / 276,20 / 166,28 Mg/ha**; `tree_reproducible=true`
  (R-16); **sem coordenadas de parcela** e só 3 parcelas → **não elegível D-T25/G2**;
  ceos-check 3 conditional (coords; PSM-03 área). Artefatos:
  `beltran_aleman_2021_{source_checklist_v1.json,observations_v1.csv,ingest_v1.json}`;
  blocos formais (ForestPlots/coords PSM-01/02/03: dono ciência/dados, 2027-01-31; ForestGEO;
  Maracá censo; RAINFOR; Zimbres/Costa/Sano/AFEX/GEO-TREES; 2027-02-10).
- **G2 draft→final:** `g2_pass16_report_v1.json` (`723f7d09…`) — **manter draft**
  (`g2_closed=false`, `promotion_eligible=false`); R-13/R-09 seguem parciais (D-T27;
  revisão 2027-01-31); D-T17 ativo (IC não calibrado em biomassa alta).
- **R-24/R-12:** `tools/audit_r24_ibge.py` generalizado por template/args preservando o
  relatório histórico (`4ae02ab3…`); 2º template `par2018_agb_map.tif` (42×42) rasterizado
  (1 classe, 158,76 ha) e reconciliado → `r24_ibge_par2018_map42_v1.json` (`fbfc05f7…`),
  `fitofisionomia_source=ibge_raster`, grid OK; Produto C v2 de Paragominas preservado
  (`2afde345…`); `mapbiomas_groups_temporary_v1` mantido para mapas sem IBGE; preditor
  IBGE não adicionado (D-T26).
- **D-T7:** matriz atualizada em `docs/142 §4`; retreino continua adiado; nenhum aceite
  `d_t7_acceptance_v1` assinado; promoção impossível sem G2 final; registry `99d8ce3c…`
  (11 challengers, 0 champion); backlog R-10/R-18/R-19 mantido.
- **Verificação:** suíte **337 passed** (`junit_p16_final.xml`, `sha256=da94408d…`);
  evidências/hashes em `docs/142`; `data/reference/validation/` novo commitado; `data/`
  rastreado limpo. **Próximo:** obter coords PSM-01/02/03 (ForestPlots/autores) e outras
  fontes pós-2017 com coords (ForestPlots/ForestGEO/GEO-TREES etc.) para D-T25; depois
  reavaliar R-13/R-09/D-T7.

## Passo 17 concluído — ponto de retomada (2026-12-17)

- **Decisões antes do código:** `docs/135 §11` D-T28 (teste pareado R-12 pré-registrado),
  D-T29 (bloqueio formal reaberto I22/PSM coords), D-T30 (R-13/R-09 parciais), D-T7-passo17;
  D-T26/D-T24 atualizadas com resultados em §10; verificação pós-merge `aa908c8`: §10 sem
  duplicidade, D-T24–D-T27 presentes.
- **Lacuna D-T25 por bioma/estrato (`g2_pass17_report_v1.json`, `41d47446…`):** Amazônia
  **0/30** pós-2017 elegíveis (faltam 30; referência condicional pré-2017 54 = CEDA 23 + FN 31
  não conta); Cerrado **0/30** (faltam 30; condicional pré-2017 27 = PLOS 27, 23 excluídas
  ≤25 km, não conta). Fontes que podem fechar: Amazônia → I19 ForestPlots (principal), I20
  AFEX até 32 parcelas 0,25 ha (se coords + decisão de fertilização), I22 até 2 parcelas
  elegíveis (PSM-01/02; PSM-03 0,192 ha falha área); Cerrado → I16 Zimbres (1.373 parcelas
  campo 1995–2020 + LiDAR, dados não públicos), I17 Costa, I18 Sano (n≈15, insuficiente
  sozinho), I19 ForestPlots; I10 Maracá nunca (holdout I08 proibido em D-T25).
- **R-06 — nova fonte pós-2017 I20 AFEX (Cunha 2021):** NERC EIDC OGL v3, DOI
  10.5285/c2587e20-ba4a-4444-8ce9-ccdec15b0aa3, zip `7f9c9a65…`, `tree_census.csv`
  `2284c51f…`; 32 parcelas 0,25 ha (4 blocos × 8 tratamentos), 4.915 registros (4.809
  válidos), censo 3 2019; `tree_reproducible=true` (Chave 2005 moist DAP apenas; sem altura
  total; mortos/perdidos excluídos); AGB p50 564,26 Mg/ha (faixa 342–804; ressalva vs
  322±54 do PDF de suporte); **sem coordenadas** e experimento de fertilização → não
  elegível D-T25; ceos-check 32 conditional (coords). Artefatos:
  `afex_2021_{source_checklist_v1.json (28a87f9d…),observations_v1.csv (f67ba900…),
  ingest_v1.json (643f6929…)}`. I22/PSM-01/02/03 segue bloqueio formal reaberto (sem coords,
  3 parcelas, PSM-03 0,192 ha, altura 341/676; pedido via ForestPlots/autores; dono
  ciência/dados, 2027-01-31); I20 coords/decisão de fertilização também 2027-01-31.
- **G2/R-13/R-09:** G2 mantido `draft` (`g2_closed=false`, `promotion_eligible=false`);
  R-13/R-09 parciais (D-T30/D-T27; revisão 2027-01-31); D-T17 ativo.
- **R-12 — teste pareado (D-T26/D-T28):** `fitofisionomia_paired_v1.json`
  (`c613670c…`, n=599, spatial 5 folds/LOSO 2, seed 42, RF 60, one-hot fitofisionomia_group
  só no treino): spatial baseline R² 0,090/RMSE 71,17 vs candidato R² 0,171/RMSE 67,93
  (ΔR² +0,081, ΔRMSE −3,23; ambos biomas positivos; viés |4,05|→|2,37|; cobertura
  0,860→0,898) e LOSO −7,594→−7,506/218,66→217,54, mas largura IC90 pior 201,68→204,15
  (`width_worse`) → **`avaliado_mantido_bloqueado`**, sem retreino/registry/champion;
  `cat_fitofisionomia_*` segue bloqueado para retreino (F1 não resolvido).
- **R-24/R-12:** D-T24 mantida (IBGE 1:250k oficial per-map; 2 templates generalizados
  `r24_ibge_fitofisionomia_v1.json` `4ae02ab3…` e `r24_ibge_par2018_map42_v1.json`
  `fbfc05f7…`); Produto C v2 `2afde345…` preservado; `mapbiomas_groups_temporary_v1`
  mantido para mapas sem IBGE.
- **D-T7:** matriz atualizada em `docs/143 §4`; retreino adiado; nenhum aceite
  `d_t7_acceptance_v1` assinado; promoção impossível sem G2 final (gate R-02 recusa os 11);
  registry `99d8ce3c…` (11 challengers, 0 champion); backlog R-10/R-18/R-19 mantido.
- **Verificação:** suíte **342 passed** (`junit_p17_final.xml`, `sha256=eb6031a8…`); +5
  testes (test_fitofisionomia_paired 3 + test_afex 2); evidências/hashes em `docs/143`;
  novos `data/reference/validation/` commitados; `data/` rastreado limpo. **Próximo:**
  registrar/concluir pedidos de coords PSM-01/02/03 (ForestPlots/autores) e AFEX
  (B1P1..B4P8) + decisão de fertilização; avançar registro ForestPlots/ForestGEO/GEO-TREES
  e dados plot-level Zimbres/Costa/Sano para fechar as 30 vagas por bioma (D-T25).

## Passo 18 concluído — ponto de retomada (2026-12-17)

- **Decisões antes do código (`docs/135 §12`):** D-T26-confirmado (teste pareado
  `avaliado_mantido_bloqueado`; não é preditor liberado; `cat_fitofisionomia_*` bloqueado até
  F1), D-T29-confirmado (I22/PSM e I20/AFEX bloqueios formais; coords + decisão de
  fertilização; dono ciência/dados; 2027-01-31), D-T30-confirmado (R-13/R-09 parciais),
  nota D-T25 (`criterion_temporal` avaliado obrigatório), D-T31 (R-24/D-T24 sem novo mapa
  nesta janela), D-T7-passo18 (retreino adiado).
- **Verificação `docs/135 §10/§11`:** D-T24–D-T30 e D-T7-passo16/17 únicos (1 linha cada);
  seções 10/11/12 únicas; notas de resultado D-T26/D-T24 presentes (`g2_pass18_report_v1.json`,
  `16f2522f…`, `docs135_unique=true`).
- **Auditoria pública 2026-12-17 (sem nova coordenada/fonte elegível):** I22 Mendeley sem
  coords e ForestPlots/DOI anônimos 404; I20 AFEX EIDC/PDF/GitHub sem coords (só centro
  ~02°24'S 59°52'W); I19 ForestPlots registro; I23 ForestGEO registro; I21 GEO-TREES login
  (site público só mapa/GeoWiki); I16 Zimbres Figshare só PDF (13,6 MB); I17 Costa sem
  depósito público localizado; I18 Sano/Bispo 2020 = 15 parcelas 0,10 ha de 2014 (pre-2017,
  não elegível D-T25). Bloqueios formais com dono/prazo mantidos (2027-01-31/2027-02-10).
- **Lacuna D-T25 reafirmada:** Amazônia **0/30** (faltam 30; condicional pré-2017 54 = CEDA 23
  + FN 31 não conta), Cerrado **0/30** (faltam 30; condicional 27 = PLOS 27 não conta).
  **G2 mantido `draft`** (`g2_closed=false`, `promotion_eligible=false`); nenhum G2 final;
  futura G2 final exige `criterion_temporal` avaliado (`map_year≠None`).
- **R-13/R-09:** D-T30/D-T27 confirmadas parciais/pendentes; revisão 2027-01-31; D-T17 ativo.
- **R-24/R-12:** D-T31/D-T24 mantidas (sem novo mapa; IBGE 1:250k oficial per-map para
  estratificação/reporte, não preditor); v1/v2 e Produto C v2 preservados; substituto
  `mapbiomas_groups_temporary_v1` para mapas sem IBGE; teste pareado R-12 segue
  `avaliado_mantido_bloqueado`.
- **D-T7:** matriz atualizada em `docs/144 §4`; retreino adiado; nenhum aceite
  `d_t7_acceptance_v1` assinado; promoção impossível sem G2 final (gate R-02 recusa os 11);
  registry `99d8ce3c…` (11 challengers, 0 champion); backlog R-10/R-18/R-19 mantido.
- **Verificação:** suíte **342 passed** (`junit_p18_final.xml`,
  `sha256=8b8bc819…`); sem testes novos nesta rodada (só script de relatório/auditoria +
  docs); `g2_pass18_report_v1.json` (`16f2522f…`) commitado; `data/` rastreado limpo.
  **Próximo:** executar/concluir pedidos de coords PSM-01/02/03 e AFEX B1P1..B4P8 + decisão
  de fertilização; registro ForestPlots/ForestGEO/GEO-TREES; obter base plot-level Zimbres e
  dados Costa/Sano para fechar as 30 vagas por bioma (D-T25).

## Passo 19 concluído — ponto de retomada (2026-12-17)

- **Decisões antes do código (`docs/135 §13`):** D-T32 (model card `model_card_v1`),
  D-T33 (G2 acceptance runner `g2_acceptance_runner_v1` dry-run), D-T34 (protocolo
  R-13/R-09), D-T35 (ledger/templates R-06) e D-T7-passo19 (retreino adiado). Verificação
  `docs/135 §10–§13`: D-T24–D-T34 e D-T7-passo16/17/18/19 únicos (1 linha cada); notas de
  resultado D-T26/D-T24 presentes.
- **G0/G7 — model card experimental (`model_card_v1`):** `src/biomass_model/model_card.py`
  validador fail-closed + `tools/build_model_card.py`; 3 cards versionados válidos
  (`valid=true`, `experimental=true`, `champion=false`, `mrv_ready=false`,
  `mrv_status=not_MRV`, 13 limitações F1–F4/D-T17/D-T25/R-24-D-T24/R-12-D-T26/D-T26/D-T8/
  R-13/R-09/D-T7, 2 changelog): `model_card_produto_c_paragominas_2018_v1.json`
  (`84a477ba…`, 8 hashes), `model_card_produto_c_paragominas_2018_v2.json`
  (`05f6dfe7…`, 11 hashes), `model_card_reissue_v2.json` (`d74ce9b7…`, 38 hashes,
  11 challengers/0 champion). G0 = lacuna de card fechada para status experimental
  (`partial_experimental_model_card_only_not_complete_for_MRV`), sem afirmar G0 completo
  para MRV nem tocar G2; testes `tests/test_model_card.py` (1 positivo + 15 negativos).
- **R-06 — G2 acceptance runner (dry-run):** `src/biomass_model/validation/g2_acceptance.py`
  + `tools/run_g2_acceptance.py`; `g2_acceptance_current_v1.json` (`c07a49e1…`) executado
  read-only no conjunto atual (104 frozen + 3 I22 + 32 AFEX; LOSO `g2_loso_v1.json`):
  **`status=blocked`**, `g2_closed=false`, `n_eligible=0`, falhas
  `temporal_not_evaluated`, `stratum_Amazônia_count_0_lt_30`, `stratum_Cerrado_count_0_lt_30`;
  Amazônia n_total=89/0 elegível, Cerrado n_total=50/0 elegível; `loso_ok=true`,
  `holdout_i08_excluded=true`; runner só retorna closed com `real_data_confirmed=true`
  (testes: fixture bloqueada + sintética 30+30 que fecha só com confirmação; holdout I08/
  used_in_fit nunca fecham). Nenhum G2 final gerado.
- **R-06 — ledger operacional e templates:** `r06_block_ledger_v1.json` (`8bd79eb9…`,
  10 fontes com falta/licença/dono/prazo/checklist CEOS pré-preenchido/template/próximo
  comando) + `tools/build_r06_ledger.py`; prazos 2027-01-31 (I22/I20/I19/I23) e
  2027-02-10 (I10/I07/I16/I17/I18/I21); busca só read-only, sem simular acesso; qualquer
  resposta entra por `ceos_source_checklist_v1` + SHA-256 + ingestão canônica
  (`tree_source_v1`/`tree_reproducible=true` se tree-level) + LOSO real + runner.
- **R-13/R-09 — protocolo pré-definido:** `r13_r09_acceptance_protocol_v1.json`
  (`dbbf022a…`, `status=blocked_without_real_data`; D-T34): R-09 cobertura IC90 85–95%
  por bioma/estrato com n/largura sob `cv_plus`/`grouped_conformal`, respeitando D-T17;
  R-13 estoque/IC do Produto C em sítios independentes com Σ densidade×área conferindo e
  componentes D-T10 declarados; sem dados reais nenhum número de aceitação produzido.
- **R-24/R-12:** D-T31/D-T24 mantidas (sem novo mapa; IBGE 1:250k oficial per-map para
  estratificação/reporte, não preditor); v1/v2 (`4ae02ab3…`, `fbfc05f7…`), Produto C v2
  (`2afde345…`) e substituto `mapbiomas_groups_temporary_v1` preservados; R-12/D-T26
  avaliado_mantido_bloqueado (`c613670c…`).
- **D-T7:** matriz atualizada em `docs/145 §5`; retreino adiado; nenhum aceite
  `d_t7_acceptance_v1` assinado; promoção impossível sem G2 final (gate R-02 recusa os 11);
  registry `99d8ce3c…` (11 challengers, 0 champion); candidatas R-17 não registradas;
  backlog R-10/R-18/R-19 mantido.
- **Verificação:** suíte **361 passed** (`junit_p19_final.xml`,
  `sha256=3d5b5cee…`); +19 testes (test_model_card 16 + test_g2_acceptance 3);
  6 evidências novas versionadas em `data/reference/validation/` com hashes em `docs/145`;
  `data/` rastreado limpo. **Próximo:** concluir pedidos de coords PSM-01/02/03 e AFEX
  B1P1..B4P8 (+ decisão de fertilização) e registro ForestPlots/ForestGEO/GEO-TREES/
  Zimbres/Costa; com dados reais rodar ingestion + LOSO + `python tools/run_g2_acceptance.py`
  (com `real_data_confirmed` só quando houver dados reais) e, então, reavaliar R-13/R-09
  pelo protocolo D-T34.

## Passo 20 concluído — ponto de retomada (2026-12-18)

- **Decisões antes do código (`docs/135 §14`):** D-T36 (varredura QA G6 read-only dos
  rasters históricos), D-T37 (drill de reprodutibilidade em tmp), D-T38 (re-tentativa
  read-only R-06 + ledger v2) e D-T7-passo20 (retreino adiado). Verificação `docs/135
  §10–§14`: D-T24–D-T38 e D-T7-passo16/17/18/19/20 únicos (1 linha cada); seções §10–§14
  únicas; notas de resultado D-T26/D-T24 presentes.
- **R-06 — re-tentativa read-only (`D-T38`):** `tools/r06_readonly_retry.py` →
  `r06_retry_readonly_2026_12_18_v1.json` (`ffa16629…`, 17 checagens/10 fontes, somente
  GET/HEAD/API e hash de arquivos locais, sem login/simulação;
  `new_coordinates_or_eligible_data=false`). I22 Mendeley API 200 (`c1692ca4…`) só
  `.xlsx` sem lat/lon, local `e6a5fb96…` inalterado; I20 EIDC JSON 200 (`721c64d1…`),
  locais inalterados, sem coords por parcela; I19 ForestPlots exige registro; I23
  ForestGEO 403; I21 GEO-TREES página pública (`e38f6430…`) só mapa/GeoWiki; I16 Figshare
  só PDF (`ed2113e2…`); I17 Crossref (`2758fe8b…`) sem depósito; I18 Sano/Bispo 15
  parcelas 0,10 ha de 2014 não elegíveis; I10/I07 locais inalterados sem altura/WD.
  `tools/update_r06_ledger_v2.py` → `r06_block_ledger_v2.json` (`ef507376…`, 10 blocos,
  v1 `8bd79eb9…` preservado, prazos 2027-01-31/2027-02-10 mantidos, `g2_state=draft`,
  `g2_closed=false`, `n_eligible=0`, `temporal_not_evaluated`). **Nada ingerido; G2 não
  fechou.**
- **G6/QA sweep read-only (`D-T36`):** `qa_raster_sweep` em `src/biomass_model/qa.py` +
  teste `tests/test_qa.py::test_qa_raster_sweep_aggregates_status_and_flags_without_modifying`;
  `tools/qa_raster_sweep.py` → `qa_raster_sweep_v1.json` (`68095418…`): 24 rasters de
  mapa/validação (`validation_base`, `benchmark`, `product_c`; padrão
  `agb|local_map|regenerated|mapgrid`), `by_status={pass:1, warn:23, fail:0}`,
  `by_flag={}`; `crs`/`grade_nao_rotacionada`/`zero_nodata`/`faixa_agbd` pass 24,
  `valores_finitos` warn 23, `bordas` warn 11 (NoData de domínio/recorte; ex.:
  `_regenerated_5km.tif` 13.845/28.900 NoData; `par21_agb_map_ndfi_mt.tif`
  1.265/1.764; `eba_on_mapgrid*.tif` 680/28.900); único `pass`
  `par2018_agb_map_ndfi.tif`. Nenhum raster regravado; avisos com dono QA/geoespacial
  (ticket G6/R-15); não fecha G6 plenamente.
- **Drill de reprodutibilidade (`D-T37`):** `tools/reproducibility_drill.py` (workdir
  isolado `data/processed/reproducibility_drill/work`, ignorado; entrada copiada sem
  `reissue_v2`) → `reproducibility_drill_v1.json` (`7c1bc458…`): `ready_r04_v3.csv`
  (`29ed02f2…`), manifesto (`b4ad7a34…`) e 3 model cards (`84a477ba…`, `05f6dfe7…`,
  `d74ce9b7…`) **byte-idênticos**; contratos `reissue_v2` 11/11 conferem; relatório
  `reissue_v2` bruto difere (`11cb70c8…` vs `255f7621…`) **só** por
  `reissued_bundle.sha256` (`reissue_v2_report_matches_except_joblib_hashes=true`);
  bundles `.joblib` 0/11 byte-idênticos (joblib/sklearn). Estável: contratos/hashes
  lógicos/entradas e alvos com timestamp fixo; instável: bytes de `.joblib`
  (`docs/133 §6.5`). Nada histórico sobrescrito.
- **G2/G0/G7:** `g2_acceptance_current_v1.json` (`c07a49e1…`) inalterado —
  `status=blocked`, `g2_closed=false`, `promotion_eligible=false`, `n_eligible=0`,
  `temporal_not_evaluated` na linha congelada (`map_year=None`), 0/30 em Amazônia e 0/30
  no Cerrado, LOSO ok, holdout I08 excluído. Gates dos 3 cards: G0
  `partial_experimental_model_card_only_not_complete_for_MRV`, G2
  `open_g2_draft_no_final_validation_D-T25`, G3 `blocked_D-T17…`, G6 `partial_QA_warn`;
  `champion=false`, `mrv_ready=false`. Nenhum G2 alterado por decreto.
- **R-24/R-12, R-13/R-09:** preservados (`4ae02ab3…`, `fbfc05f7…`, `2afde345…`,
  `c613670c…` avaliado_mantido_bloqueado; `dbbf022a…` blocked_without_real_data; D-T17
  ativo; nenhum número de aceitação).
- **D-T7:** matriz atualizada em `docs/146 §5`; retreino adiado; nenhum aceite
  `d_t7_acceptance_v1` assinado; promoção impossível sem G2 final (gate R-02 recusa os
  11); registry `99d8ce3c…` (11 challengers, 0 champion); candidatas R-17 não
  registradas; backlog R-10/R-18/R-19 mantido.
- **Verificação:** suíte **362 passed** (`junit_p20_final.xml`,
  `sha256=8412b388…`); +1 teste (sweep QA agregado); 4 evidências novas versionadas em
  `data/reference/validation/` (`qa_raster_sweep_v1.json`, `r06_retry_readonly_2026_12_18_v1.json`,
  `r06_block_ledger_v2.json`, `reproducibility_drill_v1.json`) com hashes em `docs/146`;
  baseline em `docs/130`; `data/` rastreado limpo. **Próximo:** concluir pedidos de
  coords PSM-01/02/03 e AFEX B1P1..B4P8 (+ decisão de fertilização) e registro
  ForestPlots/ForestGEO/GEO-TREES/Zimbres/Costa/Sano; com dados reais rodar ingestão +
  LOSO + `python tools/run_g2_acceptance.py` (com `real_data_confirmed` só quando houver
  dados reais) e então reavaliar R-13/R-09 pelo protocolo D-T34.

## Passo 21 concluído — ponto de retomada (2026-12-18)

- **Decisões antes do código (`docs/135 §15`):** D-T39 (política de severidade G6,
  triagem dos warns e QA de tabelas read-only), D-T40 (orquestrador de intake R-06
  dry-run + ledger v3), D-T41 (auditoria read-only G7) e D-T7-passo21 (retreino adiado).
  Verificação: D-T24–D-T41 e D-T7-passo16..21 únicos (1 linha cada); seções §10–§15 únicas.
- **Passo 21.0:** `g2_acceptance_current_v1.json` (`c07a49e1…`) inalterado (blocked,
  `g2_closed=false`, `promotion_eligible=false`, `n_eligible=0`, `temporal_not_evaluated`,
  0/30 por bioma); gate R-02 testado recusando os 11 challengers; registry `99d8ce3c…`
  (11 challengers, 0 champion).
- **G6 — triagem e QA de tabelas (`D-T39`):** `triage_raster_sweep`/`qa_table_sweep` em
  `src/biomass_model/qa.py` (+ `check_borders`/`duplicate_cols` opcionais) e testes em
  `tests/test_qa.py`. `tools/triage_g6_rasters.py` → `g6_raster_warn_triage_v1.json`
  (`be9bfd20…`): 23 warns → **23 esperados, 0 anomalias** (16 máscara estrutural de
  domínio/recorte + 7 faixa externa de recorte; `bordas` 11 esperados); dono
  QA/geoespacial; `g6_status=parcial`. `tools/qa_table_sweep.py` →
  `qa_table_sweep_v1.json` (`e7062a32…`): 7 tabelas (`ready.csv`, `features_ready.csv`,
  `total/ifn_features_total.csv`, `total/maraca_features_total.csv`, `ready_r04_v2/v3`,
  `g2_loso_predictions_v1.csv`), `by_status={pass:6, warn:1, fail:0}`; achados em
  `ready.csv` com dono/ticket: `acima_faixa` 10 linhas >600 Mg/ha (`G6-TABLE-READY-FAIXA`)
  e `fora_dominio` 11 linhas classes 25/29/33 (`G6-TABLE-READY-DOMINIO`), ambos dono
  `ciencia/dados`; nenhuma tabela/rasters alterados. **G6 permanece parcial.**
- **R-06 — intake orquestrado (`D-T40`):** `src/biomass_model/validation/r06_intake.py`
  + `tools/r06_intake.py`; `python tools/r06_intake.py --dry-run --date 2026-12-18` →
  `r06_intake_dryrun_v1.json` (`407ddc7e…`): `status=blocked`, `g2_closed=false`,
  `stage_failures=["no_new_source_data_received"]`, referencia ledger v2 (`ef507376…`),
  LOSO e runner (`c07a49e1…`); `v3_written=false`. Mecanismo `build_ledger_v3` atualiza
  bloco (status/checklist/brutos/tree_source/LOSO/runner/stage_hashes) e `g2_state` sem
  sobrescrever v2. Testes (`tests/test_r06_intake.py`, 4): fixture bloqueada dry-run →
  blocked sem v3; fixture 30+30 biomas com `tree_source_v1` válido + `real_data_confirmed`
  → closed (n_eligible=60) gravando v3 em tmp; dry-run da mesma → blocked
  (`real_data_not_confirmed`); tree_source inválido/`tree_reproducible=true` sem
  metadados → blocked fail-closed; dry-run pré-intake referenciando artefatos por hash.
- **G7 — auditoria read-only (`D-T41`):** `src/biomass_model/audit_g7.py`,
  `tools/build_g7_traceability_index.py`, `tools/audit_g7_traceability.py`; teste
  `tests/test_g7_traceability.py` (índice íntegro ok; adulterações → divergente).
  `g7_traceability_index_v1.json` (`374c3892…`): 1.425 JSONs (validation + manifests) +
  5 hashes canônicos (registry/reissue/ready) + 11 docs/ADRs + 3 model cards, excluindo
  índice e relatório. `g7_traceability_v1.json` (`95b7ebb5…`): `status=ok`,
  **`g7_status=parcial`**, 1.430 arquivos conferidos, todos os checks true, git sem
  modificações rastreadas em `data/` (5 novos `??` = evidência nova), 1.390 undocumented
  informativos (1.383 manifests + 7 validações antigas). Promoção justificada só com G2
  final; G7 não é completo.
- **D-T7:** matriz em `docs/147 §5`; retreino adiado; sem `d_t7_acceptance_v1`; promoção
  impossível sem G2 final; 0 champion; R-17 sem registro/promoção; R-13/R-09 sem número
  de aceitação (D-T17 ativo); R-24/D-T24/D-T31 inalterados; backlog R-10/R-18/R-19/R-17
  mantido.
- **Verificação:** suíte **370 passed** (`junit_p21_final.xml`, `sha256=cedd7014…`);
  +8 testes (qa +2, r06_intake +4, g7 +2); 5 artefatos novos versionados em
  `data/reference/validation/` (`g6_raster_warn_triage_v1.json`, `qa_table_sweep_v1.json`,
  `r06_intake_dryrun_v1.json`, `g7_traceability_index_v1.json`, `g7_traceability_v1.json`)
  com hashes em `docs/147`; baseline em `docs/130`; `data/` rastreado limpo.
  **Próximo:** quando coordenadas/dados reais chegarem, usar
  `python tools/r06_intake.py --source-id <Ixx> --observations <csv> --checklist <csv>
  --raw <bruto> --map-year <ano> [--tree-metadata <json>]` (sem `--dry-run`, com
  `--real-data-confirmed` só após confirmação real) para gerar `r06_block_ledger_v3.json`
  e, se o runner fechar, reavaliar R-13/R-09 pelo protocolo D-T34; manter
  `python tools/audit_g7_traceability.py` após novos artefatos versionados.

## Passo 22 concluído — ponto de retomada (2026-12-18)

- **Decisões antes do código (`docs/135 §16`):** D-T43 (achados de `ready.csv` como
  exceção conhecida legada + diagnóstico read-only por linha), D-T44 (política de legado
  G7 + índice/auditoria v2 pós-commit), D-T45 (pacotes de contato R-06 dry-run) e
  D-T7-passo22. Verificação: D-T24–D-T41 e D-T7-passo16..22 únicos (1 linha cada);
  seções §10–§16 únicas.
- **G6 — diagnóstico dos 21 achados de `ready.csv` (`D-T43`):** `qa_table_finding_rows`
  em `src/biomass_model/qa.py` (+ teste em `tests/test_qa.py`) e
  `tools/diagnose_g6_ready_findings.py` → `g6_ready_table_findings_v1.json`
  (`04e92dea…`): 21 achados legados (10 `acima_faixa` >600 Mg/ha, `G6-TABLE-READY-FAIXA`;
  11 `fora_dominio` classes 25/29/33, `G6-TABLE-READY-DOMINIO`), todos `IFN_SFB`
  (2014–2023), dono `ciencia/dados`, `known_legacy_exception=true`; `ready.csv` legado
  intocado (`912ae59b…`); os 21 estão ausentes de `ready_r04_v2/v3` com motivo
  (`mapbiomas_class_missing` 10 / `unknown_class` 11); v3 tem 599 linhas, `max AGB
  456,208 Mg/ha`, **0 >600 e 0 fora do domínio**; plausibilidade v3 min 0,1/max 500/
  `n_flagged=0`; `tables_unchanged=true`. G6 permanece parcial.
- **G7 — legado congelado e auditoria v2 (`D-T44`):** índice v2
  `g7_traceability_index_v2.json` (`d2b56396…`): 1.427 JSONs + 5 canônicos + 13 docs
  obrigatórios + 3 model cards; **1.390 legados** `legacy=true/frozen=true` (1.383
  manifests de camadas + 7 validações antigas), excluindo a si próprio, índice v1 e
  relatórios de auditoria v1/v2. `g7_traceability_v2.json` (`3c1ae53e…`, pós-commit com
  estado limpo): `schema_version=g7_traceability_v2`, `status=ok`, **`g7_status=parcial`**,
  1.432 arquivos/1.390 legados conferidos, todos os checks true
  (`legacy_hashes_match=true`), `undocumented_artifacts=[]` (não-legado) e
  `legacy_undocumented_count=1.390`; auditoria reexecutada pós-commit registra
  `git_state` limpo (`tracked_modified=[]`, `diff_names=[]`, `untracked_new_files=[]`);
  teste `tests/test_g7_traceability.py` cobre v2 íntegro ok, legado sem divergência,
  legado/normal alterado → divergente e arquivos excluídos. Nenhum artefato histórico
  alterado; G7 não é completo.
- **R-06 — pacotes de contato (`D-T45`):** `build_contact_packets` em
  `validation/r06_intake.py` + `tools/build_r06_contact_packets.py` →
  `r06_contact_packets_v1.json` (`496488dc…`): 10 pacotes (um por bloco do ledger v2
  `ef507376…`), cada um com checklist CEOS pré-preenchido, 7 campos exigidos/faltantes
  (coords ≤30 m/4–6 casas, área ≥0,25 ha, H/WD, período, licença, independência), dono,
  prazo (2027-01-31/2027-02-10), template e `ingestion_command` (`tools/r06_intake.py`
  com `--ledger-v3`), `data_acquired_claimed=false`/`data_acquired=false`; teste em
  `tests/test_r06_intake.py` cobre todos os blocos/campos/hash. Retry read-only não
  reexecutado (data do ambiente coincide com 2026-12-18; `ffa16629…` permanece; nenhum
  ledger novo).
- **D-T7:** matriz em `docs/148 §5`; retreino adiado; sem `d_t7_acceptance_v1`; promoção
  impossível sem G2 final; 0 champion; R-17 sem registro/promoção; R-13/R-09 sem número
  de aceitação (D-T17 ativo); R-24/D-T24/D-T31 inalterados; backlog R-10/R-18/R-19/R-17
  mantido.
- **Verificação:** suíte **373 passed** (`junit_p22_final.xml`, `sha256=313dadf2…`);
  +3 testes; 4 artefatos novos versionados em `data/reference/validation/`
  (`g6_ready_table_findings_v1.json`, `r06_contact_packets_v1.json`,
  `g7_traceability_index_v2.json`, `g7_traceability_v2.json`) com hashes em `docs/148`;
  baseline em `docs/130`; `data/` rastreado limpo. **Próximo:** quando coordenadas/dados
  reais chegarem, usar `tools/r06_intake.py` sem `--dry-run` (com `--real-data-confirmed`
  só após confirmação real) para gerar ledger v3 e, se o runner fechar, reavaliar
  R-13/R-09 pelo protocolo D-T34; reexecutar `audit_g7_traceability.py` após novos
  artefatos versionados.

## Lote Passos 23–27 concluído — ponto de retomada (2026-12-18)

- **Decisões antes do código (`docs/135 §17`):** D-T46 (G6 — fechado com exceções
  conhecidas legadas), D-T47 (R-06 — retry read-only só em data nova; ledger novo só
  com `new_coordinates_or_eligible_data=true`), D-T48 (Produto C — não expandir
  templates nesta janela), D-T49 (dossiê de aceite R-13/R-09 + marcos D-T7/R-17) e
  D-T7-passo23..27. Verificação: IDs `D-T24`–`D-T41`, `D-T43`–`D-T49`, `D-T7-passo16..27`
  únicos; seções `§10`–`§17` únicas.
- **Passo 23 — G6 (D-T46) e assess G0–G7:** `src/biomass_model/assess_g6.py` +
  `tools/build_g6_assessment.py` → `g6_assessment_v1.json` (`f09b71ba…`, 5.695 B):
  `status=fechado_com_excecoes_conhecidas`, `blockers=[]`, `n_exceptions=2` (tickets
  `G6-TABLE-READY-FAIXA` 10 e `G6-TABLE-READY-DOMINIO` 11, dono `ciencia/dados`,
  `ready.csv` intocado), fail-closed; consolida `68095418…`, `be9bfd20…`, `e7062a32…`,
  `04e92dea…`; teste `tests/test_g6_assessment.py` 2 passed. Assess único G0–G7 em
  `docs/149`: G0 parcial experimental; G1 parcial; G2 blocked; G3 parcial/D-T17;
  G4 parcial; G5 parcial; G6 fechado com exceções legadas; G7 parcial; nenhum portão
  completo para MRV; 0 champion.
- **Passo 24 — R-06 monitoramento (D-T47):** `r06_monitoring_decision` em
  `validation/r06_intake.py` (+ teste em `tests/test_r06_intake.py`, 6 passed). Data
  2026-12-18 coincide com o último retry (`ffa16629…`) → retry não reexecutado, “retry
  sem mudança” registrado em `docs/150`, **sem ledger novo** (`ef507376…` preservado)
  e sem regenerar pacotes (`496488dc…`). Caminho de recepção checklist→hash→ingestão→
  LOSO→runner revalidado por fixtures; `g2_closed=true` só com `real_data_confirmed=true`;
  nenhum `g2_closed=true` sem dado real.
- **Passo 25 — Produto C (D-T48):** **não executar** expansão de templates nesta
  janela (D-T31 sem necessidade real; 0 templates novos; Produto C v2 `2afde345…`,
  v1 `66bb9d0d…`, `r24_*`, model cards, mapas e IBGE preservados; produto
  `experimental=true`/`champion=false`; decisão em `docs/151`).
- **Passo 26 — dossiê R-13/R-09 (D-T49) e marcos D-T7:** `validation/r13_r09_dossier.py`
  + `tools/build_r13_r09_dossier.py` → `r13_r09_dossier_v1.json` (`f7c3562c…`, 3.970 B):
  `status=blocked_without_real_data`, 9 pendências, `signed=false`,
  `no_acceptance_number_produced=true`, `d_t17_active=true`; inputs `c07a49e1…`,
  `dbbf022a…`, `2a49309c…`, `2afde345…`, `66bb9d0d…`, `5e4d68ff…`; testes
  `tests/test_r13_r09_dossier.py` 3 passed (bloqueado; fixture completa →
  `ready_for_signoff` sem assinatura; G2 fechado com R-09/R-13 inválidos →
  `pending_requirements`). Matriz de marcos M1–M5 em `docs/152`: M1 coords/fonte
  pós-2017 (dono `ciencia/dados`, prazos 2027-01-31/2027-02-10) BLOQUEADO; M2 G2
  final BLOQUEADO; M3 aceite R-13/R-09 BLOQUEADO; M4 decisão `d_t7_acceptance_v1`
  NÃO INICIADO; M5 retreino `*_v2` NÃO INICIADO. Sem M1–M4 retreino/promoção
  bloqueados; R-17 só após M2; D-T17 ativo; nenhum número de aceitação.
- **Passo 27 (contingente) — BLOQUEADO por dado externo:** sem coordenadas/dados
  reais pós-2017; não executado/simulado; registro com dono/prazos em `docs/153`.
  `g2_acceptance_current_v1.json` (`c07a49e1…`) segue `blocked` (`n_eligible=0`, 0/30
  por bioma, `temporal_not_evaluated`); registry `99d8ce3c…` (11 challengers,
  0 champion). Quando dados chegarem: `tools/r06_intake.py` sem `--dry-run` (com
  `--real-data-confirmed` só após confirmação real) → ledger v3/v4 sem sobrescrever
  v2 → LOSO real/ceos-check → `tools/run_g2_acceptance.py` → `g2_final_v1.json` se
  D-T25 satisfeito → R-13/R-09 pelo protocolo/dossiê → M4/M5.
- **Verificação do lote:** suíte **379 passed** (`junit_lote23_27_final.xml`,
  `sha256=bfbeccfa…`); +6 testes (g6_assessment +2, r06_intake +1, r13_r09_dossier +3);
  2 artefatos novos em `data/reference/validation/` (`g6_assessment_v1.json`,
  `r13_r09_dossier_v1.json`) com hashes em `docs/153`; baseline em `docs/130`;
  `data/` rastreado limpo; nenhum artefato histórico/bundle/registry/tabela/mapa/raster
  alterado; 0 champion. **Nota G7:** índice/auditoria v2 (`d2b56396…`/`3c1ae53e…`) é
  snapshot pós-commit do Passo 22; os 2 artefatos novos do lote serão incorporados na
  próxima revisão do índice G7 (G7 parcial). Backlog mantido: R-10, R-18, R-19, R-17.
- **Próximo prompt sugerido (retomada):** “Contexto: Passos 6–27 concluídos/Passo 27
  bloqueado por dado externo; docs/149–docs/153; … Executar apenas quando houver
  coordenadas/dados reais pós-2017: rodar `tools/r06_intake.py` sem `--dry-run` com
  `--real-data-confirmed` só após confirmação real, gerar ledger v3/v4 sem sobrescrever
  v2 `ef507376…`, LOSO/ceos-check, `tools/run_g2_acceptance.py` → `g2_final_v1.json`;
  se fechar, executar R-13/R-09 pelo protocolo/dossiê e atualizar marcos M1–M5 em
  docs/NNN; caso contrário registrar bloqueio com dono/prazo; incorporar novos
  artefatos em nova revisão do índice/auditoria G7; suíte verde (379+), baseline
  atualizada, data/ limpo, 0 champion; commit/push e HANDOFF atualizado.”

## Lote Passos 28–32 concluído — ponto de retomada (2026-12-18)

- **Decisões antes do código (`docs/135 §18`):** D-T50 (G5 — hash lógico/autoritativo +
  trava de ambiente; `.joblib` não byte-reprodutível como exceção), D-T51 (assessores por
  portão fail-closed), D-T52 (fechamento G1 com exceção legada), D-T53 (rotina de status
  R-06 + acompanhamento `not_sent` nos pacotes), D-T54 (feasibility read-only do backlog)
  e D-T7-passo28..32. Verificação: IDs/seções `§10`–`§18` únicos.
- **Passo 28 — G5 (D-T50):** `src/biomass_model/environment_lock.py` +
  `tools/build_environment_lock.py`/`check_environment_lock.py` → `environment_lock_v1.json`
  (`374e369f…`, 930 B; python 3.12.10, platform Windows-11…, numpy 2.5.5 etc; checker
  `status=ok`, 0 divergências; teste 2 passed). `tools/reproducibility_drill.py` v2 →
  `reproducibility_drill_v2.json` (`1ef90134…`, 16.989 B): lock ok, `record_hash`
  `910a5d91…` estável, alvos determinísticos/contratos 11/11, relatório exceto joblib ok,
  `.joblib` 0/11 byte-idênticos (`not_byte_reproducible`, ticket
  `G5-JOBLIB-BLOB-NAO-DETERMINISTICO`, dono `engenharia/QA`), `g5_policy_ok=true`;
  `reproducibility_drill_v1.json` (`7c1bc458…`) preservado. **G5 → `fechado_com_excecoes`**
  (`g5_assessment_v1.json` `6d558f44…`), fail-closed a drift/instabilidade; docs/154 +
  adendo docs/149.
- **Passo 29 — assessores e G7 v3 (D-T51/D-T52):** `src/biomass_model/assess_gates.py`
  + `tools/build_gate_assessments.py` (+ `tests/test_gate_assessments.py` 2 passed) →
  `g0_assessment_v1.json` (`28007fb8…`, parcial), `g1_assessment_v1.json` (`5f6bd5a6…`,
  **fechado_com_excecoes** D-T52: ready_r04_v3/manifesto/plausibilidade 0 flags/
  tree_source_v1/record_hash; exceções `G6-TABLE-READY-FAIXA`/`DOMINIO`, `ready.csv`
  intocado), `g3_assessment_v1.json` (`cc2354ff…`, parcial; D-T17 + R-09/R-13 bloqueados),
  `g4_assessment_v1.json` (`fa6ef959…`, parcial; AOA não calibrada + 13 classes sem
  suporte), `g5_assessment_v1.json` (`6d558f44…`, fechado_com_excecoes), `g7_assessment_v1.json`
  (`4f932709…`, parcial; G2/auditoria externa). G7 v3
  (`g7_traceability_index_v3.json` `317e10e5…` / `g7_traceability_v3.json` `1929f81b…`):
  incorpora todos os artefatos do lote 28–32 (1.439 JSONs + 6 canônicos + 23 docs;
  1.390 legados congelados; exclui índices/relatórios v1–v3); auditoria pós-commit
  com `git_state` limpo (`status=ok`, `g7_status=parcial`, 1.445 arquivos conferidos;
  reexecução idempotente); G7 permanece parcial. `docs/130` reconciliado (388 passed)
  + adendo docs/149.
- **Passo 30 — R-06 status (D-T53):** `src/biomass_model/validation/r06_status.py` +
  `tools/r06_status_report.py` (+ teste 2 passed) → `r06_status_v1.json` (`27551cee…`,
  6.819 B): `blocked_waiting_real_data`, `g2_closed=false`, `data_acquired_claimed=false`,
  snapshot ledger `ef507376…`/retry `ffa16629…`/packets/runner `c07a49e1…`/dossier
  `f7c3562c…`, marcos M1–M3 blocked/M4–M5 not_started, prazos 2027-01-31/2027-02-10;
  mesma entrada → `no_change_no_new_status` (não regrava); `data_acquired_claimed=true`
  sem hash de bruto → `ValueError`. Pacotes v2 `r06_contact_packets_v2.json`
  (`eba6db5d…`, 59.009 B) com `follow_up=not_sent` (sent/response/response_hash null);
  v1 `496488dc…` preservado. Nenhum `g2_closed=true`; docs/157.
- **Passo 32 — backlog (D-T54):** `src/biomass_model/backlog_feasibility.py` +
  `tools/explore_backlog_feasibility.py` (+ teste 2 passed) → `backlog_feasibility_v1.json`
  (`363e352c…`, 6.079 B): `blocked`; R-18 blocked (SITS ausente/cubos unknown), R-19
  blocked (embeddings ausentes/partições unknown), R-10 blocked_external_decision;
  `any_ok_claimed=false`, `pilot_plan.executed=false`; 5 gates de piloto versionados;
  `no_external_data_downloaded=true`, `no_training_executed=true`,
  `registry_changed=false`; docs/156.
- **Passo 31 — contingente BLOQUEADO por M1:** sem coordenadas/dados reais pós-2017;
  não executado/simulado; dono `ciencia/dados`/`ciencia/modelagem`, prazos 2027-01-31/
  2027-02-10; `g2_acceptance_current_v1.json` (`c07a49e1…`) segue blocked (`n_eligible=0`,
  0/30 por bioma, `temporal_not_evaluated`); registry `99d8ce3c…` (11 challengers,
  0 champion); docs/158. Quando M1 chegar: `tools/r06_intake.py` sem `--dry-run` com
  `--real-data-confirmed` só com dados reais → ledger v3/v4 → LOSO/ceos-check →
  `tools/run_g2_acceptance.py` → R-13/R-09 → M4/M5.
- **Verificação do lote:** suíte **388 passed** (`junit_lote28_32_final.xml`,
  `sha256=6ff7c761…`); +9 testes (environment_lock 2, gate_assessments 2, r06_status 2,
  backlog_feasibility 2, g7 v3 1); 13 artefatos novos versionados (lock, drill v2, 6 assessments,
  contact packets v2, r06 status, backlog feasibility, index/audit G7 v3) com hashes em
  `docs/154`–`docs/158`; baseline em `docs/130`; `data/` rastreado limpo; nenhum
  artefato histórico/bundle/registry/tabela/raster alterado; 0 champion. **Próximo
  prompt sugerido:** aguardar M1 (dados reais pós-2017 com coords) e então executar o
  Passo 31 (`tools/r06_intake.py` real → ledger v3/v4 sem sobrescrever v2 `ef507376…` →
  LOSO/ceos-check → `tools/run_g2_acceptance.py` → `g2_final_v1.json` se D-T25
  satisfeito → R-13/R-09 pelo protocolo/dossiê → M4/M5); enquanto não houver dado,
  manter R-06/G2 blocked, backlog R-10/R-17/R-18/R-19 sem execução, reexecutar
  `tools/r06_status_report.py` só em mudança real/nova data, e incorporar quaisquer
  novos artefatos em nova revisão do índice/auditoria G7; suíte verde (388+), baseline
  atualizada, data/ limpo, 0 champion; commit/push e HANDOFF atualizado.

## Lote Passos 33–39 concluído — ponto de retomada (2026-12-18)

- **Decisões e evidências:** D-T55–D-T60 e D-T7-passo33..39 registradas em `docs/135 §19` antes do
  código; evidências em `docs/159` (guardas Passo 33), `docs/160` (R-16 Passo 34 / R-24 Passo 35),
  `docs/161` (G3/G4 Passo 36), `docs/162` (índice mestre + G7 v4 Passo 37), `docs/163` (runbook
  Passo 38), `docs/164` (Passo 39 contingente bloqueado) e `docs/165` (verificação/baseline do lote).
- **Passo 33 — guardas de processo (D-T55):** `src/biomass_model/process_guards.py` +
  `tests/test_process_guards.py` (4 passed): unicidade `D-T*`/`§10`–`§19` em `docs/135`, baseline
  `docs/130` × junit mais recente, cobertura G7 de todo JSON em `data/reference/`/`data/manifests/`,
  hashes completos em `docs/140+`. A guarda de cobertura detectou 55 JSONs legados de
  `data/reference/` fora do índice v3; corrigido no índice v4 (marcados `legacy/frozen`, sem alterar
  conteúdo).
- **Passo 34 — R-16 sensibilidade alométrica (D-T56):** `src/biomass_model/allometry/sensitivity.py`,
  `tools/run_alometric_sensitivity.py`, `tests/test_allometric_sensitivity.py` (2 passed) →
  `data/reference/validation/alometric_sensitivity_field_v1.json` (`7d3fb8ab…`, 79.247 B): AFEX
  2021 4.809 válidas/83 palmeiras e Maracá C4 2.937/209; Δ primário vs todas-Chave-2005-moist
  0,27%/5,81%; `strong_dependency=false`; 3-var/Chave 2014 bloqueadas sem altura total/WD; IFN fora;
  não é validação/acurácia; R-16 → `executado_com_limitacoes`.
- **Passo 35 — R-24 divergência (D-T57):** `src/biomass_model/r24_divergence.py`,
  `tools/r24_divergence.py`, `tests/test_r24_divergence.py` (3 passed) →
  `r24_divergence_v1.json` (`fc7f2652…`, 14.301 B): 5 km TV área/estoque 0,316/0,311
  (`divergence_high=true`); map42 TV 0/false; IBGE oficial mantido, substituto
  `mapbiomas_groups_temporary_v1` apenas fallback com aviso; R-24 permanece parcial.
- **Passo 36 — G3/G4 diagnóstico sem aceite (D-T58):** `src/biomass_model/g3_g4_diagnostics.py`,
  `tools/g3_g4_diagnostics.py`, `tests/test_g3_g4_diagnostics.py` (3 passed) →
  `g3_g4_diagnostics_v1.json` (`5dbc7c04…`, 34.116 B): AOA OOF 0,811 (erro 46,34/62,98); IC cv_plus
  ≥150 n=58 cobertura 0,224/largura ~205,6 (confirma/dimensiona D-T17); classes sem suporte
  21/39/41 = 799,20 ha; 13 classes sem observação; sem número de aceitação. `g3_assessment_v2.json`
  (`107daa3a…`) e `g4_assessment_v2.json` (`fe2abd2f…`) com nota; status parcial.
- **Passo 37 — índice mestre + G7 v4 (D-T59):** `src/biomass_model/master_index.py`,
  `tools/build_master_index.py`, `tests/test_master_index.py` (2 passed) →
  `master_traceability_index_v1.json` (`3a558061…`, 20.851 B, 24 entradas) + `g7_assessment_v2.json`
  (`59c7d184…`, parcial). G7 v4: `g7_traceability_index_v4.json`
  (`0843db8490003c2b4e331d62147ca46eced8712a6f7dafcdf07791704e1c2f8c`, 508.811 B; 1.502 JSONs,
  1.445 legados = 1.390 + 55 novos, 6 canônicos, 30 docs) e `g7_traceability_v4.json`
  (`258d09e24d5bd981f3ae09d6cbda4574cfd508169535bd947c6c83a3d2d87395`, 928.837 B; pós-commit com
  `git_state` limpo, 1.508 arquivos/1.445 legados conferidos, checks true, reexecução idempotente);
  G7 permanece parcial.
- **Passo 38 — runbook (D-T60):** `src/biomass_model/runbook.py`, `tools/build_runbook.py`,
  `tests/test_operational_runbook.py` (3 passed) → `operational_runbook_v1.json` (`3e51c4f1…`,
  13.361 B; 24 key artifacts, `--verify` status ok/0 issues); docs/163; este HANDOFF aponta para o
  runbook. Nenhum artefato histórico alterado.
- **Passo 39 — contingente BLOQUEADO por M1:** sem coordenadas/dados reais pós-2017; nada
  executado/simulado; dono `ciencia/dados`/`ciencia/modelagem`, prazos 2027-01-31/2027-02-10;
  `g2_acceptance_current_v1.json` (`c07a49e1…`) blocked, 0 elegível/0–30 por bioma/temporal não
  avaliado; registry `99d8ce3c…` 11 challengers/0 champion; docs/164.
- **Verificação do lote:** suíte **405 passed** (`junit_lote33_39_final.xml`,
  `sha256=d783cc4f…`); +17 testes; 10 artefatos novos versionados (sensibilidade, divergência,
  diagnóstico G3/G4, g3/g4/g7 assessments v2, índice mestre, runbook, índice/auditoria G7 v4) com
  hashes em docs/159–165; baseline em `docs/130`; `data/` rastreado limpo; nenhum artefato
  histórico/bundle/registry/tabela/raster/bruto alterado; 0 champion. Preservados: `ready.csv`
  (`912ae59b…`), `ready_r04_v3.csv` (`29ed02f2…`)/manifesto (`b4ad7a34…`), `r06_block_ledger_v2`
  (`ef507376…`), `r06_status_v1` (`27551cee…`), `r13_r09_dossier_v1` (`f7c3562c…`),
  `backlog_feasibility_v1` (`363e352c…`), `g6_assessment_v1` (`f09b71ba…`), `g2` (`c07a49e1…`),
  registry (`99d8ce3c…`). **Próximo prompt sugerido:** aguardar M1 e então, após
  `python tools/build_runbook.py --verify`, executar os Passos 31/39 usando o runbook
  (`tools/r06_intake.py` real com `--real-data-confirmed` e ledger v3/v4 sem sobrescrever v2
  `ef507376…` → LOSO/ceos-check → `tools/run_g2_acceptance.py` → `g2_final_v1.json` se D-T25
  satisfeito → R-13/R-09 pelo protocolo/dossiê → M4/M5); sem dado novo, manter bloqueio, não
  retreinar/promover, reexecutar auditoria G7 só em nova revisão idempotente e manter suíte verde
  (405+), baseline atualizada, `data/` limpo, 0 champion; commit/push e HANDOFF atualizado.

## Lote Passos 40–47 concluído — ponto de retomada (2026-12-18)

- **Decisões e evidências:** D-T61–D-T67 e D-T7-passo40..47 registradas em `docs/135 §20` antes do
  código; docs/166–174 publicados (Passo 47 bloqueado por M1 em docs/174); `docs/135` mantém
  unicidade; baseline em `docs/130` **420 passed** (`junit_ci_local.xml` `1268f93f…`).
- **Passo 40 — CI somente leitura (D-T61; fallback D-T61b):** push do workflow
  `.github/workflows/ci.yml` recusado pelo remoto (OAuth App sem escopo `workflow`); arquivo não
  versionado; entregue o runner local `tools/ci_local.py` + `src/biomass_model/ci_policy.py` +
  `tests/test_ci_local.py` (4 testes): lint AST sem reformatar (BOM legado apenas em memória),
  pytest com junit em `data/processed/`, guardas de processo, verificadores
  (`check_environment_lock`, `build_master_index --verify`, `build_runbook --verify`,
  `audit_g7_traceability --check-only` sem regravar), trava opcional `data/` sujo; proibido escrever
  em `data/reference/`, rede ou `git push`. Runner local: `status=ok`, 7 stages, `junit_ci_local.xml`
  `1268f93f…` (49.131 B, **420 passed**), summary `2b3f87dd…`. Sem execução GHA remota.
- **Passo 41 — dataset card (D-T62):** `dataset_card_ready_r04_v3_v1.json` (`ef8d18f4…`, 12.552 B;
  599 linhas/142 colunas; 590 IFN_SFB + 9 MARACA_PPBIO; experimental, não-MRV, `g2_closed=false`);
  `verify_dataset_card` falha se CSV/manifesto divergirem; 2 testes.
- **Passo 42 — preflight (D-T63):** `coordinates_preflight.py` + `tools/coords_preflight.py` →
  `coords_preflight_v1.json` (`6ad43c56…`, 3.645 B; fixture; `ready_for_intake=false`,
  `no_ledger_written=true`, `ingests=false`, `g2_closed=false`); valida coords/faixa Amazônia Legal
  (lat −18.5..5.5, lon −74.5..−43.0), área ≥0,25 ha, ano ≥2018, H/WD e SHA-256 dos arquivos; 3 testes.
- **Passo 43 — navegação de docs (D-T64):** `docs_index.py` + `build_docs_index.py` →
  `docs/169_docs_index_consolidation.md` (`633f5529…`, 58.518 B, 175 docs indexados; todo doc no
  índice e toda citação `docs/NNN` existente); README com entrada rápida; adendo D-T64 em docs/130
  sem apagar histórico nem renumerar; 2 testes.
- **Passo 44 — assessments v3 (D-T65):** 7 arquivos `g0/g1/g3/g4/g5/g6/g7_assessment_v3.json`
  (status mantidos: G0/G3/G4/G7 parciais, G1/G5 fechados com exceções, G6 fechado com exceções
  conhecidas; G2 blocked em `g2_acceptance_current_v1.json`); todos citam CI, dataset card,
  preflight e docs/169 com sha256; `validate_status_transition` fail-closed (mudança sem evidência
  nova+sha+justificativa falha); hashes em docs/170; 2 testes novos/adaptados.
- **Passo 45 — decisões abertas (D-T66):** `open_decisions_v1.json` (`9aa3e20e…`, 55.018 B):
  63 decisões P pendentes, 11 itens R sem dono/prazo no docs/130 com dono indicado, 3 tickets
  (`G5-JOBLIB-BLOB-NAO-DETERMINISTICO`, `G6-TABLE-READY-FAIXA`, `G6-TABLE-READY-DOMINIO`), 4 itens
  de backlog (R-10/R-17/R-18/R-19); D-T17 ativo; validator falha em item sem dono/ticket inexistente;
  2 testes; nenhum item fechado por decreto.
- **Passo 46 — índice mestre v2 + G7 v5 (D-T67):** `master_traceability_index_v2.json`
  (`109a0825…`, 47.473 B, 40 entradas; v1 `3a558061…` preservado); `g7_traceability_index_v5.json`
  (`21b984bb…`, 515.955 B; 1.513 JSONs, 1.445 legados, 6 canônicos, 39 docs; dataset card não-legado;
  exclui índices/auditorias v1–v5) e `g7_traceability_v5.json` (auditoria pós-commit com
  `git_state` limpo, checks true, reexecução idempotente; hash final em docs/172/173);
  `g7_assessment_v3.json` com nota D-T67 e status parcial.
- **Passo 47 — contingente BLOQUEADO por M1:** sem coordenadas/dados reais pós-2017; pré-validador
  não executado sobre dado real; nada simulado; dono/prazos em docs/174 (2027-01-31/2027-02-10);
  `g2_acceptance_current_v1.json` (`c07a49e1…`) blocked; registry `99d8ce3c…` 11 challengers/
  0 champion.
- **Preservados:** `ready.csv` (`912ae59b…`), `ready_r04_v3.csv` (`29ed02f2…`)/manifesto
  (`b4ad7a34…`), `r06_block_ledger_v2` (`ef507376…`), `r06_status_v1` (`27551cee…`),
  `r13_r09_dossier_v1` (`f7c3562c…`), `backlog_feasibility_v1` (`363e352c…`), `g6_assessment_v1`
  (`f09b71ba…`), assessments v1/v2, `g7_traceability_index_v4`/`v4` (`0843db84…`/`258d09e2…`),
  runbook (`3e51c4f1…`), lock/drill v2 e brutos/rasters/bundles históricos.
- **Próximo prompt sugerido:** aguardar M1 (dados reais pós-2017 com coordenadas); rodar
  `python tools/build_runbook.py --verify` e, se M1 chegar, executar Passo 47 pelo runbook:
  `tools/coords_preflight.py --input <lote_real.json> --real-data-confirmed` (exigir
  `ready_for_intake=true`) → `tools/r06_intake.py --ledger-v3 ... --real-data-confirmed` sem
  sobrescrever ledger v2 `ef507376…` → LOSO/`ceos-check` com `map_year≠None` →
  `tools/run_g2_acceptance.py` → `g2_final_v1.json` se D-T25 satisfeito → R-13/R-09 pelo
  protocolo/dossiê → M4 assinatura `d_t7_acceptance_v1` → M5 retreino com lock/record_hash G5 e
  CI read-only, sem promoção automática (promoção exige G2 final + gate R-02). Sem dado novo,
  manter R-06/G2 blocked, R-10/R-17/R-18/R-19 no backlog, nenhum `g2_closed=true`, nenhum
  retreino/promoção, reexecutar CI/verificadores e nova revisão idempotente do índice G7; suíte
  verde (420+), baseline em docs/130 atualizada, `data/` limpo, 0 champion.

## Lote Passos 48–55 concluído — ponto de retomada (2026-12-18)

- **Decisões e evidências:** D-T68–D-T74 e D-T7-passo48..55 registradas em `docs/135 §21` antes do
  código; docs/175–183 publicados (Passo 55 bloqueado por M1 em docs/183); baseline em `docs/130`
  **435 passed** (`junit_ci_local.xml` `c642727d…`).
- **Passo 48 — triagem documental (D-T68):** `decision_triage.py` + `tools/triage_open_decisions.py`
  → `open_decisions_v2.json` (`4e322311…`, 58.421 B): das 63 decisões de `open_decisions_v1.json`
  (`50ed89b1…`), 14 documentais fechadas como `closed_documented` com `closed_by`+`evidence_sha256`;
  10 científicas (inclui D-T17) e 40 externas pendentes com dono/prazo + item externo `CVE-SCAN`;
  `pending_total=50 < 63`; D-T17 não fechado; 2 testes.
- **Passo 49 — hook opcional (D-T69):** `pre_commit_hook.py` + `tools/pre_commit_check.py`;
  guardas rápidas (<1 min) fail-closed: docs135/G7 coverage/hashes docs/índice docs/baseline +
  verificadores (`test_process_guards.py`, docs index, lock, master index, runbook, G7
  `--check-only`); não roda suíte completa; instalação nunca sobrescreve hook existente; execução
  local `status=ok`, 4,11 s, 11 checks; 3 testes; `ci_local.py` não alterado no Passo 49.
- **Passo 50 — drill M1 em fixture (D-T70):** `m1_playbook_drill.py` + `tools/m1_playbook_drill.py`
  → drill em tmp `drill_*` (preflight→intake→ledger v3 fixture→LOSO/runner G2→dossiê fixture→
  status R-06 fixture), limpeza automática, `assert_drill_target` recusa `data/reference/`;
  ledger real `ef507376…` e G2 `c07a49e1…` byte-idênticos; nenhum `g2_closed=true` persistido fora
  do fixture; 2 testes; execução `summary_sha256=704e23b0…`.
- **Passo 51 — gap analysis (D-T71):** `gate_gaps.py` + `tools/gate_closure_gaps.py` →
  `gate_closure_gaps_v1.json` (`7fbf3a21…`, 15.923 B; 8 gaps para G0/G2/G3/G4/G7; G1/G5/G6
  manutenção das exceções; `status_changes=[]`; assessments v3 intocados); 2 testes.
- **Passo 52 — monitor de integridade (D-T72):** `integrity_monitor.py` + `tools/integrity_monitor.py`
  → `data_integrity_monitor_v1.json` (`ddc022e1…`, 8.429 B; status ok, 0 divergências; card/hashes/
  rasters/registry/`reference_vs_master_v2`; mesmo estado → `no_change_no_new_status`; stage
  opcional `--with-integrity` sem alterar os 7 stages default); 3 testes.
- **Passo 53 — dependências (D-T73):** `dependency_audit.py` + `tools/dependency_audit.py` →
  `dependency_audit_v1.json` (`0201bffa…`, 7.572 B; lock `374e369f…` íntegro; 17 imports
  instalados; 11 fora do lock; 0 ausentes/0 mismatches; sem rede/instalação; CVE-SCAN externo);
  3 testes.
- **Passo 54 — índice mestre v3 + G7 v6 (D-T74):** `master_traceability_index_v3.json`
  (`6e178a20…`, 118.461 B, 55 entradas; v1 `3a558061…` e v2 `f4a7e0a0…` preservados, v2 snapshot
  histórico); `g7_assessment_v4.json` (`eb20bce9…`, 8.007 B, parcial, nota D-T74);
  `g7_traceability_index_v6.json` (`0f6a6f9c…`, 521.924 B; 1.519 JSONs, 1.445 legados, 6
  canônicos, 48 docs) e `g7_traceability_v6.json` (auditoria pós-commit `git_state` limpo,
  reexecução idempotente; hash em docs/181/182); G7 permanece parcial.
- **Passo 55 — contingente BLOQUEADO por M1:** sem coordenadas/dados reais pós-2017; nada
  simulado; dono/prazos em docs/183 (2027-01-31/2027-02-10); `g2_acceptance_current_v1.json`
  (`c07a49e1…`) blocked; registry `99d8ce3c…` 11 challengers/0 champion.
- **Verificação do lote:** CI local com 8 stages (`--with-integrity`) `status=ok`; suíte **435
  passed** (`junit_ci_local.xml` `c642727d…`, 51.177 B; summary `8cdacb08…`); baseline em
  `docs/130`; targeted 36 passed após ajustes finais; `data/` rastreado limpo; nenhum artefato
  histórico/bundle/registry/tabela/raster/bruto alterado; 0 champion. **Próximo prompt sugerido:**
  aguardar M1 e então executar o Passo 55 pelo runbook (`tools/coords_preflight.py
  --real-data-confirmed` exigindo `ready_for_intake=true` → intake real/ledger v3/v4 sem
  sobrescrever `ef507376…` → LOSO/ceos-check `map_year≠None` → runner G2 → `g2_final_v1.json` se
  D-T25 satisfeito → R-13/R-09 → M4/M5); manter classes científicas/externas de
  `open_decisions_v2` pendentes (D-T17, CVE-SCAN), R-10/R-17/R-18/R-19 no backlog, nenhum
  `g2_closed=true` sem dado real, nenhum retreino/promoção, G7 parcial; suíte verde (435+),
  baseline atualizada, `data/` limpo; commit/push e HANDOFF atualizado.


## Lote Passos 56–64 concluído — ponto de retomada (2026-12-18)

- **Decisões e evidências:** D-T75–D-T82 e D-T7-passo56..64 registradas em `docs/135 §22` antes do código; docs/184–193 publicados; Passo 64 bloqueado por M1 (docs/193); baseline em `docs/130` **451 passed** (`junit_ci_local.xml` `3c3d7795…`, 53.341 B; summary `2cbab08a…`); CI local 9 stages (`--with-integrity --with-coverage`) `status=ok`; health check `health_check_v1.json` (`4caeba0b…`, 2.448 B; 11 checks ok, default sem pytest completo; `no_change_no_new_status`; elapsed 16.968 s sem `--full`).
- **Passo 56 — rebuild drill em tmp (D-T75):** `rebuild_drill.py` + `rebuild_drill_v1.json` (`294e0825…`, 10.481 B): 4 identical (open_decisions_v2, gate_closure_gaps_v1, data_integrity_monitor_v1, dataset card), 1 not_available (`ready_r04_v3`: 30 CSVs congelados são exports por modelo; não fingido), 8 divergent (7 assessments v3 + master index v3 por evolução de ci_local/ci_policy/build_master_index/build_g7/docs169; hash_diff registrado, históricos não sobrescritos); ledger/G2/registry/versionados intactos; 2 testes.
- **Passo 57 — cobertura e guarda (D-T76):** `coverage_baseline_v1.json` (`4edcef3c…`, 15.772 B; `coverage.py` ausente → `coverage=unavailable`/fallback estático declarado; guarda de não-regressão em módulos críticos; `--with-coverage` opcional sem alterar default/integrity); 3 testes.
- **Passo 58 — viabilidade local R-18/R-19 (D-T77):** `backlog_feasibility_deep.py` → `backlog_feasibility_v2.json` (`e44a624d…`, 5.720 B; offline sem download/conta/treino: R/Rscript available, sits absent, credenciais MapBiomas/SITS absent, cubos unknown, embeddings absent; R-18/R-19 blocked, open_decisions_v3 não criado; v1 `363e352c…` preservado); 2 testes.
- **Passo 59 — health check único + runbook v2 (D-T78):** `health_check.py`/`tools/health_check.py` (11 checks), `operational_runbook_v2.json` (`1d351f40…`, 18.058 B; cadência; v1 `3e51c4f1…` preservado; `--verify` ok); 3 testes.
- **Passo 60 — snapshots históricos (D-T79):** `master_traceability_snapshots_v1.json` (`c7d9d131…`; v1/v2 historical, v3 current) e v2 (`ef61118c…`, 2.320 B; v1–v3 historical, v4 current; v1–v3 preservados; guarda 33c aceita históricos declarados); 2 testes.
- **Passo 61 — model card experimental v2 (D-T80):** `model_card_experimental_v2.json` (`bbc28350…`, 12.049 B; 9 limitações/13 evidências por hash; experimental=true, champion=false, mrv_ready=false, sem approved_by; cards anteriores preservados); 2 testes.
- **Passo 62 — pacote M1 draft (D-T81):** `m1_data_request_packet_v1.json` (`545a972e…`, 7.101 B; draft_not_sent, sent_at=null, g2_closed=false; campos/faixa/prazos ≥30 por bioma/estrato; `r06_contact_packets_v2.json` `eba6db5d…` preservado com follow_up.not_sent); 2 testes.
- **Passo 63 — índice mestre v4 + G7 v7 (D-T82):** `master_traceability_index_v4.json` (`968e06a7…`, 225.881 B, 72 entradas; v1–v3 preservados), `g7_assessment_v5.json` (`7f72e7c0…`, 11.793 B, parcial), `g7_traceability_index_v7.json` (`97c394d5…`, 531.298 B; 1.530 JSONs, 1.445 legados, 6 canônicos, 58 docs) e `g7_traceability_v7.json` (`373423b5…`, 981.543 B; pós-commit código `233cb17`, `git_state` limpo, checks true, reexecução idempotente).
- **Preservados:** `registry.json` (`99d8ce3c…`; 11 challengers/0 champion), `g2_acceptance_current_v1.json` (`c07a49e1…`, blocked), `ready.csv` (`912ae59b…`), `ready_r04_v3.csv` (`29ed02f2…`)/manifesto (`b4ad7a34…`), dataset card (`ef8d18f4…`), `r06_block_ledger_v2.json` (`ef507376…`), `r06_status_v1.json` (`27551cee…`), dossiê (`f7c3562c…`), backlog v1 (`363e352c…`), assessments v1–v3, runbook v1 (`3e51c4f1…`), lock (`374e369f…`), drill v2 (`1ef90134…`), model cards v1/reissue e brutos/rasters/bundles históricos.
- **Estado:** G0/G3/G4/G7 parciais; G1/G5 fechados com exceções; G6 fechado com exceções conhecidas; G2 blocked; D-T17 ativo; 0 champion; `data/` rastreado limpo. **Próximo prompt sugerido:** aguardar M1 (dados reais pós-2017 com coordenadas) e então executar o Passo 64 pelo pacote M1/runbook: preflight real (`ready_for_intake=true`) → drill → intake real/ledger v3/v4 sem sobrescrever `ef507376…` → LOSO/ceos-check com `map_year≠None` → `run_g2_acceptance.py`/`g2_final_v1.json` se D-T25 satisfeito → R-13/R-09 (M3) → `d_t7_acceptance_v1` (M4) → retreino challenger sem promoção automática (M5; promoção exige G2 final + gate R-02). Sem dado novo, manter R-06/G2 blocked, nenhum `g2_closed=true`, nenhum retreino/promoção, reexecutar CI/health check e nova revisão idempotente do G7; suíte verde 451+, baseline em docs/130 atualizada, `data/` limpo, 0 champion.
