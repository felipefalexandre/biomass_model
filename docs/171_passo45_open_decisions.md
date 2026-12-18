# 171 — Passo 45: revisão de decisões abertas, tickets e backlog (D-T66)

**Data:** 2026-12-18 · **Base:** commit `864505f` · **Natureza:** varredura read-only de `docs/135`, `docs/130`, `backlog_feasibility_v1.json` e assessments; nenhum item é fechado por decreto; decisão D-T66 em `docs/135 §20` antes do código.

---

## 1. Implementação

- `src/biomass_model/open_decisions.py`: `build_open_decisions` lê `docs/135` (tabelas D-T), `docs/130` (itens R), `backlog_feasibility_v1.json` e `g5/g1/g6_assessment_v1.json` (exceções/tickets). `validate_open_decisions` falha se qualquer item não tiver dono/próximo passo ou se um ticket citado não existir no artefato de origem (fail-closed).
- `tools/open_decisions_review.py`: gera `data/reference/validation/open_decisions_v1.json` (`sha256=50ed89b1e48a00536aba448ac734a7d3138b43d47834d62968b12b3a9352b5cc`, 54.844 bytes; 63 decisões P pendentes, 11 itens R, 3 tickets, 4 itens de backlog).

## 2. Conteúdo do relatório

- **Decisões P com follow-up pendente:** itens extraídos de `docs/135` (D-T7-passo*, D-T17, D-T22, D-T25, D-T67 etc.) com dono e próximo passo; status honesto de bloqueio/adiamento; nenhum fechamento por decreto.
- **Tickets abertos:** `G5-JOBLIB-BLOB-NAO-DETERMINISTICO` (dono `engenharia/QA`, política D-T50), `G6-TABLE-READY-FAIXA` e `G6-TABLE-READY-DOMINIO` (dono `ciencia/dados`, `ready.csv` intocado) — todos citados com artefato de origem verificado.
- **Itens R sem dono/prazo declarado em `docs/130`:** `R-10`, `R-17`, `R-18`, `R-19`, `R-06`, `R-13/R-09`, `R-16`, `R-24` — recebem dono indicado no backlog/assessments e próximo passo, sem reabrir/executar; R-10/R-17/R-18/R-19 permanecem no backlog com motivo (R-10 fonte externa+decisão; R-17 só após M2; R-18/R-19 pilotos só com gates e decisão do dono).
- **D-T17:** ativo, dono `ciencia/modelagem`, próximo passo = aguardar M2/R-06 e validação independente; sem correção não validada.
- **Bloqueios M1–M5:** M1–M3 bloqueados, M4–M5 não iniciados; prazos 2027-01-31/2027-02-10; nenhum `g2_closed=true`; 0 champion.

## 3. Testes

- `tests/test_open_decisions.py`: relatório atual válido; fixture com item sem dono → `ValueError`/falha; ticket citado inexistente → falha; ticket real encontrado nos assessments; R-10/R-17/R-18/R-19 presentes com motivo.
- Nenhum ledger/registry/dado alterado; nenhum piloto/treino/promoção.
