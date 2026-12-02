# 88 — Calibração do limiar de NDFI (FN íntegro × PAR degradado)

**Status:** calibrado no que temos (2 sítios amazônicos). O limiar ótimo é **0,551** (adoção:
**0,55**), com acurácia balanceada 0,894. Precisa ser recalibrado com mais sítios/biomas e com
NDFI multi-temporal.

## 1. Método

- NDFI por parcela (média na janela S2 de cada parcela; data única), rotulada por sítio:
  **FN 2015 = intacto** (31 parcelas) e **PAR 2018 = degradado** (40 parcelas).
- Regra da máscara: `degradado = NDFI < limiar`.
- Varredura de limiares; escolhe o de **maior acurácia balanceada**
  (média entre recall do degradado e especificidade do intacto).
- Implementação: `ndfi_calibration.best_threshold` (+ teste em
  `tests/test_ndfi_calibration.py`).

## 2. Resultado

| Grupo | NDFI p10 | NDFI p50 | NDFI p90 |
|---|---:|---:|---:|
| FN (intacto) | 0,386 | **0,850** | 0,905 |
| PAR (degradado) | 0,019 | **0,310** | 0,536 |

| Limiar | Acurácia balanceada | Recall degradado | Especificidade intacto | TP | FP | TN | FN |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **0,551** | **0,894** | 0,950 | 0,839 | 38 | 5 | 26 | 2 |

A adoção de **0,55** é praticamente o ótimo e fica coerente com as âncoras multi-temporais
(degradado p50 ≈ 0,35; intacto p50 ≈ 0,82; `docs/86`).

## 3. Decisão

- Default do `annual-map --ndfi-threshold` passa a **0,55**.
- A regra continua **só classe 3 (floresta)**; Cerrado (classe 4) não usa esse limiar.

## 4. Limitações

- Calibração com **2 sítios** (ambos Amazônia) e rótulo **de sítio**, não de pixel.
- NDFI de **data única** por parcela; a produção usa multi-temporal (median) — recalibrar.
- Sem Cerrado nem outros biomas; sem referência de campo de degradação (AGBD degradada é H–D).
- Uma única rodada de limiar global; o ideal é por bioma/região.

## 5. Próximos passos

1. Recalibrar com **NDFI multi-temporal (median)** em mais parcelas (FN/PAR e novos sítios).
2. Incluir **Cerrado** (limiar próprio; NDFI baixo é natural em savana).
3. Reportar a matriz de confusão e a área excluída por limiar no Produto C.
4. Quando houver campo degradado, calibrar por **perda de AGB** observada, não por rótulo de sítio.

## 6. Arquivos

- `src/biomass_model/ndfi_calibration.py`, `tests/test_ndfi_calibration.py`;
- `inference/map.py` e `cli.py` (default 0,55);
- `docs/86`, `docs/87`.
