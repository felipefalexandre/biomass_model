# ADR-0035 — Domínio de validade: vegetação nativa estável; degradação mascarada por NDFI

- **Data:** 2026-12-01
- **Status:** aceito (decisão do usuário); **substituído parcialmente por ADR-0036** (o item 2, de mascarar degradação, foi substituído por estimativa experimental) **e por ADR-0038** (domínio passa a ser todas as classes de vegetação); máscara NDFI original implementada no mapa 30 m (`docs/83`)
- **Relaciona-se a:** ADR-0010 (domínio 3/4), ADR-0019 (AOA), ADR-0027 (referência), ADR-0031 (escopo)

## Contexto

A validação externa mostrou que o modelo acerta o nível médio em floresta íntegra
(FN 2015, viés −6 Mg ha⁻¹), mas **superestima fortemente floresta degradada**
(PAR 2018, viés +132; `docs/80`). A degradação por extração seletiva, fogo e borda **não muda
a classe de uso do solo**: 38 de 40 parcelas do PAR são classe 3 estáveis e ainda assim
degradadas. Portanto a classe MapBiomas (e os rasters locais de desmatamento/uso/elegibilidade)
**não identificam degradação**.

O índice **NDFI** (Normalized Difference Fraction Index; Souza Jr. et al. 2005) foi
desenvolvido exatamente para dano de dossel por extração seletiva e fogo. Teste rápido com o
NDFI calculado dos nossos recortes S2 (SMA com endmembers do MapBiomas):

| Sítio | NDFI mediano | NDFI p25–p75 |
|---|---:|---:|
| FN (íntegro) | **0,85** | 0,66–0,87 |
| PAR (degradado) | **0,31** | 0,20–0,44 |

## Decisão

1. O domínio de validade do produto v1 é **vegetação nativa estável e não degradada**:
   MapBiomas classes 3/4 no ano de referência, **NDFI acima de um limiar calibrado** (proxy de
   degradação) e dentro da Área de Aplicabilidade (AOA).
2. Áreas abaixo do limiar de NDFI são **mascaradas como degradadas/excluídas** do produto. O
   NDFI é um **proxy**, não uma medição de degradação nem uma validação.
3. **Degradação validada/modelada** (com dados de campo de sítios degradados) fica **adiada**;
   reconhece-se que tais dados são escassos e podem não aparecer no curto prazo.
4. Todo produto deve **reportar a área excluída e o motivo** (fora de 3/4, fora da AOA, abaixo
   do limiar NDFI) e declarar a **incerteza residual do proxy**.

## Consequências

- O produto representa **vegetação nativa estável e não degradada**, não "toda a vegetação".
- PAR 2018 passa a ser **evidência da limitação** e do acerto do NDFI como proxy, não validação.
- O limiar de NDFI precisa ser calibrado por bioma/sensor/estação e, idealmente, com NDFI
  multi-temporal; um único limiar global é uma simplificação.

## Nota de avaliação (docs/82)

- **NDFI como feature** foi testado (`amazon_ndfi`): não melhora, porque o treino **não tem
  NDFI < 0,5** (nenhum sítio degradado) — o modelo não aprende a relação degradação→AGB.
- **NDFI como desconto** reduz o viés do PAR in-sample, mas é **circular** (calibrado no próprio
  PAR), não cria ranking e não é estimativa oficial.
- Portanto: NDFI fica como **máscara/estratificador**; feature e desconto dependem de dados de
  campo de floresta degradada.

## Arquivos

`docs/81`, `docs/82`, `docs/77`, `docs/80`, `src/biomass_model/ndfi.py`,
`ADR/0010-dominio-classes-3-4.md`, `ADR/0019-area-de-aplicabilidade.md`.
