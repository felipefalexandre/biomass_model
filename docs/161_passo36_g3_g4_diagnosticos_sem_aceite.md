# 161 — Passo 36: diagnósticos G3/G4 sem aceite (D-T58)

**Data:** 2026-12-18 · **Base:** commit `d718cde` · **Natureza:** diagnóstico read-only de G3/G4; **nenhum número de aceitação**, nenhum dado/rastro alterado; D-T17 permanece ativo; D-T58 registrada em `docs/135 §19` antes do código.

---

## 1. Implementação e execução

- `src/biomass_model/g3_g4_diagnostics.py` (funções puras `aoa_rows`, `ic_by_agb_bin`, `unsupported_class_rows`, `agb_bin_labels`) + `tools/g3_g4_diagnostics.py` + teste `tests/test_g3_g4_diagnostics.py` (3 passed: AOA fora → flag `aoa_extrapolacao`/motivo; IC fora 85–95 → flag `cobertura_fora_85_95`/motivo; classe sem suporte/sem observação → flag/motivo).
- Comando: `python tools/g3_g4_diagnostics.py --date 2026-12-18` → `data/reference/validation/g3_g4_diagnostics_v1.json` (`sha256=5dbc7c0455dc8c09bb5daeb08f43f95bd75e2f10477d2386b8815cf0a8593c64`, 34.116 bytes). Leitura de `ready_r04_v3.csv` + `produto_c_...v2_ibge_fitofisionomia.json` (`2afde345…`) + `r24_ibge_par2018_map42_v1.json` (`fbfc05f7…`); OOF/AOA/conformal recomputados read-only (RF 60 árvores, seed 42, 5 folds espaciais; mesmo método do `r09_conformal_aoa_v1.json`).
- `no_acceptance_number=true`, `d_t17_active=true`.

## 2. Resultados

### 2.1 AOA estratificada em OOF real (n=599)

- **Geral:** cobertura AOA **0,811** (486 dentro/113 fora); erro médio absoluto dentro **46,34** Mg/ha vs fora **62,98** Mg/ha (razão 1,359) — replicando `r09_conformal_aoa_v1` (`2a49309c…`).
- **Por faixa de AGB:** `<20` (n=264) cobertura 0,826 / flag `erro_fora_maior`; `20–50` (n=149) cobertura 0,792 / `erro_fora_maior`; `50–100` (n=81) 0,778; `100–150` (n=47) 0,936; `>=150` (n=58) 0,741. Por bioma/classe no JSON (linhas com `flags`/`reason`; AOA sinaliza extrapolação no espaço de features e não valida acurácia).
- **IC por faixa de AGB (cv_plus; nominal 0,90; sem propor correção):** `<20` n=264 cobertura 0,966 / largura 231,3; `20–50` n=149 0,966 / 229,6; `50–100` n=81 1,000 / 221,9; `100–150` n=47 1,000 / 216,6; **`>=150` n=58 cobertura 0,224 / largura 205,6** (cross_conformal ≥150 cobertura 0,224 / largura 202,9). Todas as faixas fora de 85–95% (`cobertura_fora_85_95`); **confirma/dimensiona D-T17** (subcobertura severa em biomassa alta e largura ~200 Mg/ha); **nenhuma proporção de correção** é proposta; IC não inclui erro de referência/alometria.

### 2.2 Classes sem suporte / sem observação

- **Template 5 km (Produto C v2):** classes sem suporte com área >0 (flag `sem_calculo_sem_suporte`): **21 Mosaico de usos 89,01 ha; 39 Soja 386,19 ha; 41 Outras Lavouras Temporárias 324,00 ha** (total 799,20 ha sem cálculo; R-11). Demais 16 classes listadas com área 0 no template (flag `sem_area_no_template`).
- **Template map42:** apenas classe 3/IBGE 1; nenhuma classe sem suporte com área >0 (tabela vazia; nota registrada).
- **13 classes sem observação no treino:** 5, 7, 20, 35, 40, 46, 47, 48, 49, 50, 62, 77, 84 (lista com label/área nos templates/flag `sem_observacao_e_sem_calculo`); **área relevante por bioma não está disponível localmente** (apenas 2 templates de Paragominas) — registrado como limitação, sem inventar área biome-wide.

## 3. Assessments v2 (notas de resultado; v1 preservados)

- `g3_assessment_v1.json` (`cc2354ff…`) e `g4_assessment_v1.json` (`fa6ef959…`) **não foram alterados**; novas versões `g3_assessment_v2.json` (`107daa3a60d08a45deebfa2e1791a717ffc612e4da68ddfc022050069ce80666`, 2.855 B) e `g4_assessment_v2.json` (`fe2abd2f3ae0b5d2e216bce632eb7a5080344a575ebd6d5c0e5f9c3538cd74be`, 3.323 B) recebem `result_note` (D-T58/relatório `5dbc7c04…`) e evidência adicional; **status inalterado: parcial** (D-T17 ativo para G3; cobertura/classes/AOA para G4). `G7 v4` incorpora as v2.

**Verificação:** `python -m pytest tests/test_g3_g4_diagnostics.py -q --disable-warnings` → **3 passed**; nenhum número de aceitação; nenhum dado/registry/raster alterado; 0 champion.
