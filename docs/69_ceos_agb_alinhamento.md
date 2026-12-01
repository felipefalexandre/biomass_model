# 69 — Alinhamento ao protocolo CEOS de validação de AGB (Duncanson et al., 2021)

**Data:** 2026-12-01 · **Status:** diagnóstico de aderência + checagens executáveis.

Referência: Duncanson, L. et al. (2021). *Aboveground Woody Biomass Product Validation
Good Practices Protocol*, v1.0. CEOS WGCV/LPV.
DOI: `10.5067/doc/ceoswgcv/lpv/agb.001`.

## 1. O que o protocolo estabelece

| Tema | Recomendação central |
|---|---|
| **Definição** | AGB = massa seca de parte aérea lenhosa; mapa reporta **AGBD** (Mg/ha). |
| **Estágios CEOS** | 0 (sem validação) a 4 (validação sistemática com incerteza e rede fiducial). |
| **Dados de referência** | parcelas com metadados completos, alometria adequada, área ≥0,25 ha (trópicos), GNSS de 4–6 casas decimais, data ±2 anos do mapa. |
| **Inferência** | probabilística → design-based; amostras amalgamadas/ad-hoc → model-based; na prática, **hybrid inference**, pois a parcela tem erro não negligenciável. |
| **Métricas** | desvio sistemático, RMSD, MAE, distribuição completa do erro e métricas por classe de biomassa; não só R²/RMSE. |
| **Incerteza** | decompor e propagar: erro do mapa, da parcela, posicional, de amostragem dentro do pixel e de harmonização; variância total ≈ soma das variâncias (se independentes). |
| **Validação independente** | necessária, mas com triagem; dados contemporâneos, mesma resolução/suporte, metadados completos, sem circularidade. |
| **LiDAR aerotransportado** | ferramenta-chave de escala entre campo e satélite: wall-to-wall, ~4–8 pulsos/m², 30+ parcelas, cobertura de gradientes, mapas de referência com incerteza por pixel. |
| **Governança** | dados abertos, transparentes, reprodutíveis; validação publicável e auditável. |

## 2. Onde estamos

**Estágio CEOS atual: 0/1.** O piloto tem 58 UAs e CV espacial, mas:

- a “validação” é feita na **mesma fonte** do target (IFN), não é independente;
- as coordenadas do IFN têm 2–3 casas (~1,1 km a ~111 m), abaixo do critério 4–6 casas;
- a incerteza reportada é sobretudo conformal do modelo; não há decomposição dos cinco
  componentes;
- a inferência é por blocos espaciais, não design-based/híbrida;
- não há publicação peer-reviewed dos resultados;
- a cobertura é Brasil (Amazônia/Cerrado), não global.

A triagem CEOS aplicada às 60 UAs do target confirma o diagnóstico:

| Cenário | full | conditional | fail | coords | temporal ±2 anos | independente |
|---|---:|---:|---:|---:|---:|---:|
| Permitindo dependência | 0 | 60 | 0 | 0/60 | 29/60 | 0/60 |
| Exigindo independência | 0 | 29 | 31 | 0/60 | 29/60 | 0/60 |

Ou seja: o target é **treino/calibração**, não uma base de validação CEOS. Ele serve para
ensinar o modelo; não serve, sozinho, para afirmar acurácia independente.

### 2.1 Base independente construída (2026-12-01)

Montamos a primeira base independente (`docs/70`):

| Fonte | n | CEOS full | conditional | fail |
|---|---:|---:|---:|---:|
| PLOS 2018 | 77 | 0 | 77 | 0 |
| CEDA Manaus 2014 | 23 | 0 | 23 | 0 |
| ORNL SLB | 5 | 0 | 3 | 2 |
| **Maracá/PPBio 2019** | **9** | **9** | 0 | 0 |
| **Total** | **114** | **9** | **103** | **2** |

As 9 células de Maracá (censo 4, 2019) são CEOS-full: 129 parcelas de 0,05 ha
agregadas em células de 1 km com ≥0,25 ha. As demais causas são área ausente
(PLOS/ORNL) e alometria não documentada (CEDA/PLOS). A base histórica (1988–2014)
não valida o mapa S2 atual; Maracá 2019 valida, com as ressalvas de `docs/71`.

## 3. Matriz de aderência

| Critério CEOS | Nosso estado | Aderência | Ação |
|---|---|---|---|
| Definição AGB/AGBD | target em Mg/ha; field-validation separa Mg total e Mg/ha | **alta** | explicitar “AGBD” nos produtos e relatórios |
| Metadados da parcela | esquema canônico + `biomass_definition` + equação + área + data | **média/alta** | completar metadados por fonte; data exata quando possível |
| Alometria adequada e domínio | 230 equações registradas; execução vetada; flags de H/WD | **alta** | transcrever coeficientes pendentes (Goodman/Feldpausch) |
| Tamanho de parcela | 0,4/0,8 ha (IFN); 500 m² (Maracá); 0,25/1 ha (RAINFOR) | **média** | priorizar ≥0,25 ha; sinalizar pequenas |
| Geolocalização | 2–3 casas no IFN; 4–6 casas é o critério | **baixa** | obter GNSS/coordenadas melhores; usar buffer/1 km |
| Tempo (±2 anos) | 29/60 dentro de ±2 anos de 2020 | **média** | protocolo temporal por ano do mapa; descartar descompassos |
| Suporte pixel–parcela | `support_type`/`spatial_use`; sem promoção | **alta** | manter; documentar agregação/upscaling |
| Validação independente | não há holdout independente sistemático | **baixa** | montar base independente (PLOS/CEDA/ORNL/RAINFOR/Maracá) |
| Inferência | CV espacial; sem design/hybrid | **baixa** | implementar hybrid inference e pesos |
| Métricas | bias/RMSE/R²/MAE; conformal | **média** | adicionar desvio sistemático/RMSD por classe e slope/intercept |
| Incerteza decomposta | conformal + faixa de equações; sem 5 componentes | **baixa** | orçamento de variância e Monte Carlo |
| LiDAR como escala | GCA mapeado; sobreposição pequena | **média conceitual** | usar ALS wall-to-wall onde houver; não feature |
| Abertura/reprodutibilidade | manifestos, hashes, docs | **alta** | publicar validação e dados abertos |

## 4. Checagens implementadas

- `src/biomass_model/validation/ceos.py`:
  - `screen_reference_plots`: critérios de metadados, alometria, definição, área,
    coordenadas, tempo e independência; saída `full/conditional/fail`.
  - `ceos_metrics`: desvio sistemático, RMSD, MAE, R², slope/intercept, cobertura de
    intervalo e métricas por classe.
  - `uncertainty_budget`: soma de variâncias dos cinco componentes.
- Comando `ceos-check`: triagem de uma base de referência e métricas contra predições.
- Esquema canônico: `biomass_definition`, `uncertainty_components`, `independent`,
  `evidence_tier`, `support_type`, `spatial_use`.

Exemplo:

```bash
python -m biomass_model.cli ceos-check \
  --reference data/processed/features/sample_obs.csv \
  --plot-col observation_id --map-year 2020 \
  --out data/processed/ceos/sample_screening.csv
```

## 5. Lacunas prioritárias

### P0 — bloqueiam qualquer alegação de validação

1. **Base independente e triada:** ≥30 parcelas CEOS-full, independentes do treino,
   com metadados completos e coordenadas de 4–6 casas.
2. **Incerteza decomposta:** mapa, parcela, posição, amostragem no pixel e harmonização;
   propagação por Monte Carlo/hybrid.
3. **Inferência híbrida:** reconhecer que a parcela tem erro; não tratar y como verdade.
4. **Métricas CEOS:** desvio sistemático e RMSD por classe, slope/intercept, distribuição
   do erro e cobertura de IC.

### P1 — necessárias para o produto

5. Melhorar coordenadas/tempo das fontes (GNSS, data exata).
6. Harmonização pixel–parcela documentada (área real, borda, floresta no pixel).
7. Relatório de validação por fonte, bioma e classe.

### P2 — maturidade

8. ALS wall-to-wall como mapa de referência local (30+ parcelas, 4–8 pulsos/m²).
9. Estágio CEOS 2 no Brasil; depois 3 com incerteza e publicação.
10. Atualização sistemática (estágio 4).

## 6. O que **não** muda

- GEDI/LiDAR continuam **referência/calibração**, não feature bruta (`ADR-0022/0027`).
- O target continua field-first; a classe MapBiomas/IBGE continua atribuição, não verdade.
- O produto não é MRV nem “validado CEOS” enquanto os P0 não forem cumpridos.

## 7. Próximos passos

1. Rodar a triagem CEOS em PLOS, CEDA, ORNL, RAINFOR e Maracá (quando disponíveis) e
   montar a base independente.
2. Adicionar ao `mrv-check`/model card os campos de estágio CEOS e componentes de
   incerteza.
3. Implementar hybrid inference e Monte Carlo para o orçamento de incerteza.
4. Publicar um relatório de validação com métricas por classe e cobertura de IC.
