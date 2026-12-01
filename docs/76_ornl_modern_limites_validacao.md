# 76 — Limites da validação externa com o ORNL moderno (FN 2015 e PAR 2018)

**Status:** auditoria concluída. **Nenhum dos dois sítios está apto** a validação externa
neste momento. As causas são de desenho/medição, não de código de modelo. As linhas geradas
saem deliberadamente com `fit_for_use = excluded` e **não** foram usadas para extrair features,
prever ou calcular métricas CEOS.

## 1. O que se tentou

Usar os dois sítios modernos do ORNL que passaram no QC de plausibilidade (`docs/75`) como
validação externa de sítio do modelo de 30 m:

- **FN_A01 2015** (Feliz Natal, MT) — 36 parcelas de 50×50 m em 9 linhas de referência;
- **PAR_A01 2018** (Paragominas, PA) — 40 parcelas de 50×50 m.

Para isso foi feita uma ferramenta nova, `tools/build_ornl_modern_validation.py`, que:

1. reconstrói o UTM do FN (que vem com **separador de milhar**);
2. aplica o **desenho aninhado** (DBH ≥ 35 cm na parcela de 0,25 ha; 10–35 cm na subparcela);
3. converte altura (`Htot`, com `Hcom` como reserva), WSD por espécie/gênero (GWDD) e Chave 2005;
4. **exclui palmeiras e lianas**, como o adaptador canônico do ORNL (`datasets/ornl.py`);
5. valida coordenadas contra o KMZ disponível;
6. roda **análise de sensibilidade** da AGBD à área da subparcela.

## 2. Achados

### 2.1 UTM do FN: separador de milhar

O CSV do FN grava o UTM como `70.661.811.988.124` (ponto de milhar). A parte inteira tem
6 dígitos (E) e 7 dígitos (N); o restante é fração. A reconstrução foi validada contra o
**único polígono do KMZ** (parcela 1):

| Verificação | Resultado |
|---|---|
| Erro do centroide reconstruído da parcela 1 vs KMZ | **14,9 m** |
| Parcelas do FN com coordenada reconstruída | 36 |
| Extensão do FN | lon −55,1005 a −54,1940; lat −12,2811 a −11,8425 |

As parcelas do FN formam **dois agrupamentos** separados por ~100 km (lotes 1–20 perto de
−55,10/−12,25 e lotes 21–36 perto de −54,19/−11,85). Isso é compatível com linhas de
referência em blocos distintos do município, mas só a parcela 1 tem geometria oficial
disponível. As demais coordenadas dependem da reconstrução UTM.

### 2.2 Desenho aninhado e a área ambígua da subparcela do FN

O readme do FN diz que árvores **≥ 35 cm** são medidas na parcela de 50×50 m (0,25 ha) e
árvores **≥ 10 cm** na subparcela, descrita como **“2 × 50 m”**. Mas:

- 22 árvores de 10–35 cm aparecem na subparcela de algumas parcelas; numa área de 0,01 ha
  isso daria ~2.200 fustes/ha (fisicamente impossível);
- todos os outros sítios do mesmo programa usam **20 × 50 m (0,10 ha)**;
- a dispersão espacial das árvores “pequenas” tem mediana de ~16 m e chega a ~38 m em L,
  incompatível com uma faixa de 2 m.

Como a área da subparcela não está inequívoca, a AGBD do FN **depende de uma suposição de
desenho**. A sensibilidade mostra que essa suposição domina o resultado:

| Área da subparcela | AGBD p10 | AGBD p50 | AGBD máx |
|---|---:|---:|---:|
| 0,01 ha (readme “2×50 m”) | 141,0 | **281,9** | 526,1 |
| 0,10 ha (20×50 m, padrão do programa) | 39,2 | **84,1** | 210,6 |
| 0,25 ha (censo, sem escalar subparcela) | 27,0 | **77,5** | 199,8 |

A mediana varia de **77 a 282 Mg/ha** só por causa da área da subparcela. Sem confirmar o
desenho, o FN não pode ancorar uma validação quantitativa.

### 2.3 PAR 2018: altura ausente em 86% das árvores

O desenho do PAR é explícito (20×50 m), mas a cobertura de altura é o bloqueio:

| Estatística | FN 2015 | PAR 2018 |
|---|---:|---:|
| Árvores com DBH ≥ 10 cm | 683 | 1.556 |
| Com altura válida (`Htot`/`Hcom`) | 675 (98,8%) | **221 (14,2%)** |
| Mortas | 128 | 91 |
| Palmeiras/lianas (excluídas) | 4 | 24 |
| Parcelas com árvore utilizável | 31 | 40 |

Sem altura, a AGB por Chave 2005 (3 variáveis) **não é calculável** para 86% das árvores do
PAR; a AGBD sairia de uma subamostra pequena e enviesada. Não se fez imputação de altura.

### 2.4 Correção de bug: alometria de palmeira

A função `palm_agb` aplicava o DAP em **cm** numa equação calibrada em **metros**, retornando
~100 Mg para uma palmeira de 22 cm. Foi corrigida (`D = DAP/100`) e agora uma palmeira de
22 cm rende **19 kg**, valor plausível. Teste novo em `tests/test_allometry_stratification.py`.
O registro de equações (`equacoes_alometricas.csv`) foi atualizado com a nota de unidade.
Essa correção **não** foi usada para incluir palmeiras na validação: elas seguem excluídas,
como no adaptador canônico.

## 3. Decisão

- **FN 2015: não usável** — área da subparcela ambígua (resultado varia 77–282 Mg/ha) e
  coordenadas validadas só na parcela 1.
- **PAR 2018: não usável** — altura em apenas 14% das árvores; AGB não calculável sem
  imputação.
- Ambas as saídas ficam em `ornl_modern_plots.csv` com `fit_for_use = excluded`,
  `model_status = excluded` e os motivos em `quality_flags`.
- **Nenhuma** predição ou métrica CEOS foi calculada com esses sítios.
- Maracá segue como único holdout moderno, e é **interno** (não é sítio independente).

## 4. O que destrava a validação externa

1. **FN**: confirmar a área real da subparcela (0,10 ha? duas faixas? 0,01 ha?) com o
   provedor ou com a ficha de campo; obter a geometria das 36 parcelas (não só da parcela 1).
2. **PAR**: obter alturas (ou uma equação altura–diâmetro regional explicitamente
   documentada, sem imputação silenciosa).
3. Alternativamente, usar sítios com altura completa e geometria oficial (ex.: transectos
   de 2013, se as features do ano forem compatíveis) — mas isso muda o suporte para
   transecto e exige pareamento espacial.
4. Só então extrair S2/S1/DEM/MapBiomas do ano, prever e rodar as métricas CEOS.

## 5. Arquivos

- `tools/build_ornl_modern_validation.py` — parser UTM, desenho aninhado, sensibilidade,
  validação por KMZ e gate de aptidão;
- `data/processed/validation_base/ornl_modern_plots.csv` — 71 parcelas, `excluded`;
- `data/processed/validation_base/ornl_modern_plots.summary.json` — cobertura, sensibilidade
  e validação de coordenadas;
- `src/biomass_model/allometry/__init__.py` — correção da alometria de palmeira;
- `tests/test_allometry_stratification.py` — teste de plausibilidade da palmeira;
- `data/reference/equacoes_alometricas.csv` — nota de unidade da equação de palmeira.
