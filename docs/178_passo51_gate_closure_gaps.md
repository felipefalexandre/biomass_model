# 178 — Passo 51: gap analysis de fechamento por portão (D-T71)

**Data:** 2026-12-18 · **Base:** commit `d1c6d05` · **Natureza:** plano read-only; nenhum status alterado; assessments v3 intocados; decisão D-T71 em `docs/135 §21`.

---

## 1. Implementação e resultado

- `src/biomass_model/gate_gaps.py` + `tools/gate_closure_gaps.py` → `data/reference/validation/gate_closure_gaps_v1.json` (`sha256=7fbf3a212c69c3ffdda7268536b7b4821e11f01638eb56b36a34565ce20b55c2`, 15.923 B; 8 gaps para 5 portões; `status_changes=[]`, `statuses_applied=false`).
- **G0 (parcial):** falta nova versão de model cards não experimentais compatível com G2/G3/G4 (dono dono do produto + ciência; dependência G2/G3/G4/M5; prazo 2027-01-31); evidência bloqueadora `model_card_reissue_v2.json`.
- **G2 (blocked):** falta M1 com ≥30 parcelas independentes/estrato (coords ≤30 m ou ≥4 casas, área ≥0,25 ha, H/WD ou tree_source_v1, ano ≥2018, sem I08, `used_for_fit=false`) e LOSO real + ceos-check com `map_year≠None` → `g2_final_v1.json` `closed=true` (donos ciência/dados e ciência/modelagem; prazos 2027-01-31/2027-02-10); evidências bloqueadoras `g2_acceptance_current_v1.json` (`c07a49e1…`) e `r06_status_v1.json` (`27551cee…`).
- **G3 (parcial):** falta D-T17 resolvido (cobertura IC90 85–95% inclusive ≥150 Mg/ha em sítios independentes) e dossiê R-13/R-09 com aceite M3 (dono ciência/modelagem; dependência M2/M3; prazo 2027-01-31); evidências `g3_g4_diagnostics_v1.json` (`5dbc7c04…`) e `r13_r09_dossier_v1.json` (`f7c3562c…`).
- **G4 (parcial):** falta AOA com taxas de erro calibradas em validação independente e decisão documentada para classes sem suporte (13 sem observação; 3 com área nos templates); dono geoespacial + ciência/modelagem; evidências `g3_g4_diagnostics_v1.json` e `r24_divergence_v1.json` (`fc7f2652…`).
- **G7 (parcial):** falta G2 final fechado + auditoria externa independente; índice/auditoria G7 v6 cobrindo tudo; dono QA + ciência; dependência M1/M2 + auditoria externa; evidência bloqueadora `g7_traceability_index_v5.json` (`ce2873ae…`).
- **G1/G5/G6 (manutenção):** `fechado_com_excecoes`/`fechado_com_excecoes`/`fechado_com_excecoes_conhecidas` mantidos com exceções e tickets (`G5-JOBLIB-BLOB-NAO-DETERMINISTICO`, `G6-TABLE-READY-FAIXA`, `G6-TABLE-READY-DOMINIO`), donos `ciencia/dados + QA`; qualquer anomalia não classificada/sem dono reabre para parcial.
- **Nenhum portão completo para MRV; G2 blocked; D-T17 ativo; 0 champion.**

## 2. Testes

- `tests/test_gate_closure_gaps.py` (2 passed): relatório atual válido, `status_changes=[]`, `statuses_applied=false`, assessments v3 hashes conferem; fixture sem critério objetivo → falha; gap sem dono → falha; `new_status_proposed` sem `evidence_required` → falha; hash da evidência bloqueadora divergente → falha; `statuses_applied=true` → falha.
- Nenhum assessment v3/artefato histórico alterado; nenhum `new_status` aplicado.
