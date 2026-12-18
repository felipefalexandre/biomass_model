# 190 — Passo 62: pacote de especificação de dados M1 para o provedor (D-T81)

**Data:** 2026-12-18 · **Base:** commit `9039626` · **Natureza:** pacote draft somente leitura; nenhum contato disparado/follow_up alterado; decisão D-T81 em `docs/135 §22`.

---

## 1. Implementação e resultado

- `src/biomass_model/m1_request_packet.py` + `tools/build_m1_request_packet.py` → `data/reference/validation/m1_data_request_packet_v1.json` (`sha256=545a972e1d1ecafda97f9daa9a5d430a05619d185221be420ae385ccdf17447b`, 7.101 B).
- **Conteúdo:** `sent=false`, `sent_at=null`, `request_status=draft_not_sent`, `follow_up_status=not_sent`, `no_contact_triggered=true`, `g2_closed=false`; campos obrigatórios (`record_id/parcel_id`, `lat`, `lon`, `crs`, `area_ha >=0,25`, `year >=2018`, `height_m >0`, `wd_g_cm3 >0`) e opcionais; formatos `csv/json/geojson/gpkg`; faixa Amazônia Legal lat `[-18,5, 5,5]`, lon `[-74,5, -43,0]` (D-T63); mínimo ≥30 por bioma/estrato (`Amazônia`, `Cerrado`) com critérios D-T25; checklist `real_data_confirmed`; prazos 2027-01-31/2027-02-10; pós-recebimento preflight → drill → intake real/ledger v3/v4 sem sobrescrever `ef507376…` → LOSO/ceos-check → G2 final se D-T25 → R-13/R-09/M4/M5.
- **Fontes citadas por hash:** preflight `6ad43c56…`, environment lock `374e369f…`, D-T25/G2 `c07a49e1…`, decisiones `docs/135` (D-T25/D-T63/D-T70), ledger v2 `ef507376…`, drill, `r06_contact_packets_v2.json` `eba6db5d…`.
- **Pacotes R-06 intocados:** `r06_contact_packets_v2.json` `eba6db5d…` byte-idêntico; todos os `follow_up.status=not_sent`/`sent_at=null`; nenhum contato disparado.
- **Testes:** `tests/test_m1_request_packet.py` (2 passed): pacote atual válido, cita preflight/lock/D-T25 por hash, g2_closed=false, pacotes/follow_up intactos; fixture `sent_at` preenchido → falha; campo obrigatório ausente → falha; `g2_closed=true` → falha; hash de fonte divergente → falha.
- **Limitações:** não substitui licença/contrato do provedor; G2 blocked; D-T17 ativo; 0 champion.
