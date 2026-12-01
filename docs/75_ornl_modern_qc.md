# 75 — QC do ORNL moderno (2015–2018)

**Status:** QC executado. Apenas parte dos sítios modernos passa em plausibilidade;
os demais exigem correção de área/desenho antes de entrar no treino.

## 1. O que foi feito

Para cada CSV moderno do bundle ORNL:

- detecção de layout (vírgula/ponto-e-vírgula);
- escolha do ano com DBH e altura;
- WSD por espécie/gênero (GWDD);
- AGB por árvore com Chave 2005 (ou palmeira/liana);
- agregação por parcela em 0,25 ha (50 × 50 m, conforme readme);
- plausibilidade: AGBD entre 0 e 500 Mg/ha.

## 2. Resultado

| Arquivo | Sítio | Ano | Árvores | Parcelas | Cobertura H | WSD espécie | AGBD p50 | AGBD máx | Status |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| FN_A01_2015 | FN | 2015 | 550 | 31 | 1,00 | 0,86 | 70,7 | 485,8 | **ok** |
| PAR_A01_2018 | PAR | 2018 | 213 | 40 | 1,00 | 0,83 | 13,7 | 324,8 | **ok** |
| ANA_A01_2015_2018 | ANA | 2015 | 244 | 32 | 1,00 | 0,94 | 174,5 | 609,7 | limítrofe |
| TAP_A01_2015_2018 | TAP | 2015 | 253 | 9 | 1,00 | 0,84 | 168,5 | 502,7 | limítrofe |
| SAN_A01b_2016_2018 | SAN | 2016 | 77 | 7 | 1,00 | 0,82 | 135,9 | 3.389,0 | implausível |
| DUC_A01_2016 | DUC | 2016 | 1.087 | 17 | 1,00 | 0,77 | 652,8 | 4.684,1 | implausível |
| TAP_A03_2015_2018 | TAP | 2015 | 575 | 10 | 1,00 | 0,76 | 657,1 | 17.377,2 | implausível |
| TAC_A01_2015 | TAC | 2015 | — | — | — | — | — | — | layout não reconhecido |

## 3. Leitura

- **FN_A01 2015** e **PAR_A01 2018** passam em plausibilidade e têm boa cobertura de
  altura/WSD. São candidatos a validação externa (ou treino, se separados por sítio).
- **ANA 2015** e **TAP_A01** ficam no limite (máx ~610/503). Podem ser reavaliados com
  leitura do readme e área exata.
- **DUC, TAP_A03 e SAN_A01b** têm AGBD impossível (>3.000 Mg/ha). O problema não é WSD:
  é área/desenho de parcela ou duplicação. Precisam de correção por sítio antes de
  qualquer uso.
- **TAC_A01** tem layout não reconhecido (possivelmente colunas sem ano ou separador
  distinto).

## 4. O que isso significa para o treino

- **Não adicionar DUC/TAP_A03/SAN_A01b** ao treino: a AGBD está errada.
- **FN_A01 e PAR_A01** podem entrar como **validação externa** (sítios que nunca
  treinaram), desde que:
  1. as features S2/S1 do ano sejam extraídas;
  2. o sítio seja mantido inteiro de fora do treino;
  3. a área de 0,25 ha e a equação sejam registradas.
- **ANA/TAP_A01** só após checar readme/área; o máximo acima de 500 pode ser real ou
  artefato de parcela.
- **Maracá** continua a única fonte moderna já usada no treino (6 células) e holdout
  interno (3 células).

## 5. Próximos passos

1. Corrigir o parser para **TAC** e verificar área de **DUC/TAP_A03/SAN_A01b**.
2. Extrair features S2/S1 para **FN 2015** e **PAR 2018** e usá-los como validação
   externa.
3. Reavaliar **ANA/TAP_A01** com limite de plausibilidade documentado.
4. Manter a regra: sítio de validação externa não entra no treino.
5. Só então expandir o treino de alta biomassa com os sítios aprovados.

## 6. Revisão posterior (ver `docs/76`)

Esta QC usou o censo ingênuo (tudo em 0,25 ha) e a alometria de palmeira com bug de unidade.
A revisão em `docs/76` mostrou que:

- FN e PAR têm **desenho aninhado** (≥35 cm em 0,25 ha; 10–35 cm em subparcela); a AGBD
  correta não é a divisão simples por 0,25 ha;
- a **área da subparcela do FN é ambígua** (“2×50 m” no readme, mas a densidade observada
  exige área maior), e a AGBD mediana varia de 77 a 282 Mg/ha conforme a suposição;
- **PAR 2018 tem altura em apenas 14%** das árvores, então a AGB não é calculável;
- a equação de palmeira estava com o DAP em cm onde a calibração é em metros (corrigida).

Por isso **FN e PAR não estão aptos a validação externa** ainda; ver `docs/76`.

## 7. Arquivos

- `tools/audit_ornl_modern.py`;
- `data/processed/validation_base/ornl_modern_qc.csv`;
- `data/reference/wood_density.csv`;
- `src/biomass_model/allometry/wood_density.py`.
