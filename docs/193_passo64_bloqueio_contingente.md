# 193 — Passo 64 (contingente, bloqueado) e encerramento do lote 56–64

**Data:** 2026-12-18 · **Base:** commit `9039626` · **Natureza:** registro de bloqueio externo; nada executado/simulado; nenhum G2 final/aceite/retreino/promoção; decisão D-T7-passo64 em `docs/135 §22`.

---

## 1. Passo 64 — BLOQUEADO por M1

- **Estado:** **BLOQUEADO** — nenhuma coordenada/dado real pós-2017 chegou; `r06_status_v1.json` (`27551cee…`) segue `blocked_waiting_real_data`; `g2_acceptance_current_v1.json` (`c07a49e1…`) blocked (`n_eligible=0`, 0/30 por bioma, `temporal_not_evaluated`); `registry.json` (`99d8ce3c…`) 11 challengers/0 champion.
- **Donos/prazos:** `ciencia/dados` (M1) e `ciencia/modelagem` (M2/M3); prazos 2027-01-31 (I22, I20, I19, I23) e 2027-02-10 (I07, I10, I16, I17, I18, I21).
- **Nada executado/simulado:** sem intake real/ledger v3/v4 (v2 `ef507376…` preservado); sem LOSO real/`ceos-check` com `map_year≠None`; sem `g2_final_v1.json`; sem aceite R-13/R-09; sem `d_t7_acceptance_v1`; sem retreino `*_v2`/challengers; sem promoção. O pacote M1 (`docs/190`) é draft não enviado e todos os `follow_up` de `r06_contact_packets_v2.json` (`eba6db5d…`) seguem `not_sent`.
- **Checklist quando M1 chegar:** seguir o pacote `m1_data_request_packet_v1.json` (formato/faixa/campos/prazos) → `python tools/coords_preflight.py --input <lote_real.json> --real-data-confirmed --date <data>` exigindo `ready_for_intake=true` (sem `--fixture`); replicar o caminho do drill (`docs/177`) com dado real: `tools/r06_intake.py --ledger-v3` real com `--real-data-confirmed` → ledger v3/v4 sem sobrescrever v2 `ef507376…`; checklist + SHA-256 + `tree_source_v1` quando tree-level; atualizar `r06_status_v1` + pacotes only com resposta real (`response_hash` verdadeiro, nunca simulado); LOSO real + `ceos-check` com `map_year≠None` → `g2_acceptance_runner_v1`; se D-T25 satisfeito (≥30 pós-2017 por bioma/estrato, coords ≤30 m, área ≥0,25 ha, H/WD, sem I08, `used_for_fit=false`) → `g2_final_v1.json` `closed=true`; então M3 R-13/R-09 pelo protocolo `dbbf022a…`/dossiê `f7c3562c…`; M4 decisão `d_t7_acceptance_v1`; M5 retreino com CSVs congelados, lock/record_hash G5, CI local + health check rodando, sem promoção automática; promoção exige G2 final + gate R-02; R-17 só após M2.
- **Se o dado não chegar:** manter bloqueio com dono/prazos; nada é simulado; prazos vigentes.

## 2. Encerramento do lote 56–64

- Decisões D-T75–D-T82 e D-T7-passo56..64 registradas em `docs/135 §22` antes do código; docs/184–193 publicados; rebuild drill e cobertura com limitações declaradas honestamente; R-18/R-19 seguem bloqueados; health check + runbook v2; snapshots v1/v2; model card experimental v2; pacote M1 draft sem envio; índice mestre v4 + G7 v7 pós-commit idempotente; G7 permanece parcial.
- Backlog mantido com motivo: R-10 (não lenhoso — fonte externa + decisão), R-17 (só após M2), R-18/R-19 (pilotos somente com gates do `backlog_feasibility_v2.json` + decisão do dono; D-T77 só mede viabilidade), CVE-SCAN (externo; rede/decisão).
- Nenhum champion; nenhum artefato histórico/bundle/registry/tabela/raster/bruto alterado; G0/G3/G4/G7 parciais; G1/G5 fechados com exceções; G6 fechado com exceções conhecidas; G2 blocked; D-T17 ativo.
