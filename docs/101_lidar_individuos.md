# 101 — LiDAR, indivíduos e biomassa de floresta degradada: análise

**Pergunta:** o dado de LiDAR mostra os indivíduos; ele poderia entrar como **feature** para
melhorar a biomassa em floresta degradada? Com indivíduos, a estimativa não seria mais eficiente?

**Resposta curta:** a **estrutura** LiDAR (altura, cobertura, clareiras, métricas por indivíduo)
é provavelmente o **melhor sinal** para degradação e ajudaria muito — sua intuição está correta.
Mas há três ressalvas: (1) o projeto **não tem LiDAR aerotransportado** (só GEDI, que é produto
amostral e auxiliar); (2) usar **AGB derivada de LiDAR** como feature é **circular**; o uso
correto é de **métricas estruturais brutas** como feature e AGB-LiDAR como **referência
secundária/avaliação**; (3) o suporte muda (indivíduo → pixel de 30 m).

## 1. Por que LiDAR é o sensor certo para degradação

Degradação florestal é um fenômeno **estrutural** (perda de dossel, clareiras, menos
indivíduos, menor altura/biomassa), e não apenas de verde. O NDFI (óptico) pode **não ver** esse
tipo de degradação. Evidência do nosso próprio piloto PAR:

- 37 parcelas válidas no mapa de 30 m: **NDFI mediano 0,81** (parece floresta íntegra), mas
  **AGB observada média 77,6 Mg/ha** (p50 69,2; faixa 5–210). O mapa atribui **192,7** (viés
  **+115**). Ou seja, o NDFI alto convive com biomassa baixa.
- Isso mostra o limite do proxy óptico e reforça que estrutura (LiDAR) capturaria o que o
  NDFI/índices não capturam.

## 2. Indivíduos: o que dá para extrair e o que é modelo

- **Métricas estruturais brutas** (por pixel/parcela a partir da nuvem): percentis de altura
  (p50/p95/p98), cobertura de dossel, fração de lacunas, complexidade vertical, contagem de
  copas, proxy de área basal. São **observações estruturais** — candidatas legítimas a feature.
- **Segmentação de indivíduos (ITD)**: detecta copas → altura/copa por árvore → **AGB por
  indivíduo** via alometria. É atraente, mas: (a) ITD erra em floresta densa (oclusão, copas
  sobrepostas); (b) a alometria (DAP a partir de altura/copa) é um **modelo**, com incerteza;
  (c) floresta degradada/aberta tem ITD mais fácil, mas ainda incerta.
- AGB por indivíduo **não é observação** de biomassa: é uma **estimativa** que precisa de
  calibração de campo. Usá-la como feature do modelo óptico pode **vazar** o alvo.

## 3. Por que não usar AGB-LiDAR como feature (circularidade)

- A hierarquia do projeto (ADR-0027) define: **campo é referência primária**; LiDAR **calibrado
  com campo** é referência **secundária** (com suporte/erro/origem documentados); GEDI é
  **auxiliar de calibração/avaliação**, sem uso como variável ou prior na inferência.
- Se a AGB-LiDAR foi calibrada nas mesmas parcelas de campo usadas para treinar o modelo,
  colocá-la como feature **vaza** a resposta (o modelo "vê" o alvo). Mesmo calibrada em parcelas
  distintas, ela carrega o erro do seu próprio modelo.
- **Uso correto:** métricas estruturais **brutas** como features; AGB-LiDAR como **referência
  de avaliação** (e, no máximo, calibração local), sempre com partições espaciais.

## 4. Disponibilidade de dados no projeto

- **Não há LiDAR aerotransportado (ALS)** no repositório; o catálogo marca ALS dedicado como
  **não disponível** (RF02, custo).
- Há **GEDI L4A/L4B** (produto de modelo, amostral ~25 m) e **ICESat-2** (fotoncontagem,
  segmentos ~100 m). Nenhum é cobertura wall-to-wall em 30 m.
- Consequência: GEDI **não pode** ser feature de produção para um mapa 30 m contínuo; serve para
  **calibração/avaliação/estratificação**. Métricas GEDI L2A (rh98, cover) poderiam enriquecer a
  avaliação, mas com cobertura esparsa.

## 5. O que fazer quando houver LiDAR (ou GEDI L2A)

1. Extrair **métricas estruturais** por pixel de 30 m (e por parcela), alinhadas ao suporte do
   mapa: percentis de altura, cobertura, lacunas, contagem de copas, área basal proxy.
2. Testar como **challenger** do modelo óptico, com **folds espaciais congelados**
   (`data/reference/audit/folds_manifest.csv`) e **sem vazamento** entre calibração e validação.
3. Avaliar **por estado de degradação** (intacto × degradado) e por fitofisionomia; medir ganho
   incremental sobre óptico + temporal/NDFI.
4. Se usar AGB-LiDAR, tratá-la como **referência secundária** (calibrada com campo, com erro e
   origem), **nunca** como feature de produção.
5. Documentar suporte (footprint/voo), erro e data; não misturar anos sem controle.

## 6. Conclusão

- **Sua intuição está certa:** estrutura/indivíduos LiDAR atacaria exatamente o ponto cego do
  NDFI (NDFI 0,81 com AGB 78 no PAR). Seria mais eficiente que o proxy óptico/temporal atual.
- **O bloqueio é de dados e de desenho**, não de método: sem ALS no projeto, e com GEDI apenas
  amostral/auxiliar, não dá para colocar LiDAR como feature wall-to-wall agora.
- **Prioridade recomendada:** adquirir ALS (ou usar GEDI L2A onde houver) e testar **métricas
  estruturais brutas** como challenger; manter GEDI como referência auxiliar (ADR-0027). A
  calibração local com campo (docs/102) corrige o **nível**; a estrutura LiDAR tende a corrigir
  o **ranking**, que é o que falta.

## 7. Arquivos

`docs/102` (calibração local), `ADR/0027`, `ADR/0036`, `docs/05_catalogo_de_dados.md` (D01–D03),
`docs/22_redflags_e_restricoes.md` (RF02), `src/biomass_model/ndfi.py`.
