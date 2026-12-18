# 174 — Passo 47 (contingente, bloqueado) e encerramento do lote 40–47

**Data:** 2026-12-18 · **Base:** commit `864505f` · **Natureza:** registro de bloqueio externo; nada executado/simulado; nenhum G2 final/aceite/retreino/promoção; decisão D-T7-passo47 em `docs/135 §20`.

---

## 1. Passo 47 — BLOQUEADO por M1

- **Estado:** **BLOQUEADO** — nenhuma coordenada/dado real pós-2017 chegou; o pré-validador do Passo 42 não foi executado sobre dado real (apenas fixture versionada `coords_preflight_v1.json` com `ready_for_intake=false`). `r06_status_v1.json` (`27551cee…`) segue `blocked_waiting_real_data`; `g2_acceptance_current_v1.json` (`c07a49e1…`) segue blocked (`n_eligible=0`, 0/30 por bioma, `temporal_not_evaluated`).
- **Donos/prazos:** `ciencia/dados` (M1) e `ciencia/modelagem` (M2/M3); prazos 2027-01-31 (I22, I20, I19, I23) e 2027-02-10 (I07, I10, I16, I17, I18, I21).
- **Nada executado/simulado:** sem intake real/ledger v3/v4 (v2 `ef507376…` preservado); sem LOSO real/`ceos-check` com `map_year≠None`; sem `g2_final_v1.json`; sem aceite R-13/R-09; sem `d_t7_acceptance_v1`; sem retreino `*_v2`/challengers; sem promoção; `registry.json` (`99d8ce3c…`) 11 challengers/0 champion.
- **Checklist quando M1 chegar:** rodar `python tools/coords_preflight.py --input <lote_real.json> --real-data-confirmed --date <data>` e exigir `ready_for_intake=true` (sem `--fixture`); então `tools/r06_intake.py --ledger-v3` real com `--real-data-confirmed` → ledger v3/v4 sem sobrescrever v2 `ef507376…`; checklist + SHA-256 + `tree_source_v1` quando tree-level; atualizar `r06_status_v1` + pacotes `follow_up` apenas com resposta real (`response_hash` verdadeiro, nunca simulado); LOSO real + `ceos-check` com `map_year≠None` → `g2_acceptance_runner_v1`; se D-T25 satisfeito (≥30 pós-2017 por bioma/estrato, coords ≤30 m, área ≥0,25 ha, H/WD, sem I08, `used_for_fit=false`) → `g2_final_v1.json` `closed=true`; então M3 R-13/R-09 pelo protocolo `dbbf022a…`/dossiê `f7c3562c…`; M4 decisão `d_t7_acceptance_v1`; M5 retreino com CSVs congelados, lock/record_hash G5, CI do Passo 40 rodando, sem promoção automática; promoção exige G2 final + gate R-02. R-17 só após M2.
- **Se o dado não chegar:** manter bloqueio com dono/prazos; nada é simulado; prazos vigentes.

## 2. Encerramento do lote 40–47

- Decisões D-T61–D-T67 e D-T7-passo40..47 em `docs/135 §20` antes do código; docs/166–174 publicados; backlog mantido com motivo (R-10/R-17/R-18/R-19); G0/G3/G4/G7 parciais; G1/G5 fechados com exceções; G6 fechado com exceções conhecidas; G2 blocked; D-T17 ativo; 0 champion; nenhum artefato histórico/bundle/registry/tabela/raster/bruto alterado.
