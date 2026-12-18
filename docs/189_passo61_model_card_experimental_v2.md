# 189 — Passo 61: model card experimental v2 com limitações acumuladas (D-T80)

**Data:** 2026-12-18 · **Base:** commit `9039626` · **Natureza:** novo card (não sobrescreve cards anteriores); nenhum status de portão alterado; decisão D-T80 em `docs/135 §22`.

---

## 1. Implementação e resultado

- `src/biomass_model/model_card_v2.py` + `tools/build_model_card_v2.py` → `data/reference/model_card_experimental_v2.json` (`sha256=bbc28350a34a592b8b78fc22cc21eb7bd8949d3e72feaa874a51a7c518932efb`, 12.049 B; `schema_version=model_card_experimental_v2`): `experimental=true`, `champion=false`, `mrv_ready=false`, `product_mrv=false`, `g2_closed=false`, **sem `approved_by`**, 13 artefatos citados por SHA-256 e 9 limitações obrigatórias:
  - **R-16** `executado_com_limitacoes` (sensibilidade alométrica `7d3fb8ab…`; não é validação/acurácia; Chave 2014/3-var bloqueadas; IFN fora);
  - **R-24** parcial (divergência `fc7f2652…`; TV 5 km `divergence_high=True`; IBGE oficial, substituto fallback);
  - **D-T17** ativo (IC em biomassa alta; diagnóstico `5dbc7c04…`);
  - **G2** blocked (`c07a49e1…`, 0 elegível/0–30/temporal_not_evaluated);
  - **G4** parcial (799,20 ha sem suporte; 13 classes sem observação; Produto C v2 `2afde345…`);
  - **AOA** signal-only 0,811 (não é taxa de erro calibrada);
  - **G5-JOBLIB** `.joblib` não byte-reprodutível (drill v2 `1ef90134…`; ticket `G5-JOBLIB-BLOB-NAO-DETERMINISTICO`);
  - **DATASET** `ready_r04_v3` experimental (dataset card `ef8d18f4…`; CSV `29ed02f2…`; manifesto `b4ad7a34…`);
  - **G7** parcial (índice mestre v3 `6e178a20…`; G7 v6 `0f6a6f9c…`).
- **Usos proibidos:** MRV/REDD+, aceite G2/G3/G4 ou publicação como mapa validado, promoção sem G2 final + R-02 + decisão do dono, retreino sem `d_t7_acceptance_v1` assinado, GEDI/LiDAR como feature/prior.
- **Cards anteriores preservados:** `model_card_produto_c_paragominas_2018_v1/v2.json` e `model_card_reissue_v2.json` intocados.
- **Testes:** `tests/test_model_card_experimental_v2.py` (2 passed): card v2 atual válido com todas as limitações/hashes; fixture hash divergente → falha; `approved_by` → falha; `mrv_ready=true` → falha; hash de evidência de limitação divergente → falha.
- **Nenhum status de portão alterado** (G0/G3/G4/G7 parciais; G2 blocked; D-T17 ativo; 0 champion).
