# 175 — Passo 48: triagem documental das decisões P pendentes (D-T68)

**Data:** 2026-12-18 · **Base:** commit `d1c6d05` · **Natureza:** triagem read-only; `open_decisions_v1.json` preservado (`50ed89b1…`); decisão D-T68 em `docs/135 §21` antes do código.

---

## 1. Implementação

- `src/biomass_model/decision_triage.py` + `tools/triage_open_decisions.py` classificam as 63 decisões de `open_decisions_v1.json` em:
  - **(a) documental (14):** `D-T12 (R-16)`, `D-T18`, `D-T39`, `D-T40`, `D-T41`, `D-T43`, `D-T46`, `D-T49`, `D-T51`, `D-T52`, `D-T59`, `D-T65`, `D-T66`, `D-T67` — fechadas como `closed_documented` com `closed_by="D-T68 (Passo 48) triagem documental"` + `evidence_path` + `evidence_sha256` verificável.
  - **(b) científica (10):** exige escolha do dono (inclui `D-T17`, `D-T14` R-08, `D-T25`, `D-T26`, `D-T56`, `D-T58`, `D-T48` etc.) — permanecem pendentes com dono/prazo.
  - **(c) externa (40):** depende de dado/prazo (M1, licenças, retreino M4, `D-T7-passo*`) — permanecem pendentes com dono/prazo.
  - Item externo novo `CVE-SCAN` (D-T73/D-T53 do Passo 53) adicionado como classe (c) pendente.
- Validador fail-closed: fechar classe científica/externa → falha; fechar sem `evidence_sha256`/`closed_by` → falha; evidência divergente/contagem errada/D-T17 fechado → falha.

## 2. Resultado versionado

- **Comando:** `python tools/triage_open_decisions.py --date 2026-12-18` → `data/reference/validation/open_decisions_v2.json` (`sha256=4e32231173976ea49ba06d8c50dbaae29e78b77dc0a1d2ec76226207b7620f05`, 58.421 B).
- **Contagens:** 64 itens = 63 de v1 + 1 externo (CVE-SCAN); documental 14 (14 fechadas, 0 pendentes); científica 10 pendentes; externa 40 pendentes (39 v1 + CVE-SCAN); `pending_total=50 < 63` (v1); `closed_count=14`; `d_t17_closed=false`; `gate_status_changed=false`.
- **Preservados:** `open_decisions_v1.json` `50ed89b1…`; `G2 blocked`; `D-T17` pendente científico; R-10/R-17/R-18/R-19 mantidos no backlog com motivo; 0 champion.

## 3. Testes

- `tests/test_open_decisions_v2.py` (2 passed): v2 atual válido e com menos pendências que v1; `D-T17`/externos não fechados; CVE-SCAN externo pendente; fixture fechando `D-T17` (classe científica) → falha; fechando documental sem `evidence_sha256` → falha; evidência adulterada → falha; contagem divergente → falha.
- Nenhum portão/status/aceite alterado; nenhum dado histórico tocado.
