# 123 — Trajetória MapBiomas, auditoria de classe em buffer e sensibilidade não lenhosa

**Status:** diagnóstico e implementação incremental (2026-12-14). Continua `docs/122` e
registra em ADR-0038 a regra temporal, a máscara de vegetação e o alvo AGB total. Nada foi
promovido: todos os resultados são challengers/diagnósticos.

## 1. ADR-0038

`ADR/0038-regra-temporal-vegetacao-agb-total.md` consolida:

- alvo AGB total = AGB lenhosa + componente não lenhoso de primeira ordem (faixa low/high,
  qualidade `estimated_nonwoody`; não é calibração);
- máscara de vegetação = todas as classes de vegetação explícitas em
  `vegetation_mask.py` (natural + pastagem + agricultura + mosaico), excluindo água, urbano,
  não vegetado, afloramento, mineração, glaciar e códigos não listados;
- regra temporal causal: treino canônico sem S2 futuro (`feature_year_offset > 0`), histórico
  MapBiomas até ano da parcela − 1, clima causal, trajetória futura só para diagnóstico;
- avaliação por classe/bioma e validação independente antes de promoção.

Substitui parcialmente ADR-0010 (domínio 3/4) e ADR-0035 (domínio de validade). ADR-0036
(degradação experimental em classes florestais) permanece. Índice atualizado em `ADR/README.md`
e `docs/26`.

## 2. Trajetória causal MapBiomas (`mb_traj`)

- `src/biomass_model/land_context.py`: `history_trajectory_features`,
  `mapbiomas_history_trajectory`, `mapbiomas_buffer_composition` (janela causal
  `2007..ano-1`, sem futuro).
- Novas colunas `mb_*`: `mb_forest_frac`, `mb_savanna_frac`, `mb_pasture_frac`,
  `mb_natural_frac`, `mb_vegetation_frac`, `mb_domain_frac`, `mb_class_tm1`, `mb_class_tm2`,
  `mb_class_tm3`, `mb_class_tm5`.
- `feature_prep.build_mb_traj_layer` + CLI **`features-mbtraj`** (layer `mb_traj`,
  idempotente, usa `reference_date`/`year` da parcela, nunca `feature_year` do S2).
- **Paridade com o mapa:** `_mb_history` em `inference/map.py` chama o mesmo helper;
  teste `tests/test_land_context.py::test_map_mb_history_matches_land_context`.
- Execução no store `biome`: **7.018 observações** com ano; as 611 com features têm cobertura
  total das 10 colunas. `ready.csv` reexportado (7.475 linhas, 113 colunas).
- **Challenger** no cenário temporal `strict` (mesmas 517 IFN + 9 Maracá, `total_strict`):

| Modelo | n | CV R² | CV RMSD | Maracá viés | Maracá RMSD | Maracá R² |
|---|---:|---:|---:|---:|---:|---:|
| amazon_baseline (base) | 151 | 0,251 | 84,1 | −92,2 | 94,3 | −1,79 |
| amazon_baseline + `mb_traj` | 151 | 0,250 | 84,2 | −92,7 | 95,2 | −1,84 |
| amazon_maraca (base) | 157 | 0,272 | 87,7 | +15,6 | 43,0 | 0,42 |
| amazon_maraca + `mb_traj` | 157 | 0,273 | 87,7 | +15,3 | 44,4 | 0,38 |
| cerrado (base) | 361 | 0,160 | 41,4 | — | — | — |
| cerrado + `mb_traj` | 361 | 0,157 | 41,5 | — | — | — |

- **Leitura:** sem ganho agregado; no Cerrado `mb_class_tm5` aparece em 3º no ranking
  (0,0597) e há melhora em algumas classes (classe 4 R² −0,12 → −0,06; classe 11
  +0,12 → +0,23; classe 12 −8,36 → −6,68; classe 21 −0,97 → −0,84), mas piora em classe 3
  e 39. Na Amazônia o efeito é nulo/negativo no holdout. **Não promovido.**
- Limitação: `mb_class_tmk` são códigos numéricos tratados como contínuos pela RF; uma
  codificação one-hot/grupo poderia ser testada depois.

## 3. Auditoria da classe no ponto × buffer (~1 km)

`tools/audit_class_buffer.py` compara a classe do ponto (ano da parcela) com um buffer
quadrado de `half_m=500 m` (≈1 km) em MapBiomas Col. 11:
`data/processed/class_buffer_audit/audit.csv` e `summary.json`.

Resultados (611 parcelas com features; 12 não vegetação — 7 água, 3 afloramento, 1 não
vegetada, 1 outra):

| Métrica | Valor |
|---|---:|
| Maioria do buffer = classe do ponto | 450/611 (73,6%) |
| Divergência ponto × maioria do buffer | **161/611 (26,4%)** |
| Cerrado / Amazônia (divergências) | 117 / 44 |
| Baixa confiança (divergência, maioria < 50% ou válidos < 50%) | **203/611 (33,2%)** |
| Mediana da fração da maioria no buffer | 0,73 |
| Mediana da fração válida | 1,00 |

- A divergência é grande para coordenadas IFN declaradas com ~11 km de precisão e paisagens
  heterogêneas; **não** invalida o ponto como observação de campo, mas mostra que a classe
  de pixel é frágil (~1/4 dos casos). 10 das 12 parcelas com ponto não vegetado têm maioria
  vegetada no buffer.
- As 7 parcelas com ponto classe 33 (água) e AGB de 2 a 351 Mg/ha: em 5 o buffer é
  majoritariamente florestal/savânico (RR_498_N: maioria 6, 0,85; AC_330: maioria 3, 0,51;
  AM_1602: maioria 6, 0,32; MA_24: maioria 5, 0,57; MA_816: maioria 4, 0,77), confirmando
  provável erro de coordenada/amostragem; AP_149 e SP_317 têm maioria 33 e 20.
- **Achado de crosswalk:** a classe **20 (cana-de-açúcar)** aparece no buffer de SP_317 e
  não está em `CLASS_NAME`/`VEGETATION_CLASSES` (`vegetation_mask.py`); hoje fica fora da
  máscara como "desconhecida". Precisa de decisão explícita (provavelmente agricultura) e
  atualização do crosswalk/`vegetation_mask` — não alterada aqui.
  **Atualização (2026-12-14, `docs/124`):** revisada contra a legenda oficial da Coleção 11;
  classe 20 e demais classes novas (7, 35, 62, 77, 84; excluídas 23, 31, 75, 91) incorporadas.
- Recomendação: usar `low_confidence` como flag QC (ex.: relatório por estrato, eventual
  exclusão/estratificação em sensibilidade), sem substituir automaticamente a classe do ponto
  por maioria de buffer (exigiria paridade treino↔mapa e validação espacial).

## 4. Sensibilidade do componente não lenhoso (low/central/high)

Mesmo cenário `strict` (517 IFN + 9 Maracá), variando o alvo entre
`agb_total_mg_ha_low`, `agb_total_mg_ha` (central) e `agb_total_mg_ha_high`:

| Alvo | Modelo | n | CV R² | CV RMSD | Maracá viés | Maracá RMSD | Maracá R² |
|---|---|---:|---:|---:|---:|---:|---:|
| low | amazon_baseline | 151 | 0,261 | 84,2 | −94,3 | 95,9 | −1,89 |
| central | amazon_baseline | 151 | 0,251 | 84,1 | −92,2 | 94,3 | −1,79 |
| high | amazon_baseline | 151 | 0,242 | 83,9 | −92,3 | 94,3 | −1,79 |
| low | amazon_maraca | 157 | 0,283 | 87,7 | +14,6 | 42,5 | 0,43 |
| central | amazon_maraca | 157 | 0,272 | 87,7 | +15,6 | 43,0 | 0,42 |
| high | amazon_maraca | 157 | 0,265 | 87,3 | +16,9 | 42,7 | 0,43 |
| low | cerrado | 361 | 0,163 | 41,3 | — | — | — |
| central | cerrado | 361 | 0,160 | 41,4 | — | — | — |
| high | cerrado | 361 | 0,160 | 41,9 | — | — | — |

- A faixa low/high move CV R² em ≤0,02 e RMSD em ≤0,5 Mg/ha; ranking e conclusões
  (Maracá, classes) são estáveis. O componente não lenhoso **não é o gargalo** dos modelos
  atuais, mas segue não calibrado e sua faixa deve acompanhar o produto.
- `tools/train_biome_models.py` passou a preservar no `_select` as colunas de faixa e
  metadados (`agb_total_mg_ha_low/high`, `agb_nonwoody_mg_ha`, método/fonte), necessárias
  para rodar alvos alternativos sem virar feature.
- Artefatos: `data/processed/features/train_611_temporal/models_strict_{low,central,high}/`.

## 5. Limitações e próximos passos

1. Decidir o crosswalk da classe 20 e revisar a lista de `VEGETATION_CLASSES` com a legenda
   oficial da Coleção 11.
2. Buffer: transformar `low_confidence` em flag persistente no store/relatórios; avaliar
   exclusão sensível por classe e, se usado como preditor, implementar paridade no mapa.
3. Trajetória: testar codificação categórica/grupo das classes recentes e séries espectrais
   anuais onde houver compostos (par2018 2019–2025 é só futuro para AGB medida em 2018).
4. Calibrar o componente não lenhoso e buscar sítios independentes (validação externa, G2).

## 6. Testes

`python -m pytest` → **197 passed** (6 novos em `tests/test_land_context.py`).
