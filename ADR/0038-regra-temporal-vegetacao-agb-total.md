# ADR-0038 — Regra temporal, máscara de vegetação e alvo AGB total

- **Data:** 2026-12-14
- **Status:** aceito (consolida as decisões de escopo de 2026-12-11/14 em `docs/120`–`docs/122`)
- **Relaciona-se a:** ADR-0010 (domínio 3/4 — **substituído parcialmente**), ADR-0018
  (histórico MapBiomas), ADR-0021 (produto anual), ADR-0025 (domínio vs estrato), ADR-0027
  (hierarquia de referência), ADR-0030 (30 m), ADR-0031 (escopo AGB e inventários), ADR-0033
  (champion/challenger), ADR-0035 (domínio de validade — **substituído parcialmente**),
  ADR-0036 (estimativa experimental de degradação), ADR-0037 (clima).
- **Substitui parcialmente:** ADR-0010 (o domínio de modelagem deixa de ser só 3/4 e passa a
  ser a máscara de vegetação) e ADR-0035, item 1 (domínio de validade deixa de ser apenas
  vegetação nativa 3/4). O item de estimativa experimental de degradação do ADR-0036 continua
  valendo para classes florestais.

## Contexto

A auditoria de `docs/120` mostrou que as IFN são majoritariamente pastagem e vegetação aberta
(fora de 3/4) e que 73 parcelas de 2014–2016 usavam S2 de 2017 (futuro) porque o acervo
`sentinel-2-l2a` do Earth Search v1 não tem cenas anteriores a 2017 nos tiles testados
(`docs/122`). Em paralelo, a AGB da IFN é lenhosa (equações de árvore), insuficiente para
pastagem/agricultura/campo, e o histórico MapBiomas já era causal (`min(history_end, year-1)`).
Era necessário registrar em ADR a regra temporal, a máscara de vegetação e a definição de alvo
usadas nos treinos e no pipeline operacional.

## Decisão

1. **Alvo AGB total:** `AGB_total = AGB_lenhosa + componente_não_lenhosa(grupo da classe)`
   (`src/biomass_model/agb_total.py`). A AGB lenhosa medida é preservada em `agb_woody_mg_ha`;
   o componente não lenhoso é um default explícito de literatura com faixa low/central/high,
   método, qualidade (`estimated_nonwoody`) e fonte. É harmonização de primeira ordem, **não
   calibração local**; a faixa deve ser reportada e o componente recalibrado quando houver
   dados de campo. Sensibilidade low/high deve ser documentada (ver `docs/123`).
2. **Máscara de vegetação:** o domínio de modelagem passa a ser `VEGETATION_CLASSES` de
   `src/biomass_model/vegetation_mask.py` — vegetação natural (3, 4, 5, 6, 11, 12, 32, 49, 50),
   pastagem (15), agricultura (9, 39, 40, 41, 46, 47, 48) e mosaico (21). Ficam fora água (33),
   urbano (24), não vegetado (25), afloramento rochoso (29), mineração (30), glaciar (34),
   códigos desconhecidos e classes não listadas. A lista é explícita, auditável e deve ser
   atualizada por decisão própria (ex.: classe 20 observada em buffer, `docs/123`). A avaliação
   é sempre reportada por classe/bioma, não só no agregado.
3. **Regra temporal causal:** features de uma observação de ano `t` só podem usar informação
   disponível até `t`. Em particular:
   - o S2 usa o ano da parcela; o fallback prefere o passado (`0, -1, -2, …`) antes de anos
     futuros; `feature_year_offset = feature_year - year` é gravado como QC;
   - **treino canônico exclui S2 futuro** (`feature_year_offset > 0`); usar anos futuros é
     permitido só em análise de sensibilidade explícita e não pode ser promovido;
   - o histórico MapBiomas termina em `t - 1` (nunca `feature_year - 1`);
   - clima usa baseline causal (ADR-0037); trajetória espectral/MapBiomas usa apenas anos
     passados/incluindo `t`.
   Para as 73 IFN de 2014–2016 sem S2 anterior no acervo atual, a decisão é excluí-las do
   treino canônico (`strict`, 517 IFN) ou buscar fonte alternativa (Landsat/outro acervo) em
   trabalho posterior; não preencher com S2 futuro.
4. **Trajetória passado × futuro:** `vegetation.trajectory_features` e as features causais
   `mb_*` (layer `mb_traj`, `src/biomass_model/land_context.py`) só usam anos passados. O
   futuro (`*_future_*`) serve para diagnóstico/retrospectivo; o mapa operacional usa
   `include_future=False` e não pode usar trajetória futura como preditor.
5. **Amostragem de classe:** a classe no ponto (ano da parcela) permanece a variável
   operacional; a composição em buffer (~1 km, maioria e frações) é auditoria/QC para
   sinalizar baixa confiança (coordenadas IFN ~11 km). Promover buffer a preditor exige
   paridade treino↔mapa e validação espacial (ver `docs/123`).
6. **Avaliação e promoção:** métricas por classe/bioma, cenário temporal `strict`, AOA e
   incerteza; nenhum modelo é promovido sem validação independente e evidência dos portões
   aplicáveis (`docs/44` e ADR-0033).

## Consequências

- Modelos antigos treinados com S2 futuro e domínio 3/4 não são promovidos; ficam como
  challengers históricos. O baseline temporalmente defensável é o `strict` de `docs/122`.
- A camada `mb_traj` é uma feature nova em layer separado (incremental, ADR-0034), com
  paridade em `inference/map.py` (`_mb_history`).
- O produto passa a cobrir todas as classes de vegetação explicitamente listadas, com
  relatório de área excluída por motivo e frações por grupo/classe.
- O componente não lenhoso é o principal componente epistêmico não calibrado do alvo; sua
  faixa low/high deve acompanhar qualquer estimativa publicada.

## Evidência

`docs/120`, `docs/121`, `docs/122`, `docs/123`; testes
`tests/test_land_context.py`, `tests/test_feature_store.py`, `tests/test_agb_total.py`,
`tests/test_vegetation_mask.py`; `src/biomass_model/vegetation_mask.py`,
`src/biomass_model/agb_total.py`, `src/biomass_model/land_context.py`,
`src/biomass_model/feature_prep.py`, `src/biomass_model/inference/map.py`.

## Adendo (2026-12-14, docs/124)

Lista de classes revisada contra a legenda oficial da Coleção 11
(`data/reference/mapbiomas/legend_code_mapbiomas_brazil_collection_11.csv`): naturais
acrescentadas 7, 77 e 84; agricultura acrescentada 20 (Cana), 35 (Dendê) e 62 (Algodão
beta); excluídas explícitas acrescentadas 23, 31, 75 e 91. Flag de baixa confiança da
classe persistida na camada `class_qc` (prefixo `qc_`, fora do modelo).
