# ADR-0036 — Estimativa experimental de AGB em vegetação degradada (NDFI + trajetória temporal)

- **Data:** 2026-12-02
- **Status:** aceito (decisão do usuário); **experimental**, sem validação de campo
- **Relaciona-se a:** ADR-0010 (domínio 3/4), ADR-0018 (histórico MapBiomas), ADR-0019 (AOA),
  ADR-0027 (referência), ADR-0031 (escopo), ADR-0035 (domínio/degradação — **substituído
  parcialmente**)
- **Substitui parcialmente:** ADR-0035, item 2 (áreas abaixo do limiar NDFI eram **mascaradas**).
  Os itens 1, 3 e 4 do ADR-0035 permanecem (domínio 3/4; sem validação de campo; reportar área e
  motivo).

## Contexto

Pesquisa de inventários (decisão do usuário, 2026-12-02): **não existem inventários de campo em
áreas degradadas**. O inventário serve para derivar equações alométricas de floresta cheia e
entender a biomassa por indivíduo/fitofisionomia — não para degradação. Ao mesmo tempo, o produto
precisa de biomassa em áreas que o MapBiomas ainda classifica como 3/4 em t-1 e t+1, hoje
**excluídas** pela máscara NDFI (ADR-0035).

O ADR-0035 já registrava que NDFI como feature não melhora (treino sem NDFI < 0,5) e que o
desconto calibrado no PAR é circular. A mudança aqui é **aceitar explicitamente** uma estimativa
**não validada**, baseada no comportamento das features e na evolução temporal, em vez de mascarar.

## Decisão

1. **Potencial intacto:** mantém-se a predição do modelo campo-first (calibrado em floresta
   cheia) como `agbd_intact_mg_ha`.
2. **AGB degradada:**
   `agbd = agbd_intact * retencao(severidade, estado_temporal)`, com `retencao ∈ [r_min, 1]`.
3. **Severidade** a partir do NDFI (Souza Jr. et al. 2005), ancorada no **limiar calibrado**
   (0,55; `docs/88`): `severidade = clip((0,55 − NDFI)/0,55, 0, 1)`. NDFI ≥ 0,55 → sem desconto.
4. **Estado temporal** pela trajetória MapBiomas (t-1, t, t+1) e anos desde a mudança:
   `intact`, `degraded`, `recovering` (4→3), `deforested_next` (t+1 fora de 3/4 → excluído por
   ora) e `outside`.
5. **Classe 4 (savana):** não recebe desconto por NDFI (NDFI baixo é natural no Cerrado); mantém o
   potencial. Degradação de savana fica para etapa posterior.
6. **Experimental e explícito:** `degradation_state` e `retention` são bandas do mapa; o produto
   reporta área por estado, parâmetros (`r_min`, `alpha`) e que **não há validação de campo**.
   GEDI/EBA são **benchmarks**, nunca calibração de produção (ADR-0027).
7. **Classes além de 3/4** ficam para decisão explícita posterior (ADR-0010).

## Resultados (PAR 2018, ~5 km, 30 m)

Mapa: 16.062 válidos; **15.048 intactos** e **1.014 degradados estimados**; 404 desmatados em
t+1 (excluídos). Intacto ~190,1 Mg/ha; degradado **105,9** (potencial 203,1 × retenção ~0,52);
NDFI mediano do degradado 0,30.

| Benchmark (pareado) | n | referência | modelo | viés | Pearson | R² |
|---|---:|---:|---:|---:|---:|---:|
| GEDI L4A | 858 | 111,2 | 186,7 | +75,5 | **+0,20** | −0,53 |
| EBA (~2018) | 15.673 | 77,3 | 184,8 | +107,5 | **+0,20** | −5,91 |

- **Antes (mapa mascarado):** GEDI viés +71,1, r=−0,15; EBA viés +105,9, r=−0,05.
- **Depois:** a **ordenação espacial melhorou** (r de negativo para +0,20) e as áreas degradadas
  passaram a ter estimativa (EBA viés +67,4; GEDI +77,0 nos 42 footprints degradados).
- **O viés de nível continua alto no intacto** (EBA +110, GEDI +75): é o problema de
  representatividade do treino (parcelas de floresta cheia numa paisagem degradada), não do
  estimador de degradação.

## Consequências

- O produto deixa de ser "vegetação não degradada": passa a incluir **AGB degradada
  experimental**, com flag e incerteza.
- A retenção é uma **premissa** (`r_min=0,10`, `alpha=1,0`), não uma calibração; deve ser testada
  com dados de campo degradados quando existirem.
- Não promover a MRV sem validação independente e sem evidência dos portões de `docs/44`.

## Arquivos

`src/biomass_model/degradation.py`, `src/biomass_model/inference/map.py` (bandas
`agbd_intact_mg_ha`, `retention`, `degradation_state`), `docs/97`, `docs/98`,
`tools/make_gedi_benchmark.py`, `tools/make_global_map_benchmark.py`, `docs/88`.

## Adendo — sensibilidade e suporte (2026-12-03)

- **Suporte (docs/99):** treino re-extraído em 30 m; holdout Maracá melhorou (RMSD 63,7 → 57,7;
  viés −3,0 → +0,5). `slope`/`aspect` seguem sensíveis ao sub-pixel.
- **Sensibilidade (docs/100):** o viés degradado varia de +38/+46 (r_min=0,05, alpha=0,5) a
  +92/+103 (0,20, 2,0) para EBA/GEDI; o viés geral (~+114/+83) é dominado pelo intacto. Os
  parâmetros default permanecem **premissa**, não calibração de benchmark.
