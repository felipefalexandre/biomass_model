# 188 — Passo 60: higiene de snapshots históricos do índice mestre (D-T79)

**Data:** 2026-12-18 · **Base:** commit `9039626` · **Natureza:** mapa de snapshots históricos sem regravar versionados; guarda de cobertura atualizada; decisão D-T79 em `docs/135 §22`.

---

## 1. Implementação e resultado

- `src/biomass_model/master_snapshots.py` + `tools/build_master_snapshots.py` → `data/reference/validation/master_traceability_snapshots_v1.json` (`sha256=c7d9d131f2a059d0dda855b0884b4b33b0321c87d3e841ef3629c974bb86a111`, 1.849 B):
  - `master_traceability_index_v1.json` (`3a558061…`) e `master_traceability_index_v2.json` (`f4a7e0a0…`) marcados `historical_not_reverified`, com `superseded_by=master_traceability_index_v3.json`, hashes e motivo (fontes evoluíram; snapshots não regravados/não reverificados);
  - `master_traceability_index_v3.json` (`6e178a20…`) marcado `current` (current único; `superseded_by=null`).
- **Nenhum versionado regravado:** v1/v2/v3 preservados byte-idênticos; o mapa v1 é novo artefato (e v2 no Passo 63, com v4 current e v1–v3 historical).
- **Guarda 33c atualizada:** `check_traceability_coverage` aceita explicitamente JSON declarado como histórico no mapa de snapshots e falha apenas para JSON não indexado no G7 e não declarado histórico; teste fixture: `old_v1.json` declarado histórico passa, `novo_v1.json` fora de ambos → falha; removido o novo → passa.
- **Testes:** `tests/test_master_snapshots.py` (2 passed): v1/v2 reconhecidos históricos, v3 current, hashes conferem, v1/v2 não regravados, cobertura atual verde; fixture valida a regra "indexado ou declarado histórico".
- **Limitações:** snapshots históricos não são reverificados; índice mestre atual é v3 enquanto v4 não é gerado (Passo 63); G7 parcial; G2 blocked; 0 champion.
