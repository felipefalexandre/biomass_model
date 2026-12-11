# 118 — Maracá: consistência interna e compatibilidade com as amostras IFN

**Status:** diagnóstico (2026-12-11; §3 corrigida no mesmo dia). Os dados de **parcela** de
Maracá são internamente consistentes (censo 4/2019, equação documentada, coordenadas precisas).
A **agregação em 9 células é reproduzível** — a regra está em `validation_base._maraca` e foi
extraída para `maraca_cell_table` + `tools/build_maraca_cells.py` (§3.1). A base **não é
compatível** com as IFN como holdout principal: é um único sítio ecotonal, com clima distinto e
features climáticas quase constantes dentro do sítio. Isso explica por que as features "se
confundem" com Maracá.

> **Correção (2026-12-11):** a primeira versão deste doc afirmava que a agregação em 9 células
> "não era reprodutível" porque não havia script no repo. O script existia: a regra estava em
> `src/biomass_model/validation_base.py::_maraca` (grade de 0,01° por `floor`, filtro de
> plausibilidade ≤500 Mg/ha e mínimo de 5 parcelas/célula). A reprodução exata — 9 células, 52
> parcelas e o mesmo split por trilha — foi confirmada com
> `tools/build_maraca_cells.py --check` (§3.1).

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

## 3. O que não está consistente

### 3.1 129 parcelas × 52 parcelas — a regra é reproduzível

`docs/71_validacao_independente_maraca.md` §1 afirma "129 parcelas ... agregadas em 9 células".
`maraca_cells.csv` tem **n = 52 no total** (5+6+7+6+5+7+6+5+5) e `support_area_ha` de
0,25–0,35 ha → **2,6 ha**, não 6,45 ha (129 × 0,05 ha). Isso é **por desenho**, não por perda de
informação: a regra de `_maraca` é

1. AGBD da parcela = `biomass_total_Mg/500m² × 20` (Mg/ha);
2. descarte de parcelas fora de `0 ≤ AGBD ≤ 500` Mg/ha (plausibilidade);
3. célula = **floor** da coordenada / 0,01° (não arredondamento), rótulo `lon_lat`;
4. a célula entra só com **≥5 parcelas** (≥0,25 ha, mínimo CEOS);
5. AGBD da célula = média das parcelas; split por trilha (L5/L6 = validação).

Reprodução verificada nos dados brutos: **129 → 122** parcelas após o filtro de plausibilidade
(7 acima de 500 Mg/ha, máximo 767,5); **28** células de 0,01°; **9** células com ≥5 parcelas,
usando **52** parcelas. As outras **70** parcelas caem em **19** células com 1–4 parcelas
(total 77 = 7 descartadas + 70 em células pequenas).

O CSV era gerado por um script que não ficou no repo, mas a regra estava em
`validation_base._maraca`; ela foi promovida a `maraca_cell_table` e a
`tools/build_maraca_cells.py`. O `--check` reproduz as 9 células, a AGB, as trilhas e o split
exatamente (diferença < 1e-9).

### 3.2 Por que "arredondamento 0,01°" não reproduz

A tentativa anterior usou **arredondamento** e **não** aplicou o filtro de 500 Mg/ha. Isso
mistura células vizinhas e inclui parcelas de alta biomassa. Exemplo: o rótulo `-61.45_3.37` no
arredondamento junta 6 parcelas (média 260,2), mas a célula `floor` `-61.45_3.37` tem 5 parcelas
e média 133,9. Com `floor` + filtro, os valores batem. Não há grade UTM customizada.

### 3.3 Metadados perdidos no store de treino — corrigido

Em `observations.csv`, as 9 linhas `maraca:*` tinham **NaN** em `source`, `support_area_ha`,
`location_accuracy_m`, `method`, `allometric_equation`, `agb_uncertainty_mg_ha`,
`quality_flags`, `license` e `citation` — apesar de todos esses campos existirem no
`maraca_canonical.csv`. A causa era o registro das features sem o canônico
(`tools/reextract_old.py`). O preenchimento foi feito por
`tools/repair_maraca_metadata.py` (0 NaN nos 22 campos restaurados) e o `reextract_old` passou a
aplicar `attach_maraca_metadata`, evitando a perda em reconstruções futuras. AGB, coordenadas e
features **não** foram alteradas.

## 4. Compatibilidade com as IFN da Amazônia

Comparação com as **233 IFN amazônicas com features** (base ampliada de 2026-12-11). Como **104
são MapBiomas classe 15 (pastagem)**, a comparação também é feita com o subconjunto do domínio
3/4/6 (96 sítios), que é o alvo do mapa:

| Dimensão | Maracá (9 células) | IFN todas (233) | IFN 3/4/6 (96) | Leitura |
|---|---:|---:|---:|---|
| AGB média (Mg/ha) | **259,3** | 76,5 | 110,6 | **+1,9 DP** / **+1,4 DP**; Maracá é alta até contra floresta |
| AGB DP | 73,8 | 94,9 | 108,8 | menos heterogeneidade interna |
| Chuva estação seca (mm) | **821,8** | 253,7 | 269,0 | **+2,7 DP / +3,0 DP**; regime distinto |
| Anomalia seca 3 anos (mm) | **+464,1** | +40,2 | +113,1 | +1,0 DP / +0,7 DP |
| `era5_t2m_c` (°C) | 24,9 | 26,4 | 26,3 | −1,3 / −1,2 DP |
| `era5_swvl1` | 0,42 | 0,29 | 0,30 | +1,3 DP (mais úmido) |
| `mapbiomas_class` | 3,0 (todas) | 10,6 (média) | 3,5 (média) | todas mistura classes; 3/4/6 é comparável |
| Precisão da coordenada | **0,056 m** | **11.000 m** (declarada) | 11.000 m | descompasso grave |
| Suporte | 0,25–0,35 ha em 5–7 parcelas de 0,05 ha | 0,17 ha (média) | 0,26 ha (média) | área comparável no domínio; cluster diferente |
| Sítios | **1** | 233 | 96 | Maracá não representa a população |

Mesmo contra o subconjunto 3/4/6, Maracá é **+1,4 DP em AGB** e **+3,0 DP em chuva da estação
seca**; a conclusão de sítio distinto não depende de incluir pastagem. A precisão de 11 km das
IFN vem de `inventory/adapters.py` (`location_accuracy_m: 11000.0`);
é uma limitação conhecida, mas mostra que o par feature–AGB das IFN é muito mais ruidoso que o
de Maracá.

## 5. Por que as features "se confundem" com Maracá

As features climáticas são **quase constantes dentro de Maracá** porque as 9 células caem em
1–2 células de 0,1° do MERGE/ERA5:

| Feature | Valores únicos em Maracá | DP Maracá | DP IFN (233) |
|---|---:|---:|---:|
| `clim_precip_annual_mm` | **2** | 2,4 | 357,5 |
| `clim_precip_dry_mm` | **2** | 12,8 | 211,5 |
| `clim_anom_3y_mm` | **2** | 9,0 | 443,1 |
| `era5_t2m_c` | **2** | 0,07 | 1,17 |
| `era5_ssrd_mj_m2_day` | **2** | 0,03 | 3,15 |
| `era5_swvl1` | **2** | 0,001 | 0,100 |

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
- **Agregado em 9 células**, é **reproduzível** (`maraca_cell_table` /
  `tools/build_maraca_cells.py`), mas usa 52 de 129 parcelas: 7 descartadas por plausibilidade
  e 70 em células com <5 parcelas. Os metadados foram restaurados no store (§3.3).
- **Como holdout principal**, não é compatível com as IFN: sítio único, clima distinto,
  coordenadas precisas vs 11 km, suporte/cluster diferente, validação intercalada e n=3
  células. O contraste persiste mesmo contra o subconjunto 3/4/6 (§4).
- A hipótese do usuário procede: as features climáticas **funcionam como assinatura do sítio
  Maracá**, e por isso o modelo "se confunde" com ele. Maracá deve ser **stress test**, não o
  árbitro principal de features/promoção.

## 8. Recomendações

1. **Não usar Maracá sozinho** para selecionar clima nem para promoção; reportá-lo como
   validação externa/stress test separada.
2. **Seleção de modelo:** leave-one-site-out entre os sítios IFN da Amazônia, com blocos
   espaciais e buffer; Maracá entra como um sítio externo, não como o único holdout.
3. **Reconstrução reproduzível (feito):** `maraca_cell_table` +
   `tools/build_maraca_cells.py --check` reproduzem as 9 células/52 parcelas/split a partir do
   bruto. Resta **restaurar os metadados no store** (`support_area_ha`,
   `location_accuracy_m`, `method`, `allometric_equation`, fonte, licença e incerteza), que
   foram perdidos quando as features foram registradas sem o `maraca_canonical.csv`.
   Alternativa a avaliar: usar as 129 parcelas com células maiores em vez de descartar 70.
4. **Tratar clima como covariável regional:** avaliar dentro de blocos IFN e em múltiplos sítios
   externos; não usar features constantes dentro do sítio para estimar AGB intra-sítio.
5. **Reportar o descompasso de coordenadas** (IFN 11 km vs Maracá 0,06 m) e o suporte
   (0,25–0,35 ha em parcelas separadas vs UA conglomerada).
