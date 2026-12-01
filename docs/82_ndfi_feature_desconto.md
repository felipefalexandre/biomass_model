# 82 — NDFI como feature e como desconto de biomassa: avaliação

**Status:** avaliado. O NDFI é um bom **proxy/máscara de degradação**, mas como **feature** não
ajuda com o treino atual (não há sítios degradados), e como **desconto** funciona só como
heurística calibrada nos próprios dados (não é validação).

## 1. Distribuição de NDFI

| Conjunto | n | NDFI mín | p50 | máx | fração < 0,5 |
|---|---:|---:|---:|---:|---:|
| Treino (`amazon_maraca`) | 35 | 0,668 | 0,866 | 0,937 | **0,0** |
| FN (íntegro) | 31 | 0,078 | 0,850 | 0,911 | — |
| PAR (degradado) | 40 | −0,061 | 0,310 | 0,656 | — |

O treino cobre **só NDFI alto** (floresta íntegra): não há exemplo degradado para o modelo
aprender a relação “NDFI baixo → AGB baixa”.

## 2. NDFI como feature

Challenger `amazon_ndfi`: mesmas 22 features + `s2_ndfi` (26 no total), mesmo protocolo
(35 linhas, RF 400, blocos 200 km, buffer 25 km).

| Modelo | CV R² | FN: viés | FN RMSE | FN R² | PAR: viés | PAR RMSE | PAR R² |
|---|---:|---:|---:|---:|---:|---:|---:|
| base `amazon_maraca` | ~−0,33 | −6,2 | 67,1 | −0,05 | +131,9 | 138,8 | −8,79 |
| `amazon_ndfi` | −0,33 | +10,4 | 78,9 | −0,08 | +132,7 | 139,5 | −8,89 |

**Não melhora** (e piora um pouco no FN). Motivo: sem exemplos degradados no treino, o NDFI
não tem variação para aprender; o modelo continua extrapolando alto no PAR.

## 3. NDFI como desconto de biomassa (heurística)

Ideia: `AGB_ajustada = AGB_prevista × (1 − L · severidade)`, com
`severidade = clip((NDFI_íntegro − NDFI)/(NDFI_íntegro − NDFI_degradado), 0, 1)`,
âncoras NDFI_íntegro = 0,85 e NDFI_degradado = 0,31 (medianas FN/PAR).

| Sítio | L | viés | RMSE | R² |
|---|---:|---:|---:|---:|
| FN | 0,00 | +8,2 | 77,7 | −0,04 |
| FN | 0,50 | −9,6 | 75,8 | 0,00 |
| FN | 0,67 | −15,7 | 78,5 | −0,07 |
| PAR | 0,00 | +131,9 | 138,8 | −8,79 |
| PAR | 0,50 | +43,0 | 63,7 | −1,06 |
| PAR | 0,67 | +12,7 | 51,4 | −0,34 |

O desconto **reduz muito** o viés/RMSE do PAR (viés +132 → +43/+13; RMSE 139 → 64/51), mas:

1. as âncoras e o `L` foram **calibrados no próprio FN/PAR** — é **in-sample**, não validação;
2. adiciona incerteza não quantificada (relação NDFI→perda de biomassa, NDFI de data única,
   endmembers, fenologia);
3. **não cria ranking** (R² do PAR segue negativo);
4. sem dados de campo degradados independentes, não há como fixar `L` de forma defensável.

## 4. Avaliação honesta

- **Como máscara/estratificador:** sim, o NDFI é o melhor caminho (separa FN 0,85 × PAR 0,31) e
  sustenta a ADR-0035.
- **Como feature:** só passa a valer quando o treino tiver **gradiente de degradação** (NDFI
  baixo a alto) com AGB de campo; aí retreina-se e valida-se.
- **Como desconto:** viável mecanicamente, mas **não é estimativa oficial** — seria uma camada
  de sensibilidade/heurística, com calibração independente e incerteza declarada. Sem isso,
  adiciona mais incerteza do que resolve.

## 5. Recomendação

1. Manter o **NDFI como máscara** de degradação (excluir NDFI abaixo do limiar do produto).
2. **Adiar** o NDFI como feature até existir treino com sítios degradados.
3. Se o desconto for desejado, publicá-lo como **camada experimental** (“degradation-adjusted”),
   explicitamente não validada e com envelope de `L`.
4. A lacuna central continua sendo **dados de campo de floresta degradada**.

## 6. Arquivos

- `src/biomass_model/ndfi.py`, `tests/test_ndfi.py`;
- `data/processed/features/biome_models/amazon_maraca_ndfi.csv` e `amazon_ndfi.joblib`;
- `data/processed/validation_base/*_features_ndfi.csv` e `*_preds_ndfi.csv` (locais);
- `ADR/0035-dominio-vegetacao-estavel.md`, `docs/81`.
