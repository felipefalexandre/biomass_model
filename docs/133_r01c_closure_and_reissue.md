# 133 — Fechamento de R-01c: matriz de aceite, desvios, achados e decisões P

**Data:** 2026-12-15 · **Commit-base:** `f885098` · **Natureza:** auditoria +
reemissão versionada de contratos + início controlado de R-05.
**Baseline de testes corrigido:** o plano citava **203**; a suíte medida no início
desta rodada era **242 passed, 0 failed, 0 skipped, 1 warning** (Pydantic em
`planetary_computer`) e terminou em **259 passed** com os testes novos desta rodada.

**Regra de leitura:** este documento separa explicitamente (a) o que foi **observado**,
(b) o que é **decisão registrada** e (c) o que permanece **lacuna/pendência**. Nenhuma
decisão foi aplicada em código antes de estar escrita na seção 5.
**Continuação (Passos 6–9):** fechamento de R-05, R-03, R-04 e gate R-02 em `docs/134`.

---

## 1. Estado de R-01 e R-01c

- R-01a/R-01b (domínio canônico e fail-closed em contrato, treino, inferência, mapa,
  Produto C, `mrv-check` e CLI) estão implementados e cobertos por testes; ver `docs/132`
  §3.1–3.8 e `docs/130` R-01.
- **R-01c-audit:** concluída em `docs/132` (somente leitura).
- **R-01c-reissue:** **pendente no início desta rodada**; executada na seção 6 com
  **saída versionada** (`reissue_v1`), sem sobrescrever os 11 bundles originais.
- **R-05:** iniciada na seção 7 apenas nos dois gaps bloqueantes identificados
  (CRS ausente e decomposição zero/fora do raster); o restante de R-05 continua aberto.

## 2. Matriz de aceite de R-01 (critérios de `docs/130`)

| # | Critério de aceite | Status | Evidência | Lacuna |
|---|---|---|---|---|
| C1 | Teste de fluxo completo contrato→treino→mapa→polygon→mrv prova classes canônicas dentro/fora | **parcial** | Cobertura por etapa: `tests/test_contract.py` (24 classes, `domain_kind`), `tests/test_train_field.py` (domínio no treino, `supported_classes`), `tests/test_map.py` (máscaras `outside/unsupported/missing`, `domain_kind`), `tests/test_polygon_raster.py` (canônico, NoData, sem suporte), `tests/test_mrv.py` (G4 canônico), `tests/test_cli_domain.py` (wiring CLI) | **Não existe um único teste ponta a ponta** que encadeie as cinco etapas com o mesmo contrato. As etapas estão provadas isoladamente. Registrado como lacuna de teste (não de código). |
| C2 | Nenhuma referência de default `(3,4)` em código de produto | **atendido com ressalvas** | `contract.py` resolve `domain_classes` para `canonical_domain_classes()` (`_UNSET`/`None`); `training/field.py:210-215` idem; `training/inference.py:37` usa `contract_domain`; `inference/map.py:298-306` usa o contrato; `aggregation/polygon.py:234-241` idem; `mrv.py:50-55` idem; CLI `_parse_domain_classes(None)` → canônico. Testes: `test_contract.py`, `test_train_field.py`, `test_map.py`, `test_polygon_raster.py`, `test_mrv.py`, `test_cli_domain.py`. | Ocorrências legadas de `(3,4)` permanecem fora da máscara de produto (seção 4.1): `features.py:397,462,563`, `inference/map.py:178`, `land_context.py:66`, `observation_features.py:242`, `stratification/reconcile.py:46`, `degradation.py:60,84,88`. Estão documentadas em `docs/132` §3.4 e pinadas por testes de feature/degradação/estratificação; **não** são default de máscara de produto. |
| C3 | Artefatos reemitidos com `domain_classes` não nulo | **atendido (sidecar)** | Seção 6: 11 bundles reemitidos em `data/processed/features/train_611_temporal/reissue_v1/`, com `domain_classes` = 24 canônicas, `domain_kind="canonical"`, `supported_classes` observadas, `contract_sha256`, hash do bundle original e `domain_source`. Relatório: `data/reference/model_registry/reissue_v1.json`. | O `registry.json` **não** foi alterado; os reemitidos são artefatos sidecar/versionados até decisão de política de crescimento (D2). |
| C4 | Relatório de `dropped_outside_domain` por bundle | **atendido** | Seção 6.3: 0 linhas fora do domínio em cada um dos 11 CSVs de treino (os CSVs já vêm de `total/` com `vegetation_filter=true`). O `total/summary.json` registra **12** IFN não vegetadas removidas antes (7 classe 33, 3 classe 29, 1 classe 25) e 0 em Maracá. | O valor "0" é trivialmente verdadeiro porque o filtro já ocorreu na harmonização; o relatório declara isso explicitamente para não confundir com prova de compatibilidade. |
| C5 | Nenhum registro sai de `challenger`; nenhum champion | **atendido** | `registry.json`: 11 modelos, `statuses={'challenger'}`. Nenhuma chamada de `promote_model`/`register_model` nesta rodada. | — |
| C6 | Nenhum artefato histórico sobrescrito | **atendido** | `metrics_sha256` dos 11 confere com o registry; hashes dos `.joblib` originais registrados antes/depois; saída nova em `reissue_v1/`. `git diff --name-only -- data/` era vazio no início; o diff final contém apenas artefatos **novos** (seção 8). | — |

## 3. Desvios em relação ao plano

| # | Desvio | Justificativa | Pendência |
|---|---|---|---|
| V1 | R-01c foi executado inicialmente **só como auditoria** (docs/132), não como reemissão. | Correto não pular para reemissão antes das decisões P; mas a etapa deve ser lida como **R-01c-audit concluída / R-01c-reissue pendente** até a seção 6. | Fechado nesta rodada pela seção 6. |
| V2 | `docs/132` recomendou **retreino = yes** para os 11. | É recomendação, não decisão. Retreinar agora repetiria F1–F3 e geraria 11 challengers com os mesmos defeitos. A ordem correta é reemissão de contrato → decisões de feature → R-05 → retreino. | D2 registra "reemissão agora, retreino depois". |
| V3 | Baseline de testes do plano era 203. | A suíte tinha 242 testes no início da rodada (o número do plano estava desatualizado) e 259 ao final, com os 17 testes novos de reemissão e Produto C. | Corrigido no cabeçalho; `docs/130` não citava 203 literalmente, então não houve número a corrigir ali. |
| V4 | Achados novos (fitofisionomia e `ls_*`) não estavam em nenhum R-item. | Sem ticket, R-05 poderia "passar" ignorando `unknown` no mapa. | F1/F2 com tickets R-20/R-21 (seção 4). |
| V5 | O schema de evidência de promoção de R-02 não menciona `domain_kind`/`supported_classes`. | São exatamente os campos ausentes nos 11 contratos. | Incluir no schema de R-02 antes do gate (ticket R-23). |
| V6 | O smoke de dados reais (`total/`, 599 linhas) não estava confirmado. | Executado agora em modo read-only (seção 3.1). | Fechado. |
| V7 | R-11 é necessária já em R-05 para a política de "sem cálculo". | R-05 não pode inventar suporte; `supported_classes` precisa de origem versionada. | D3 resolve a origem; a política de "sem cálculo" por classe continua R-11. |

### 3.1 Smoke read-only em `total/` (executado)

`data/processed/features/train_611_temporal/total/summary.json`:

- IFN: **590** linhas; `excluded_non_vegetation=12` (7 classe 33, 3 classe 29, 1 classe 25);
  `total_mean=53.56`, `woody_mean=48.12`, `nonwoody_mean=5.43`;
  `quality.estimated_nonwoody=590`.
- Maracá: **9** linhas; `excluded_non_vegetation=0`; `total_mean=261.30`.
- `target=agb_total_mg_ha`; `method=woody + nonwoody_default_v1`; `vegetation_filter=true`.
- Total = **599** linhas (590 + 9), como no plano.

Distribuição de classes observada:

| arquivo | n | classes (n) |
|---|---:|---|
| `ifn_features_total.csv` | 590 | 3:189, 4:118, 6:17, 9:2, 11:34, 12:20, 15:187, 21:12, 32:1, 39:8, 41:2 |
| `maraca_features_total.csv` | 9 | 3:9 |

Todas as classes estão em `VEGETATION_CLASSES` (24). Nenhuma classe excluída (23,24,25,29,
30,31,33,34,75,91) sobrevive ao filtro. O total tem **11 classes com suporte** e **13 sem
suporte** (5,7,20,35,40,46,47,48,49,50,62,77,84), consistente com `docs/128`/`docs/130`
R-11.

## 4. Achados novos e classificação

### 4.1 Ocorrências legadas de `(3,4)` (grep, `src/`)

| Arquivo:linha | Papel | Classificação |
|---|---|---|
| `features.py:397` (`build_field_table`), `:462` (`build_training_table`), `:563` (`build_landsat_field_table`) | default de filtro de domínio na extração de features; `mb_domain_*` | **legado de feature**; documentado em `docs/132 §3.4`; coberto por testes de feature/land_context (que pinam a semântica antiga). Não é máscara de produto. |
| `inference/map.py:178` (`_mb_history`) | `mb_domain_years` (feature), não a máscara | **legado de feature**; coberto por `tests/test_land_context.py`/`test_map.py`. |
| `land_context.py:66` | `mb_domain_frac` (feature) | **legado de feature**; coberto por `tests/test_land_context.py:52`. |
| `observation_features.py:242` | `mb_domain_years` (feature) | **legado de feature**; coberto por `tests/test_observation_features.py:96`. |
| `stratification/reconcile.py:46` | regra específica de reconciliação fitofisionomia×MapBiomas | **legado de estratificação**; coberto por `tests/test_allometry_stratification.py:71`. Não é máscara de produto. |
| `degradation.py:60,84,88` | classes de referência do estimador de degradação (floresta/savana) | **legado de degradação**; coberto por `tests/test_degradation.py` e `tests/test_ndfi.py`. Não é máscara de produto. |

**Conclusão C2:** os caminhos de **máscara de produto** não têm mais default `(3,4)`. As
ocorrências restantes são semânticas de features/degradação/estratificação, documentadas e
pinadas por teste. A decisão D1 congela essa semântica como legado, sem alterá-la nesta
rodada.

### 4.2 F1 — `cat_fitofisionomia_group_*`: treino IBGE × mapa MapBiomas

- **Observado:** no treino, `fitofisionomia_group` vem da IBGE
  (`forest`/`savanna`/`ecotone`/`unknown`) e não é função determinística da classe
  MapBiomas. Exemplos: Amazônia classe 6 → 11 forest / 4 savanna; Cerrado classe 4 →
  26 forest / 79 savanna / 10 unknown. No mapa, `_encode_categoricals` faz
  `3→forest`, `4→savanna`, **resto→unknown** (`inference/map.py:133-136`).
- **Impacto:** pixels de classe 6, 11, 12, 15, 21, 32, 39, 41 recebem `unknown` no mapa,
  embora no treino tenham recebido `forest`/`savanna`/`ecotone`. O bloco de 4 one-hot é
  semanticamente incompatível treino↔mapa.
- **Classificação:** **bloqueante de retreino** (é preciso redefinir o bloco ou levar
  IBGE ao mapa). **Bloqueante de R-05 apenas para o requisito "por fitofisionomia"** se o
  relatório do Produto C tentar rotular `by_fitofisionomia` a partir de MapBiomas; o
  Produto C deve exigir um raster IBGE explícito ou declarar a ausência.
- **Ticket:** R-24 (P1, junto de R-12).

### 4.3 F2 — 6 bundles Landsat falham no mapa com `KeyError` nos 32 `ls_*`

- **Observado:** `check_features` levanta `KeyError` listando
  `ls_blue…ls_afri2100` para `s2_landsat_*` e `landsat_ref_*`; `build_cell_features`/
  `build_features_30m` nunca produzem `ls_*`.
- **Impacto:** os 6 modelos não podem alimentar `predict_map`/`predict_map_30m`. Só são
  utilizáveis em inferência tabular com CSV que contenha `ls_*` (ex.: tabela congelada
  pré-2017).
- **Classificação:** **bloqueante de retreino** para uso em mapa; **não bloqueante de
  R-05** (R-05 consome um raster de mapa de um modelo compatível; os Landsat simplesmente
  não são candidatos). **Fora do P0** como capacidade de pipeline.
- **Ticket:** R-20 (P2): extrator Landsat de mapa com paridade comprovada com
  `extract_landsat_training.py`.

### 4.4 F3 — `history_start=2004` quebraria a paridade se reextraído

- **Observado:** `features.py:465` tem `history_start=2004`; os CSVs atuais têm início
  implícito 2007 (359/361) e 2008 (2). O mapa usa `start=2007, end=year-1`
  (`inference/map.py:254-256,491-493`).
- **Impacto:** reextrair features com o default `2004` produz `mb_history_years` e
  `mb_domain_*` diferentes, quebrando a paridade treino↔mapa dos modelos atuais.
- **Classificação:** **bloqueante de retreino** (registrar `history_start` efetivo e
  alinhar default ao mapa antes de qualquer reextração). **Não bloqueante de R-05**
  (R-05 consome o raster já produzido).
- **Ticket:** R-21 (P1): alinhar default a 2007 e registrar a janela no contrato/feature
  metadata.

### 4.5 F4 — `by_class` omite classes com `n<3`

- **Observado:** `training/field.py:309,319` só reporta classes com `sum>=3`. Nos 11
  modelos, `by_class` tem 5 classes na Amazônia e 7 no Cerrado, embora o treino tenha 8 e
  9 classes com suporte.
- **Impacto:** relatório subestima a cobertura de classes; classes 21/32/41 e 9/41 não têm
  métrica por classe.
- **Classificação:** **não bloqueante** de retreino nem de R-05; lacuna de relatório de
  treino. **Ticket:** R-22 (P2).

### 4.6 F5 — Produto C assume EPSG:4326 quando o polígono não tem CRS

- **Observado:** `aggregation/polygon.py:44-45` faz
  `if gdf.crs is None: gdf = gdf.set_crs("EPSG:4326")`.
- **Impacto:** um polígono sem CRS é reinterpretado como WGS84; a área e a interseção
  podem ficar erradas sem erro. O plano exige "CRS ausente rejeitado (não assumido)".
- **Classificação:** **bloqueante de R-05**; corrigido na seção 7 com teste que
  caracteriza o comportamento anterior.

### 4.7 F6 — Produto C não decompõe zero nem área fora do raster

- **Observado:** `aggregation/polygon.py` reporta `outside_domain_class`,
  `unsupported_class`, `degraded_ndfi`, `outside_aoa`, `nodata_or_cloud`; **não** reporta
  `zero_agb_*` nem `outside_raster_*`. `raster_inside_area_ha` é aproximado por
  `inside_cells * cell_area` (`:465`).
- **Impacto:** zero (AGB válido igual a 0) e NoData podem ser lidos como a mesma coisa;
  área do polígono fora da extensão do raster fica diluída em `area_excluded_ha`.
- **Classificação:** **bloqueante de R-05**; corrigido parcialmente na seção 7.

## 5. Decisões P registradas (antes do código)

> Status: **registradas nesta rodada** como decisão de engenharia, sujeitas a aceite
> formal do usuário para virarem política permanente. Foram escolhidas as opções menos
> invasivas (não alteram features nem sobrescrevem histórico).

### D1 — `mb_domain_years` / `mb_domain_frac`: congelar como legado `[3,4]` documentado

- **Decisão:** **não** redefinir nem versionar agora. As features continuam com a
  semântica `{3,4}` e passam a ser declaradas explicitamente como **legado** no contrato
  reemitido (`feature_semantics`/`domain_source`), no model card e em `docs/132`.
- **Rationale:** redefinir para `VEGETATION_CLASSES` mudaria a distribuição de features e
  exigiria retreino; a máscara canônica é aplicada pelo contrato (não por essas features).
  Criar `mb_vegetation_years` é uma feature **nova**, que só entra em um challenger de
  retreino futuro.
- **Consequência:** nenhum código de feature muda nesta rodada. A divergência
  `mb_domain_frac` vs `mb_vegetation_frac` (−0,356 Cerrado; −0,553 Amazônia) fica
  documentada como limitação conhecida do legado.

### D2 — Reemissão dos 11: somente contrato/metadados agora

- **Decisão:** reemitir **contrato + metadados** em `reissue_v1/`, preservando os bundles
  originais e o `registry.json`. **Não** retreinar agora.
- **Rationale:** retreinar antes de resolver F1–F3 reproduziria os mesmos defeitos e
  criaria 11 challengers novos com os mesmos problemas. O retreino entra depois de
  R-06/R-07/R-08 e das correções de feature.
- **Política de crescimento do registry (se houver retreino futuro):** novos `model_id`
  com sufixo de versão (`*_v2` ou `*_r01c`), antigos preservados; nenhum `champion` sem
  G2; o registry pode crescer para 22+ registros, mas a promoção continua bloqueada por
  ADR-0033/G2.
- **Consequência:** os reemitidos são sidecar; `model-list` continua mostrando os 11
  originais. O relatório de reemissão é a evidência de C3.

### D3 — Origem de `supported_classes` para R-05/R-11

- **Decisão:** `supported_classes` vem do **contrato do bundle reemitido**, derivado das
  classes observadas no CSV de treino congelado e registrado em
  `data/reference/model_registry/reissue_v1.json` (com hash do CSV). R-05 lê do contrato;
  se ausente, reporta `supported_classes=None`/"desconhecido" e **não** assume suporte.
- **Rationale:** evita lista externa não versionada e mantém rastreabilidade
  CSV→classes→contrato→Produto C.
- **Consequência:** a política de "sem cálculo" por classe continua R-11; R-05 apenas
  propaga o que o contrato declara.

**Precedência de contrato (alinhada em 2026-12-15 a `contract.resolve_contract`, 3 casos):**
(1) sidecar presente + embutido presente → sidecar só prevalece se `contract_digest`
idêntico ao embutido; divergência é erro fail-closed; (2) sidecar sem embutido → exige hash
declarado no bundle (`metadata.reissue.contract_sha256`/`metadata.contract_sha256`)
conferindo com o sidecar; (3) sem sidecar → usa o embutido (ou `missing`, rejeitado no
fluxo de produto). **Upgrade de bundle legado = `reissue_bundle`; sidecar ao lado de
legado embutido falha** (`tests/test_contract_sidecar.py:82`, caso de inferência em `:173`,
sidecar sem hash declarado em `:112`). Detalhes em `docs/134 §1.2`.

## 6. Reemissão de contratos (R-01c-reissue)

**Status:** executada como sidecar em `reissue_v1`. Nenhum retreino, recalibração ou
promoção. `registry.json` não foi escrito (hash antes/depois idêntico). Os 11 bundles
originais e os 11 `.metrics.json` foram re-hasheados depois da execução e permanecem
byte-a-byte iguais.

### 6.1 Comando executado

```text
python tools/reissue_challenger_contracts.py \
  --registry data/reference/model_registry/registry.json \
  --out-dir data/processed/features/train_611_temporal/reissue_v1 \
  --report data/reference/model_registry/reissue_v1.json \
  --total-summary data/processed/features/train_611_temporal/total/summary.json
```

Saída (resumo): `models=11`, `dropped_outside_domain=0`,
`registry_sha256=99d8ce3c4315a78dc4f9efd26c302b98846209c0d71b6349287637c8e1b7231d`.
Implementação: `src/biomass_model/model_registry/reissue.py` (`sha256_file`,
`contract_digest`, `observed_classes`, `reissue_contract`, `reissue_bundle`,
`reissue_registry_contracts`) e script em `tools/reissue_challenger_contracts.py`.

### 6.2 O que mudou no contrato reemitido

Cada contrato em `reissue_v1/` agora tem (ver `reissue_contract`):

- `domain_classes` = 24 classes de `VEGETATION_CLASSES`; `domain_kind="canonical"`;
- `supported_classes` = classes efetivamente observadas no CSV de treino congelado,
  restritas ao domínio (D3);
- `domain_source` = `biomass_model.vegetation_mask.VEGETATION_CLASSES (...)`;
- `feature_semantics` declarando `mb_domain_years`/`mb_domain_frac` como legado `{3,4}` (D1);
- bloco `reissue` com `version`, `reissued_at`, `original_contract_sha256`,
  `original_bundle_sha256`, `source_csv`, `source_csv_sha256`, `retrained=false`,
  `promoted=false` e nota de que o modelo não foi retreinado.

O hash do contrato é o SHA-256 do JSON canônico (`sort_keys`, sem espaços). O mesmo hash
é gravado no `metadata.reissue` do bundle novo e no relatório. Os arquivos `.contract.json`
ao lado dos bundles são a via de leitura sem carregar o `.joblib`.

### 6.3 Os 11 challengers (prefixos de 16 caracteres; hashes completos no relatório)

`data/reference/model_registry/reissue_v1.json`
(`sha256=bb1f8b47f66e694a57cab5b08595211d24be551fd4c4385545cbea9dfd9ff771`,
`generated_at=2026-12-15T17:42:12+00:00`):

| model_id | classes com suporte | dropped | contract_sha256 | bundle original | bundle reemitido |
|---|---|---:|---|---|---|
| `s2_strict_amazon_baseline` | 3, 6, 11, 12, 15, 21, 32, 41 | 0 | `3260f6f4e696f846` | `b62b3e3928127cc9` | `66f96387bd2df05d` |
| `s2_strict_amazon_maraca` | 3, 6, 11, 12, 15, 21, 32, 41 | 0 | `3c7eeaddbf1321f8` | `033c89319a7738c5` | `9497d91a46148e13` |
| `s2_strict_cerrado` | 3, 4, 9, 11, 12, 15, 21, 39, 41 | 0 | `42edc679aad8e0e2` | `b8f7d00d768c97f9` | `0d19fc657642cdff` |
| `s2_strict_matched_amazon_baseline` | 3, 6, 11, 12, 15, 32, 41 | 0 | `cec916b32d1b89d8` | `fc3fb47a9b1507cf` | `2bb3635e0def6aa6` |
| `s2_strict_matched_amazon_maraca` | 3, 6, 11, 12, 15, 32, 41 | 0 | `4f2d0ce42a100a87` | `5d2c622edde74955` | `fd347458abbc006b` |
| `s2_landsat_amazon_baseline` | 3, 6, 11, 12, 15, 32, 41 | 0 | `d934c2abb811c2a4` | `bf55a5f849775e25` | `37e9227fb152d2a4` |
| `s2_landsat_amazon_maraca` | 3, 6, 11, 12, 15, 32, 41 | 0 | `ab3c930c6b40a06d` | `fb735cf941b211a6` | `f03b40dd24c8a263` |
| `s2_landsat_cerrado` | 3, 4, 9, 11, 12, 15, 21, 39, 41 | 0 | `5ea8203fa57aae6d` | `b251abdcafac182f` | `50adfc4d2ccb06cd` |
| `landsat_ref_amazon_baseline` | 3, 6, 11, 12, 15, 32, 41 | 0 | `5f165679e579c2f2` | `a6227c36dba0e1b6` | `ed24c60f06578c43` |
| `landsat_ref_amazon_maraca` | 3, 6, 11, 12, 15, 32, 41 | 0 | `cf2f6e1407d5a0c5` | `508d8ef3325b84c6` | `29f5fa70f3204137` |
| `landsat_ref_cerrado` | 3, 4, 9, 11, 12, 15, 21, 39, 41 | 0 | `72d0d62a017625d4` | `e8541a99ebc19375` | `1c2067f71d10ccd6` |

Exemplo de rastreabilidade completa (`s2_strict_cerrado`): `contract_sha256=42edc679aad8e0e2dd350a4fede00358bfd9b0bc99f22e35be9b3176297f393d`,
`original_contract_sha256=ba649e019f061f2f467e590e48939206576c3d7609a99b41e645ac8e2bda9e16`,
`original_bundle_sha256=b8f7d00d768c97f9b51f279d654e0e0274eebd05befe572d70aacdd909dae9d5`,
`source_csv_sha256=57b058809aaedbd176b914016a00ddbd75dc0d6e12ae71740638370003f2287b`.

### 6.4 `dropped_outside_domain` e o filtro prévio

O valor **0** em todos os 11 não é prova de compatibilidade treino↔mapa: os CSVs de
treino já vêm de `total/`, cujo `summary.json`
(`sha256=7d6d65e6b594baee7ff7b9888d160889e98e383ce6fa7a9c9707dc3af9d5b4a4`) registra
`vegetation_filter=true`, **12** exclusões não vegetadas no IFN (7 classe 33, 3 classe 29,
1 classe 25) e **0** em Maracá. O relatório repete essa evidência em
`upstream_vegetation_filter` e em `conventions.dropped_outside_domain`. O valor é
calculado de novo a partir do CSV (`mapbiomas_class` fora do domínio), agora com a
explicação explícita.

### 6.5 Integridade e política de versionamento

- `registry.json` não foi alterado (`sha256` idêntico antes/depois; 11 status
  `challenger`; nenhum `champion`).
- Bundles e métricas originais: inalterados (verificação por hash antes/depois).
- Artefatos novos: `reissue_v1/<model_id>.joblib` e `.contract.json` (22 arquivos) +
  `data/reference/model_registry/reissue_v1.json`.
- **Política de Git:** `data/processed/` é ignorado (`.gitignore:16`); portanto os
  bundles/contratos reemitidos são artefatos locais reproduzíveis, não versionados no
  Git. O que entra no Git é o relatório com todos os hashes e o script de reprodução.
  Isso é coerente com a regra de manter artefatos grandes fora do Git; qualquer pessoa
  reproduz os arquivos com o comando de 6.1 e confere os hashes.
- Nenhum mapa antigo foi reescrito; mapas históricos permanecem **legado sem máscara de
  domínio** (contrato original com `domain_classes=None`).
- **Reprodutibilidade:** o `contract_sha256` é determinístico para o mesmo
  `--reissued-at` (o timestamp entra no contrato) e o hash do bundle original é estável;
  o `.joblib` reemitido pode não ser byte-idêntico entre execuções do joblib/sklearn, por
  isso o relatório registra o `sha256` do artefato arquivado. O `--dry-run` calcula tudo
  sem gravar arquivos (teste `test_reissue_registry_dry_run_writes_nothing`).

## 7. Início de R-05 (gaps bloqueantes)

Escopo desta rodada: apenas os dois achados bloqueantes de R-05 (F5 e F6) e a propagação
do `supported_classes` de D3. O restante de R-05 (relatório completo por fitofisionomia,
política "sem cálculo" por classe, incerteza agregada) continua aberto e dependente de
R-11/R-13/R-24.

### 7.1 Método: teste antes da correção

Os testes foram escritos e executados **antes** da mudança de `aggregation/polygon.py`.
Resultado registrado: **3 failed**, exatamente os três comportamentos a corrigir:

- `test_polygon_rejects_polygon_without_crs` → `DID NOT RAISE` (o código assumia
  `EPSG:4326` silenciosamente);
- `test_polygon_reports_zero_and_outside_raster` → falhou por ausência dos campos de
  decomposição (`schema_version`, `outside_raster_ha`, `zero_agb_*`);
- `test_polygon_partial_cell_with_center_outside_uses_intersection` → `ValueError:
  nenhuma célula válida no polígono após os filtros` (a célula tocada pelo polígono era
  descartada porque seu centro caía fora dele).

Depois da correção, `tests/test_polygon_raster.py` passou com **17 passed** e a suíte
completa com **259 passed**.

### 7.2 Correções aplicadas (`src/biomass_model/aggregation/polygon.py`)

- **CRS ausente rejeitado** (`_read_polygon`, linha ~44): polígono sem CRS levanta
  `ValueError` em vez de ser reinterpretado como WGS84. GeoJSON com CRS omitido ainda é
  lido como 4326 por spec do formato; o teste usa Shapefile sem `.prj` para exercitar a
  ausência real.
- **Interseção real para todas as células candidatas** (linhas ~345-360): a máscara passa
  a usar `all_touched=True`; células de borda têm a área exata
  `célula ∩ polígono`, inclusive quando o centro da célula cai fora do polígono. As
  células internas continuam com área cheia. A área analisada e as áreas por motivo usam
  essa mesma base, em vez da contagem de centros.
- **Área fora do raster** (linhas ~305-315 e ~470): `raster_inside_area_ha` passa a ser a
  interseção geométrica polígono ∩ extensão do raster; `outside_raster_ha` é
  `polygon_area_ha − raster_inside_area_ha`. Polígono totalmente fora continua
  falhando alto (`polígono fora da extensão do raster`), sem virar zero silencioso.
- **Zero separado de NoData** (linhas ~409-411): `zero_agb_cells`, `zero_agb_area_ha` e
  `zero_agb_fraction`; zero continua sendo valor válido e permanece nas estatísticas,
  mas não se confunde com `nodata_or_cloud`.
- **Decomposição explícita**: `schema_version="polygon_raster_stats_v2"`,
  `raster_intersection_area_ha`, `outside_raster_ha`,
  `area_excluded_inside_raster_ha`, `nodata_area_ha`, `outside_domain_area_ha`,
  `unsupported_area_ha`, `outside_aoa_area_ha`; `excluded_by_reason_ha` mantido.
- **`supported_classes` do contrato** (linhas ~235 e ~266): já vinha do contrato; agora
  há teste explícito com contrato reemitido (`domain_kind="canonical"`,
  `supported_classes=[3,6]`, classe 4 excluída como sem suporte). A política de "sem
  cálculo" por classe continua R-11; R-05 apenas propaga o que D3 declarou.

### 7.3 Testes novos

`tests/test_polygon_raster.py` (+7):

| Teste | Prova |
|---|---|
| `test_polygon_rejects_polygon_without_crs` | CRS ausente rejeitado, não assumido |
| `test_polygon_reports_zero_and_outside_raster` | zero, NoData e área fora do raster em campos distintos |
| `test_polygon_partial_cell_with_center_outside_uses_intersection` | célula de borda com centro fora entra pela interseção real |
| `test_polygon_uses_reissued_contract_supported_classes` | Produto C lê `supported_classes` do contrato reemitido |
| `test_polygon_preserves_hole_area` | furo preservado (0,72 ha, 8 células) |
| `test_polygon_multipolygon_sums_real_area` | multipolígono soma 0,18 ha |
| `test_polygon_reprojects_from_other_crs` | reprojeção WGS84→3857 preserva área (~0,81 ha) |

### 7.4 O que continua aberto em R-05

- `by_fitofisionomia` exige raster IBGE explícito; o mapa MapBiomas não é substituto
  (F1/R-24). O Produto C não deve rotular fitofisionomia a partir de MapBiomas.
- Política por classe "sem cálculo/sem suporte" com área e destaque é R-11; o campo
  `supported_classes` já permite implementá-la sem nova origem de dados.
- Incerteza agregada com dependência espacial além do block bootstrap e componentes
  declarados é R-13.
- A decomposição de área por motivo continua podendo se sobrepor (documentado em
  `limitations`), e polígono integralmente fora do raster falha alto em vez de retornar
  relatório com 100% fora.

## 8. Verificação, integridade e limitações

### 8.1 Testes efetivamente executados

| Comando | Resultado |
|---|---|
| `python -m pytest tests/test_reissue_contracts.py -q -p no:warnings` | **10 passed** |
| `python -m pytest tests/test_polygon_raster.py -q -p no:warnings` | **17 passed** |
| `python -m pytest -q -p no:warnings --junitxml=.../junit_r05_final.xml` | **259 passed, 0 failed, 0 errors, 0 skipped** (12,7 s) |

O baseline de 242 subiu para 259 (10 de reemissão + 7 de Produto C), sem remoção de
testes. O warning único, quando warnings estão habilitados, é o `PydanticDeprecatedSince20`
de `planetary_computer`, já presente antes desta rodada.

Smoke com bundle real (sem valor de validação, apenas prova de fluxo; revisado no
Passo 6): o reemitido `s2_strict_cerrado` roda em `predict_field_model` sobre o CSV de
treino congelado com as contagens completas `n=361`, `n_pred=361`, `n_nodata=0`,
`n_outside_domain=0`, `n_unsupported_class=0`, `dropped_outside_domain=0`,
`domain_kind="canonical"`, `contract_source="sidecar"`,
`contract_sha256=42edc679…`, `supported_classes=[3,4,9,11,12,15,21,39,41]` (substitui a
formulação anterior "361/361"). O bundle **original** do mesmo modelo levanta
`ValueError: contrato sem domain_classes válido; fluxo de produto é fail-closed`.
Isso demonstra a mudança de estado do artefato, não acurácia.

### 8.2 Integridade verificada

| Verificação | Resultado |
|---|---|
| `git diff --name-only -- data/` no início da rodada | vazio |
| `registry.json` após a rodada | `sha256=99d8ce3c4315a78dc4f9efd26c302b98846209c0d71b6349287637c8e1b7231d`, idêntico ao inicial; 11 `challenger`; 0 `champion` |
| 11 bundles + 11 `.metrics.json` originais | hashes idênticos aos capturados antes da reemissão |
| 22 artefatos reemitidos | `sha256` do bundle e do `.contract.json` conferem com o relatório |
| `data/reference/model_registry/reissue_v1.json` | `sha256=bb1f8b47f66e694a57cab5b08595211d24be551fd4c4385545cbea9dfd9ff771`; 11 modelos; `retrained=0`, `promoted=0`, `champions=0` |
| `git status --porcelain -- data/` | apenas arquivos **novos** não rastreados: `reissue_v1.json` e `independent_inventory_eligibility.csv`; nenhum arquivo rastreado modificado. `data/processed/reissue_v1/` é ignorado por `.gitignore:16` (política de artefatos grandes) |
| CLI | `polygon`, `mrv-check`, `train-field`, `annual-map`, `model-list` com `--help` retornam 0 |

### 8.3 Limitações que afetam o uso destes resultados

1. **Não houve retreino.** O modelo, hiperparâmetros e calibração dos 11 challengers são
   os originais; apenas contrato/metadados foram reemitidos. As métricas continuam sendo
   as antigas e não podem ser apresentadas como resultado de um modelo re-treinado.
2. **`dropped_outside_domain=0` é explicado pelo filtro prévio** em `total/`
   (`vegetation_filter=true`, 12 exclusões não vegetadas). Não é evidência de paridade
   treino↔mapa.
3. **F1–F4 continuam abertos:** descompasso de `cat_fitofisionomia_*` (R-24),
   `ls_*` ausente no caminho de mapa (R-20), `history_start=2004` (R-21) e `by_class` com
   `n>=3` (R-22). Retreinar antes disso repetiria os defeitos; por isso D2 adiou o
   retreino.
4. **Os artefatos reemitidos não estão no Git** por serem grandes (`data/processed/`
   ignorado). A reprodutibilidade depende do comando de 6.1 e da conferência dos hashes do
   relatório; o contrato pequeno também pode ser lido do `.contract.json` local.
5. **R-05 está parcial:** CRS, interseção real, zero/NoData/fora do domínio/fora do raster
   e `supported_classes` estão cobertos; fitofisionomia IBGE, "sem cálculo" por classe
   (R-11) e incerteza agregada (R-13) seguem abertos.
6. **O Produto C não foi executado sobre um mapa real nesta rodada.** As provas são
   geométricas/fixtures; qualquer número de estoque real depende do raster de AGB, da
   versão do mapa e da máscara de domínio desse raster.
7. **CI de features do mapa Landsat:** os 6 modelos Landsat continuam sem paridade de
   features para mapa; são usáveis apenas em inferência tabular com CSV que contenha
   `ls_*`.

### 8.4 Próximos passos propostos (sem execução nesta rodada)

1. Revisão/aceite formal de D1–D3 e deste relatório.
2. Resolver R-20, R-21 e R-24 antes de qualquer retreino; então abrir challengers `*_v2`
   com novos `model_id`, preservando os atuais e sem promoção (ADR-0033/G2).
3. Completar R-05 com raster IBGE explícito, relatório por fitofisionomia e política
   R-11 por classe; depois R-13.
4. Incluir `domain_kind`/`supported_classes` no schema de evidência de R-02 (ticket R-23).
