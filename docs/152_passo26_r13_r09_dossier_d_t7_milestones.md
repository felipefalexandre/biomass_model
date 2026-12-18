# 152 — Passo 26: dossiê de aceite R-13/R-09 (D-T49) e matriz de marcos D-T7/R-17

**Data:** 2026-12-18 · **Base:** commit `270cf54` · **Natureza:** dossiê versionado (bloqueado, sem aceite) + matriz de marcos; nenhum número de aceitação produzido, nada assinado, nenhum retreino/promoção; `data/` histórico somente leitura.

**Decisões (`docs/135 §17`):** D-T49 (forma do dossiê de aceite R-13/R-09) e D-T7-passo26 (retreino bloqueado por marcos). Verificação: IDs e seções do lote únicos.

---

## 1. D-T49 — dossiê de aceite R-13/R-09

**Forma:** artefato versionado `r13_r09_dossier_v1.json` gerado por `src/biomass_model/validation/r13_r09_dossier.py` (`build_r13_r09_dossier`) + `tools/build_r13_r09_dossier.py`. O dossiê coleta, quando houver dados reais: (i) saída do `g2_acceptance_runner_v1` (`status=closed`, `g2_closed=true`, `real_data_confirmed=true`, `temporal_evaluated=true`, ≥30 elegíveis por bioma/estrato, sem falhas); (ii) métricas R-09 (cobertura IC90 85–95% por bioma/estrato com `n` ≥30 e largura média, métodos `cv_plus`/`grouped_conformal`, sítios independentes, holdout I08 excluído); (iii) validação R-13 do Produto C (estoque/IC em sítios independentes, `Σ densidade×área` conferindo, componentes D-T10 declarados `used`/`excluded`, `n` ≥30, sem I08); (iv) `d_t7_acceptance_v1` opcional. **Não assina nada nem produz número de aceitação** (`signed=false`, `acceptance_decision_taken=false`, `no_acceptance_number_produced=true`).

**Status:** sem dados reais → `blocked_without_real_data` com `pending_fields`; fixture completa → `ready_for_signoff` (apenas pronto para assinatura do dono, sem assinar); G2 fechado mas R-09/R-13 inválidos → `pending_requirements`. Gates no dossiê: `retrain_allowed=false`, `promotion_possible=false` sempre; `r17_reevaluation_allowed=true` somente com G2 pronto (M2); `d_t17_active=true`.

**Testes (`tests/test_r13_r09_dossier.py`, 3 passed):**
1. bloqueado sem dados reais: `status=blocked_without_real_data`, `signed=false`, `no_acceptance_number_produced=true`, pendências `g2_final_closed_real_data`, `g2_temporal_not_evaluated`, `r09_metrics_missing`, `r13_product_validation_missing`; input não mutado;
2. fixture completa (G2 closed/real confirmed + R-09 30/30 por bioma cobertura 0,90/0,88 + R-13 30 sítios `stock_sum_check_matches=true`/componentes D-T10/IC90 válido) → `ready_for_signoff`, `signed=false`, sem pendências, gates de retreino/promoção falsos, R-17 reavaliação liberada só após M2;
3. G2 fechado com R-09/R-13 inválidos → `pending_requirements` (cobertura fora 85–95%, n<30, soma não confere).

**Execução real (estado atual):** `python tools/build_r13_r09_dossier.py --date 2026-12-18` → `data/reference/validation/r13_r09_dossier_v1.json` (`sha256=f7c3562c2f0f4a119f89bebb83645cdca6371f7a9b9747ea38106dbbb968cfb2`, 3.970 bytes):

- `status=blocked_without_real_data`, `ready_for_signoff=false`, `signed=false`, `no_acceptance_number_produced=true`, `d_t17_active=true`.
- `checks`: `g2_ready=false`, `r09_ready=false`, `r13_ready=false`, `d_t7_acceptance_provided=false`, `acceptance_metrics_complete=false`.
- `pending_fields`: `g2_closed_false`, `g2_final_closed_real_data`, `g2_has_failures`, `g2_real_data_not_confirmed`, `g2_stratum_Amazônia_lt_30`, `g2_stratum_Cerrado_lt_30`, `g2_temporal_not_evaluated`, `r09_metrics_missing`, `r13_product_validation_missing`.
- Inputs por hash: `g2_acceptance_current_v1.json` (`c07a49e1…`, `n_eligible=0`), protocolo `r13_r09_acceptance_protocol_v1.json` (`dbbf022a…`), referências `r09_conformal_aoa_v1.json` (`2a49309c…`, OOF não é aceite), Produto C v2 (`2afde345…`), v1 (`66bb9d0d…`), `g2_loso_v1.json` (`5e4d68ff…`).
- **Nenhum número de aceitação foi produzido; D-T17 permanece ativo.**

---

## 2. Matriz de marcos D-T7 / R-17 (com datas)

| Marco | Descrição | Dono | Prazo / data | Critério de conclusão | Estado atual (2026-12-18) |
|---|---|---|---|---|---|
| **M1** | Fonte/coordenadas reais pós-2017 disponíveis (≥30 parcelas independentes por bioma/estrato, coords ≤30 m ou 4–6 casas, área ≥0,25 ha, H/WD, período compatível, sem I08) | `ciencia/dados` | 2027-01-31 / 2027-02-10 (prazos do ledger v2 `ef507376…`) | Dados baixados com SHA-256 e checklist CEOS (`ceos_source_checklist_v1`); entrada pelo Passo 27 (`tools/r06_intake.py`) | **BLOQUEADO** — sem coords/dados novos; retry `ffa16629…` sem mudança; pacotes de contato `496488dc…` (10 fontes, `data_acquired=false`) |
| **M2** | G2 final `closed` | `ciência/modelagem` | após M1 | `g2_acceptance_runner_v1` com `status=closed`, `g2_closed=true`, `real_data_confirmed=true`, temporal avaliado, ≥30 elegíveis por bioma/estrato, LOSO real, sem I08 | **BLOQUEADO** — `g2_acceptance_current_v1.json` (`c07a49e1…`) `blocked`, `n_eligible=0`, 0/30 por bioma, `temporal_not_evaluated` |
| **M3** | Aceite R-13/R-09 pelo protocolo D-T34 | `ciência/modelagem` | após M2 | Dossiê `r13_r09_dossier_v1.json` `ready_for_signoff` com R-09 IC90 85–95% por bioma/estrato em sítios independentes e R-13 estoque/IC Produto C com `Σ densidade×área` conferindo, componentes D-T10, n≥30, sem I08 | **BLOQUEADO** — dossiê `f7c3562c…` `blocked_without_real_data`; protocolo `dbbf022a…` `blocked_without_real_data`; D-T17 ativo |
| **M4** | Decisão do dono sobre `d_t7_acceptance_v1` | dono do produto + ciência | após M1–M3 | `d_t7_acceptance_v1` assinado com escopo/defeitos/prazo (não existe aceite hoje) | **NÃO INICIADO** — nenhum `d_t7_acceptance_v1` assinado; promoção já bloqueada por R-02/G2 |
| **M5** | Retreino `*_v2`/challengers (se aprovado em M4) | engenharia + ciência | após M4 | Novos challengers versionados (`*_v2`), 30 CSVs congelados preservados, registry atualizado como challenger; promoção continua exigindo G2 final + gate R-02 | **NÃO INICIADO** — retreino adiado; registry `99d8ce3c…` 11 challengers/0 champion |

**Regras confirmadas:** sem **M1–M4** retreino e promoção bloqueados; **R-17** (reavaliação de arquiteturas) só após **M2** (G2 final); **D-T17** mantido ativo até correção validada em biomassa alta; sem M2/M3 nenhum número de aceitação R-09/R-13 é produzido; Dossiê só fica `ready_for_signoff` (não assina); qualquer promoção futura exige G2 final + gate R-02 + decisão explícita.

---

## 3. Verificação

- `python -m pytest tests/test_r13_r09_dossier.py -q --disable-warnings` → **3 passed**.
- `python tools/build_r13_r09_dossier.py --date 2026-12-18` → `r13_r09_dossier_v1.json` (`f7c3562c…`; `status=blocked_without_real_data`; 9 pendências; nenhum número de aceitação).
- Preservados: `g2_acceptance_current_v1.json` (`c07a49e1…`), `r13_r09_acceptance_protocol_v1.json` (`dbbf022a…`), `registry.json` (`99d8ce3c…`), model cards, Produto C v1/v2, `r09_conformal_aoa_v1.json` (`2a49309c…`); suíte completa do lote em `docs/153`/`docs/130`.
