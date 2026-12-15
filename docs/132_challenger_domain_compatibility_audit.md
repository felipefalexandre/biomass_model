# 132 — Auditoria de compatibilidade de domínio dos 11 challengers (R-01c)

**Data:** 2026-12-15 · **Commit-base:** `f885098` · **Natureza:** auditoria
**somente leitura**. Nenhum bundle, modelo, registry, dado ou resultado histórico foi
alterado. Nenhum treinamento, recalibração ou promoção foi executado. R-05 não foi
iniciada.

**Pergunta:** cada um dos 11 challengers registrados (`docs/127`) é compatível com o
contrato de domínio canônico (24 classes de `VEGETATION_CLASSES`, `vegetation_mask.py:21-34`)
introduzido em R-01a/R-01b? Em que dimensão — estrutura do contrato, semântica do
domínio e features — e precisa ser retreinado?

**Resposta curta:** nenhum dos 11 challengers é compatível de forma plena. Todos são
**estruturalmente `partial`** (contrato v1 presente, mas sem `domain_classes`,
`domain_kind`, `supported_classes` nem hash de contrato), **semanticamente `partial`**
(amostra contida nas 24 classes canônicas, mas apenas 8–9 classes com suporte e features
`mb_domain_*` definidas por `{3,4}`), e **features `partial`** (5 modelos S2 são
alimentáveis pelo caminho de mapa; 6 modelos Landsat não são; há descompasso semântico
em `cat_fitofisionomia_group_*`). **Retreinamento é necessário (`yes`)** para um produto
de domínio canônico completo e para paridade de features no mapa. Sob o recorte restrito
de R-11 (somente classes com suporte), 5 modelos S2 poderiam dispensar retreinamento
**apenas** mediante reemissão de metadados com `supported_classes` explícito e aceitação
do descompasso de fitofisionomia; os 6 Landsat continuam `undetermined` até existir um
caminho de features Landsat com paridade comprovada.

---

## 1. Escopo e método

- **Fonte de verdade:** `data/reference/model_registry/registry.json` (11 registros,
  todos `challenger`), bundles `.joblib`, `*.metrics.json` e os CSVs de treino em
  `data/processed/features/train_611_temporal/models_{strict,strict_ls_matched,strict_ls,landsat_ref}/`.
- **Código consultado:** `contract.py`, `vegetation_mask.py`, `training/field.py`,
  `training/inference.py`, `inference/map.py`, `observation_features.py`,
  `land_context.py`, `aggregation/polygon.py`, `mrv.py`, `cli.py`, `model_registry/registry.py`.
- **Regra de evidência:** o que foi lido/executado está marcado como **observado**; o que
  depende de insumo ausente está marcado como **hipótese/lacuna**. Reemissão de metadados
  **não** foi tratada como prova de compatibilidade semântica; compatibilidade estrutural
  **não** foi tratada como validade científica.
- **Artefatos temporários** (fora do repositório):
  `%TEMP%\opencode\inspect_challengers.py`, `r01c_empirical.py`,
  `challengers_audit.json`, `r01c_empirical.json`.
- **Integridade:** `metrics_sha256` do registry confere com os 11 `*.metrics.json`
  (`integrity_issues=0`) e `git diff --name-only -- data/` está vazio.

## 2. Inventário e integridade

| model_id | família | n treino | n feats | features de mapa | contrato |
|---|---|---:|---:|---|---|
| `s2_strict_amazon_baseline` | S2 strict | 151 | 59 | completas | v1, sem domínio |
| `s2_strict_amazon_maraca` | S2 strict | 157 | 59 | completas | v1, sem domínio |
| `s2_strict_cerrado` | S2 strict | 361 | 59 | completas | v1, sem domínio |
| `s2_strict_matched_amazon_baseline` | S2 matched | 148 | 59 | completas | v1, sem domínio |
| `s2_strict_matched_amazon_maraca` | S2 matched | 154 | 59 | completas | v1, sem domínio |
| `s2_landsat_amazon_baseline` | S2+Landsat | 148 | 91 | **faltam 32 `ls_*`** | v1, sem domínio |
| `s2_landsat_amazon_maraca` | S2+Landsat | 154 | 91 | **faltam 32 `ls_*`** | v1, sem domínio |
| `s2_landsat_cerrado` | S2+Landsat | 361 | 91 | **faltam 32 `ls_*`** | v1, sem domínio |
| `landsat_ref_amazon_baseline` | Landsat ref | 151 | 49 | **faltam 32 `ls_*`** | v1, sem domínio |
| `landsat_ref_amazon_maraca` | Landsat ref | 157 | 49 | **faltam 32 `ls_*`** | v1, sem domínio |
| `landsat_ref_cerrado` | Landsat ref | 363 | 49 | **faltam 32 `ls_*`** | v1, sem domínio |

S2 strict/matched: 17 `clim_`, 10 `era5_`, 17 `s2_`, 6 `mb_`, 5 `cat_`, 4 outras
(`elev`, `slope`, `aspect`, `mapbiomas_class`). S2+Landsat: os mesmos 59 + 32 `ls_`.
Landsat ref: 32 `ls_`, 12 `mb_`, 1 `cat_biome_*`, 4 outras (sem `s2_`/`clim_`/`era5_`).
Alvo de todos: `agb_total_mg_ha`; estimador `RandomForest`; `prediction_clip=[0,600]`;
`contract.support="mixed"` (S2/Landsat) ou `"not_recorded"` (Landsat ref);
`contract.temporal_window="observation_year"`.

**Hashes (evidência de integridade; não são hashes de contrato — o contrato não tem hash
armazenado):**

| model_id | `model_sha256` (prefixo) | `metrics_sha256` (prefixo) | fingerprint do contrato |
|---|---|---|---|
| `s2_strict_amazon_baseline` | `b62b3e39…` | `220bc6eb…` | `19812143…` |
| `s2_strict_amazon_maraca` | `033c8931…` | `9671db42…` | `d6b5215e…` |
| `s2_strict_cerrado` | `b8f7d00d…` | `117658e6…` | `a3983a64…` |
| `s2_strict_matched_amazon_baseline` | `fc3fb47a…` | `389e5edc…` | `f758a285…` |
| `s2_strict_matched_amazon_maraca` | `5d2c622e…` | `289c6e81…` | `7699c21c…` |
| `s2_landsat_amazon_baseline` | `bf55a5f8…` | `93a67163…` | `8fe01565…` |
| `s2_landsat_amazon_maraca` | `fb735cf9…` | `b0d29783…` | `c89625c9…` |
| `s2_landsat_cerrado` | `b251abdc…` | `c2975af6…` | `83da1063…` |
| `landsat_ref_amazon_baseline` | `a6227c36…` | `ecfa7413…` | `8cfd11c7…` |
| `landsat_ref_amazon_maraca` | `508d8ef3…` | `4e8f191c…` | `be86fcf4…` |
| `landsat_ref_cerrado` | `e8541a99…` | `c03310b5…` | `59ffe428…` |

- `fingerprint do contrato` = SHA-256 do dict `bundle["contract"]` serializado
  (`json.dumps(sort_keys=True)`). Foi **derivado agora** para rastreabilidade; não está
  gravado no bundle, nas métricas nem no registry.

## 3. Evidências transversais (observadas)

### 3.1 Contrato: o que existe e o que falta

Os 11 bundles têm `contract.version=1` e os campos `target_unit`, `support`,
`temporal_window`, `missing_policy`, `prediction_clip`, `categorical_levels`, `features`
(com `group`/`source`/`unit`/`missing_policy`) e `aoa`
(`contract.py:112-136`). Em **todos** os 11:

- `contract["domain_classes"] = None`;
- `contract` **não contém** `domain_kind` nem `supported_classes`
  (as chaves simplesmente não existem — não são `null`);
- `metrics.json` contém `domain_classes=null` e `dropped_outside_domain=0`, mas **não
  contém** `domain_kind`, `supported_classes`, `unsupported_domain_classes` nem
  `domain_applied`;
- não há hash de contrato em bundle, métricas ou registry.

Isso é compatível com bundles gerados **antes** do `build_contract` de R-01b
(`contract.py:112-136`), que passou a gravar `domain_kind`/`supported_classes` e a
resolver `domain_classes=None` para o domínio canônico (`contract.py:95-100`). O
`dropped_outside_domain=0` é trivialmente verdadeiro porque nenhum domínio foi aplicado;
**não** é evidência de que o modelo conheça as 24 classes.

### 3.2 Fluxo de produto é fail-closed

- `contract_domain_classes(contract, for_product=True)` levanta `ValueError` para domínio
  ausente/`None`/vazio (`contract.py:139-163`).
- `contract_domain(contract, allow_legacy=False)` levanta o mesmo erro; com
  `allow_legacy=True` retorna `domain_classes=()`, `domain_kind="legacy_missing"`,
  `legacy_contract=True` (`contract.py:166-197`).
- `contract_result_status()` classifica esse retorno como
  `diagnostic_only=True`, `product_status="diagnostic_legacy_contract"`
  (`contract.py:200-221`).

**Observado:** para os 11 modelos, o caminho estrito (`predict_field_model`/
`predict_map` sem flag) falha com
`ValueError: contrato sem domain_classes válido; fluxo de produto é fail-closed`.
Com `allow_legacy_contract=True`, a inferência tabular de
`s2_strict_amazon_baseline` roda em n=151, retorna `domain_kind="legacy_missing"`,
`legacy_contract=True`, `domain_classes=None`, `supported_classes=None`,
`n_outside_domain=0`, `n_unsupported_class=None` — ou seja, um resultado **diagnóstico**,
não um produto oficial.

### 3.3 Suporte amostral real por bioma

As classes efetivamente presentes nos CSVs de treino (observado, por contagem):

| bioma | classes com suporte | n classes | classes canônicas sem suporte |
|---|---|---:|---|
| Amazônia | 3, 6, 11, 12, 15, 21, 32, 41 | 8 | 16 (`4,5,7,9,20,35,39,40,46,47,48,49,50,62,77,84`) |
| Cerrado | 3, 4, 9, 11, 12, 15, 21, 39, 41 | 9 | 15 (`5,6,7,20,32,35,40,46,47,48,49,50,62,77,84`) |

- Todas as classes observadas estão **dentro** das 24 canônicas; nenhuma amostra fora do
  domínio.
- `by_class` nas métricas reporta apenas classes com `n>=3`
  (`training/field.py:309,319`): 5 classes na Amazônia (3,6,11,12,15) e 7 no Cerrado
  (3,4,11,12,15,21,39). Classes com 1–2 observações (21/32/41 na Amazônia; 9/41 no
  Cerrado) existem no treino mas **não** têm métrica por classe. Isso é uma lacuna de
  relatório, não de dados.
- Contagens completas por modelo estão na seção 4 (variam 1–3 linhas entre
  strict/matched/Landsat por causa da interseção com pixels Landsat).

### 3.4 `mb_domain_*` codifica a definição legada `{3,4}`, não o domínio canônico

- No treino, `mb_domain_years`/`mb_domain_frac` vêm de `features.py:505-506` e
  `land_context.py:66,74`, com `domain_classes` default `(3,4)` (`features.py:397,462,563`);
  `observation_features.py:242` usa `np.isin(series, [3, 4])`.
- **Observado em todos os CSVs:** `mb_domain_years == mb_forest_years + mb_savanna_years`
  exatamente (diferença máxima 0,0) e `mb_domain_frac == mb_domain_years / mb_history_years`
  (diferença máxima 0,0).
- **Observado:** `mb_domain_frac` difere de `mb_vegetation_frac` (que usa
  `VEGETATION_CLASSES`) em média **−0,356** no Cerrado e **−0,553** na Amazônia. Isto é,
  a feature de "domínio" histórica enxerga apenas floresta+savana e ignora pastagem,
  agricultura, mosaico, campestre, alagado etc.
- Consequência: um modelo treinado com essas features aprendeu uma noção de domínio
  **menor** que o canônico. Reemitir `domain_classes` para 24 classes sem retreinar não
  altera o que a feature significa; apenas muda o rótulo do contrato.

### 3.5 Janela temporal

- `mb_history_years` observado: 10–16; `reference_date` 2015–2023 (Amazônia) e
  2017–2023 (Cerrado). O início implícito do histórico é **2007** em 359/361 linhas e
  **2008** em 2 linhas.
- O mapa usa `_mb_history(..., start=2007, end=year-1, current_year=year)`
  (`inference/map.py:171-202,254-256,491-493`), ou seja, 2007..ano−1. Para 2017 → 10
  anos; para 2023 → 16 anos. **Há paridade de janela** entre treino e mapa (exceto as 2
  linhas com início em 2008, que merecem explicação na proveniência).
- O default `history_start=2004` de `features.py:465` **não** é o usado nesses CSVs; se
  outro comando reextrair features com o default, a paridade quebra. Registrar o
  `history_start` efetivo é necessário.

### 3.6 Caminho de mapa: 5 modelos alimentáveis, 6 não

O caminho de mapa (`build_cell_features` e `build_features_30m`, `inference/map.py:220,460`)
produz `s2_*`, `era5_*`, `clim_*` (com `--merge-nc`), `mb_*` (6, ou 12 no `land_context`),
terreno, `mapbiomas_class` e `cat_*` derivadas. **Nunca produz `ls_*`.**

- Simulação realista (`_encode_categoricals` a partir de `categorical_levels`, mais as
  demais features de mapa): os 5 S2 strict/matched passam em `check_features`.
- Para os 6 modelos Landsat, `check_features` levanta `KeyError` listando os 32 `ls_*`
  ausentes (`ls_blue`, `ls_blue_std`, …, `ls_afri2100`). Portanto **não podem ser usados
  em `predict_map`/`predict_map_30m`**.
- A tabela congelada `data/reference/validation/frozen_pre2017_features.csv` (90 colunas,
  inclui `ls_*`) permite **inferência tabular** dos modelos Landsat, mas isso é avaliação
  histórica, não mapa de 30 m.
- `build_features_30m` também não produz `clim_*` sem `--merge-nc`; modelos S2 strict
  exigem esse insumo no mapa. É uma dependência operacional, não uma incompatibilidade
  de contrato.

### 3.7 Descompasso semântico de `cat_fitofisionomia_group_*`

- No treino, `fitofisionomia_group` veio da fitofisionomia IBGE
  (`forest`/`savanna`/`ecotone`/`unknown`) e **não** é função determinística da classe
  MapBiomas. Crosstab observado:
  - Amazônia: classe 3 → 55 forest / 9 savanna; classe 6 → 11 forest / 4 savanna;
    classe 11 → 7 forest / 7 savanna / 1 unknown; classe 12 → 4 forest / 1 savanna;
    classe 15 → 6 ecotone / 27 forest / 16 savanna; classe 21 → 1 forest;
    classe 32 → 1 unknown; classe 41 → 1 ecotone.
  - Cerrado: classe 3 → 46 forest / 62 savanna / 2 unknown; classe 4 → 26 forest /
    79 savanna / 10 unknown; classe 9 → 1 forest / 1 savanna; classe 11 → 4 forest /
    14 savanna; classe 12 → 13 savanna / 1 unknown; classe 15 → 1 ecotone / 27 forest /
    54 savanna / 1 unknown; classe 21 → 5 forest / 5 savanna; classe 39 → 4 forest /
    4 savanna; classe 41 → 1 forest.
- No mapa, `_encode_categoricals` deriva `3→forest`, `4→savanna`, **todo o resto →
  `unknown`** (`inference/map.py:133-136`).
- Consequência: pixels de classe 6, 11, 12, 15, 21, 32, 39, 41 recebem `unknown` no mapa,
  embora no treino tenham recebido `forest`/`savanna`/`ecotone`. Mesmo para 3 e 4 a
  derivação não reproduz a distribuição do treino. O bloco de 4 one-hot
  `cat_fitofisionomia_group_*` é, portanto, **semanticamente incompatível** entre treino
  e mapa. Isso não é corrigível só reemitindo metadados; exige camada IBGE no mapa ou
  retreinar sem/redefinindo esse bloco.
- `cat_biome_*` tem um único nível por modelo (`Amazônia` ou `Cerrado`); o mapa usa
  `categories[0]` quando há um nível (`inference/map.py:137-138`), então essa parte é
  consistente para modelos de um bioma.

### 3.8 Caminho tabular

- `predict_field_model` estrito falha closed para os 11; com
  `allow_legacy_contract=True` roda e marca `legacy_contract=True`. É um caminho de
  diagnóstico/compatibilidade, não de produto.
- Para os 5 S2, a tabela de treino contém todas as features; para os 6 Landsat, é preciso
  uma tabela com `ls_*` (por exemplo, a tabela congelada pré-2017).

## 4. Classificação individual

Escala: `proven | partial | unknown | incompatible` (estrutura/semântica/features) e
`yes | no | undetermined` (retreinamento). A coluna "retreino" refere-se ao **produto de
domínio canônico completo (24 classes) e paridade de features no mapa**.

| # | model_id | Estrutural | Domínio | Features | Retreino | Motivo curto |
|---:|---|---|---|---|---|---|
| 1 | `s2_strict_amazon_baseline` | partial | partial | partial | yes | contrato sem domínio; 8/24 classes; `cat_fitofisionomia` mapa≠treino |
| 2 | `s2_strict_amazon_maraca` | partial | partial | partial | yes | idem; 157 linhas, mesmas 8 classes |
| 3 | `s2_strict_cerrado` | partial | partial | partial | yes | contrato sem domínio; 9/24 classes; `cat_fitofisionomia` mapa≠treino |
| 4 | `s2_strict_matched_amazon_baseline` | partial | partial | partial | yes | idem #1; 148 linhas |
| 5 | `s2_strict_matched_amazon_maraca` | partial | partial | partial | yes | idem #2; 154 linhas |
| 6 | `s2_landsat_amazon_baseline` | partial | partial | partial | yes | idem #1 + 32 `ls_*` ausentes no mapa |
| 7 | `s2_landsat_amazon_maraca` | partial | partial | partial | yes | idem #2 + 32 `ls_*` ausentes no mapa |
| 8 | `s2_landsat_cerrado` | partial | partial | partial | yes | idem #3 + 32 `ls_*` ausentes no mapa |
| 9 | `landsat_ref_amazon_baseline` | partial | partial | partial | yes | só `ls_*` + `mb_`; sem mapa; 8/24 classes |
| 10 | `landsat_ref_amazon_maraca` | partial | partial | partial | yes | idem #9; 157 linhas |
| 11 | `landsat_ref_cerrado` | partial | partial | partial | yes | idem #9; 9/24 classes |

### Notas por dimensão

- **Estrutural `partial` (todos):** o contrato tem versão, unidade, suporte, janela,
  política de ausentes, clipping, níveis categóricos, features e AOA, mas **não** tem
  `domain_classes`/`domain_kind`/`supported_classes` e **não** tem hash de contrato. O
  fluxo estrito é fail-closed; o fluxo legado é explicitamente diagnóstico. Não é
  `incompatible` porque o formato é legível e o fail-closed funciona; não é `proven`
  porque falta a parte de domínio do próprio contrato.
- **Domínio `partial` (todos):** todas as amostras estão dentro das 24 classes canônicas
  (bom sinal), mas o modelo viu 8 (Amazônia) ou 9 (Cerrado) classes, as features
  `mb_domain_*` usam `{3,4}`, e nenhum domínio foi declarado. Não é `unknown` porque a
  composição amostral é conhecida e verificável; não é `proven` porque 16/15 classes
  canônicas não têm suporte e a semântica de domínio treinada é menor que a canônica.
- **Features `partial` (todos):** S2/clima/ERA5/terreno/`mb_` têm paridade de nome e
  unidade no caminho de mapa para os 5 S2; `cat_fitofisionomia_group_*` divergem
  semanticamente; `cat_biome_*` é consistente para bioma único; os 6 Landsat não têm
  `ls_*` no mapa. Não é `proven` por causa do descompasso categórico e dos `ls_*`; não é
  `retrain_required` na dimensão de features para os 5 S2 (o nome/valor das features de
  mapa existe), embora o retreino geral seja necessário pelo domínio.
- **Retreino `yes` (todos):** para estimar as 24 classes canônicas e para corrigir a
  semântica de `cat_fitofisionomia_group_*` no mapa. **Condicional:** sob R-11 (produto
  restrito às classes com suporte), os 5 S2 poderiam ser `no` **somente** com
  reemissão de contrato com `supported_classes` explícito e aceitação documentada do
  descompasso de fitofisionomia; os 6 Landsat continuam `undetermined` até um caminho
  Landsat de mapa com paridade comprovada (sem ele, o modelo só serve a inferência
  tabular).

## 5. Matriz comparativa

| Dimensão | `s2_strict_*` (3) | `s2_strict_matched_*` (2) | `s2_landsat_*` (3) | `landsat_ref_*` (3) |
|---|---|---|---|---|
| `contract.version` | 1 | 1 | 1 | 1 |
| `domain_classes` | `None` | `None` | `None` | `None` |
| `domain_kind` no contrato | ausente | ausente | ausente | ausente |
| `supported_classes` no contrato | ausente | ausente | ausente | ausente |
| `metrics.domain_classes` | `null` | `null` | `null` | `null` |
| `dropped_outside_domain` | 0 (sem filtro) | 0 (sem filtro) | 0 (sem filtro) | 0 (sem filtro) |
| Hash de contrato armazenado | não | não | não | não |
| Fluxo estrito | `ValueError` | `ValueError` | `ValueError` | `ValueError` |
| Modo legado | `diagnostic_legacy_contract` | idem | idem | idem |
| Classes com suporte | 8 (ou 9) | 8 (ou 9) | 8 (ou 9) | 8 (ou 9) |
| Cobertura canônica | 8/24 ou 9/24 | 8/24 ou 9/24 | 8/24 ou 9/24 | 8/24 ou 9/24 |
| `mb_domain_years` = forest+savanna | sim (0,0) | sim | sim | sim |
| `mb_domain_frac` = domain/history | — (sem `frac`) | — | — | sim (0,0) |
| Features de mapa completas | sim | sim | **não (32 `ls_*`)** | **não (32 `ls_*`)** |
| `cat_fitofisionomia` treino×mapa | divergente | divergente | divergente | não tem (só `cat_biome`) |
| Caminho tabular | sim | sim | com CSV `ls_*` | com CSV `ls_*` |
| Estrutural | partial | partial | partial | partial |
| Domínio | partial | partial | partial | partial |
| Features | partial | partial | partial | partial |
| Retreino (canônico) | yes | yes | yes | yes |

## 6. Lista de retreinamento e justificativa

| model_id | Retreinar? | Por quê | O que precisa existir antes |
|---|---|---|---|
| `s2_strict_amazon_baseline` | **yes** | domínio canônico + `cat_fitofisionomia` mapa×treino | features de mapa com fitofisionomia IBGE (ou remover o bloco); `domain_classes`/`supported_classes` no bundle |
| `s2_strict_amazon_maraca` | **yes** | idem | idem |
| `s2_strict_cerrado` | **yes** | idem + 15 classes sem suporte | idem + dados para classes novas, se o produto for de 24 classes |
| `s2_strict_matched_amazon_baseline` | **yes** | idem #1 | idem |
| `s2_strict_matched_amazon_maraca` | **yes** | idem #2 | idem |
| `s2_landsat_amazon_baseline` | **yes** | idem #1 + `ls_*` ausente no mapa | extrator Landsat com paridade + domínio + fitofisionomia |
| `s2_landsat_amazon_maraca` | **yes** | idem #2 + `ls_*` | idem |
| `s2_landsat_cerrado` | **yes** | idem #3 + `ls_*` | idem |
| `landsat_ref_amazon_baseline` | **yes** | só `ls_*`; sem caminho de mapa; 8/24 classes | extrator Landsat com paridade + domínio |
| `landsat_ref_amazon_maraca` | **yes** | idem | idem |
| `landsat_ref_cerrado` | **yes** | idem + 9/24 classes | idem |

- **Não** é retreinamento "automático": é lista de candidatos. Qualquer retreino deve
  seguir R-06/R-07/R-08 (partições independentes, calibração dentro dos folds,
  comparação com baseline) e ser registrado como novo challenger (ADR-0033), sem
  promover nem substituir os artefatos atuais.
- Se a decisão for **não** treinar para as 24 classes e usar o recorte de R-11, a
  alternativa é reemitir contrato com `supported_classes` = classes observadas +
  `domain_classes` canônico, marcar as demais como "sem cálculo/sem suporte" e
  documentar que `cat_fitofisionomia_group_*` no mapa é aproximação. Nesse cenário, os 5
  S2 passariam a `no` (com ressalva); os 6 Landsat permaneceriam `undetermined` para
  mapa.

## 7. Lacunas

1. **Sem suporte amostral para 16/15 classes canônicas.** Não há como estimar 24 classes
   com os dados atuais; R-11 decide se declara "sem cálculo" ou adquire dados.
2. **Sem prova de que os modelos foram treinados com o contrato atual.** Os bundles são
   anteriores a R-01b; não há `domain_kind`/`supported_classes` nem hash de contrato.
   Não é possível provar, só pelos artefatos, qual código/versão gerou cada bundle.
3. **`cat_fitofisionomia_group_*` não é reproduzível no mapa** sem a camada IBGE (ou sem
   retreinar sem esse bloco). É o descompasso semântico mais concreto.
4. **6 modelos Landsat não têm caminho de features de mapa.** A paridade entre
   `extract_landsat_training.py` e um futuro `build_*_landsat` não foi demonstrada.
5. **`by_class` omite classes com n<3.** A cobertura real (8/9 classes) é maior que a
   reportada nas métricas (5/7). Relatórios futuros devem declarar as classes omitidas.
6. **2 linhas com início de histórico em 2008** (não 2007) não estão explicadas na
   proveniência; verificar se é ausência de raster ou data de referência.
7. **Sem validação independente G2.** Nada aqui muda o bloqueio de promoção; os 11
   continuam challengers.
8. **`support="not_recorded"` nos Landsat ref** e `"mixed"` nos demais não é
   suficientemente específico para MRV; declarar suporte por feature/fonte é trabalho de
   R-14.

## 8. Recomendação de tratamento por modelo

- **5 S2 strict/matched:** manter como challengers diagnósticos. Não usar como produto
  até (a) reemitir contrato com `domain_classes` canônico + `supported_classes`
  explícito, (b) corrigir/retreinar o bloco `cat_fitofisionomia_group_*`, (c) decidir
  R-11 para as classes sem suporte. Enquanto isso, qualquer saída deve carregar
  `diagnostic_legacy_contract` e não pode ser apresentada como mapa oficial.
- **3 S2+Landsat:** mesmo tratamento dos S2, **e** não usar em mapa/30 m enquanto não
  houver extrator Landsat com paridade. Para avaliação histórica, usar somente a tabela
  congelada e rotular como tabular/diagnóstica.
- **3 Landsat ref:** tratar como referência histórica tabular, não como modelo de mapa.
  Reemitir contrato só depois de decidir se o papel é "referência pré-2017" ou
  "candidato a mapa"; no segundo caso, o extrator Landsat é pré-requisito.
- **Nenhum modelo deve ser promovido** com base nesta auditoria. A promoção continua
  bloqueada por G2 (R-06) e pelo próprio R-01 (contrato/domínio), conforme ADR-0033.

## 9. Verificação executada e integridade

- **Testes focados:** `python -m pytest tests/test_model_registry.py tests/test_contract.py
  tests/test_train_field.py tests/test_map.py tests/test_cli_domain.py tests/test_mrv.py -q`
  → **44 passed**.
- **Suíte completa:** `python -m pytest -q` → **242 passed, 1 warning**
  (Pydantic `planetary_computer`, não relacionado).
- **Integridade dos artefatos:** `metrics_sha256` do registry confere com os 11
  `*.metrics.json` (`integrity_issues=0`); `git diff --name-only -- data/` vazio.
- **Escopo:** nenhum bundle, modelo, registry, CSV de treino, predição ou resultado foi
  alterado; nenhum treinamento/recalibração/promoção foi executado; R-05 não foi
  iniciada.
- **Limite:** as conclusões sobre suporte amostral, `mb_domain_*`, `cat_fitofisionomia`
  e `ls_*` são observadas nos artefatos e no código; a decisão de **o que fazer** com as
  classes sem suporte e com o descompasso de fitofisionomia é metodológica e cabe ao
  aceite de R-11/R-01, não a esta auditoria.
