# 125 — Auditoria RAINFOR/ORNL, linha congelada pré-2017 e proximidade ao treino

**Status:** execução e diagnóstico (2026-12-14). Continua `docs/124`. Nada promovido.
Atende à prioridade: auditar RAINFOR/ORNL (área, geometria, altura, biomassa); extrair a
linha congelada Landsat pré-2017 para PLOS/CEDA/FN com suporte declarado; sinalizar
proximidade das parcelas de validação ao treino; reportar por fonte/região.

## 1. O que já estava feito (não refeito)

- **RAINFOR (EIDC DOI 10.5285/63d4b774-4e03-4db2-95ad-dcca18f0d681):** auditado em
  `docs/61` §6.1 e executado por `field-validation`
  (`data/processed/field_validation/rainfor_report.json`): 8.729 árvores, 29 parcelas,
  `DBH` em mm, `Plot_number`, `Tree_ID`, `Tag_No`, Latitude/Longitude (2 casas ≈ 556 m
  declarados; ~1,1 km). O arquivo tem **apenas 6 colunas**: não há altura, área da
  parcela (0,25 ou 1 ha), densidade da madeira, espécie, condição viva/morta nem data por
  parcela. 770 árvores têm `DBH <= 0` (abaixo do domínio/ inválidas). A execução da equação
  usou 7.959 árvores → 9.461,7 Mg totais, **sem Mg/ha** (`area_available=false`; T3,
  `fit_for_use=equation`). Licença OGL v3. **Não foi recalculada AGB/ha nesta etapa**
  porque os campos necessários não estão no pacote — ver decisão pendente §6.
  Auditoria reproduzível: `tools/audit_rainfor.py` →
  `data/reference/validation/rainfor_audit.json` e `rainfor_plots_audit.csv` (29 linhas).
- **ORNL histórico/2015–2018:** coordenadas dos sítios em `docs/55`/`ornl_sites_coords.csv`;
  QC moderno 2015–2018 e desenho em `docs/75`/`docs/76`; validação antiga em `docs/56`;
  `FN_A01_2015` em `docs/77`; `PAR_A01_2018` em `docs/80`. O que faltava era uma
  auditoria unificada 2009–2018 campo a campo.

## 2. Auditoria unificada ORNL 2009–2018 (novo)

Ferramenta: `tools/audit_ornl_inventories.py`; saída
`data/processed/validation_base/ornl_inventory_audit.csv`/`.json` (cópia versionada em
`data/reference/validation/ornl_inventory_audit.csv`/`.json`).

Resumo (31 arquivos; 47 arquivos-ano; anos 2009–2016 e 2018; **não há 2017**):

- **8 site-anos >=2017** (todos 2018); **somente 1** tem cobertura de altura ≥50%:
  `AND_A01_2018` (75,5%; 20 parcelas 50×50 m, 595 árvores DBH≥10 cm, 621 com espécie).
  Os demais 2018 (`ANA`, `CAU`, `PAR` 2 arquivos, `SAN_A01b`, `TAP_A01`, `TAP_A03`)
  têm **0% de altura** (exceto `PAR_A01_2018` com 14%).
- **Área explícita:** apenas 2 arquivos (JAM 2011) têm coluna `area_sampled`; nenhum
  site-ano 2018 tem área explícita no CSV. A coluna `area`/`area.code` é código do sítio,
  não hectares. Desenhos vêm dos readmes (ex.: AND 20 parcelas 50×50 m; recrutas 2018 em
  subparcela 20×50 m; FN/PAR em `docs/76`).
- **Biomassa/WSD fornecidos:** 8 arquivos (todos pré-2017: FNA/FST/JAM/SFX/TAN) têm
  coluna `AGB`; 13 têm `WSD`; nenhum 2018 tem AGB/WSD (precisariam de GWDD por espécie).
- **Geometria:** 31 KMZ (todos os arquivos; nº de polígonos coincide com nº de parcelas
  em vários, ex.: AND 20, ANA 32, CAU 176, PAR_A01_2013_2018 20) e 30 zips de shapefile de
  transectos. São **26 sítios** no pacote; `ornl_sites_coords.csv` cobre 25 — `CAU_A01` é
  o único sem linha/coords de sítio na tabela atual.
- **Anomalia de coordenada:** `DUC_A01_2016` usa `UTM.Easting`/`UTM.Northing` com valores
  `-2.94/-59.94` (longitude/latitude trocados); flag `coords_look_lonlat`.
- **Leitura:** `AND_A01_2018` é o único candidato recente com altura suficiente para
  *sensibilidade*, mas falta decisão sobre altura ausente (24,5%), desenho aninhado dos
  recrutas e área explícita; `ANA/CAU/SAN/TAP/PAR` 2018 não são aptos a AGB sem altura.
  O pacote ORNL continua útil como **referência complementar** (séries 2009–2016 com
  altura/espécie/WSD parcial; 8 arquivos já trazem AGB) e como **fonte de validação
  candidata** após decisão — não sozinho como validação temporal recente.

## 3. Proximidade das parcelas de validação ao treino (novo)

Ferramenta: `tools/audit_validation_proximity.py` + função
`validation.spatial.nearest_training_distance_km`; treino de referência = 517 IFN do
cenário `strict` + 6 células Maracá de treino (523 pontos). Distância haversine mínima e
flags dentro de 1, 5, 10, 25 km (`data/reference/validation/validation_proximity_summary.json`).

| Conjunto | n | ≤1 km | ≤5 km | ≤10 km | ≤25 km | mín (km) | mediana (km) |
|---|---:|---:|---:|---:|---:|---:|---:|
| MARACA_PPBIO (`validation_base_all`) | 9 | **6** | 9 | 9 | 9 | 0,0 | 0,0 |
| PLOS2018 (`validation_base_all`) | 77 | 0 | 1 | 6 | **30** | 3,57 | 31,7 |
| CEDA_MANAUS (`validation_base_all`) | 23 | 0 | 0 | 0 | 0 | 26,96 | 61,3 |
| ORNL_SLB (`validation_base_all`) | 5 | 0 | 0 | 0 | 0 | 178,3 | 372,1 |
| ORNL_MODERN (`ornl_modern_plots`) | 71 | 0 | 0 | 0 | 0 | 92,7 | 93,8 |
| PLOS2018 (frozen 2007–2014) | 50 | 0 | 1 | 4 | **23** | 3,57 | 27,3 |
| CEDA_MANAUS (frozen 2014) | 23 | 0 | 0 | 0 | 0 | 26,96 | 61,3 |
| ORNL_MODERN_FN2015 (frozen) | 31 | 0 | 0 | 0 | 0 | 155,6 | 209,3 |

**Achado importante:** `validation_base_all.csv` tem 9 células Maracá, mas **6 são
células de treino** (distância 0) — só 3 células holdout L5/L6 são independentes
(docs/74/118). Para PLOS, 30/77 (ou 23/50 frozen) caem a ≤25 km do treino (mesmo buffer
dos folds), 6/77 a ≤10 km e 1/77 a 3,57 km. CEDA e ORNL estão todos >25 km. O relatório
futuro deve excluir/flagrar por limiar explícito e reportar por fonte e região/bioma.

## 4. Linha congelada Landsat pré-2017 (PLOS/CEDA/FN)

- Protocolo único (`src/biomass_model/frozen_validation.py`,
  `tools/extract_frozen_pre2017.py`): Landsat C2 L2 (MPC), mediana ±45 dias da data do
  censo, `qa_pixel`, grade UTM 30 m de 1 km centrada na parcela; **suporte**:
  - CEDA (polígono 100×60 m do shapefile): pixels com centro dentro do polígono
    (`polygon_mask`), área real da parcela ~0,60 ha;
  - PLOS (ponto, área/suporte desconhecidos; 5 casas ≈ 1 m) e FN (centroide reconstruído
    do UTM; sem polígono disponível para as parcelas com AGB): janela 3×3 Landsat
    (~90 m), declarada como `point_window_3x3` — não é área da parcela;
  - features iguais para todas as fontes: 6 bandas + índices (`ls_ndvi`, `ls_ndmi/ndii`,
    `ls_nbr`, `ls_nirv`, `ls_evi`, SAVI/OSAVI/MSAVI2/GNDVI/VARI/VIG/PSRI/PSSR/NDPI/kNDVI/
    AFRI), `ls_nobs`, `ls_valid_fraction`, desvios por banda, terreno (elev/slope/aspect
    no ponto), MapBiomas do ano + histórico causal 2007..ano−1 + `mb_traj`;
  - metadados por parcela: data do censo, ano, área da parcela (NaN quando desconhecida),
    geometria/coordenada, tipo/fonte da geometria, regra de AGB, equação, incerteza,
    licença/citação, flags de suporte e de `pre2017_frozen`. Datas: PLOS usa a data do
    inventário do sítio (algumas ano/mês); FN recupera a data real por parcela do CSV
    bruto (13–19/08/2015; `date_source=raw_plot_census_date`); CEDA só informa o ano
    (2014), então a extração usa a **janela de referência da estação seca 2014-08-15
    ±45 dias** com `date_source=year_only_fallback_dry_season` — isso é uma premissa de
    extração declarada, não a data do censo (que continua ano-apenas).
- Fontes preparadas: **104 parcelas** — PLOS 50 (2007–2014; 27 pré-2004/2005–2006 fora
  do recorte MapBiomas local), CEDA 23 (2014, polígonos), FN 31 (2015, pontos;
  `parcel_area_ha=0.25`, subparcela aninhada 0,025 ha registrada; AGBD Mg/ha preservada
  da tabela FN). Tabela de metadados:
  `data/processed/frozen_pre2017/frozen_pre2017_parcels.csv` (e cópia versionada).
- **Resultado da extração (concluída):** **104/104 parcelas** (2 falhas de conexão
  `CURL error: Recv failure` no FN foram reprocessadas com retry; 0 erros finais).
  Tabela final `frozen_pre2017_features.csv`: **104 linhas × 90 colunas**, **32 features
  `ls_*`**, **0 NA** nas features `ls_*`; `ls_valid_fraction` mínima 0,78 (PLOS). Cópia
  versionada em `data/reference/validation/frozen_pre2017_features.csv` + manifesto.

| Fonte | n | suporte de extração | pixels (mediana) | support_area_ha (mediana) | parcela (ha) | AGB (Mg/ha, média; faixa) |
|---|---:|---|---:|---:|---|---|
| PLOS2018 | 50 | `point_window_3x3` | 9 | 0,81 | desconhecida (NaN) | 25,7 (4,8–50,2) |
| CEDA_MANAUS | 23 | `polygon_mask` | 4 | 0,36 | 0,60 (polígono) | 131,6 (66,1–201,8) |
| ORNL_MODERN_FN2015 | 31 | `point_window_3x3` | 9 | 0,81 | 0,25 (aninhada 0,025) | 142,1 (2,8–315,8) |

- Datas: PLOS 2007–2014 (data do sítio); FN 11–20/08/2015 (data real por parcela do CSV
  bruto); CEDA ano 2014 com janela de referência da estação seca 15/08/2014 ±45 dias
  (`inventory_date=2014-01-01`, `date_precision=year`, `extraction_reference_date=2014-08-15`).
- Em CEDA, o mascaramento por centro de pixel em parcelas de 100×60 m resulta em ~4
  pixels (0,36 ha de suporte, contra 0,60 ha da parcela) — descompasso de suporte
  declarado; não houve `all_touched`. Em PLOS/FN a janela 3×3 (~0,81 ha) também excede a
  área da parcela (0,25 ha no FN) e não deve ser descrita como "área da parcela".

## 5. Limitações

- A linha Landsat pré-2017 é uma **referência histórica congelada**; o modelo `strict`
  atual é S2+clima e não usa `ls_*`. Avaliação com ela exige modelo de referência
  Landsat (ou uso como features de um modelo histórico) — decisão pendente.
- PLOS não tem área/suporte de parcela; FN não tem polígono para as parcelas com AGB;
  portanto o resumo Landsat é por janela 3×3 declarada, não pela área da parcela.
- A extração não inclui MERGE (sem NetCDF local) nem ERA5 nesta rodada; ambos podem ser
  anexados depois sem alterar as features Landsat congeladas.
- RAINFOR e ORNL 2018 têm lacunas de área/altura que impedem AGBD medida/derivada sem
  decisão explícita (ver §6).

## 6. Decisões registradas em 2026-12-15

1. **Limiar de proximidade ao treino:** confirmado **25 km** como critério principal
   (mesmo buffer dos folds CV), com sensibilidade em **5 e 10 km**. Implementado como
   default em `tools/audit_validation_proximity.py` (`--primary-buffer-km 25`,
   `--buffers-km 5,10,25`), com colunas `near_training_primary`/`validation_primary_kept`;
   sumários rerodados em `data/reference/validation/validation_proximity_summary.json`
   e `frozen_pre2017_proximity_summary.json`.
2. **RAINFOR:** opção **(c)** — manter somente **AGB total por parcela, sem Mg/ha**, sem
   imputação, até obter área/altura/WD dos metadados; tabela versionada
   `data/reference/validation/rainfor_plots_agb_total.csv` (29 parcelas; 9.461,7 Mg;
   `agb_mg_ha` vazio/NaN).
3. **ORNL 2018:** **excluir** `AND_A01_2018` (e os demais site-anos 2018) até obter
   alturas medidas; `data/reference/validation/ornl_recent_2018_exclusions.csv` lista os
   8 site-anos excluídos (maior cobertura de altura 75,5%). Não há validação recente
   ORNL em 2026-12-15.
4. **Landsat:** avaliada a possibilidade de ganho; como existe chance de ganho/cobertura
   histórica, foi iniciada a extração Landsat do treino `strict` (517 IFN + 9 Maracá) com
   o mesmo protocolo para testar ganho incremental e linha de referência — resultado em
   `docs/126`.

## 7. Arquivos

- `tools/audit_rainfor.py`, `tools/audit_ornl_inventories.py`,
  `tools/audit_validation_proximity.py`, `tools/extract_frozen_pre2017.py`;
- `src/biomass_model/frozen_validation.py`, `src/biomass_model/validation/spatial.py`
  (`nearest_training_distance_km`);
- `tests/test_frozen_validation.py`, `tests/test_validation_spatial.py`;
- `data/reference/validation/` (auditorias e tabela congelada pequenas versionadas:
  `rainfor_audit.json`, `rainfor_plots_audit.csv`, `ornl_inventory_audit.csv/.json`,
  `validation_proximity_summary.json`, `frozen_pre2017_parcels.csv`,
  `frozen_pre2017_features.csv`, `frozen_pre2017_manifest.json`,
  `frozen_pre2017_proximity_summary.json`); rasters/artefatos grandes em
  `data/processed/` (fora do Git).
