# 135 — Decisões P do Passo 10 (alvo, features e reprocessamento)

**Data:** 2026-12-15 · **Natureza:** registro de decisões antes do código (Passo 10b e
política do Passo 10a.1), com dono e prazo. Nenhuma decisão altera `data/`, bundles ou
mapas históricos; nenhum retreino nesta rodada.

**Regra:** enquanto a decisão não estiver aqui, não entra em código. As decisões abaixo
foram registradas antes da implementação do Passo 10a.

---

## 1. Política de definição do alvo (Passo 10a.1) — D-T1

**Decisão:** o alvo canônico continua `agb_mg_ha`, mas cada linha passa a carregar
`agb_target_definition`:

- `total_v1`: AGB total (lenhosa + não lenhosa) obtida pela harmonização
  `woody_ifn_plus_nonwoody_default_v1`;
- `woody_fallback`: linha em que a harmonização total não foi possível; `agb_mg_ha` é a
  AGB **lenhosa**.

Regras:
1. `target_to_observations(..., woody_fallback="exclude")` (default) **exclui** linhas
   `woody_fallback` e devolve a lista em `df.attrs["excluded_woody_fallback"]` (id, motivo,
   valor). `woody_fallback="allow"` é o opt-in explícito; a mistura fica marcada por linha.
2. `mapbiomas_class` ausente/NaN → motivo `mapbiomas_class_missing`; classe sem default não
   lenhoso → `unknown_class`; `agb_total_mg_ha` ausente/não finita → `agb_total_missing`.
3. `write_observations(..., allow_woody_fallback=False)` recusa (fail-closed) tabela com
   linhas `woody_fallback`; com `allow_woody_fallback=True` grava no relatório/manifesto
   `target.version="agb_target_v1"`, contagem por definição e a política usada.
4. Treino (`train_field_model`) exclui `woody_fallback` por default
   (`allow_woody_fallback=False`) e registra `dropped_woody_fallback`; opt-in explícito
   apenas via `allow_woody_fallback=True`. CSV legado sem a coluna não é afetado.
5. Nenhum export novo é gerado nesta rodada (`data/` somente leitura).

**Dono:** modelagem/alvo (engenharia de dados do pipeline). **Prazo:** implementado no
Passo 10a; qualquer export novo só depois desta correção.

## 2. Estado factual dos artefatos históricos (documentar em docs/134)

Observado em modo read-only:
- Os **11 bundles registrados** têm `target="agb_total_mg_ha"` (contrato e métricas) e
  seus CSVs de treino congelados têm `agb_total_mg_ha = agb_mg_ha + não lenhosa`
  (ex.: `models_strict/cerrado.csv`: diferença 2–8 Mg/ha; `amazon_baseline.csv`: 2–8).
  Eles foram treinados no alvo **total**.
- `data/processed/feature_store/biome/ready.csv` (7.475 linhas) e
  `data/processed/features/features_ready.csv` têm apenas `agb_mg_ha` (lenhosa), sem
  `agb_total_mg_ha`: são alvo **lenhoso**.
- `tools/train_biome_models.py` tem `--target` default `agb_mg_ha` (lenhoso); o usuário
  precisa passar `--target agb_total_mg_ha` para treinar total.

**Consequência:** métricas antigas de modelo lenhoso e novas de alvo total não são
comparáveis; toda comparação deve declarar a definição do alvo. O texto de docs/134 §1.1
(limitações) usa esta redação factual.

## 3. Demais decisões P (Passo 10b)

| ID | Decisão | Dono | Prazo | Impacto |
|---|---|---|---|---|
| D-T2 | `mb_domain_years`/`mb_domain_frac`: **congelar como legado `{3,4}` documentado** (D1 mantida); não versionar agora. Se um retreino futuro quiser feature versionada (`mb_vegetation_years`), entra como feature nova em challenger `*_v2`. | Features/modelagem | Antes de qualquer retreino | Nenhuma mudança de código de feature nesta rodada |
| D-T3 | Destino de `ls_*`: implementar extrator de mapa com paridade comprovada (**R-20**) antes de qualquer promoção/retreino de modelos Landsat para mapa; até lá Landsat só em inferência tabular com CSV contendo `ls_*`. Destino de `cat_fitofisionomia_group_*`: redefinir bloco ou levar IBGE ao mapa com paridade (**R-24**); não usar fitofisionomia de treino como preditor de mapa enquanto divergir. | Engenharia geoespacial + modelagem | R-20/R-24 na Sprint P1; antes de retreino | Bloqueia retreino dos 6 Landsat e do bloco de fitofisionomia |
| D-T4 | `history_start`: alinhar default ao mapa (`2007`) e registrar janela efetiva no contrato/metadados (**R-21**). `by_class`: reportar todas as classes com n explícito, sem omitir n<3 (**R-22**). | Features/treino | Antes de retreino / próximo treino | Sem mudança agora |
| D-T5 | **Plausibilidade: manter-com-motivo** no export canônico (não remover silenciosamente). `plausibility_flag`/`plausibility_reason` marcam `>500` e `<0,1`; qualquer treino/análise que exclua deve fazê-lo por filtro explícito e registrado (threshold no relatório). `targets.build_target` mantém a regra de remoção existente (`<=0` ou `>500`) com motivo por linha. | Ciência + modelagem | Regra ativa já no export; política por estrato revisada em R-08/R-11 | Nenhum dado atual regravado |
| D-T6 | Reprocessamento do `ready.csv`: **somente como nova exportação versionada** (ex.: `ready_r04_v2.csv` + manifesto com hashes e `target_version="agb_target_v1"`), nunca sobrescrevendo `ready.csv`/`features_ready.csv`. Apenas a nova exportação com definição de alvo explícita pode ser usada como treino; a atual segue como legado lenhoso (inferência/diagnóstico, não treino novo de alvo total). O exportador (ex.: `FeatureStore.export`/script versionado) deve rodar após aprovação e gravar relatório de plausibilidade e hashes. | Engenharia de dados + revisão | Após decisão formal; antes de qualquer retreino | Bloqueia retreino até existir export versionado |
| D-T7 | **Gate de retreino:** só após 10a.1 implementado + todas as decisões 10b registradas + R-04 reprocessado em export versionado + R-20/R-21/R-24 resolvidos ou explicitamente aceitos; novos `model_id`/challengers (`*_v2`), antigos preservados, política de crescimento do registry explícita (22+ registros possíveis) e nenhuma promoção automática (ADR-0033/G2). | Dono do produto + ciência | Após P1/R-06 | Retreino permanece não executado |

## 4. Itens seguintes (Passo 11)

Ordem registrada: **R-11** (política de suporte mínimo por classe → alimenta
`supported_classes`/“sem cálculo”), **R-13** (incerteza agregada do Produto C), **R-24**
(raster IBGE para `by_fitofisionomia`), depois **R-06** (evidência G2 real — único caminho
para qualquer promoção) e **R-16** (protocolo alométrico de fontes árvore-a-árvore).

## 5. Decisões P do Passo 11 (registradas antes do código)

| ID | Decisão | Dono | Prazo | Impacto |
|---|---|---|---|---|
| D-T8 | `tools/train_biome_models.py`: default `--target` passa a ser `agb_total_mg_ha`; alvo lenhoso legado (`agb_mg_ha`/`agbd`) só com opt-in explícito `--allow-woody-target`, senão falha antes de ler os dados com aviso de legado. Nunca treino silencioso lenhoso pós-D-T6. | Engenharia de dados | Implementado no Passo 11.0 | Script apenas; nenhum dado alterado |
| D-T9 (R-11) | Política de suporte mínimo **`support_min_n_v1`**: uma classe é “suportada” se tiver **≥3 linhas** no CSV de treino congelado do modelo (contagem por classe dentro daquele CSV/bioma). Classes com 1–2 linhas e classes ausentes ficam **sem suporte** → `sem_calculo`, excluídas do estoque e listadas com área/motivo no Produto C. Artefato oficial: relatório versionado `data/reference/model_registry/reissue_v2.json` + contratos `reissue_v2/<model>.contract.json` com bloco `support_policy` (`version`, `min_n=3`, `class_support_detail`), sem jamais sobrescrever `reissue_v1`. Limiar alinhado ao `n>=3` de `by_class` (R-22). | Ciência + produto | Implementado no Passo 11 (R-11) | Cria `reissue_v2`; `reissue_v1` preservado |
| D-T10 (R-13) | Incerteza agregada no Produto C decomposta em 4 componentes: `target_equations` (banda/raster de incerteza do alvo), `model` (banda/raster de incerteza de modelo, se disponível), `sampling_disaggregation` (escalar Mg/ha) e `spatial_block_bootstrap` (método existente). Componentes não fornecidos aparecem **`not_available` com `null`** (nunca zero). Propagação em quadratura assumindo independência entre componentes; IC90 combinado por normal z=1,6448536, com método e seed registrados; `covered_components`/`not_covered_components` explícitos. | Ciência/modelagem | Implementado no Passo 11 (R-13) | Produto C ganha bloco `uncertainty` |
| D-T11 (R-24) | Verificação read-only em 2026-12-15: `data/raw/ibge/` contém apenas malha municipal 2025 (`BR_Municipios_2025.*`), **não** camada de fitofisionomia IBGE; crosswalks existem em `data/reference/` mas não são raster temático. Bloqueio registrado. Alternativa temporária explicitamente nomeada: `fitofisionomia_substitute="mapbiomas_groups_temporary"` usando `vegetation_mask.class_group` (crosswalk declarado), reportada em campo separado `by_fitofisionomia_substitute`; **nunca** rotulada como “fitofisionomia IBGE”; `by_fitofisionomia` continua `not_provided` até o raster IBGE existir. | Geoespacial + ciência | Bloqueio até dado IBGE; alternativa disponível no Passo 11 | Não fecha G4 plenamente |
| D-T12 (R-16) | Schema mínimo de ingestão árvore-a-árvore `tree_source_v1`: exige hash SHA-256 do arquivo de árvores, equação + versão + executável + fonte, WD com fonte e rank (`species`/`genus`/`global`), método de imputação de altura (ou cobertura declarada), regra de agregação por parcela. Sem todos os campos a ingestão é bloqueada; `tree_reproducible=true` só é concedido com esses campos; não se aplica ao painel IFN (sem dados por árvore) e nenhum coeficiente é inventado. | Engenharia de dados + alometria | Implementado no Passo 11 (R-16) | Nova validação de ingestão |
| D-T7-forma | Forma do **aceite explícito** para retreino (D-T7): ver §6 abaixo. | Dono do produto + ciência | Antes de qualquer retreino | Registro versionado obrigatório |

## 6. Forma do aceite explícito de D-T7 (restrições e rastreabilidade)

Um retreino sob D-T7 só pode ser aceito com registro JSON versionado (ex.:
`docs/aceites/<data>_retreino_<escopo>.json`) contendo, no mínimo:

```json
{
  "schema_version": "d_t7_acceptance_v1",
  "scope": {
    "model_ids": ["..."],
    "biomes": ["..."], "years": ["..."],
    "classes_with_support": ["..."],
    "excluded_classes": ["..."]
  },
  "known_defects": [
    {"defect": "...", "ticket": "R-xx", "impact": "...", "mitigation": "..."}
  ],
  "model_card_updates": {
    "target_definition": "total_v1",
    "domain_source": "VEGETATION_CLASSES",
    "support_policy": "support_min_n_v1",
    "limitations": ["..."]
  },
  "prerequisites_evidence": {
    "D_T6_export": {"path": "...", "sha256": "...", "target_version": "agb_target_v1"},
    "R_04_reprocess": {"path": "...", "sha256": "..."},
    "feature_parity": {"path": "...", "sha256": "..."},
    "R_20_status": "resolvido|aceito_como_limitacao",
    "R_21_status": "...",
    "R_24_status": "..."
  },
  "signature": {"approved_by": "nome/função", "date": "YYYY-MM-DD"},
  "review_deadline": "YYYY-MM-DD",
  "cancellation_rule": "revogado se ..."
}
```

Regras:
1. **Escopo restrito** a `model_ids`/biomas/anos/classes listados; nenhum aceite cobre
   outro modelo ou bioma.
2. **Defeito conhecido no model card**: cada defeito remanescente (F1–F4, R-11/R-13 etc.)
   precisa constar no `model_card` do bundle como limitação com ticket.
3. **Assinatura** (`approved_by` + data) e **prazo de revisão** obrigatórios; sem
   assinatura ou sem prazo, o aceite é inválido.
4. **Novos model_id**: retreino sempre cria `*_v2`/challenger; antigos preservados;
   `promotion_ready` continua sujeito a G2 (R-06) e o gate R-02 continua recusando
   promoção sem evidência real.
5. O aceite não promove nada, não altera `registry.json` e não sobrescreve artefatos
   históricos.

## 7. Decisões P do Passo 13 (registradas antes do código)

| ID | Decisão | Dono | Prazo | Impacto |
|---|---|---|---|---|
| D-T13 | **Diagnóstico D-T6/população:** o `mapbiomas_class_missing` em `ready.csv` é artefato de `feature_store.py::register_observations` (linha ~60 removia `mapbiomas_class`; `META_COLUMNS` não o listava). Correção: preservar `mapbiomas_class` em `observations` e incluí-lo em `META_COLUMNS` (camadas não duplicam). Gerar **`ready_r04_v3.csv` + manifesto** versionados (nunca sobrescrever `v2`), documentando proveniência da classe (camada `static.csv`, hash) e raiz-causa. População de treino permanece **599 = 590 IFN + 9 Maracá**, exatamente o conjunto `train_611_temporal/total` (UAs, alvo e classes conferem 1:1); nenhum subconjunto (Maracá incluso) é perdido. As 6.865 observações do store fora do coorte de 611 extrações ficam excluídas com motivo `mapbiomas_class_missing`; recuperá-las exige reingestão/re-extração com o store corrigido, não é efeito colateral deste export. | Engenharia de dados + modelagem | Implementado no Passo 13.0 | `ready_r04_v3` novo; `v2`/`ready.csv` preservados |
| D-T15 | **R-09:** implementar conformal agrupado (por bioma/fold) e variantes jackknife+/CV+ em OOF, reportando cobertura/largura por bioma/estrato/fold; caracterizar AOA (cobertura, erro dentro/fora, limitações). Incerteza de modelo (entropy/margin) não é IC de AGB; aceite 85–95% em sítios independentes fica **parcial pendente de R-06**. Componentes de incerteza seguem D-T10 (sem tratar ausente como zero). | Ciência/modelagem | Implementado no Passo 13 | Relatório/parcial |
| D-T16 | **R-15:** QA automatizado por versão/ano/fonte/classe/raster: finitos, faixa, nodata, bordas, duplicatas espaciais/temporais, declive temporal abrupto, zero×NoData×fora do domínio, CRS/grade/alinhamento; integrado ao `mrv-check` e ao fluxo de mapa; toda anomalia recebe flag/motivo. | Engenharia + QA | Implementado no Passo 13 | Novo módulo/integração |
| D-T14 | **R-08 (critério de adoção, antes do experimento):** avaliar dentro dos folds (nunca no fold de teste) baseline vs transformação log/Box-Cox-like, pesos/oversampling de alta biomassa e recalibração linear/isotônica/quantílica; adotar somente se houver ganho consistente em OOF espacial (slope≈1, sd_ratio≈1, redução de viés por faixa sem piorar RMSE e cobertura IC90); caso contrário **não adotar** e manter baseline. Validação independente fica pendente de R-06 (escopo parcial declarado). **Resultado (docs/139 §2):** nenhum candidato obteve ganho consistente — baseline spatial rmse=71,17, slope=0,159, sd_ratio=0,475; log_target pior (73,60; slope 0,097); high_weight/oversample pior (78,26/76,25); linear_calibration ganho marginal (70,70; r2 0,102) sem corrigir slope/sd_ratio e sem ganho em LOSO; isotônica pior (72,78); quantílica muito pior (86,18). **Decisão: NÃO adotar transformação/recalibração; manter baseline; sem correção pós-hoc; validação independente R-06 pendente.** | Ciência/modelagem | Resultado registrado em docs/139 após experimento | Sem correção pós-hoc; sem retreino |

## 8. Decisões P do Passo 14 (registradas antes do código)

| ID | Decisão | Dono | Prazo | Impacto |
|---|---|---|---|---|
| D-T17 | **Bloqueador G3:** cobertura IC90 de **0,333** em Maracá/biomassa alta (n=9; widths ~310 Mg/ha) é insuficiente e bloqueia G3. **Consequência explícita:** nenhum IC de produto (mapa/Produto C) pode ser apresentado como calibrado em biomassa alta até R-06/correção validada em sítios independentes; os ICs atuais são OOF internos/exploratórios. | Ciência + QA | Bloqueio até R-06 | Relatórios/Produto C devem rotular IC como não calibrado em alta biomassa |
| D-T18 | **Produto C em mapa real:** usar `par2018_agb_5km_30m_degrad.tif` (calibração/validação experimental, 30 m, EPSG:32722) e polígono real do município de Paragominas/PA (IBGE Malha Municipal 2025, arquivo novo derivado em `data/processed/produto_c/inputs/`), contrato canônico `reissue_v2/s2_strict_amazon_baseline.contract.json`; saída versionada `produto_c_paragominas_2018_v1.json`, **experimental, sem champion**; fitofisionomia IBGE ausente → `not_provided` + substituto nomeado `mapbiomas_groups_temporary_v1`; componentes de incerteza ausentes = `not_available`; validação de campo do polígono insuficiente (0 sítios independentes dentro do polígono/mapa vs mínimo ≥30 parcelas do projeto; base disponível 114 linhas/89 sítios fora) — R-13 permanece parcial nessa metade. | Geoespacial + ciência | Executado no Passo 14 | Novo relatório; nenhum mapa histórico alterado |
| D-T19 | **R-14:** validar colunas de treino/inferência contra `feature_catalog.py` bloqueando `als_*`, tokens GEDI/LiDAR/ICESat, `lon`/`lat` (e aliases) e famílias fora do catálogo; registrar em metrics/registry `data_sha256`, `features_sha256`, `environment` (versões de libs), `seed`, `commit`, `command` e `reproducibility.record_hash`; reprodução em fixture com mesmo comando deve dar mesmo hash; artefatos grandes continuam fora do Git (reprodução via comando+hash). | Engenharia de ML + QA | Implementado no Passo 14 | Fail-closed em features vedadas |
| D-T20 | **R-17:** benchmark diagnóstico de arquiteturas (baseline RF, compartilhado com bioma/fitofisionomia, pooling hierárquico, especialista por classe com fallback, dois estágios) usando `ready_r04_v3` + folds espaciais + LOSO sob seed/protocolo idênticos; relatório versionado em `data/reference/validation/architecture_benchmark_v1.json`; **nenhum vencedor declarado** sem G2/R-06; nenhuma candidata registrada/promovida no registry; comparação por estrato/faixa/IC com n explícito. | Ciência/modelagem | Executado no Passo 14 | Diagnóstico apenas; registry intacto |

## 9. Decisões P do Passo 15 (registradas antes do produto/decisão final)

| ID | Decisão | Dono | Prazo | Impacto |
|---|---|---|---|---|
| D-T21 | **R-06/R-07 (G2 draft):** processar as 3 fontes reais já congeladas (PLOS2018, CEDA_MANAUS, ORNL_MODERN_FN2015) com `ceos_source_checklist_v1` + SHA-256, LOSO real (`validation/source_eval.py`, RF baseline vs média, `return_oof=True`) e `ceos-check` anexado; gerar `data/reference/validation/g2_draft_v1.json` com `status=draft`, `g2_closed=false`, `promotion_eligible=false`, `champion=false`, `registry_changed=false`. Fontes pós-2017 continuam bloqueadas por acesso/registro/metadados e são registradas com dono e prazo (`blocks`). Nenhuma promoção; G2 real continua aberto. | Ciência/dados + modelagem | Executado no Passo 15; blocos até 2027-01-27/2027-02-10 | Evidência G2 draft condicional; registry intacto |
| D-T22 | **R-13/R-09 (fechamento):** manter **parcial/pendente**. O aceite 85–95% em sítios independentes não é avaliável sem R-06 real (0 sítios pós-2017; linha congelada condicional). Reavaliar imediatamente após o primeiro conjunto independente pós-2017 adquirido/ingerido; dono ciência/modelagem; prazo de revisão 2027-01-31. D-T17 continua: nenhum IC de produto apresentado como calibrado em biomassa alta. | Ciência/modelagem | Revisão 2027-01-31 (após R-06) | Nada fecha G2/G3 |
| D-T23 | **R-24/R-12 (fitofisionomia IBGE):** camada oficial IBGE 1:250.000 v2026 (áreas, `legenda_2`) obtida e validada: licença e SHA-256 registrados em `r24_ibge_fitofisionomia_v1.json`; rasterizada na grade do mapa de Paragominas 2018 (CRS/grade iguais; 3 classes); reconciliação com MapBiomas executada; Produto C v2 com `by_fitofisionomia` real (`fitofisionomia_source=ibge_raster`, status `ok`, hash no relatório); v1 preservado. A alternativa `mapbiomas_groups_temporary_v1` (`is_ibge=false`) permanece nomeada para mapas sem IBGE e nunca é rotulada como IBGE. Preditor de fitofisionomia não é adicionado sem ganho em validação espacial (ADR-0029). | Geoespacial + ciência | Executado no Passo 15 | R-24 reaberto; sem retreino |
| D-T7-passo15 | **Retreino continua adiado:** matriz D-T7 atualizada em `docs/141 §3` (10a.1, 10b, D-T6/D-T13, R-20, R-21, R-22, R-14 ✅; R-24 reaberto; R-06/R-07/R-13/R-09 parciais; nenhum aceite `d_t7_acceptance_v1` assinado). Promoção impossível sem G2 real (gate R-02 recusa os 11 challengers); nenhuma candidata R-17 registrada/promovida; backlog R-10/R-18/R-19 mantido. | Dono do produto + ciência | Adiado | Registry 11 challengers, 0 champion |

## 10. Decisões P do Passo 16 (registradas antes do código)

**Regra:** registradas antes de qualquer implementação/aquisição do Passo 16.

| ID | Decisão | Dono | Prazo | Impacto |
|---|---|---|---|---|
| D-T24 | **Escopo do raster IBGE de fitofisionomia:** a camada IBGE 1:250.000 v2026 (`vege_area`, `legenda_2`, licença IBGE dados públicos, SHA-256 no manifesto e nos relatórios) é a **fonte oficial única** para `by_fitofisionomia` no Produto C quando rasterizada na grade exata do mapa (validação obrigatória de CRS/transform/shape + hash no relatório). O uso é **estratificação/avaliação e reporte de estoque por fitofisionomia**; não é preditor (D-T26), não é verdade de campo e não tem atribuição anual (é mapa estático generalizado 1:250k). A rasterização é **por mapa/template** (além de Paragominas 2018, outros mapas/anos podem ser rasterizados na própria grade via CLI/tool versionada, com hash e versão registrados); `mapbiomas_groups_temporary_v1` (`is_ibge=false`) permanece apenas substituto nomeado quando o raster IBGE não estiver disponível para aquele mapa, nunca rotulado IBGE. Produto segue experimental/sem champion; limitações de escala generalizada e cobertura declaradas. **Resultado Passo 17:** `audit_r24_ibge.py` generalizado por template e validado em 2º mapa-template (`par2018_agb_map_42px`, 42×42, 1 classe/158,76 ha; `r24_ibge_par2018_map42_v1.json`). | Geoespacial + ciência | Executado no Passo 16/17; novos mapas sob demanda | Generaliza R-24/R-12; sem mudar domínio/preditor |
| D-T25 | **Critério de fechamento de G2 (G2 final):** só contam para fechar G2 sítios/parcelas **independentes** (nunca usados em ajuste, pré-processamento, hiperparâmetro ou calibração; fora do buffer de 25 km do treino; nunca o holdout interno Maracá I08), **pós-2017** (período compatível com o mapa), com área/suporte documentado, coordenadas ≤30 m ou ≥4 casas, altura e densidade de madeira documentadas ou árvore-a-árvore reproduzível sob `tree_source_v1`/R-16 com método de imputação de altura declarado, licença/proveniência e `ceos_source_checklist_v1` + SHA-256; triagem CEOS por parcela sem falha crítica (`fail`) e relatório `ceos-check` anexado. **Critério do projeto (não CEOS):** ≥30 parcelas independentes triadas **por bioma/estrato** (Amazônia e Cerrado no mínimo) para declarar G2 fechado naquele estrato; se um estrato não atingir ≥30, G2 permanece parcial/bloqueado nele. As fontes congeladas pré-2017 (PLOS/CEDA/FN) continuam **evidência condicional** e não contam para atingir ≥30 nem para virar `g2_closed=true`. Avaliação obrigatória por LOSO e partições fonte/região/período (`validation/source_eval.py`), baseline sob protocolo idêntico, métricas R²/RMSE/MAE/viés/IC com n e cobertura OOF por fonte/bioma/estrato/fold, sem vazamento; permanecem os critérios métricos vigentes do projeto (`docs/44 §7.5`, `docs/129`). Sem tudo isso, o relatório continua `g2_draft`/`g2_closed=false`. | Ciência/modelagem + dados | Revisão 2027-01-31 (depende de aquisição) | Nenhum G2 fechado sem fonte pós-2017 |
| D-T26 | **Fitofisionomia IBGE como preditor (`cat_fitofisionomia_group_*`):** **não entra** no retreino/modelo atual; permanece bloqueada como preditor até teste pareado sob mesmo split/blocos/buffer/seed/baseline (R-07), com n explícito e ganho sustentado em OOF espacial e por estrato, sem vazamento, e decisão registrada (ADR-0029). A camada IBGE é usada para estratificação/avaliação/reporte, não como preditor; `cat_fitofisionomia_group_*` segue bloqueado para retreino enquanto D-T26 não for superada por evidência. **Resultado Passo 17 (D-T28, `fitofisionomia_paired_v1.json`): avaliado, mantido bloqueado** — spatial R² 0,090→0,171/RMSE 71,17→67,93 (ΔR² +0,081, ΔRMSE −3,23; viés |4,05|→|2,37|; cobertura 0,860→0,898) e LOSO levemente melhor (R² −7,594→−7,506; RMSE 218,66→217,54), mas largura IC90 piorou (201,68→204,15; `width_worse`); sem retreino/registry/champion, F1 não resolvido. | Ciência/modelagem | Antes de qualquer retreino que use fitofisionomia | Avaliado no Passo 17; seguiu bloqueado |
| D-T27 | **R-13/R-09 (reavaliação conjunta):** mantêm-se parciais/pendentes até existir G2 final conforme D-T25 (ou fonte pós-2017 independente suficiente); qualquer fechamento do aceite 85–95% em sítios independentes exige a mesma base independente, sem reabrir condicionais pré-2017, e respeita D-T17 (nenhum IC de produto como calibrado em biomassa alta até correção validada). Revisão/reavaliação imediata após nova fonte pós-2017 ingerida; prazo 2027-01-31. Se nenhuma fonte pós-2017 atender D-T25 nesta janela, registrar bloqueio por fonte e manter decisão. | Ciência/modelagem | 2027-01-31 | R-13/R-09 seguem parciais |
| D-T7-passo16 | **Retreino continua adiado:** matriz D-T7 atualizada em `docs/142 §4`; nenhum aceite `d_t7_acceptance_v1` assinado (forma em `docs/135 §6`); promoção impossível sem G2 final real (D-T25; gate R-02 recusa os 11 challengers); nenhuma candidata R-17 registrada/promovida; futuros retreinos, se aprovados, seriam `*_v2`/challengers com antigos preservados; backlog R-10 (não lenhoso, só com fonte externa + decisão), R-18 (SITS/temporal) e R-19 (embeddings/active learning) mantido. | Dono do produto + ciência | Adiado | Registry 11 challengers, 0 champion |

## 11. Decisões P do Passo 17 (registradas antes do código)

| ID | Decisão | Dono | Prazo | Impacto |
|---|---|---|---|---|
| D-T28 | **R-12 / D-T26 — teste pareado pré-registrado:** executar diagnóstico `baseline vs baseline + fitofisionomia_group one-hot` sobre `ready_r04_v3` (599 linhas) sob protocolo idêntico ao benchmark/R-08 (mesmos folds espaciais com buffer e LOSO 2 fontes, seed 42, RF 60 árvores, pré-processamento/seleção de features só no treino, métricas por bioma/estrato/faixa/IC com n explícito). Sem retreino definitivo, sem registry, sem champion. Critério de adoção: somente se houver ganho pareado consistente em OOF espacial (RMSE menor e R² maior sem piorar viés/cobertura IC90/largura e com ganho em ambos os biomas) e em LOSO não degradado; caso contrário, manter bloqueado. Resultado e decisão final registrados em `docs/143` e atualização de D-T26 (sem alterar o bloqueio de `cat_fitofisionomia_*` para retreino enquanto F1 não for resolvido). | Ciência/modelagem | Executado no Passo 17 | Diagnóstico apenas |
| D-T29 | **R-06 / I22 e coords PSM-01/02/03:** I22 (Beltrán-Alemán 2021) permanece **bloqueio formal reaberto** e não é “fonte validada”: sem coordenadas de parcela, apenas 3 parcelas (PSM-03 0,192 ha <0,25 ha), altura medida em 341/676 com DAP, não elegível D-T25/G2. Registrar pedido formal de coordenadas oficiais PSM-01/02/03 junto a ForestPlots (registro) e/ou autores (licença/proveniência); dono ciência/dados; prazo 2027-01-31; sem coords, G2 continua draft (`g2_closed=false`). | Ciência/dados | 2027-01-31 | Nenhuma validação G2 com I22 |
| D-T30 | **R-13/R-09 (reavaliação conjunta):** permanecem parciais/pendentes (D-T27) porque D-T25 não foi satisfeito (0 parcelas independentes pós-2017 elegíveis por bioma/estrato; I22 sem coords); revisão 2027-01-31; D-T17 ativo (nenhum IC de produto apresentado como calibrado em biomassa alta). Se G2 final não for atingido nesta janela, registrar bloqueio por fonte (falta/dono/prazo) e manter decisão. | Ciência/modelagem | 2027-01-31 | Nada fecha G2/G3 |
| D-T7-passo17 | **Retreino continua adiado:** matriz D-T7 atualizada em `docs/143`; nenhum aceite `d_t7_acceptance_v1` assinado; promoção impossível sem G2 final (gate R-02 recusa os 11); nenhuma candidata R-17 registrada/promovida; futuros retreinos, se aprovados, seriam `*_v2`/challengers; backlog R-10/R-18/R-19 mantido. | Dono do produto + ciência | Adiado | Registry 11 challengers, 0 champion |

## 12. Confirmações e decisões P do Passo 18 (registradas antes do código)

| ID | Decisão / confirmação | Dono | Prazo | Impacto |
|---|---|---|---|---|
| D-T26-confirmado | **R-12/D-T26 — resultado confirmado:** teste pareado executado (`fitofisionomia_paired_v1.json`, `c613670c…`) e decidido **`avaliado_mantido_bloqueado`** (`width_worse`: IC90 201,68→204,15; spatial R² 0,090→0,171/RMSE 71,17→67,93; LOSO margem mínima). **Não é preditor liberado**; `cat_fitofisionomia_*` segue bloqueado para retreino até F1 (treino IBGE × mapa MapBiomas) ser resolvido e novo teste pareado atender o critério; nenhum retreino/registry/champion. | Ciência/modelagem | Mantido bloqueado | Sem preditor novo |
| D-T29-confirmado | **R-06 — bloqueios formais I22/PSM e I20/AFEX:** I22 (PSM-01/02/03) e I20 AFEX (B1P1..B4P8) permanecem **bloqueio formal reaberto**, não “fontes validadas”; sem coords nenhuma das duas conta para D-T25/G2 (`g2_closed=false`). Registrar pedido de coords oficiais com licença/termos: PSM via ForestPlots.net/autores (CC BY 4.0 atual); AFEX via autores/EIDC (OGL v3); dono ciência/dados; prazo **2027-01-31**. AFEX exige também **decisão registrada sobre desenho de fertilização** (tratamentos vs controle n=4; pseudorreplicação em um sítio) antes de qualquer uso como referência. | Ciência/dados | 2027-01-31 | Nenhuma validação G2 com I22/I20 |
| D-T30-confirmado | **R-13/R-09 — estado confirmado:** permanecem **parciais/pendentes** (D-T27/D-T30); revisão 2027-01-31; D-T17 ativo (nenhum IC de produto como calibrado em biomassa alta até correção validada); sem G2 final, nada fecha R-13/R-09. | Ciência/modelagem | 2027-01-31 | Nada fecha G2/G3 |
| D-T25-nota | **D-T25 — nota operacional:** G2 final exige também `criterion_temporal` **avaliado** (`map_year≠None`) no `ceos-check`; lacuna atual permanece **Amazônia 0/30 e Cerrado 0/30** elegíveis pós-2017 (condicionais pré-2017 54/27 não contam). | Ciência/modelagem + dados | Revisão 2027-01-31 | Mantém G2 draft |
| D-T31 | **R-24/D-T24 (baixo risco):** não há novo mapa-template demandado nesta janela; D-T24 permanece (IBGE 1:250k v2026 fonte oficial per-map para estratificação/reporte, não preditor D-T26). Se estendido a outros mapas, usar `tools/audit_r24_ibge.py` preservando licença/hash/versão/paridade CRS/transform/shape e `fitofisionomia_source="ibge_raster"`; v1/v2 existentes preservados; `mapbiomas_groups_temporary_v1` (`is_ibge=false`) segue para mapas sem IBGE. | Geoespacial + ciência | Sem nova rasterização nesta janela | Nada muda em R-24 |
| D-T7-passo18 | **Retreino continua adiado:** matriz D-T7 atualizada em `docs/144` (fechados: 10a.1, 10b, D-T6/D-T13, R-08/D-T14, R-20/R-21/R-22/R-14, R-24/D-T24; parciais/bloqueios: R-06/G2, R-13, R-09/D-T30, D-T17, R-12/D-T26, R-10); nenhum aceite `d_t7_acceptance_v1` assinado; promoção impossível sem G2 final (gate R-02 recusa os 11); nenhuma candidata R-17 registrada/promovida; futuros retreinos, se aprovados, `*_v2`/challengers; backlog R-10/R-18/R-19 mantido. | Dono do produto + ciência | Adiado | Registry 11 challengers, 0 champion |

## 13. Decisões P do Passo 19 (registradas antes do código)

| ID | Decisão | Dono | Prazo | Impacto |
|---|---|---|---|---|
| D-T32 | **Model card versionado (`model_card_v1`) para G0/G7 experimental:** um card JSON versionado por artefato experimental — Produto C Paragominas 2018 v1, Produto C Paragominas 2018 v2 e conjunto canônico `reissue_v2` (bundle/challengers) — com campos obrigatórios: `schema_version=model_card_v1`, `card_id`/`artifact_type`/`artifact_version`, status `experimental=true`, `champion=false`, `mrv_ready=false`/`mrv_status="not_MRV"`, domínio efetivo (`VEGETATION_CLASSES`, `domain_kind`, `domain_classes`, `supported_classes`/`supported_classes_by_model`, `support_policy=support_min_n_v1`, `min_support_n=3`), alvo (`agb_target_v1`, definição `total`, `woody_fallback_excluded=true`), resolução/CRS/ano/fonte do mapa (para Produto C/mapa), hashes SHA-256 obrigatórios (bundle/contrato/mapa/polygon/registry/reissue_v2 conforme artefato), limitações conhecidas com ticket (F1–F4, D-T17, D-T25, R-24/D-T24, R-12/D-T26, D-T8 alvo lenhoso histórico, R-13/R-09) e `changelog` com data/commit. Validador fail-closed rejeita card sem domínio/suporte/hashes/limitações/changelog ou com alegação de MRV/champion; gerador versionado em `data/reference/validation/` com hash em `docs/145`. Fecha a lacuna de G0 apenas para o status experimental (não afirma G0 completo para MRV nem toca G2). | Modelagem + QA/geoespacial | Implementado no Passo 19 | Cards versionados; sem promoção |
| D-T33 | **G2 acceptance runner (`g2_acceptance_runner_v1`, dry-run):** o fechamento de G2 será executado por runner reproduzível quando coordenadas/fontes chegarem; por ora só dry-run/fixtures. Dado observações + `ceos-check` + relatório LOSO (`validation/source_eval.py`), valida D-T25: ≥30 parcelas independentes pós-2017 por bioma/estrato, CEOS sem falha crítica com `criterion_temporal` avaliado (`map_year≠None`), coords ≤30 m/≥4 casas, área ≥0,25 ha, H/WD documentados ou `tree_source_v1` reproduzível, exclusão do holdout I08, sítios nunca usados em ajuste, cobertura OOF/leakage do LOSO; saída `status=closed|blocked` com falhas por fonte/estrato. **Nunca** retorna `g2_closed=true` sem flag explícita `real_data_confirmed=true`; execução atual (sem flag) é dry-run/blocked; testes com fixture bloqueada e fixture sintética que cumpre critérios (espera blocked no atual e closed na sintética com `real_data_confirmed=true`). | Ciência/modelagem + QA | Implementado no Passo 19 | Nenhum G2 final gerado |
| D-T34 | **R-13/R-09 — protocolo de aceite pré-definido (sem executar sem dados):** **R-09:** fechamento exige cobertura IC90 empírica **85–95%** em sítios independentes pós-2017, reportada por bioma/estrato com `n` explícito e largura média do IC, sob `cv_plus`/`grouped_conformal`, respeitando D-T17 (nenhum IC de produto apresentado como calibrado em biomassa alta até correção validada em sítios independentes) e D-T30/D-T27. **R-13:** fechamento exige validação de estoque/IC do Produto C em sítios independentes dentro/ao redor do polígono, com soma Σ densidade×área conferindo (`stock_sum_check.matches=true`), `uncertainty` D-T10 com componentes `covered_components`/`not_covered_components` declarados (ausente=`not_available`, nunca zero), `fitofisionomia_source`/status e AOA reportados, n mínimo de projeto (≥30 parcelas independentes) e sem sítios do holdout I08; aceite só com execução real e decisão registrada. Sem dados elegíveis, status permanece `blocked` e nenhum número de aceitação é produzido. | Ciência/modelagem + QA | Protocolo registrado; execução aguarda G2/D-T25 | R-13/R-09 seguem parciais |
| D-T35 | **R-06 — desbloqueio operacional e templates:** consolidar o ledger de bloqueios a partir de `g2_pass18_report_v1.json` em tabela única (fonte, o que falta, licença, dono, prazo 2027-01-31/2027-02-10, próximo comando) e montar templates de pedido pré-preenchidos com checklist CEOS e contrato de ingestão para I19 ForestPlots, I20 AFEX (coords + decisão de fertilização), I23 ForestGEO, I21 GEO-TREES, I16 Zimbres (plot-level), I17 Costa, I18 Sano e coords PSM I22. Buscar apenas fontes publicamente acessíveis por comando/API read-only; o que exigir login/pedido permanece bloqueio formal — não simular acesso nem inventar coordenadas. Qualquer resposta de dados entra por `ceos_source_checklist_v1` + SHA-256 + ingestão canônica (`tree_source_v1`/`tree_reproducible=true` se tree-level) + LOSO real sob baseline idêntica; sem dados reais, G2 continua draft (`g2_closed=false`). | Ciência/dados | Contínuo; prazos 2027-01-31/2027-02-10 | Retomada operacional; sem G2 fechado |
| D-T7-passo19 | **Retreino continua adiado:** matriz D-T7 atualizada em `docs/145` (fechados: 10a.1, 10b, D-T6/D-T13, R-08/D-T14, R-20/R-21/R-22/R-14, R-24/D-T24; parciais/bloqueios: R-06/G2, R-13, R-09/D-T30, D-T17, R-12/D-T26, R-10); nenhum aceite `d_t7_acceptance_v1` assinado (aceite não pode cobrir mudança de população não diagnosticada); promoção impossível sem G2 final (gate R-02 recusa os 11); 0 champion; candidatas R-17 não registradas; futuros retreinos, se aprovados, `*_v2`/challengers; backlog R-10/R-18/R-19 mantido. | Dono do produto + ciência | Adiado | Registry 11 challengers, 0 champion |

## 14. Decisões P do Passo 20 (registradas antes do código)

| ID | Decisão / confirmação | Dono | Prazo | Impacto |
|---|---|---|---|---|
| D-T36 | **G6/QA — varredura de rasters históricos (read-only):** aplicar `qa_raster_map` a todos os rasters de mapa/validação em `data/processed/` (ex.: `par2018_agb_5km*`, `local_model_par*`, `par2025`, `_regenerated_5km` etc.) e gravar relatório versionado `qa_raster_sweep_v1.json` com, por raster, CRS/grade/alinhamento, contagem finitos/NoData/zero/faixa/bordas, anomalias com `flag`+`reason` e SHA-256. Nenhum raster é alterado/regravado; discrepâncias viram achados com dono/ticket (não mascaradas); agregação testada. `mrv-check --map-raster` existente segue como caminho de checagem individual; o sweep é diagnóstico read-only e não fecha G6 plenamente. | QA + geoespacial | Executado no Passo 20 | Relatório versionado; sem alterar rasters |
| D-T37 | **Drill de reprodutibilidade:** regenerar em diretório temporário/controlado, com `--reissued-at`/`--generated-at` fixos iguais aos originais (e caminhos relativos equivalentes), os artefatos derivados versionados (`reissue_v2` contratos/relatórios/bundles, `ready_r04_v3.csv`+manifesto, model cards) e comparar SHA-256 com os commitados. O que é determinístico (contratos JSON, relatórios/manifestos, cards com timestamp fixo) deve conferir byte-a-byte; `.joblib` pode não ser byte-idêntico entre execuções (joblib/sklearn) — nesse caso registrar hashes das execuções, o que é estável (contrato/hashes lógicos) e o que não é, como em `docs/133 §6.5`. Divergência inesperada em artefato determinístico é achado antes de qualquer mudança; nenhum arquivo histórico é sobrescrito (saída somente em tmp). | Engenharia + QA | Executado no Passo 20 | Evidência de reprodutibilidade; sem tocar histórico |
| D-T38 | **R-06 — re-tentativa automatizada read-only de acesso:** reexecutar por comando/API pública as checagens das 10 fontes do ledger (I22 Mendeley; I20 EIDC/PDF/GitHub; I19 DOI/registro ForestPlots; I23 ForestGEO; I21 GEO-TREES; I16 Figshare; I17 Costa; I18 Sano/Bispo; I10/I07 quando aplicável), com saída e SHA-256 por checagem, e gravar `r06_block_ledger_v2.json` novo (preservando v1) com resultado da rodada, dono/prazos mantidos (2027-01-31/2027-02-10) e `readonly_retry_2026_12_18`. Nada de login/simulação; se coordenadas/dados elegíveis surgirem, entrada obrigatória por `ceos_source_checklist_v1` + SHA-256 + ingestão canônica (`tree_source_v1`/`tree_reproducible=true` se tree-level) + LOSO real + `g2_acceptance_runner_v1` (só o runner fecha G2 com `real_data_confirmed=true`). Se nada surgir, manter G2 `draft` (`g2_closed=false`, `promotion_eligible=false`, 0 elegível) e registrar a rodada como bloqueio. | Ciência/dados + engenharia | Executado no Passo 20; prazos mantidos | Ledger v2; sem G2 fechado |
| D-T7-passo20 | **Retreino continua adiado:** matriz D-T7 atualizada em `docs/146` (fechados: 10a.1, 10b, D-T6/D-T13, R-08/D-T14, R-20/R-21/R-22/R-14, R-24/D-T24, G0/G7 experimental; parciais/bloqueios: R-06/G2, R-13, R-09/D-T30, D-T17, R-12/D-T26, R-10); nenhum aceite `d_t7_acceptance_v1` assinado; promoção impossível sem G2 final (gate R-02 recusa os 11); 0 champion; candidatas R-17 não registradas; futuros retreinos `*_v2`/challengers; backlog R-10/R-18/R-19 mantido; R-24/R-12 só reabre generalização para novo mapa se houver necessidade real (D-T31). | Dono do produto + ciência | Adiado | Registry 11 challengers, 0 champion |

## 15. Decisões P do Passo 21 (registradas antes do código)

| ID | Decisão / confirmação | Dono | Prazo | Impacto |
|---|---|---|---|---|
| D-T39 | **G6/QA — política de severidade, triagem dos warns e QA de tabelas (read-only):** política: `fail` é anomalia bloqueante; `warn` só é **esperado** quando (a) a checagem é `valores_finitos`/`bordas`, (b) `n_anomalies=0` (sem `zero_agb`/`acima_faixa`/`raster_sem_crs`/`raster_unreadable`) e (c) o padrão de NoData é estrutural de domínio/recorte (fração de NoData ≥0,10 do raster ou todo NoData dentro de faixa externa de 4 células), com borda <0,5 explicada pelo mesmo NoData; qualquer outro warn vira **anomalia com dono e ticket**. G6 só pode ser declarado **parcial** enquanto houver qualquer `fail` ou warn não classificado; a triagem não fecha G6 plenamente. Entregas: `g6_raster_warn_triage_v1.json` derivado de `qa_raster_sweep_v1.json` (por raster: padrão/motivo, esperado×anomalia, dono, ticket e próximo comando; sem regravar rasters) e `qa_table_sweep_v1.json` aplicando `qa_predictions` read-only a `ready.csv`, `features_ready.csv`, `total/*.csv`, `ready_r04_v2/v3` e `g2_loso_predictions_v1.csv` (finitos/faixa/NoData/duplicatas/temporal/zero×NoData×fora do domínio, anomalias com `flag`+`reason`+dono/ticket, SHA-256 por tabela); testes de agregação/triagem sem alterar arquivos. | QA + geoespacial | Executado no Passo 21 | Triagem versionada; G6 permanece parcial; achados com dono/ticket |
| D-T40 | **R-06 — orquestrador de intake (dry-run) e ledger v3:** comando único reproduzível `tools/r06_intake.py` (módulo `validation/r06_intake.py`): SHA-256 dos brutos + `ceos_source_checklist_v1` → ingestão canônica (valida `tree_source_v1` e só concede `tree_reproducible=true` com metadados completos, sem inventar coeficientes) → LOSO real via `validation/source_eval.py` (`evaluate_leave_one_source_out`, pré-processamento ajustado só no treino) → `g2_acceptance_runner_v1` (`evaluate_g2_acceptance`). `--dry-run` não escreve ingestão/ledger e força `real_data_confirmed=false` (nunca fecha G2); sem `real_data_confirmed=true` o runner nunca retorna `closed`. Ao ingerir fonte real com `real_data_confirmed=true`, atualização do bloco em `r06_block_ledger_v3.json` (status/checklist/hash/bruto/etapas/LOSO/runner) sem sobrescrever v2. Nenhum login/simulação de acesso; saída versionada com hashes por etapa; testes de fixture bloqueada→`blocked` e fixture que cumpre D-T25 + `real_data_confirmed`→`closed`, e mecanismo v3 em tmp. | Ciência/dados + engenharia | Executado no Passo 21 | Orquestrador testado; G2 segue draft; ledger v2 preservado |
| D-T41 | **G7 — auditoria read-only de rastreabilidade (parcial):** escopo desta rodada = conferir hashes dos JSONs de `data/reference/validation/` e `data/manifests/` contra índice versionado (`g7_traceability_index_v1.json`), verificar que hashes documentados em `docs/NNN` conferem, que ADRs referenciados, model cards (`model_card_v1`) e changelog existem, e que nenhum artefato histórico foi alterado (`git status --porcelain -- data/`, `git diff -- data/`, hashes de registry/bundles/ready/reissue/cards). `tools/audit_g7_traceability.py` é somente leitura e gera `g7_traceability_v1.json` com `status=ok|divergente`, lista de arquivos/canonical hashes e estado git; teste com índice íntegro e adulterado em tmp. G7 permanece **parcial** (promoção justificada só com G2 final); nenhum artefato histórico é modificado para passar a auditoria. | QA + ciência | Executado no Passo 21 | Auditoria versionada; G7 parcial honesto |
| D-T7-passo21 | **Retreino continua adiado:** matriz D-T7 atualizada em `docs/147` (fechados: 10a.1, 10b, D-T6/D-T13, R-08/D-T14, R-20/R-21/R-22/R-14, R-24/D-T24, G0/G7 experimental; parciais/bloqueios: R-06/G2, R-13, R-09/D-T30, D-T17, R-12/D-T26, G6, G7, R-10); nenhum aceite `d_t7_acceptance_v1` assinado; promoção impossível sem G2 final (gate R-02 recusa os 11); 0 champion; nenhuma candidata R-17 registrada/promovida; futuros retreinos, se aprovados, `*_v2`/challengers; R-13/R-09 sem número de aceitação antes de dados reais (D-T17 ativo); R-24/D-T24 e D-T31 inalterados; backlog R-10/R-18/R-19/R-17 mantido com motivo. | Dono do produto + ciência | Adiado | Registry 11 challengers, 0 champion |


