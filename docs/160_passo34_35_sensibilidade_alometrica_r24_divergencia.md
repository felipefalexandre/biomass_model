# 160 — Passos 34–35: R-16 sensibilidade alométrica em campo (D-T56) e R-24 divergência IBGE×substituto×MapBiomas (D-T57)

**Data:** 2026-12-18 · **Base:** commit `d718cde` · **Natureza:** diagnósticos read-only (brutos AFEX/Maracá e rasters lidos, nunca alterados); nenhum retreino/promoção; decisões D-T56/D-T57 registradas em `docs/135 §19` antes do código.

---

## 1. Passo 34 — R-16 sensibilidade alométrica (D-T56)

**Implementação:** `src/biomass_model/allometry/sensitivity.py` (`classify_registry_equations`, `run_tree_sensitivity`) + `tools/run_alometric_sensitivity.py` + teste `tests/test_allometric_sensitivity.py` (2 passed: registry executável/pendente bloqueado; fixture DAP dentro/fora do domínio com palmeira e sem H/WD → 3-var/Chave 2014 bloqueadas). Nenhum bruto foi alterado; IFN fora do escopo (sem dados por árvore, `tree_reproducible=false`).

**Comando:** `python tools/run_alometric_sensitivity.py --date 2026-12-18` → `data/reference/validation/alometric_sensitivity_field_v1.json` (`sha256=7d3fb8abc123853e6749997c95f01fd3b049e65e8b2523920a9b51c32237c513`, 79.247 bytes).

**Registry de equações (validado por `allometry/protocol.py`):** 230 linhas; 222 `SFB_painel` `catalogo` bloqueadas (sem coeficientes validados), 2 `pendente_coeficientes`, 1 `prior_externo`; **5 executáveis** (`AGB_Chave_2005_moist`, `AGB_palmeira_ORNL`, `AGB_liana_ORNL`, `AGB_Chave_2005_3var`, `AGB_Chave_2014`); domínio DAP declarado (mín. 5 cm no registry; filtro de análise 10 cm). Na prática, sem altura total/WD completos, 3-var/Chave 2014 ficam **bloqueadas** (`height_total_missing_or_incomplete; wood_density_missing_or_incomplete`); lianas não identificadas nos brutos → `AGB_liana_ORNL` não executada.

**AMOSTRAS (read-only):**

| Fonte | linhas brutas | vivas/DAP≥10 | árvores | palmeiras | parcelas | resultado primário vs alternativo (todas em Chave 2005 moist) |
|---|---:|---:|---:|---:|---:|---|
| AFEX 2021 (`tree_census.csv`, censo 3 2019) | 4.915 | **4.809** | 4.726 | 83 (Arecaceae) | 32 (0,25 ha) | primário **4.457,02 Mg** (Chave 2005 moist + palmeira ORNL) vs alternativo **4.469,08 Mg**; Δ=+12,06 Mg (**+0,271%**); share palmeiras 0,015% |
| Maracá C4 2019 (`Plan1`, `diameter_C4`) | 3.122 | **2.937** | 2.728 | 209 | 129 | primário **3.008,66 Mg** vs alternativo **3.183,36 Mg**; Δ=+174,70 Mg (**+5,807%**); share palmeiras 0,176% |

- **Por faixa de DAP (AFEX):** 10–20 cm 2.965 ind. Δ+2,47% (palmeiras concentradas); 20–30, 30–50 e ≥50 cm Δ=0% (sem palmeiras). Por parcela: 32 (AFEX) e 129 (Maracá) totais em Mg; Maracá sem área de parcela na planilha → sem Mg/ha (limitação registrada).
- **`flags.strong_dependency=false`** (limiares registrados: |Δ|≥10% ou share palmeiras ≥10%); nenhum card versionado foi alterado e nenhum card v2 foi necessário; a limitação fica registrada no relatório e em `docs/130` (R-16 → `executado_com_limitacoes`).
- **Limitações:** sensibilidade diagnóstica, **não é validação/acuracia**; AFEX sem coords/altura total (MH = altura de medição/POM) e desenho de fertilização não usado; Maracá sem área/altura total; nenhum coeficiente/H/WD inventado; IFN fora do escopo.

---

## 2. Passo 35 — R-24 divergência IBGE × substituto × MapBiomas (D-T57)

**Implementação:** `src/biomass_model/r24_divergence.py` (`compute_divergence_from_arrays`, TV distance, limiar `DIVERGENCE_HIGH_THRESHOLD=0.10`) + `tools/r24_divergence.py` + teste `tests/test_r24_divergence.py` (3 passed: fixture conhecida 50/25/25 vs 100% forest → TV 0,5/flag high; fixture sem divergência → TV 0/low; células inelegíveis ignoradas).

**Comando:** `python tools/r24_divergence.py --date 2026-12-18` → `data/reference/validation/r24_divergence_v1.json` (`sha256=fc7f26526859d4a3ebd7abc1fc4f2702031768ac63c02c0de9c11322ba4eff8d`, 14.301 bytes).

| Template | células elegíveis / área | IBGE oficial (D-T24) | Substituto `mapbiomas_groups_temporary_v1` (crosswalk `class_group`) | TV área / TV estoque | `divergence_high` (limiar 0,10) |
|---|---|---|---:|---:|---|
| `par2018_agb_5km_30m_degrad` | 16.062 / 1.445,58 ha | classes 1/2/3: 989,01 / 154,71 / 301,86 ha (bate com Produto C v2 `2afde345…`: **true**) | forest 100% (células elegíveis são MapBiomas classe 3; distribuição completa do template: 3,6,15,21,33,39,41) | **0,3158 / 0,3111** | **true** |
| `par2018_agb_map_42` | 1.762 / 158,58 ha | classe IBGE 1 (forest) 100% | forest 100% (MapBiomas classe 3) | 0,0000 / 0,0000 | false |

- **Decisão registrada:** divergência material no template 5 km (IBGE fino 3 classes vs substituto grosseiro 100% forest) → **manter IBGE como estratificação oficial** (D-T24/D-T26: não preditor) e **usar `mapbiomas_groups_temporary_v1` apenas como fallback com aviso**; **R-24 permanece parcial** (licença/cobertura por template/validação; não fechado por decreto).
- **Limitações:** IBGE 1:250k mais grosseira que o mapa 30 m; substituto não é IBGE; comparação mede composição temática, não acurácia; apenas 2 templates locais; nenhum raster/produto/IBGE alterado.

**Verificação:** `python -m pytest tests/test_allometric_sensitivity.py tests/test_r24_divergence.py -q --disable-warnings` → **5 passed**; preservados `produto_c_*`, `r24_*`, rasters IBGE/MapBiomas, brutos AFEX/Maracá, `registry.json` (`99d8ce3c…`, 0 champion).
