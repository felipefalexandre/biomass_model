# 62 — Plano de features e abordagem (do target observado ao mapa de AGB)

**Data:** 2026-11-27 · **Status:** proposta para decisão. Complementa `docs/61` (plano do
target) e `docs/60` (enriquecimento IFN).

Artefatos desta etapa:

| Artefato | Caminho |
|---|---|
| Catálogo de features | `data/reference/features_biomassa.csv` |
| Variáveis alométricas e equações | `data/reference/alometria_alvo.csv` |
| Fluxograma | `docs/figuras/plano_1_fluxo.png` |
| Grupos de features | `docs/figuras/plano_2_features.png` |
| Target: histogramas e cobertura | `docs/figuras/plano_3_target_hist.png` |

## 1. O target atual é o indicado? (avaliação)

**O que ele é:** 96 UAs com pixels confirmados (604 pixels de 30 m) e 1.088 UAs com célula
de ~1,1 km homogênea, cada uma com AGB mín · mediana · máx entre equações. **Um target por
UA** (1.184 amostras independentes), com suporte `pixel_30m` ou `celula_1km`.

**Pontos fortes**

- É **observado e rastreável**: campo → classe/tipologia → equação → AGB, com proveniência.
- A confirmação espacial (precisão da coordenada + homogeneidade da classe) elimina
  ambiguidade de localização onde ela existe.
- A faixa mín–mediana–máx carrega a incerteza de equação, hoje o maior componente.
- O filtro é conservador: só entra o que passa em dominância, classe e plausibilidade.

**Limitações (por que ele não deve ser o único conjunto de treino)**

1. **n efetivo pequeno**: 96 UAs no Tier A e 1.088 no Tier B; os 604 pixels são
   pseudo-réplicas de 96 valores.
2. **Viés de seleção**: só UAs com precisão ≥2 casas, classe homogênea e plausibilidade —
   não é amostra representativa do domínio.
3. **Cobertura espacial desigual**: Tier A concentrado em 13 UFs; Tier B em 25, mas com
   classes desbalanceadas (Savana 330, FOD 302, Savana-Estépica 250; várias com <35).
4. **Suporte misto**: pixel de 30 m e célula de 1,1 km não são o mesmo alvo; exige modelo
   em dois estágios (ver §4).
5. **Upscaling** da célula (0,4/0,8 ha → 1,1 km) e **incerteza de equação** (faixa de 3–8×
   a mediana) precisam estar no modelo.

**Veredito:** manter o target como **âncora de alta confiança e conjunto de validação**, e
usar os **6.838 UAs elegíveis (Tier C, atributo + pegada)** como base de treino com
fitofisionomia como estrato/efeito aleatório. O Tier A/B (Tiers confirmados) calibra e
valida o modelo e permite a espacialização de alta confiança. Um modelo treinado **apenas**
nos 1.184 confirmados seria honesto, mas pequeno e enviesado.

## 2. Features recomendadas (catálogo)

Critérios: existir **na inferência**, no **mesmo suporte** do alvo, com ganho demonstrado em
validação espacial e sem vazamento. Catálogo completo em `data/reference/features_biomassa.csv`
(com prioridade e status ADR).

| Grupo | Features principais | Literatura | Prioridade |
|---|---|---|---|
| Óptico S2 | bandas B2–B12/B8A; NDVI, EVI, SAVI, NDRE, CIgreen/CIre, NBR, NDFI; textura GLCM; fenologia | alta | 1 |
| Óptico Landsat | bandas/índices anuais (série histórica e legado) | alta | 2 |
| SAR S1 | VV, VH, VH/VV, RVI, textura, série anual | alta | 1 |
| Terreno | elevação, declividade, aspecto, TPI, curvatura, HAND | alta | 1–2 |
| Clima | chuva anual, sazonalidade, temperatura, VPD/DEF | alta | 1–2 |
| Solo | argila, areia, silte, CTC, profundidade/drenagem | alta | 1–2 |
| Histórico | classe MapBiomas do ano, idade desde conversão, estabilidade, fogo | alta | 1–2 |
| Paisagem | distância à borda, tamanho do fragmento, densidade de borda | média | 2–3 |
| **Vedado como feature** | GEDI L2A/L4A, LiDAR aerotransportado, ICESat-2; lon/lat | — | 0 |

**Regras:** GEDI e LiDAR são referência de calibração/avaliação (ADR-0022/0027), nunca
feature; coordenadas só em splits; SOC apenas experimental com ablação e checagem de
circularidade (ver resposta sobre solo). S1 é o complemento natural de S2 em dossel denso e
nuvem; textura e fenologia são os blocos com maior ganho documentado em florestas tropicais.

![Grupos de features](figuras/plano_2_features.png)

## 3. Alometria: as variáveis das equações também são parte do modelo

O target não nasce do nada: ele é `f(DAP, H, WD, palmeiras)` via equações. O registro
completo está em **`data/reference/equacoes_alometricas.csv`** (230 equações: 222 do
painel SFB + 5 padrão/auxiliares), com variáveis, domínio (DAP mín/máx), fonte e uso.
O catálogo de variáveis é `data/reference/alometria_alvo.csv`; o que falta por fonte está
em `data/reference/variaveis_faltantes.csv`.

| Variável | Unidade | Papel | Disponibilidade |
|---|---|---|---|
| DAP | cm | variável primária de 220/222 equações SFB | campo (IFN interno; painel publica só AGB por UA) |
| Altura total (H) | m | 124 equações SFB + Chave 2014 | medida no IFN interno; estimar por H–DAP e marcar |
| Densidade da madeira (WD) | g/cm³ | Chave 2014 e 1 equação SFB | não publicada; prior por gênero (GWDD/TRY) |
| Palmeiras | ind./ha | equação própria (Goodman 2013) | campo; coeficientes pendentes |
| Área da parcela | ha | converte biomassa total em Mg/ha | parcial (bloqueio do RAINFOR) |

O target usa a **mediana entre as equações do painel** (com mín/máx como faixa); a lista
completa permite auditar quais equações entram em cada UA e quais variáveis cada uma exige.
Para novas bases, usar um protocolo único (Chave 2014 + WD local + H medida/estimada) e
registrar equação, variáveis e imputações. Nunca aplicar equação específica de uma parcela
em outra sem checar domínio (DAP, bioma, tipologia).

**Distinção de papéis (docs/66/68):** inventário é **evidência observada**; satélite é
**covariável** que espacializa/temporaliza; equação é **mediação**. A classe
MapBiomas/IBGE afeta a atribuição espacial, não a veracidade da medição.

## 4. Abordagem recomendada

**Dois estágios, com validação espacial e alvo intervalar:**

1. **Estágio 1 (1 km / célula):** modelo AGB ~ features no suporte da célula (S2/S1 anuais,
   clima, solo, histórico) com os 6.838 UAs elegíveis e fitofisionomia como efeito aleatório
   ou estrato; alvo = mediana (com faixa min–máx como peso/intervalo); CV por blocos
   espaciais com buffer e leave-one-source-out.
2. **Estágio 2 (30 m):** downscaling com features de alta resolução, calibrado e validado
   pelos **Tier A** (604 pixels) e pelos Tier B; AOA e conformal por célula.
3. **Incerteza:** conformal por fold + faixa de equações + componentes declarados
   (referência, alometria, modelo, máscara); cobertura de IC90 por estrato e por polígono.
4. **Validação:** holdout de campo independente (Maracá/RAINFOR/PLOS/ORNL/CEDA), por região
   e por fonte; comparação com A0 sob o mesmo protocolo; promoção só via ADR-0033.

![Fluxograma do pipeline](figuras/plano_1_fluxo.png)

**Por que não um único modelo global de 30 m agora?** Porque o target confirmado em 30 m é
pequeno (96 UAs) e a incerteza de colocação/equação domina; o modelo em dois estágios usa
todo o campo disponível no suporte em que ele é confiável e só desce a 30 m onde há
evidência (Tier A) e AOA.

## 5. Benchmarks: Chloris e Kanop (o que fazem e onde podemos superar)

- **Chloris Geospatial:** mapas globais de AGB a partir de fusão multissensor (óptico, SAR,
  LiDAR) com calibração por campo e aprendizado de máquina, com foco em incerteza e uso em
  mercados de carbono.
- **Kanop:** plataforma de MRV para projetos de carbono, combinando parcelas de campo,
  LiDAR e satélite em modelos de AGB/carbono, com foco em escala de projeto e verificação.

**Nossos diferenciais no Brasil:** base IFN nacional (7.466 UAs) com desenho amostral
documentado; fitofisionomia IBGE e classes MapBiomas; dados legados brasileiros (RADAM/
PRONASOLOS) e campanhas nacionais (Paisagens Sustentáveis); equações locais e a matriz de
equações auditada; target em tiers com confirmação espacial e três valores de AGB; e
portões MRV (docs/44) desde o desenho. O que eles têm e precisamos construir: automação
operacional, cobertura wall-to-wall e ciclos de atualização.

## 6. Plano de experimentos (após definir features e target)

| Exp. | Pergunta | Desenho | Critério |
|---|---|---|---|
| E3 | baseline por estrato vs RF | média por fitofisionomia; RF com S2 | RMSE/viés, R² |
| E4 | ganho de SAR/textura/fenologia | ablação por grupo | ganho em CV espacial |
| E5 | dois estágios 1 km→30 m | estágio 1 + downscaling | erro no Tier A |
| E6 | incerteza | conformal, quantílico | cobertura IC90 por estrato |
| E7 | validação externa | Maracá/RAINFOR/PLOS/ORNL | erro por fonte/região |

## 7. Leitura do target atual (dados reais)

![Target: histogramas e cobertura](figuras/plano_3_target_hist.png)

- Tier A (96 UAs): mediana de AGB concentrada entre 20–160 Mg/ha, com cauda até ~320.
- Tier B (1.088): distribuição assimétrica à direita (Savana/estépica em valores baixos;
  florestas até ~400).
- Cobertura por fitofisionomia é suficiente para Savana, FOD e Savana-Estépica; insuficiente
  para Estepe, Pioneira, Campinarana e FOM.

## 8. Riscos e decisões pendentes

1. **Equação**: manter a mediana ou modelar a faixa? Recomendo alvo intervalar.
2. **Suporte**: treinar em 1 km e descer a 30 m, ou treinar direto em 30 m com pseudo-réplicas?
   Recomendo dois estágios.
3. **SOC**: só experimental, com ablação e checagem de circularidade.
4. **GEDI/LiDAR**: só referência; se um dia entrarem como feature, exigirá revisão de ADR.
5. **Bases externas**: RAINFOR bloqueado por área; Maracá/Vourlitis pendentes de download.

## 9. Próximos passos imediatos

1. ~~Consolidar o target por UA (1.184)~~ **feito em 2026-11-27** (`docs/63`):
   1.184 UAs no catálogo completo; 824 em Amazônia+Cerrado (36 Tier A, 788 Tier B);
   comando `target-consolidate`, CSV/GeoPackage/manifesto com hash.
2. ~~Tornar o catálogo de features um contrato executável~~ **feito**: comando
   `features-catalog`, `feature_set_hash` da prioridade 1
   (`205c859…`), exclusão permanente de GEDI/LiDAR/ICESat-2/lon-lat.
3. ~~Converter o target em observações canônicas e amostra~~ **feito**:
   comando `target-observations`; amostra piloto de 60 UAs do Tier B
   (31 Amazônia / 29 Cerrado; 33 floresta / 27 savana), semente 42.
4. ~~Calcular o cubo de features por grupo (S2, terreno, histórico)~~ **piloto feito**
   (`docs/65`): 58 UAs Tier B, 26 features, hash `d85879e…`; S1, clima e solo pendentes.
5. ~~Rodar E3/E4 com CV espacial~~ **E3 feito; E4 parcial**: R² 0,774/RMSE 42,6 contra
   baseline 0,323/73,8 (200 km/25 km), mas R² within-bioma negativo; sem bioma, R² 0,721
   e S2 (NBR/NDII/NDMI) assume.
6. ~~Adicionar S1 (VV/VH), textura e repetir a ablação~~ **feito** (`docs/67`):
   S1+textura não melhoram no estado atual (S1 sozinho R² 0,579; com S2 0,602);
   melhor conjunto é S2+terreno+histórico (R² 0,773/RMSE 42,7).
7. ~~Curva de aprendizado~~ **feita com folds fixos**: RMSE 69,5 (n=10) → 43,0 (n=50);
   regime limitado por dados.
8. **Transferência entre biomas falha** (Cerrado→Amazônia viés −135 Mg/ha;
   Amazônia→Cerrado +133): modelo por bioma + calibração local (ADR-0002/0017).
9. ~~E8/E9: por bioma, por classe e partial pooling~~ **feito** (`docs/73`):
   `per_biome` é o melhor (CV R² 0,796/RMSD 40,6; holdout viés −65,8/RMSD 95,7);
   `per_class` e prior hierárquico não melhoram; global sem bioma colapsa.
   **Decisão:** adotar modelo por bioma; não separar por classe/fitofisionomia agora.
10. ~~Modelo por bioma com Maracá no treino~~ **feito** (`docs/74`): split por trilha
    6 treino/3 holdout; `amazon_maraca` reduz viés de −59,8 para −3,0 Mg/ha, mas CV
    piora (−0,10 → −0,33) e o holdout é interno. **Não promovido.**
11. ~~`train-field --biome` e WSD por espécie/gênero~~ **feito**: filtro de bioma no
    treino e lookup GWDD (`wood_density.csv`; 8.224 espécies, 1.673 gêneros).
12. **ORNL moderno**: desenho resolvido pela Tabela 1 oficial (`docs/76`): FN 2015 usa
    subparcela de 5×50 m = 0,025 ha (não 2×50). **FN 2015 validado** como primeiro sítio
    externo (`docs/77`): viés no domínio −6,2 Mg/ha, mas R² ≈ 0 e alta biomassa subestimada;
    modelo não promovido. PAR 2018 segue bloqueado (altura em 14%). Próximo: obter alturas
    do PAR e atacar a falta de habilidade de ordenação / alta biomassa.
    DUC/TAP_A03/SAN_A01b seguem com AGBD impossível.
13. **Evidência e equações** (`docs/66`): 230 equações registradas e variáveis faltantes;
    `field-validation` implementado; expandir a amostra para as 788 UAs Tier B.
14. Ingerir RAINFOR (após área) e manter um holdout externo final.

### 9.1 Achado da execução que ajusta o plano

O Tier A no escopo é **36 UAs**, não 96: 60 pixels confirmados estão em Caatinga/Mata
Atlântica. O downscaling para 30 m deve, portanto, apoiar-se em validação independente e
AOA, e não em pseudo-réplicas; o estágio 1 continua com as 824 UAs (788 em ~1,1 km).

