# 131 — Avaliação da arquitetura do modelo de AGB

**Data:** 2026-12-15 · **Modo:** avaliação baseada em auditoria somente leitura (`docs/128`, `docs/129`, `docs/130`), sem treinar nenhum modelo nem declarar vencedor. **Pergunta:** a arquitetura atual (RandomForest por bioma) é adequada para estimar AGB em todas as classes de vegetação da Amazônia e do Cerrado, com suporte amostral desigual e bloqueio de validação independente?

## 1. Restrições que qualquer arquitetura deve respeitar

- **Alvo:** AGB total (lenhoso + não lenhoso por default de literatura); campo é referência primária; GEDI L4A/LiDAR/ICESat-2/`als_` nunca como feature ou prior (ADR-0022/0027; catálogo de 67 features com 4 vedadas). Mapas globais apenas benchmark.
- **Domínio:** `VEGETATION_CLASSES` (24 classes; `vegetation_mask.py:20-33`), não vegetação excluída; classes sem suporte podem ser declaradas "sem cálculo" com área e motivo (decisão do usuário 2026-12-15; ADR-0038). O domínio precisa estar ligado ao contrato/mapa/Produto C (hoje não está: `domain_classes=None` nos bundles; `docs/128 §1`).
- **Temporal:** regra causal estrita (`feature_year_offset ≤ 0`; MapBiomas até `t-1`; clima causal; ADR-0038:40-51); features de um ano `t` só usam dados disponíveis até `t`; sem vazamento entre anos/versões da mesma parcela.
- **Validação:** partições espaciais com buffer por blocos, leave-one-source-out e, sobretudo, **campo independente nunca usado no ajuste/hiperparâmetro/calibração**. OOF/k-fold mede ajuste do modelo aos dados (Wadoux et al. 2021; no SITSbook `sits_kfold_validate` também não é acurácia de mapa); acurácia/área de mapa exige desenho probabilístico estratificado e estimativa ajustada por área/IC (Olofsson et al. 2013/2014), complementando a validação de campo e o CEOS do projeto.
- **Produto:** mapa anual 30 m (resolução oficial) e 1 km em diagnóstico; Produto C de primeira classe com área real de interseção, furos, CRS, estoque Mg, incerteza e relatório por estrato/classe; sem BGB/carbono/CO₂e/desmatamento.
- **Limitação transversal:** 599 observações no treino final (590 IFN + 9 Maracá) para 24 classes e 2 biomas; 11 classes têm suporte, 13 não têm; a validação independente pós-2017 é zero.

## 2. Evidência observada sobre a arquitetura atual

| Aspecto | Observação | Implicação para arquitetura |
|---|---|---|
| Modelo | RandomForest por bioma (Amazônia baseline, Amazônia+Maracá, Cerrado), 59–91 features conforme cenário, blocos espaciais + buffer 25 km (`tools/train_biome_models.py`; `validation/spatial.py:34-102`). | Simples, estável e auditável; mas sem pooling entre biomas/classes e com categorias raras colapsadas. |
| Desempenho OOF | R² 0,16–0,33 nos 10 diretórios de `train_611_temporal`; `models_strict_ls_matched`: R² 0,267/0,300/0,160; nenhum modelo é independente. | O ganho de features/escolha de modelo é modesto frente ao gargalo de dados/validação; não há base para trocar arquitetura sem protocolo externo. |
| Regressão à média | Em `models_strict_ls_matched`: slope pred~obs 0,294/0,293/0,219; sd_ratio 0,564/0,534/0,525; Pearson r 0,521/0,548/0,417 (baseline estratificado 0,289/0,310/0,381); viés +451%/+454%/+189% em `<20 Mg ha⁻¹` e −47%/−48%/−67% em `>150`; predito máx. 256/267/147 vs observado máx. 458/458/296. | O modelo encolhe a distribuição; trocar só o learner não corrige automaticamente isso: é preciso dados de alta biomassa, suporte adequado, diagnóstico por faixa e calibração validada fora do fold (R-08). |
| Suporte por classe (treino final 599) | 3=198, 15=187, 4=118, 11=34, 12=20, 6=17, 21=12, 39=8, 9=2, 41=2, 32=1. Sem suporte (13): 5, 7, 20, 35, 40, 46, 47, 48, 49, 50, 62, 77, 84. | Modelos especialistas por classe não são estimáveis para 13 classes e são frágeis para as de n=1–8; a decisão deve separar "estrato com suporte" de "sem cálculo". |
| Suporte por bioma | Amazônia 235 (15=104, 3=87, 6=17, 11=16, 12=6, 21=2, 4=1, 32=1, 41=1); Cerrado 364 (4=117, 3=111, 15=83, 11=18, 12=14, 21=10, 39=8, 9=2, 41=1). | A composição de classes difere muito entre biomas; pooling precisa permitir interceptos/efeitos por bioma e classe sem emprestar suporte de onde não existe observação. |
| Fitofisionomia | `fitofisionomia_group` no treino: forest 292, savanna 271, ecotone 19, unknown 17; crosswalk IBGE temático em `docs/124`; IBGE como preditor exigiu teste pareado (ADR-0029; `docs/48`). | Há sinal para estratificação, mas o grupo atual agrega fisionomias heterogêneas; a camada IBGE completa deve entrar primeiro como estrato/relatório, depois como preditor se houver ganho em validação espacial (R-12). |
| Incerteza/AOA | Conformal simétrico OOF quantil 0,90; cobertura global ~0,90, largura 283–291 (Amazônia) e 118 (Cerrado); mín. por fold 0,429; Maracá 0,333; nota do artefato exclui erro de referência/alometria; AOA distância euclidiana quantil 0,95 apenas sinaliza. | Independente da arquitetura, a incerteza precisa ser decomposta e calibrada por estrato/fold em campo independente (R-09); conformal simples não corrige viés estrutural. |
| Produto/estratificação | Mapa sem máscara de vegetação (`domain_classes=None`); defaults 3/4 em contrato/mrv/polygon/CLI; Produto C usa área real/furos, mas sem domínio corrigido e sem champion. | Antes de comparar arquiteturas, o fluxo contrato→mapa→Produto C deve estar correto (R-01/R-05); comparar modelos sobre domínio/métrica errados não é interpretável. |
| Alvo | AGB total = lenhoso IFN (mediana de 222 equações) + default não lenhoso por grupo; nenhuma fonte mede herbáceo; `ready.csv` não tem total; 222 equações não executáveis a partir de árvore. | O ruído/viés do label (default não calibrado, equação não reproduzível) limita o ganho de arquiteturas complexas; melhorar o alvo (R-04/R-16) e calibrar não lenhoso (R-10) pode render mais que trocar o learner. |

## 3. Arquiteturas candidatas (descrição e trade-offs)

> **Não há vencedor declarado.** Todas são hipóteses a testar sob o protocolo da §4. A arquitetura atual permanece a referência challenger até existir validação independente.

### A. Modelo global compartilhado com covariáveis de bioma/fitofisionomia
- **Ideia:** um único modelo (ou stacked/ensembling) treinado com Amazônia+Cerrado, incluindo bioma, classe/fitofisionomia e interações, com regularização.
- **Prós:** mais dados por nó; fácil de versionar; menor custo operacional.
- **Contras:** pode misturar relações distintas (parcelas IFN de pastagem/agricultura vs floresta; densidades muito diferentes); categorias raras em interações colapsam; risco de o bioma virar proxy de fonte/região de coordenadas.
- **Evidência necessária:** comparar com B em splits espaciais e por fonte; verificar se o ganho não vem de vazamento de fonte/região; métricas por bioma/estrato/faixa.

### B. Modelo por bioma (arquitetura atual)
- **Ideia:** RF separado para Amazônia e Cerrado; variantes com/sem Maracá; features S2/Landsat/clima/MapBiomas/terreno.
- **Prós:** respeita diferenças regionais; já implementado, testado e documentado; permite intervenção por bioma (ex.: Maracá no holdout interno); simples de explicar.
- **Contras:** Amazônia tem n=235 e Cerrado n=364, com classes muito desbalanceadas; não compartilha informação entre biomas; 13 classes sem suporte continuam sem modelo; regressão à média severa; holdout atual é interno.
- **Estado:** referência challenger; nenhum champion. Deve ser mantido como linha de base do benchmark.

### C. Especialistas por fitofisionomia/classe com fallback hierárquico
- **Ideia:** treinar modelos por estrato (ex.: floresta, savana, pastagem/agricultura, campestre) e usar fallback ao modelo de bioma quando o estrato não tiver suporte mínimo; para classes sem observação, declarar "sem cálculo" (R-11).
- **Prós:** respeita a heterogeneidade fitofisionômica e o objetivo de AGB para toda vegetação; alinha-se ao relatório por fitofisionomia IBGE; pode reduzir confusão pastagem×floresta.
- **Contras:** fragmenta dados; com n=1–8 por classe, modelos específicos superajustam; a escolha de limiar de suporte é sensível; exige validação por estrato com n adequado (≥30 independentes ou decisão explícita).
- **Evidência necessária:** formalizar critério mínimo de suporte; comparar com B/A usando partições externas e métricas por estrato; testar se o fallback é transparente e se há degradação em classes com suporte.

### D. Pooling hierárquico/parcial (multi-nível)
- **Ideia:** estrutura hierárquica bioma → classe/fitofisionomia → observação, com efeitos parciais (ex.: random effects/regularização/stacking de predições de modelos de bioma e de estrato, ou GBM/RF com validação cruzada hierárquica); o encolhimento é explícito e controlado pelo suporte.
- **Prós:** formaliza o trade-off viés–variância com pool entre biomas/classes; pode reduzir extrapolação de classes raras sem fingir que todas têm mesmo suporte; compatível com métricas por estrato.
- **Contras:** mais complexo de implementar/auditar em Python puro (sem dependência não prevista no `pyproject`); risco de vazamento entre níveis se folds não respeitarem grupos; interpretabilidade menor; ainda limitado pela falta de dados de alta biomassa e validação independente.
- **Evidência necessária:** benchmark contra B/A/C com mesmo split/seed/buffer/baseline e verificação de que a informação não flui entre partições; reportar cobertura e calibração por faixa; manter modelo simples como fallback.

### E. Dois estágios: estrato/domínio → regressão de AGB
- **Ideia:** primeiro estimar/estratificar classe de vegetação/fitofisionomia (ou usar MapBiomas do ano e QC de composição como base, evitando predição desnecessária) e então regredir AGB dentro do estrato, com regra de fallback para estrato incerto.
- **Prós:** pode reduzir confusão entre pastagem/agricultura e floresta/savana; transparência por classe; alinha ao requisito de relatório por fitofisionomia/estrato.
- **Contras:** o MapBiomas já fornece classe anual; um classificador adicional pode propagar erro e criar acoplamento; o gargalo principal é suporte/validação de AGB, não classificação de uso; risco de estimativa circular se o estrato usar AGB direta ou composição futura; exige paridade treino↔mapa.
- **Evidência necessária:** testar apenas como challenger pareado contra usar MapBiomas/classe observada; comparar erro de estimativa de AGB (não acurácia de classificação isoladamente); garantir causalidade temporal (`t` disponível) e não usar dados futuros.

### F. Exploratório temporal/profundo (SITSbook, embeddings, modelos de sequência)
- **Ideia:** regularizar cubos/coleções (`sits_regularize` com `period`/`res`/`grid_system`, timeline fixa amostra↔cubo; `sits_reduce` com estatísticas temporais; `sits_mixture_model` NNLS/NNDFI; TempCNN/LSTM/MAE/LeJEPA etc. exploratórios), sempre sem AGB-LiDAR/GEDI como feature.
- **Prós:** pode capturar fenologia/sazonalidade e lacunas de observação; features temporais cultivadas apenas até o ano `t`.
- **Contras:** pipeline atual é Python/tabular; misturar R/sits silenciosamente quebra proveniência e contrato; risco de vazamento temporal se a timeline/regularização incluir futuro; ganho modesto frente ao gargalo de campo; modelos profundos exigem mais dados e validação externa; `sits_kfold_validate` mede ajuste de treino, não acurácia de mapa.
- **Evidência necessária:** piloto isolado (R-18), mesmos splits espaciais/externos, comparação pareada contra baseline S2/Landsat atual, registro de versões/seed/endmembers, decisão de não adoção se não superar baseline. Se houver R/sits, trocar artefatos por GeoTIFF/Parquet e manter proveniência; não misturar pilhas.

## 4. Protocolo mínimo para comparar arquiteturas

1. **Pré-requisitos P0:** R-01/R-05 (domínio `VEGETATION_CLASSES` em contrato/mapa/Produto C), R-04 (alvo/proveniência/QA), R-03 (critérios CEOS×projeto e `mrv-check`). Sem isso, a comparação mede o domínio errado.
2. **Conjuntos e partições:** (a) treino/OOF com blocos espaciais + buffer poligonal/geodésico e seed fixa (R-07); (b) leave-one-source-out e partições por fonte/região/período; (c) campo independente reservado, nunca usado em ajuste, seleção de hiperparâmetro, calibração de incerteza ou transformação de alvo; (d) baseline de média estratificada sob o mesmo protocolo.
3. **Métricas:** R², RMSE, MAE, viés global e por faixa de AGB/classe/fitofisionomia/bioma; slope/intercepto e sd_ratio (regressão à média); cobertura e largura de IC90 por estrato/fold; cobertura da AOA e erro dentro/fora; área e estoque no Produto C quando aplicável. Reportar n e cobertura amostral de cada estrato; não reportar métrica de classe com n insuficiente sem destaque.
4. **Incerteza:** decompor componentes (referência/alometria/posição/amostragem no pixel/harmonização/modelo) e calibrar fora do fold; não confundir incerteza de classificação/ML (`entropy`, `margin`, etc.) com IC de AGB; validar cobertura em campo independente.
5. **Acurácia de mapa/área:** complementar a validação de campo com desenho probabilístico estratificado e estimativa ajustada por área/IC (Olofsson et al. 2013/2014), separando ajuste de treino (k-fold/OOF) de acurácia de mapa; seguir CEOS para triagem de parcelas.
6. **Critério de decisão:** arquitetura só é promovida se superar o baseline/referência em **sítios independentes** nos estratos/faixas relevantes sem degradar cobertura de IC nem área/estoque, com modelo versionado, hashes, seed, relatório e aprovação explícita (ADR-0033; G0–G7 de `docs/44`). Caso contrário, permanece challenger documentado. Não declarar vencedor por OOF, por R² agregado ou por uma única métrica.

## 5. Recomendação de sequência (sem vencedor)

1. **[R] Manter B (por bioma) como referência challenger** e corrigir primeiro P0 (domínio, alvo, critérios, gate). Registrar explicitamente que B hoje não é promotável: OOF R² 0,16–0,33, regressão à média severa, sem validação independente.
2. **[R] Investigar o alvo e a calibração antes de arquiteturas:** R-04/R-16 (proveniência/equações), R-10 (não lenhoso), R-08 (regressão à média e recalibração dentro dos folds). Hipótese [H]: parte do erro e da compressão vem do label/defasagem de suporte e da falta de alta biomassa, não apenas do learner; verificar com dados independentes.
3. **[R] Preparar dados e protocolo para A/C/D/E:** R-06 (campo independente pós-2017 e triagem CEOS), R-07 (leave-one-source-out/folds espaciais), R-11 (classes sem suporte "sem cálculo"), R-12 (IBGE como estrato/preditor condicional). Definir limiar mínimo de suporte por estrato (ex.: n e sítios independentes) antes de criar especialistas; não treinar modelo por classe com n=1–8.
4. **[R] Executar benchmark A/B/C/D/E (R-17)** somente depois de 2–3, com mesmo protocolo e relatório por bioma/estrato/faixa/IC. Não decidir por R² agregado. Se o ganho de A/C/D/E não se sustentar em sítios independentes, manter B e concentrar esforço em dados/calibração/incerteza.
5. **[R] Exploração temporal/profunda (F, R-18/R-19)** depois do benchmark, como challenger separado, com paridade temporal e sem misturar R/sits silenciosamente; usar SITSbook para regularização/features temporais/NDFI conceitual e protocolo de amostragem/acuracia, não como sinônimo de mapa de AGB.

## 6. Riscos e limitações desta avaliação

- Baseada em evidência observada de OOF existente (não independente), contagens de suporte do recorte `train_611_temporal/total/` e leitura de código; nenhuma arquitetura candidata foi treinada nem avaliada nesta auditoria.
- As hipóteses sobre causas da regressão à média (label, suporte de alta biomassa, heterogeneidade de classes, mudança de domínio) são **[H]** e precisam de experimentos controlados; não são conclusões causais.
- A falta de campo independente pós-2017 impede declarar qual arquitetura generaliza melhor; qualquer ranking futuro baseado apenas em OOF/k-fold não é acurácia de mapa.
- A decisão de manter classes sem suporte fora do cálculo é do usuário (2026-12-15) e precisa ser refletida no mapa/relatório antes de comparar modelos em cobertura total do domínio.
