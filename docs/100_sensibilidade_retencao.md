# 100 — Sensibilidade da retenção de AGB degradada (r_min × alpha)

**Status:** executado. A retenção afeta o viés **das áreas degradadas** (EBA +38 a +92; GEDI
+46 a +103), mas **quase não muda o viés geral**, dominado pelo modelo intacto (~+83 a +118). O
default (`r_min=0,10`, `alpha=1,0`) fica mantido como **premissa**; a escolha por benchmark seria
calibração circular (ADR-0036).

## 1. Método

- Mapa: `par2018_agb_5km_30m_degrad.tif` (modelo 30 m + estimativa de degradação).
- Recomputa a AGB final a partir das bandas `agbd_intact_mg_ha`, `ndfi`, `degradation_state` e
  `mapbiomas_class`, para `r_min ∈ {0,05; 0,10; 0,20}` e `alpha ∈ {0,5; 1,0; 2,0}`.
- Avalia contra **GEDI L4A** e **EBA** (benchmarks, não campo), no conjunto pareado e no
  subconjunto degradado.
- Ferramenta: `tools/degradation_sensitivity.py`.

## 2. Resultados

| r_min | alpha | EBA degradado viés | GEDI degradado viés | EBA geral viés | GEDI geral viés | EBA r | GEDI r |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0,05 | 0,5 | **+37,6** | **+45,9** | +114,2 | +82,2 | 0,259 | 0,263 |
| 0,05 | 1,0 | +61,1 | +70,8 | +115,6 | +83,5 | 0,241 | 0,256 |
| 0,05 | 2,0 | +78,5 | +89,9 | +116,7 | +84,4 | 0,222 | 0,244 |
| 0,10 | 0,5 | +44,1 | +52,6 | +114,6 | +82,6 | 0,261 | 0,265 |
| **0,10** | **1,0** | **+66,3** | **+76,1** | **+115,9** | **+83,7** | **0,242** | **0,259** |
| 0,10 | 2,0 | +82,8 | +94,2 | +117,0 | +84,6 | 0,224 | 0,247 |
| 0,20 | 0,5 | +57,1 | +65,9 | +115,4 | +83,2 | 0,264 | 0,271 |
| 0,20 | 1,0 | +76,8 | +86,8 | +116,6 | +84,3 | 0,246 | 0,265 |
| 0,20 | 2,0 | +91,5 | +102,9 | +117,5 | +85,0 | 0,227 | 0,253 |

## 3. Leitura

1. **Quanto mais forte o desconto** (menor `r_min`, menor `alpha`), **menor o viés degradado**:
   EBA +37,6 e GEDI +45,9 no extremo (0,05; 0,5), contra +91,5/+102,9 no extremo oposto.
2. A correlação **aumenta levemente** com desconto mais forte (r ~0,26 vs ~0,22–0,23).
3. O **viés geral** é praticamente constante (~+114 a +118 no EBA; ~+82 a +85 no GEDI): é
   dominado pelo **intacto** (~199 Mg/ha), que a retenção não altera.
4. O default (0,10; 1,0) fica no meio da faixa; o melhor ajuste aos benchmarks é (0,05; 0,5),
   mas adotá-lo seria **calibrar no benchmark** — proibido pela hierarquia (ADR-0027) e pelo
   ADR-0036 (retenção é premissa, não calibração).

## 4. Recomendação

- Manter `r_min=0,10`, `alpha=1,0` até haver **campo degradado**; reportar a faixa de
  sensibilidade em todo produto.
- Se for necessário um cenário conservador (menos biomassa em degradado), usar (0,05; 0,5) como
  **cenário**, explicitamente rotulado, não como default calibrado.
- O gargalo dominante é o **nível do intacto**: resolver com sítios de referência na paisagem
  degradada/calibração local (ADR-0017) e validação independente (ADR-0033).

## 5. Artefatos

- `tools/degradation_sensitivity.py`;
- `data/reference/benchmark/sensibilidade_retencao.csv` e `.json`;
- `docs/figuras/sensibilidade_retencao.png`.
