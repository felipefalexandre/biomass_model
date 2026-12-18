# 163 — Passo 38: runbook operacional de retomada (D-T60)

**Data:** 2026-12-18 · **Base:** commit `d718cde` · **Natureza:** runbook versionado + mini-verificador de hashes; decisão D-T60 registrada em `docs/135 §19` antes do código; nada histórico alterado.

---

## 1. Implementação

- `src/biomass_model/runbook.py` (`build_operational_runbook`, `verify_runbook`) + `tools/build_runbook.py` (`--verify` confere todos os `key_artifacts` e falha se hash mudou/arquivo ausente) + teste `tests/test_operational_runbook.py` (3 testes: runbook atual íntegro; fixture com hash adulterado/arquivo ausente falha; fixture mínima gera comandos/proibições/hashes).
- **Comando:** `python tools/build_runbook.py --date 2026-12-18` → `data/reference/validation/operational_runbook_v1.json` (`sha256=3e51c4f165bdf80e9c1f9e9945b0b8893ae61f136c57a74871ae044d35473345`, 13.361 bytes; 24 artefatos-chave com SHA-256 calculado).
- `python tools/build_runbook.py --verify` → `status=ok`, `n_issues=0`, 24 key artifacts conferidos.

## 2. Conteúdo do runbook

- **Estado:** gates G0 `parcial`, G1 `fechado_com_excecoes`, G2 `blocked`, G3 `parcial`, G4 `parcial`, G5 `fechado_com_excecoes`, G6 `fechado_com_excecoes_conhecidas`, G7 `parcial`; registry `99d8ce3c…` 11 challengers/0 champion; R-06 `blocked_waiting_real_data`; `g2_closed=false`; marcos M1–M3 bloqueados/M4–M5 não iniciados; prazos 2027-01-31 (I22,I20,I19,I23) e 2027-02-10 (I07,I10,I16,I17,I18,I21).
- **Comandos condicionados a estado:** retry read-only **somente em data nova** (D-T47); status **somente em mudança real ou pedido do dono** (D-T53); intake real com `--ledger-v3` e `--real-data-confirmed` **somente com dados reais** → LOSO/runner G2; dossiê R-13/R-09 após M2; lock/drill (D-T50); assessments/índice mestre (D-T51/D-T52/D-T59); auditoria G7 pós-commit; `--verify` do runbook; suíte e guardas de processo.
- **Proibições explícitas:** nunca `g2_closed=true` sem dado real; nunca retreinar sem `d_t7_acceptance_v1` assinado (M4); nunca promover sem G2 final + gate R-02 + decisão explícita; nunca simular acesso/login/coordenadas ou preencher resposta de pacote; nunca sobrescrever artefatos/ledgers/índices/docs versionados; nunca alterar `data/` histórico, registry, bundles, tabelas, rasters, mapas ou brutos; nenhum champion/MRV sem G2/G3/G4.
- **Marcos M1–M5 e prazos** incluídos no estado; ordem M1→M5.
- `HANDOFF.md` aponta para o runbook (`operational_runbook_v1.json`) como ponto de retomada.

## 3. Verificação

- `python -m pytest tests/test_operational_runbook.py -q --disable-warnings` → **3 passed**.
- `python tools/build_runbook.py --verify` → `status=ok`, 0 issues.
- G7 v4 (Passo 37, gerado depois) inclui o runbook nos artefatos cobertos; nenhum dado histórico alterado; 0 champion.
