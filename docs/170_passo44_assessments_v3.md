# 170 — Passo 44: refresh dos assessores de portão v3 (D-T65)

**Data:** 2026-12-18 · **Base:** commit `864505f` · **Natureza:** assessments v3 com status mantido e evidências novas (CI, dataset card, preflight, índice de docs); nenhum portão completo para MRV; decisão D-T65 em `docs/135 §20` antes do código.

---

## 1. Implementação

- `src/biomass_model/assess_gates.py`: `validate_status_transition(previous, current, new_evidence, justification)` — status igual é permitido com nota; mudança de status exige evidência nova com `sha256` válido e justificativa (fail-closed).
- `tools/build_gate_assessments.py --version 3`: gera `g0/g1/g3/g4/g5/g7_assessment_v3.json` (não sobrescreve v1/v2) com as evidências novas (Passos 40–43) e `g6_assessment_v3.json` derivado de `g6_assessment_v1.json`; `tools/build_g6_assessment.py` não é alterado.
- Evidências novas citadas com SHA-256 em cada assessment v3: `tools/ci_local.py`, `src/biomass_model/ci_policy.py`, `tests/test_ci_local.py`, `data/reference/dataset_card_ready_r04_v3_v1.json` (`ef8d18f4…`), `data/reference/validation/coords_preflight_v1.json` (`6ad43c56…`).
- Índice de docs citado nos assessments: `docs/169_docs_index_consolidation.md` (`b8b1a0241caf6c38aeeceeda0a660a5ed172ed3b8595e2042cf7e9dca78d0c6d`).
- **Status mantidos:** G0 parcial, G1 fechado_com_excecoes, G3 parcial, G4 parcial, G5 fechado_com_excecoes, G6 fechado_com_excecoes_conhecidas, G7 parcial; G2 segue `blocked` em `g2_acceptance_current_v1.json` (`c07a49e1…`); nenhum portão fecha para MRV; 0 champion.

## 2. Arquivos v3 versionados

| Assessment | bytes | SHA-256 |
|---|---:|---|
| `g0_assessment_v3.json` | 4.529 | `5b49e03fbf720e361bbef967e8038704585b1196dd6ede41f26ada497e65e6a6` |
| `g1_assessment_v3.json` | 4.068 | `ad13b34d70d54d7b198fe5478248112907787006db747c763d137ce51389a962` |
| `g3_assessment_v3.json` | 3.520 | `5dccb62d3f933d8f317878adac8b57b74c3009b48e107c2556618ba175ce0163` |
| `g4_assessment_v3.json` | 3.988 | `32eb3301300e91e34d4d80c2a51a2ea23e0bd244b55f9822a852eae1b7016243` |
| `g5_assessment_v3.json` | 4.171 | `a635382b8627deb5eee5d7ede0a631786ddd952be55c3b0c15b2355aff5ebb41` |
| `g6_assessment_v3.json` | 7.136 | `9e1ebdd325b1d129b322b8a8c51243a8206e59ab5c45ed49aa389091f7ec879c` |
| `g7_assessment_v3.json` | 4.769 | `8a184ce6188b3feee086e42853743ebd9f272c0e6e73aab1fe0f6e2dfda4df2f` |

## 3. Testes e limitações

- `tests/test_gate_assessments.py`: agregação/negativos existentes + transições: mudança de status sem evidência nova/justificativa → `ValueError`; com evidência nova+sha256 e justificativa → aceita; status reais das v3 iguais aos anteriores (sem fechamento por decreto); evidence nova presente em todos os 7.
- G7 assessment v3 recebe nota do índice mestre v2 + G7 v5 no Passo 46 (permanece parcial); nenhuma promoção/aceite; nenhum dado histórico alterado.
