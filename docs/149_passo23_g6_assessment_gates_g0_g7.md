# 149 — Passo 23: consolidação G6 (D-T46) e assess único dos portões G0–G7

**Data:** 2026-12-18 · **Base:** commit `270cf54` · **Natureza:** consolidação read-only de QA/G6 e assess único G0–G7; nenhum retreino/promoção; `data/` histórico somente leitura; novo artefato pequeno `data/reference/validation/g6_assessment_v1.json` versionado.

**Decisões registradas antes do código (`docs/135 §17`):** D-T46 (G6 — política *fechado com exceções conhecidas legadas*), D-T7-passo23 (retreino adiado) e, para o lote, D-T47/D-T48/D-T49 e D-T7-passo24..27. Verificação: IDs `D-T24`–`D-T41`, `D-T43`–`D-T49` e `D-T7-passo16..27` únicos; seções `§10`–`§17` únicas.

---

## 1. D-T46 — política de fechamento do G6

**Decisão:** adotar **(a) “fechado com exceções conhecidas legadas”**, justificada por `docs/44` G6 (“QA/QC automatizado e flags: faixas válidas, nodata, bordas, consistência anual, duplicatas — relatório de QA + flags”):

- sweep de **24 rasters** (`qa_raster_sweep_v1.json` `68095418…`): `0 fail`, `23 warn` todos classificados como NoData estrutural de domínio/recorte (`g6_raster_warn_triage_v1.json` `be9bfd20…`: 23 esperados, 0 anomalias);
- sweep de **7 tabelas** (`qa_table_sweep_v1.json` `e7062a32…`): `6 pass / 1 warn / 0 fail`; todos os 21 achados de `ready.csv` com `flag`+`motivo`+dono+ticket;
- diagnóstico por linha (`g6_ready_table_findings_v1.json` `04e92dea…`): 10 linhas >600 Mg/ha (`G6-TABLE-READY-FAIXA`, todas `mapbiomas_class_missing`) e 11 classes 25/29/33 (`G6-TABLE-READY-DOMINIO`, `unknown_class`); todos ausentes de `ready_r04_v2/v3`; `ready.csv` legado (`912ae59b…`) **intocado**; `ready_r04_v3` 599 linhas, max 456,21 Mg/ha, 0 >600 / 0 fora do domínio;
- R-15 e R-03 fechados (`qa_predictions`/`qa_raster_map` integrados ao `mrv-check` e fluxo de mapa; G3/G4 do `mrv-check` corrigidos).

**Exceções conhecidas (abertas e monitoradas, dono `ciencia/dados`):** `G6-TABLE-READY-FAIXA` (10 linhas legadas >600) e `G6-TABLE-READY-DOMINIO` (11 linhas legadas classes 25/29/33). Exports futuros excluem/flagam com motivo (v2/v3 já excluem). **Fail-closed:** qualquer `fail`, anomalia não classificada, achado inesperado/sem dono ou divergência de agregação reverte o status para `parcial`. Fechar G6 **não** fecha G2/G3/G4 nem significa MRV completo.

### 1.1 Implementação e avaliação versionada

- `src/biomass_model/assess_g6.py` (`build_g6_assessment`, agregação + fail-closed) e `tools/build_g6_assessment.py`; teste `tests/test_g6_assessment.py` (2 passed: fecha com exceções conhecidas; reverte para parcial em fail/anomalia não classificada/achado inesperado/tabela alterada/v3 suja/mismatch de flags).
- Comando: `python tools/build_g6_assessment.py --date 2026-12-18` → `data/reference/validation/g6_assessment_v1.json` (`sha256=f09b71ba21eec1f38a39413c9ff4b0c5b4652cf08fd3a894e17f13d6e0360b85`, 5.695 bytes).
- Saída: `status=fechado_com_excecoes_conhecidas`, `g6_status=fechado_com_excecoes_conhecidas`, `blockers=[]`, `n_exceptions=2`, `closed_exception_tickets=[G6-TABLE-READY-DOMINIO, G6-TABLE-READY-FAIXA]`, `policy.mrv_complete=false`, `policy.legacy_table_untouched=true`; hashes dos 4 inputs registrados (`68095418…`, `be9bfd20…`, `e7062a32…`, `04e92dea…`); `checks.no_blockers=true`, `raster_sweep_no_fail=true`, `raster_triage_all_expected=true`, `table_sweep_no_fail=true`, `legacy_ready_table_untouched=true`, `legacy_findings_excluded_v3=true`, `v3_clean=true`.

---

## 2. Assess único dos portões G0–G7 (read-only)

Base: `docs/44 §7`, `docs/129`, `docs/130`, model cards `model_card_v1` e evidências versionadas. **Nenhum portão é declarado completo além do que a evidência suporta; o produto segue experimental, 0 champion, não apto a MRV.**

| Portão | Status atual | Evidência (hash / documento) | O que falta / bloqueio |
|---|---|---|---|
| **G0 Escopo** | **parcial experimental** | 3 model cards `model_card_v1` (`84a477ba…` v1, `05f6dfe7…` v2, `d74ce9b7…` reissue_v2) com versão/ano/bioma/domínio/alvo/resolução/limitações/changelog; `experimental=true`, `champion=false`, `mrv_ready=false`; ADR-0027/0028/0030/0032/0038 | Model cards para produtos/versões futuros (novos mapas/retreino) e status MRV completo dependem de G2/G3/G4 e decisão do dono; G0 cobre status experimental, não liberação MRV |
| **G1 Dados/proveniência** | **parcial** | `ready_r04_v3.csv` (`29ed02f2…`, 599 linhas) + manifesto (`b4ad7a34…`); `ready.csv` legado (`912ae59b…`); `ready_r04_v2/v3` + 30 CSVs históricos congelados; 1.384 manifests em `data/manifests/` (1.383 legados congelados indexados); R-04/D-T13, R-14 (`data_sha256`/`features_sha256`/ambiente/seed/commit), R-16 (`tree_source_v1`), I20/I22 ingeridos sem coords; G7 index v2 `d2b56396…` (1.427 JSONs) | Fontes externas novas/coords pós-2017 (R-06/M1); 13/24 classes de vegetação sem observação; 222 equações SFB ainda `catalogo`/não executáveis; proveniência de novas fontes a verificar; portanto parcial |
| **G2 Validação** | **bloqueado (não atende)** | `g2_acceptance_current_v1.json` (`c07a49e1…`): `blocked`, `g2_closed=false`, `promotion_eligible=false`, `n_eligible=0`; Amazônia 89/0 e Cerrado 50/0 (`0/30`); `temporal_not_evaluated`; `loso_ok=true`; holdout I08 excluído; `g2_draft_v1.json` (`fc1065c1…`); `g2_loso_v1.json` (`5e4d68ff…`); retry `ffa16629…` sem dado novo; intake dry-run `407ddc7e…`; gate R-02 recusa os 11 | ≥30 parcelas independentes pós-2017 por bioma/estrato (coords ≤30 m/4–6 casas, área ≥0,25 ha, H/WD, período, sem I08, não usadas no ajuste), LOSO real e runner `closed` com `real_data_confirmed=true` (M1→M2); fontes R-06 bloqueadas |
| **G3 Incerteza** | **parcial (D-T17 ativo)** | `r09_conformal_aoa_v1.json` (`2a49309c…`, n=599): `cv_plus` cobertura 0,9015/largura 225,94; `grouped_conformal` 0,9015/220,17; `cross_conformal` 0,8932/223,20; AOA; `conformal.py`/`aoa.py`; model card G3 `blocked_D-T17_high_biomass_IC_not_calibrated`; R-09 parcial; D-T17 ativo (Maracá IC90 0,333 em biomassa alta) | Aceite R-09 (M3) exige cobertura IC90 85–95% por bioma/estrato em sítios independentes com n/largura e `cv_plus`/`grouped_conformal`; D-T17 precisa correção validada em biomassa alta; decomposição/calibração dos componentes D-T10 pendente; IC de produto não pode ser apresentado como calibrado |
| **G4 Estratificação** | **parcial** | R-01 domínio canônico `VEGETATION_CLASSES` fail-closed/reissue_v2 (`255f7621…`); R-11 `support_min_n_v1`/`unsupported_classes` sem_calculo; R-24/R-12 IBGE 1:250k v2026 per-map (`4ae02ab3…`, `fbfc05f7…`) e Produto C v2 `by_fitofisionomia` real (`2afde345…`, `fitofisionomia_source=ibge_raster`); substituto `mapbiomas_groups_temporary_v1`; pareado R-12 `c613670c…` `avaliado_mantido_bloqueado`; G6 confirma `ready_r04_v3` sem classes fora do domínio | Expansão IBGE para novos templates só com necessidade real (D-T31/D-T48: não executar nesta janela); AOA apenas sinaliza (sem taxa de erro dentro/fora); 13/24 classes sem observação (declaradas sem cálculo); validação independente da estratificação/composição pendente |
| **G5 Reprodutibilidade** | **parcial** | R-14 fechado (registry/metrics gravam `data_sha256`, `features_sha256`, ambiente, seed, commit, comando, `reproducibility`); drill `7c1bc458…` (contratos 11/11, `ready_r04_v3`+manifesto e 3 cards byte-idênticos; `.joblib` 0/11 byte-idênticos conforme `docs/133 §6.5`); suíte 373 passed (`junit_p22_final.xml`, `313dadf2…`); `docs/57` ambiente; `feature_catalog` bloqueia features vedadas | Bytes de `.joblib`/reexecução completa do modelo não determinísticos (documentado, não resolvido); pacote de reprodução externo/champion ausente; G5 sem promoção |
| **G6 QA/QC** | **fechado com exceções conhecidas legadas (D-T46)** | `g6_assessment_v1.json` (`f09b71ba…`): consolida `qa_raster_sweep_v1.json` (`68095418…`, 24 rasters/0 fail), `g6_raster_warn_triage_v1.json` (`be9bfd20…`, 23 esperados/0 anomalias), `qa_table_sweep_v1.json` (`e7062a32…`, 7 tabelas/0 fail) e `g6_ready_table_findings_v1.json` (`04e92dea…`, 21 achados legados excluídos de v2/v3); `ready.csv` intocado; `blockers=[]` | Exceções conhecidas abertas e monitoradas com dono `ciencia/dados`: `G6-TABLE-READY-FAIXA` (10) e `G6-TABLE-READY-DOMINIO` (11); qualquer novo fail/anomalia não classificada reverte para parcial; G6 fechado não implica G2/G3/G4/MRV |
| **G7 Auditoria** | **parcial** | `g7_traceability_index_v2.json` (`d2b56396…`): 1.427 JSONs + 5 canônicos + 13 docs/ADRs + 3 model cards; 1.390 legados congelados; `g7_traceability_v2.json` (`3c1ae53e…`): `status=ok`, `g7_status=parcial`, 1.432 arquivos conferidos, `legacy_hashes_match=true`, `git_state` limpo pós-commit; ADRs/model cards/changelog presentes; `docs/128`–`docs/148` | Auditoria externa independente; incorporar em próxima revisão do índice G7 os artefatos novos do lote 23–26 (g6_assessment, dossiê etc.; índice v2 é snapshot do Passo 22); promoção justificada só com G2 final (D-T44) |

**Conclusão do assess:** portões **bloqueantes para MRV** continuam G2 (validação independente), G3 (incerteza calibrada/D-T17), G4 (estratificação/AOA/validação) e G1/G5/G7 parciais; **G6** está fechado com exceções legadas rastreadas sob D-T46; **G0** cobre apenas o status experimental. Nenhum portão foi declarado completo sem evidência; 0 champion; nenhum aceite `d_t7_acceptance_v1`; retreino adiado (D-T7-passo23).

---

## 3. Verificação

- `python -m pytest tests/test_g6_assessment.py -q --disable-warnings` → **2 passed**.
- `python tools/build_g6_assessment.py --date 2026-12-18` → `g6_assessment_v1.json` (`f09b71ba…`; `status=fechado_com_excecoes_conhecidas`; `blockers=[]`; 2 exceções com ticket).
- Nenhum dado histórico alterado: `ready.csv` `912ae59b…`, `ready_r04_v3.csv` `29ed02f2…`, `ready_r04_v3.manifest.json` `b4ad7a34…`, `g2_acceptance_current_v1.json` `c07a49e1…`, `registry.json` `99d8ce3c…` (11 challengers/0 champion).
- Suíte completa e baseline atualizadas na entrega do lote (`docs/130`/`HANDOFF.md`).

---

## Adendo — Passos 28–29 (2026-12-18): revisão de G1 e G5

- **G5 → `fechado_com_excecoes` (D-T50):** `environment_lock_v1.json` (`374e369f…`, 930 B) + checker `ok` (0 divergências); `reproducibility_drill_v2.json` (`1ef90134…`, 16.989 B): lock ok, `record_hash` `910a5d91…` estável, alvos determinísticos/contratos 11/11/relatório exceto joblib ok, `.joblib` 0/11 byte-idênticos reportado `not_byte_reproducible` (exceção `G5-JOBLIB-BLOB-NAO-DETERMINISTICO`, dono `engenharia/QA`); `g5_assessment_v1.json` (`6d558f44…`) `fechado_com_excecoes`, 0 blockers, 1 exceção; drift/instabilidade reverte para `parcial`. Ver `docs/154`.
- **G1 → `fechado_com_excecoes` (D-T52):** `g1_assessment_v1.json` (`5f6bd5a6…`): `ready_r04_v3.csv` 599 linhas `29ed02f2…` + manifesto `b4ad7a34…`, metadados/licenças reais, plausibilidade `n_flagged=0` (`agb_total` min 2,119/max 458,208 em [0,1; 500]), `tree_source_v1` + `record_hash_stable`, G6 fechado com exceções legadas; exceções únicas = `G6-TABLE-READY-FAIXA`/`G6-TABLE-READY-DOMINIO` (dono `ciencia/dados`, `ready.csv` intocado); qualquer outlier/flag/hash ausente reverte para `parcial`. Ver `docs/155`.
- **Demais portões:** G0 (`28007fb8…`), G3 (`cc2354ff…`), G4 (`fa6ef959…`), G7 (`4f932709…`) seguem **parciais**; G2 `blocked` (`c07a49e1…`); G6 `fechado_com_excecoes_conhecidas` (`f09b71ba…`). **Nenhum portão completo para MRV**; produto experimental; 0 champion.
