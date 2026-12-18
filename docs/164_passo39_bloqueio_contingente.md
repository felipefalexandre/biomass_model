# 164 — Passo 39 (contingente, bloqueado) e encerramento do lote 33–39

**Data:** 2026-12-18 · **Base:** commit `d718cde` · **Natureza:** registro de bloqueio externo; nada executado/simulado; nenhum G2 final/aceite/retreino/promoção; decisão D-T7-passo39 em `docs/135 §19`.

---

## 1. Passo 39 — BLOQUEADO por M1

- **Estado:** **BLOQUEADO** — nenhuma coordenada/dado real pós-2017 chegou (último retry `ffa16629…` com `new_coordinates_or_eligible_data=false`; `r06_status_v1.json` `27551cee…` `blocked_waiting_real_data`).
- **Dono/prazos:** `ciencia/dados` (M1) e `ciencia/modelagem` (M2/M3); prazos do ledger v2 `ef507376…`: 2027-01-31 (I22,I20,I19,I23) e 2027-02-10 (I07,I10,I16,I17,I18,I21).
- **Nada executado/simulado:** sem intake real/ledger v3/v4; sem LOSO real/ceos-check com `map_year≠None`; sem `g2_final_v1.json`; sem aceite R-13/R-09; sem `d_t7_acceptance_v1`; sem retreino `*_v2`/challengers; sem promoção. `g2_acceptance_current_v1.json` (`c07a49e1…`) segue `blocked` (`n_eligible=0`, 0/30 por bioma, `temporal_not_evaluated`); registry `99d8ce3c…` (11 challengers, 0 champion).
- **Checklist quando M1 chegar:** `python tools/r06_intake.py --source-id <Ixx> --observations <csv> --checklist <csv> --raw <bruto> --map-year <ano> [--tree-metadata <json>] --ledger-v2 data/reference/validation/r06_block_ledger_v2.json --ledger-v3 <nova_versao> --real-data-confirmed` (sem `--dry-run`; `real_data_confirmed=true` só com dados reais) → ledger v3/v4 sem sobrescrever v2 `ef507376…`; checklist+SHA-256+`tree_source_v1` quando tree-level; LOSO real + `ceos-check` (`map_year≠None`) → `python tools/run_g2_acceptance.py` com dados reais; se D-T25 satisfeito (≥30 pós-2017 por bioma/estrato, coords ≤30 m, área ≥0,25 ha, H/WD, sem I08, não usados no ajuste) → `g2_final_v1.json` `closed=true`; então M3 R-13/R-09 pelo protocolo `dbbf022a…`/dossiê `f7c3562c…`, M4 decisão `d_t7_acceptance_v1`, M5 retreino `*_v2` (30 CSVs congelados; lock/record_hash G5; sem promoção automática; R-17 só após M2; promoção exige G2 final + gate R-02).
- Mantido o bloqueio com dono/prazos; nada é simulado.

## 2. Encerramento do lote 33–39

- Decisões D-T55–D-T60 e D-T7-passo33..39 registradas em `docs/135 §19` antes do código correspondente; IDs/seções únicos.
- Docs: `docs/159` (Passo 33), `docs/160` (Passos 34–35), `docs/161` (Passo 36), `docs/162` (Passo 37 — índice mestre/G7 v4), `docs/163` (Passo 38), `docs/164` (Passo 39 bloqueado), `docs/165` (verificação do lote/baseline).
- Backlog mantido com motivo (não executado): R-10 (não lenhoso — fonte externa + decisão), R-17 (só após M2), R-18/R-19 (pilotos apenas com gates do `backlog_feasibility_v1.json` e decisão do dono).
- Nenhum champion; nenhum artefato histórico/bundle/registry/tabela/raster/mapa/bruto alterado; `data/` rastreado limpo após commit; G7 permanece parcial.
