# 66 — Evidência observada, covariáveis e equações (contrato científico)

**Data:** 2026-11-30 · **Status:** princípio registrado; registro de equações e
variáveis faltantes implementado. A harmonização operacional (suporte/geometria) está em
`docs/68`.

## 1. O princípio

O inventário de campo é a **evidência mais real** que temos: árvores medidas, espécies
identificadas e, quando o protocolo permite, AGB calculada. O que ele **não** tem é
cobertura para espacializar ou temporalizar. As covariáveis de satélite, terreno, clima e
histórico é que permitem levar essa evidência para o espaço e para o tempo.

Portanto, o projeto separa três coisas que não devem ser confundidas:

| Camada | O que é | Força | Limite |
|---|---|---|---|
| **Evidência observada** | parcela, árvore, DAP, H, espécie, AGB medida | verdade local, medida a mão | esparsa, posição/data incertas, suporte pequeno |
| **Covariável (feature)** | S2, S1, terreno, clima, solo, histórico | cobertura espacial/temporal | indireta; não é verdade por si só |
| **Mediação** | equações alométricas, harmonização, incerteza | converte árvore em AGB | depende de variáveis que podem faltar |

A confirmação por MapBiomas/IBGE é um critério de **atribuição espacial** (onde a parcela
cai e qual classe a representa), **não** um critério de veracidade da medição. Uma parcela
medida em campo continua sendo evidência mesmo que a classe de satélite discorde; o que
muda é o quanto podemos afirmar sobre o pixel e sobre a estratificação.

## 2. Incompletude é prejudicial? Depende do uso

A pergunta certa não é “o dado é completo?”, mas “**para que ele é apto?**”. Os impactos
abaixo são quantificados com o target atual (`target_uas.csv`) e com a estrutura das
equações.

| Falta | Efeito | Magnitude | Uso seguro |
|---|---|---|---|
| **Área da parcela** | Mg/ha varia com a área assumida | 0,25 vs 1 ha = **4×** | não usar como target de densidade até resolver |
| **H por árvore** | AGB ∝ H^0,976 na Chave 2014 | ±20% em H → **±19,5%** em AGB | estimar H–DAP, marcar imputação, alargar IC |
| **WD** | AGB ∝ WD^0,976 | ±10% em WD → **±9,7%** em AGB | prior por gênero, com incerteza |
| **Escolha de equação** | envelope entre candidatas | spread max/min p50 **85,6×**, p90 **566×** | filtrar domínio (DAP, bioma, tipologia); usar mediana + faixa |
| **Coordenada** | erro de posição | 2 casas ≈ **1,1 km**; 3 casas ≈ **111 m** | 2 casas só em ~1 km; nunca em 30 m |
| **Data** | descompasso temporal | 457 UAs IFN sem ano | validação multi-anual, não mapa anual |
| **Classe MapBiomas/IBGE** | atribuição/estratificação | não altera a AGB medida | validação com buffer; não usar como pixel confirmado |
| **Espécie** | prior de WD e composição | afeta WD, não DAP | composição/plausibilidade, não accuracy de AGB |

O target atual carrega essa incerteza: a meia-faixa entre equações dividida pela mediana
tem **p50 1,72** e **p90 2,85** (ou seja, a faixa é maior que a mediana na maioria dos
casos). O spread de 85,6× é um **envelope de candidatas**, não uma posterior: muitas
equações estão fora do domínio da parcela. Isso reforça duas regras:

1. **Nunca usar uma equação sem checar domínio** (DAP mínimo/máximo, bioma, tipologia).
2. **Nunca reportar só a mediana**: o produto honesto é mediana + faixa + IC do modelo.

## 3. Aptidão por uso (fit-for-use)

| Nível | Critério mínimo | Uso permitido | Exemplos |
|---|---|---|---|
| **T1 — target de treino** | AGB, área, data, coordenada ≤1 km, equação/faixa | treinar/validar espacialmente | IFN Tier A/B (96/1.088 UAs) |
| **T2 — validação independente** | AGB ou árvores + variáveis, data, coordenada com buffer | viés, MAE/RMSE, cobertura de IC, distribuição | PLOS, CEDAR, ORNL, RAINFOR (após área), Maracá (após biomassa) |
| **T3 — execução de equação** | DAP + H/WD/área (medidos ou imputados com método) | recalcular AGB e comparar com o modelo | inventários árvore-a-árvore |
| **T4 — contexto/composição** | espécie, tipo, florística | prior de WD, plausibilidade, estratificação | IFN botânico, Maracá florístico |
| **T5 — não utilizável** | sem área/data e sem como recuperar | nenhum | JCarbon no estado atual |

A mesma fonte pode estar em T2 para distribuição e T4 para composição. O que não se pode
é usar T4 como se fosse T1.

## 4. Regras de uso (para não transformar incompletude em viés)

1. **Nada de imputação silenciosa.** Toda variável estimada leva
   `variavel_imputada`, `metodo_imputacao`, `fonte` e `incerteza`.
2. **Faixa, não ponto.** Mediana entre equações + mín/máx + IC do modelo; a faixa é
   parte do resultado.
3. **Peso por qualidade.** Precisão da coordenada, data conhecida, área conhecida e
   número de equações entram como peso/flag, não como verdade binária.
4. **Validação com buffer.** Evidência de coordenada grossa valida em ~1 km, não no pixel.
5. **Distribuição antes de R².** Com n pequeno e evidência incompleta, viés, MAE, mediana
   dos resíduos e cobertura de IC dizem mais que R².
6. **Separação de papéis.** Treino, validação, contexto e benchmark ficam em tabelas/
   campos distintos; a mesma fonte não é “independente” de si mesma.
7. **Sensibilidade.** Repetir a conclusão com e sem as fontes de baixa qualidade; se
   mudar, a conclusão não é robusta.

## 5. Registro de equações

`data/reference/equacoes_alometricas.csv` (230 linhas, versão 2026-12-01):

- **222 equações do painel SFB**, exatamente as que alimentam o intervalo do target;
- 220 exigem DAP; 124 exigem H; 1 exige WD; 1 é só H (Eq.211); 1 usa volume (Eq.228);
- todas as 222 estão marcadas `presente_no_painel=True`;
- 8 equações padrão/auxiliares:
  - `AGB_Chave_2014` (DAP;H;WD) — padrão pantropical, coeficientes conhecidos;
  - `AGB_Chave_2005_moist` (DAP) — alternativa sem H/WD;
  - `AGB_Chave_2005_3var` (DAP;H;WD) — já implementada em `allometry.chave2005`;
  - `AGB_palmeira_ORNL` (DAP) e `AGB_liana_ORNL` (DAP) — coeficientes do adaptador ORNL;
  - `AGB_Goodman_2013_palmeiras` — **coeficientes pendentes**;
  - `H_Feldpausch_2012` — modelo H–DAP, **coeficientes pendentes**;
  - `WD_GWDD_genero` — prior de densidade, não é equação de AGB.

Composição por variáveis: `DAP;H` 123, `DAP` 99, `DAP;H;WD` 2, `H` 1, `V` 1,
`especie_genero` 1.

`data/reference/variaveis_faltantes.csv` lista, por fonte, o que falta para executar as
equações (DAP, H, WD, área, espécie, palmeiras), como obter e o impacto.

## 6. O que o modelo pode “preencher” — e o que não pode

- **AGB direta** continua sendo o produto principal: o modelo aprende AGB ~ covariáveis.
- **H**: pode ser estimada por H–DAP (Feldpausch) ou por modelo auxiliar se houver dados;
  o valor imputado entra na equação com incerteza, nunca como medido.
- **WD**: prior por gênero/espécie (GWDD/TRY; IFN botânico; Maracá florístico). É uma
  distribuição, não um valor exato.
- **Área**: **não modelar**. Se a área da parcela é desconhecida, a densidade Mg/ha não é
  identificável; resolver no metadado (ForestPlots/autores) antes de usar.
- **Espécie**: composição e prior de WD; não é covariável de satélite.
- **Palmeiras**: equação própria; não usar equação de dicotiledôneas.

A execução da equação em inventários independentes é uma **checagem de consistência** do
modelo, não um segundo target. Se o modelo de AGB e a equação discordarem além da faixa,
o caso vira diagnóstico (classe, dossel, perturbação, equação fora de domínio).

## 7. Protocolo de validação revisado

1. **Interna:** CV espacial em blocos com buffer no target (T1), por tier e por
   fitofisionomia.
2. **Independente:** PLOS, CEDAR, ORNL, RAINFOR (após área) e Maracá (após biomassa),
   com equação executada e buffers de posição; reportar viés, MAE, RMSE, cobertura de IC
   e fração na AOA.
3. **Não confirmada:** as 6.838 UAs IFN elegíveis por atributo (T2/T4) entram como
   checagem de cobertura, viés e plausibilidade — **não** como accuracy independente,
   porque são a mesma fonte do target.
4. **Composição:** IFN botânico e Maracá florístico para priors de WD e plausibilidade
   (T4).
5. **Sensibilidade:** repetir sem as fontes de baixa qualidade; se a conclusão mudar,
   declarar.
6. **CEOS:** a triagem de parcelas, o estágio 0–4 e o orçamento de incerteza seguem o
   protocolo Duncanson et al. (2021); ver `docs/69`. O produto está em estágio 0/1 até
   cumprir os P0 (base independente, incerteza decomposta, inferência híbrida).

## 8. Próximos passos

1. ~~Adicionar `evidence_tier` e `fit_for_use` ao esquema canônico~~ **feito**;
   `support_type`/`spatial_use` também entraram (`docs/68`).
2. ~~Implementar `field-validation`~~ **feito**: executa equação em árvores, agrega por
   parcela e preserva o suporte (sem copiar coordenada de parcela para árvore).
3. Resolver os bloqueios de área (RAINFOR) e biomassa (Maracá) para subir essas fontes
   de T5/T4 para T2.
4. Rodar a sensibilidade do E3 com/sem evidência de baixa qualidade e comparar com a
   execução de equações onde houver variáveis.
5. Manter o registro de equações versionado; qualquer nova equação entra com fonte,
   domínio e variáveis.
6. Implementar `harmonization-audit` e pesos/efeitos de fonte (`docs/68`).
