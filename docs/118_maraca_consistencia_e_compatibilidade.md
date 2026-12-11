# 118 — Maracá: consistência interna e compatibilidade com as amostras IFN

**Status:** diagnóstico (2026-12-11). Os dados de **parcela** de Maracá são internamente
consistentes (censo 4/2019, equação documentada, coordenadas precisas). Mas a **agregação em
9 células** não é reprodutível a partir do repositório e a base **não é compatível** com as IFN
como holdout principal: é um único sítio ecotonal, com clima distinto e features climáticas
quase constantes dentro do sítio. Isso explica por que as features "se confundem" com Maracá.

## 1. Arquivos e o que cada um contém

| Arquivo | Conteúdo |
|---|---|
| `data/raw/inventarios/maraca/biometric/maracá_data_base_forest-inventory.xlsm` | 3.122 indivíduos, **129 parcelas**, 4 censos (2016–2019), DBH, POM, grupo (tree/palm) |
| `.../biomass/biomass_carbon.xlsx` | AGB por parcela em **Mg/500 m²** (0,05 ha); 129 parcelas |
| `.../biomass/location_plot.xlsx` | coordenadas das 129 parcelas (6 casas; UTM e WGS84) |
| `data/processed/validation_base/maraca_cells.csv` | **9 células**, n=5–7 parcelas, AGB, trilha, split |
| `data/processed/validation_base/maraca_canonical.csv` | 9 células com metadados CEOS |
| `data/processed/feature_store/biome/observations.csv` | 9 linhas `maraca:*` usadas no treino |

## 2. O que está consistente

- **129 parcelas** no dado bruto; AGB total = 1.830,31 Mg/500 m²; média **283,8 Mg/ha**
  (mediana 271,4; faixa 69,4–767,5).
- Censo 4 em **2019-01-15..20**, sem DBH faltante no censo 4.
- AGB de Maracá = Chave 2014 (árvores) + **Goodman 2013 (palmeiras)**, acima do solo
  (tree+palm), documentada em `maraca_canonical.csv`.
- Coordenadas de **6 casas** e `location_accuracy_m = 0,056 m`.
- As 9 células têm AGB 133,9–374,4 Mg/ha (média 259,3), compatível com floresta ecotonal de
  alta biomassa.

## 3. O que não está consistente/reprodutível

### 3.1 129 parcelas × 52 parcelas

`docs/71_validacao_independente_maraca.md` §1 afirma "129 parcelas ... agregadas em 9 células".
Mas `maraca_cells.csv` tem **n = 52 no total** (5+6+7+6+5+7+6+5+5) e
`support_area_ha` de 0,25–0,35 ha → **2,6 ha**, não 6,45 ha (129 × 0,05 ha).

- As 9 células usam **52 parcelas**; **77 parcelas ficaram fora**.
- O critério de seleção não está no repositório (não há script gerador de `maraca_cells.csv`).
- Não é possível reproduzir a seleção a partir dos arquivos versionados; a documentação
  superestima a base usada.

### 3.2 A GB das células não bate com agregação simples

Agrupando as 129 parcelas por arredondamento de 0,01° ou por UTM/1 km, os grupos **não**
reproduzem as 9 células. Exemplo:

- célula `-61.45_3.37`: 6 parcelas no arredondamento, AGB média **260,2**; no
  `maraca_cells.csv`, n=5 e AGB **133,9**;
- célula `-61.46_3.36`: 5 parcelas no arredondamento, média **308,2**; no CSV, n=7 e AGB
  **222,9**.

Uma busca em grades UTM com origem deslocada (0–950 m) só reproduziu 3 das 9 células. Ou seja,
a grade/origem/regra de agrupamento é **customizada e não documentada**; os valores podem estar
certos, mas não são reproduzíveis com o que está no repo.

### 3.3 Metadados perdidos no store de treino

Em `observations.csv`, as 9 linhas `maraca:*` têm **NaN** em `source`, `support_area_ha`,
`location_accuracy_m`, `method`, `allometric_equation`, `agb_uncertainty_mg_ha`,
`quality_flags`, `license` e `citation` — apesar de todos esses campos existirem no
`maraca_canonical.csv`. O treino usa só AGB/features, mas auditoria CEOS/suporte a partir do
store fica impossibilitada.

## 4. Compatibilidade com as IFN da Amazônia

Comparação com as 48 IFN amazônicas prontas (`ready_merge.csv`, S2 disponível):

| Dimensão | Maracá (9 células) | IFN Amazônia (48) | Leitura |
|---|---:|---:|---|
| AGB média (Mg/ha) | **259,3** | 157,9 | Maracá ~0,84 DP acima; faixa mais estreita |
| AGB DP | 73,8 | 120,6 | menos heterogeneidade interna |
| Chuva estação seca (mm) | **821,8** | 273,3 | **+2,7 DP**; regime distinto |
| Anomalia seca 3 anos (mm) | **+314,4** | −2,5 | +2,3 DP |
| `era5_t2m_c` (°C) | 24,9 | 26,5 | −1,3 DP |
| `era5_swvl1` | 0,42 | 0,29 | +1,2 DP (mais úmido) |
| `mapbiomas_class` | 3,0 (todas) | 6,0 (média) | IFN mistura classes; Maracá só floresta |
| Precisão da coordenada | **0,056 m** | **11.000 m** (declarada) | descompasso grave |
| Suporte | 0,25–0,35 ha em 5–7 parcelas de 0,05 ha | UA 0,01–0,4 ha (conglomerado) | suporte/cluster diferente |
| Sítios | **1** | 48 | Maracá não representa a população |

A precisão de 11 km das IFN vem de `inventory/adapters.py` (`location_accuracy_m: 11000.0`);
é uma limitação conhecida, mas mostra que o par feature–AGB das IFN é muito mais ruidoso que o
de Maracá.

## 5. Por que as features "se confundem" com Maracá

As features climáticas são **quase constantes dentro de Maracá** porque as 9 células caem em
1–2 células de 0,1° do MERGE/ERA5:

| Feature | Valores únicos em Maracá | DP Maracá | DP IFN |
|---|---:|---:|---:|
| `clim_precip_annual_mm` | **2** | 2,4 | 318,0 |
| `clim_precip_dry_mm` | **2** | 12,8 | 203,8 |
| `clim_anom_3y_mm` | **2** | 9,0 | 456,9 |
| `era5_t2m_c` | **2** | 0,07 | 1,25 |
| `era5_ssrd_mj_m2_day` | **2** | 0,03 | 2,78 |
| `era5_swvl1` | **2** | 0,001 | 0,106 |

Ou seja: para o modelo, uma feature climática é praticamente um **identificador de sítio**.
Ela separa Maracá das IFN, mas não ordena a biomassa **dentro** de Maracá. Isso é exatamente o
padrão observado nos testes:

- com `t2m` apenas, Maracá R² **0,609**;
- com radiação/climatologia, Maracá R² **−1,65 a −1,71**;
- `era5_ssrd_clim` chega a ser a **1ª feature** do `amazon_baseline` (0,289) e a 6ª do
  `amazon_maraca` (0,040), embora seja quase constante em Maracá.

O AOA atual dá **9/9 dentro** para Maracá, então ele **não detecta** esse problema: é
*concept shift* (a relação feature–AGB muda), não apenas *covariate shift*.

## 6. O holdout é espacialmente independente?

Não de forma robusta:

- as 9 células ocupam **2,1 × 5,0 km**;
- as células de validação (c02, c03, c06) estão a **1,0–2,2 km** da célula de treino mais
  próxima (c07, c01, c01);
- as trilhas L1–L6 são paralelas e intercaladas; o split por trilha não cria um bloco espacial
  com buffer;
- validação = **3 células / 20 parcelas / 1,0 ha**; um único valor muda o R².

Isso explica a instabilidade do R² de Maracá entre execuções e por que ele não deve ser usado
sozinho para escolher features.

## 7. Conclusão

- **Parcela a parcela**, Maracá é consistente e bem documentado.
- **Agregado em 9 células**, não é reprodutível/documentado (52 de 129 parcelas; grade
  customizada; metadados perdidos no store).
- **Como holdout**, não é compatível com as IFN: sítio único, clima distinto, coordenadas
  precisas vs 11 km, suporte/cluster diferente, validação intercalada e n=3 células.
- A hipótese do usuário procede: as features climáticas **funcionam como assinatura do sítio
  Maracá**, e por isso o modelo "se confunde" com ele. Maracá deve ser **stress test**, não o
  árbitro principal de features/promoção.

## 8. Recomendações

1. **Não usar Maracá sozinho** para selecionar clima nem para promoção; reportá-lo como
   validação externa/stress test separada.
2. **Seleção de modelo:** leave-one-site-out entre os sítios IFN da Amazônia, com blocos
   espaciais e buffer; Maracá entra como um sítio externo, não como o único holdout.
3. **Reconstruir Maracá de forma reproduzível:** documentar a regra das 52 parcelas ou usar as
   129 com um critério explícito (ex.: ≥5 parcelas/célula), salvar o script e restaurar
   `support_area_ha`, `location_accuracy_m`, `method`, `allometric_equation` e incerteza no store.
4. **Tratar clima como covariável regional:** avaliar dentro de blocos IFN e em múltiplos sítios
   externos; não usar features constantes dentro do sítio para estimar AGB intra-sítio.
5. **Reportar o descompasso de coordenadas** (IFN 11 km vs Maracá 0,06 m) e o suporte
   (0,25–0,35 ha em parcelas separadas vs UA conglomerada).
