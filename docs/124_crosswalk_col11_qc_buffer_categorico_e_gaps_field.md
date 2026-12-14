# 124 — Crosswalk Col. 11, QC de classe persistente, classes recentes categóricas e lacunas de campo

**Status:** execução e diagnóstico (2026-12-14). Continua `docs/123` e ADR-0038. Nada
promovido; flags QC e challengers ficam registrados.

## 1. Crosswalk oficial da Coleção 11

Baixada e versionada a legenda oficial
`data/reference/mapbiomas/legend_code_mapbiomas_brazil_collection_11.csv` (33 classes) e
revisado `src/biomass_model/vegetation_mask.py`:

- **Naturais adicionadas:** 7 (Savana Alagada beta), 77 (Formação Herbáceo Arbustiva —
  remap 13→77), 84 (Marismas beta). Grupos: 7 savanna, 77 grassland, 84 wetland.
- **Agricultura adicionada:** 20 (Cana), 35 (Dendê), 62 (Algodão beta) — com 9, 39, 40,
  41, 46, 47, 48.
- **Excluídas explícitas adicionadas:** 23 (Praia, Duna e Areal), 31 (Aquicultura),
  75 (Usina Fotovoltaica), 91 (Parque eólico beta) — junto com 24, 25, 29, 30, 33, 34.
- Nomes corrigidos para os oficiais (ex.: `Formação Herbáceo Arbustiva`,
  `Restinga Herbácea ou Arbustiva`).
- Testes novos/atualizados em `tests/test_vegetation_mask.py`. As classes dos 611 pontos
  de treino não mudaram (nenhum ponto novo/removido); o buffer de SP_317 passa a ter a
  classe 20 reconhecida como vegetação/agricultura.

## 2. Flag QC persistente (`class_qc`)

`feature_prep.build_class_qc_layer` + CLI **`features-classqc`** persistem a auditoria de
buffer (~1 km, `half_m=500`) na camada `class_qc` (colunas com prefixo `qc_`, fora dos
prefixos de feature — **não entram no modelo**). Executado com `--only-with-layer static`:
**611 linhas**.

- Resultado igual ao de `docs/123`: maioria = ponto em 450/611 (73,6%); divergência em
  161/611 (26,4%); `qc_low_confidence` em **203/611 (33,2%)**.
- Nos dados temporais `strict` (517 IFN + 9 Maracá): flag baixa em **33/154** Amazônia e
  **148/363** Cerrado; Maracá 0/9.

**Erro OOF por estrato** (modelos `strict` de `docs/122`):

| Modelo | Estrato | n | R² | RMSE | viés |
|---|---|---:|---:|---:|---:|
| amazon_baseline | todos | 151 | 0,251 | 84,1 | +6,1 |
| amazon_baseline | confiantes | 119 | 0,244 | 90,2 | +3,9 |
| amazon_baseline | baixa confiança | 32 | **0,090** | 55,9 | **+14,1** |
| amazon_maraca | todos | 157 | 0,272 | 87,7 | +3,4 |
| amazon_maraca | confiantes | 125 | 0,255 | 94,4 | +0,5 |
| amazon_maraca | baixa confiança | 32 | **0,137** | 54,4 | **+14,4** |
| cerrado | todos | 361 | 0,160 | 41,4 | +1,9 |
| cerrado | confiantes | 214 | 0,167 | 44,1 | +0,9 |
| cerrado | baixa confiança | 147 | 0,146 | 37,2 | +3,3 |

O RMSE menor no estrato de baixa confiança reflete o alvo médio menor (pastagem/vegetação
aberta), não melhor acurácia: o R² é menor e o viés é maior na Amazônia.

**Sensibilidade por exclusão:** retreino `strict_clean` removendo os pontos de baixa
confiança (336 IFN + 9 Maracá) piora tudo:

| Modelo | n | CV R² | CV RMSD | Maracá viés | Maracá RMSD | Maracá R² |
|---|---:|---:|---:|---:|---:|---:|
| amazon_baseline | 119 | 0,209 | 92,3 | −99,6 | 100,4 | −2,16 |
| amazon_maraca | 125 | 0,211 | 97,1 | +23,5 | 49,4 | 0,24 |
| cerrado | 214 | 0,119 | 45,4 | — | — | — |

Conclusão: a flag deve ser usada para **reportar por estrato e em análises de
sensibilidade**, não para excluir automaticamente (a exclusão muda a composição do treino e
reduz n). Mantê-la na camada `class_qc` e no relatório de produto.

## 3. Classes recentes: codificação categórica

Teste com o mesmo cenário `strict` (517 IFN + 9 Maracá): as 4 colunas numéricas
`mb_class_tm1/2/3/5` foram substituídas por **28 indicadores one-hot** (4 anos × 7 grupos:
forest, savanna, grassland, wetland, pasture, agriculture, mosaic).

| Modelo | n | CV R² | CV RMSD | Maracá viés | Maracá RMSD | Maracá R² |
|---|---:|---:|---:|---:|---:|---:|
| amazon_baseline | 151 | 0,248 | 84,3 | −92,2 | 94,4 | −1,80 |
| amazon_maraca | 157 | 0,277 | 87,4 | +16,5 | 44,2 | 0,386 |
| cerrado | 361 | 0,160 | 41,4 | — | — | — |

Comparação: base strict 0,251 / 0,272 / 0,160; trajetória numérica 0,250 / 0,273 / 0,157.
A codificação categórica melhora levemente a CV da Amazônia e recupera o Cerrado, mas o
holdout Maracá piora (R² 0,42 → 0,39). `mb_tm5_agriculture` 0,0588 aparece em 3º no
Cerrado. **Sem ganho consistente; não promovido** (não precisa de paridade no mapa até ser
promovido).

## 4. Calibração do componente não lenhoso: lacuna de dados

Auditoria das fontes de campo atuais (`data/reference/inventarios_esquema.csv`):

- **IFN/SFB:** AGB lenhosa por equações de árvore; sem medição de estrato herbáceo/rasteiro.
- **PLOS 2018:** AGB **lenhosa acima do solo** por sítio; sem componente não lenhoso.
- **CEDA Manaus 2014:** AGB de árvores por parcela; sem herbáceo.
- **ORNL SLB:** AGB por árvore (Chave + WSD); palmeiras/lianas parciais; sem herbáceo.
- **Maracá:** AGB por classe (árvores e palmeiras); sem estrato herbáceo/rasteiro.
- **RAINFOR/Vourlitis:** árvores; sem componente não lenhoso utilizável.

Não há, portanto, observação de campo do componente não lenhoso para calibrar os defaults
de `agb_total.py`. Manter os defaults de literatura com faixa low/central/high e qualidade
`estimated_nonwoody` é a decisão honesta (ADR-0038); a sensibilidade `docs/123` mostra que
esse componente move pouco os modelos atuais. Próximo passo exige **novos dados**: parcelas
de clipagem/serrapilheira/estrato herbáceo pareadas com parcelas lenhosas por classe/bioma,
ou meta-análise estruturada com incerteza; até então, o produto deve publicar a faixa.

## 5. Validação externa independente (G2): viabilidade atual

O modelo `strict` tem 59 features (S2, clima, ERA5, terreno, histórico/índices). Limitações
das fontes independentes existentes:

- **PLOS 2012–2013 / CEDA 2014 / FN 2015:** anteriores a 2017; o acervo `sentinel-2-l2a`
  do Earth Search v1 não tem cenas antes de 2017 (`docs/122`), e não há tabela de features
  S2+clima+ERA5 com paridade para esses pontos. Validar exigiria um modelo de referência
  com Landsat (existe pipeline Landsat, mas outro modelo e outro contrato).
- **PAR 2018:** tem features 30 m, mas é sítio degradado e já usado em diagnósticos de
  degradação; não é independente para o alvo atual.
- **Maracá 2019:** é o holdout interno de `train_biome_models` (L5/L6), não independente de
  sítio; além disso é alta biomassa e única localidade.
- **ORNL moderno:** 2017–2018 teria paridade S2, mas falta WSD/AGB por árvore e área
  confiável (`docs/75`/`76`).
- **RAINFOR:** sem área/altura/cobertura temporal adequada (`docs/68`).

Nenhuma validação G2 independente nova foi executada neste passo. Caminhos: (a) obter
inventário independente **2017+** com coordenadas, área, alometria e ano (ex.: ORNL moderno
com WSD; parcelas RAINFOR recentes com H/área), extrair features com o mesmo protocolo e
avaliar por classe; ou (b) construir a linha de referência Landsat com paridade temporal
para PLOS/CEDA/FN, declarando o descompasso de sensor. Sem isso, o modelo segue challenger,
não MRV.

## 6. Testes e artefatos

- `python -m pytest` → **199 passed** (novos: crosswalk Col. 11 e `class_qc`).
- Camada `class_qc` no store `biome` (611 linhas); `ready.csv` reexportado (7.475 × 129).
- Artefatos locais: `data/processed/class_buffer_audit/`,
  `data/processed/features/train_611_temporal/{models_strict_clean,strict_traj_cat,models_strict_traj_cat}/`.
- Base oficial: `data/reference/mapbiomas/legend_code_mapbiomas_brazil_collection_11.csv`.
