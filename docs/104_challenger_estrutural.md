# 104 — Challenger estrutural no PAR (GEDI como feature, validação espacial)

**Status:** implementado e reexecutado com amostra ampliada (5 grânulos L2B, 10.522 footprints).
No suporte consistente (footprint a ≤50 m, n=8), a **estrutura tem o único R² positivo (+0,22)** e
RMSE 32,1 Mg/ha, contra 132,5 (mapa) e 133,4 (NDFI). Em 100 m (n=21) o descasamento de suporte
dilui o ganho. **Exploratório** (n pequeno); não é validação.

## 1. Pergunta

A calibração local (`docs/102`) corrigiu o **nível**, mas não o **ranking** (R² negativo). A
estrutura LiDAR/GEDI (`docs/101`, `docs/103`) captura o que o NDFI não vê. Pergunta: métricas
estruturais **melhoram a predição** da AGB degradada sob validação espacial?

## 2. Dados

- **40 parcelas** do PAR (campo, AGB Chave 2005 + GWDD).
- **GEDI L2B:** 5 grânulos (`O02209`, `O05468`, `O13917`, `O16387`, `O23962`), **10.522**
  footprints na bbox; `cover`, `pai`, `fhd_normal`.
- **GEDI L2A:** `O05468` (n=6 parcelas), `rh98`/`rh95`.
- Agregação por raio em torno da parcela (`tools/extract_structure.py`); **50 m = suporte
  consistente** (footprint ~25 m dentro da parcela de 0,25 ha), 100 m = sensibilidade.

### 2.1 Features de densidade e estrutura vertical

O LiDAR é usado como **feature de estrutura/densidade/indivíduos**, não como AGB pronta (o produto
pode trazer AGB, mas não a usamos como alvo/variável):

- **L2B:** `cover` (cobertura), `pai` (índice de área de planta ≈ densidade), `fhd_normal`
  (diversidade vertical), `rh100`.
- **L2A:** percentis `rh10/25/50/75/90/95/98/100` e razões verticais `rh25_ratio`, `rh50_ratio`,
  `rh75_ratio` (`rhX/rh98`). Um `rh50_ratio` baixo indica material também no sub-bosque
  (estrutura densa/heterogênea); alto indica dossel concentrado no topo.
- **No PAR (50 m, n=6):** `rh25_ratio` e `rh50_ratio` têm **Spearman 0,886** com AGB — o perfil
  vertical "sob a copa" separa o que o NDFI não separa. É a materialização da ideia de que o
  LiDAR vê o que a fotografia de cima não vê.

## 3. Desenho

- Leave-one-block-out (KMeans espacial), Ridge padronizado (`tools/structure_challenger.py`).
- Modelos: `mapa` (atual, sem ajuste); `ndfi`; `estrutura` (cover+pai+fhd); `combinado`.
- Métricas OOF: viés, RMSE, MAE, R², Pearson, Spearman.

## 4. Resultado — 50 m (suporte consistente, n=8)

| Modelo | n | viés | RMSE | MAE | R² | Pearson | Spearman |
|---|---:|---:|---:|---:|---:|---:|---:|
| mapa | 7 | +129,9 | 132,5 | 129,9 | −17,8 | 0,54 | 0,32 |
| NDFI | 8 | +37,7 | 133,4 | 69,8 | −12,6 | −0,63 | −0,48 |
| **estrutura** | 8 | **−2,5** | **32,1** | **27,2** | **+0,22** | 0,58 | 0,29 |
| combinado | 8 | +12,9 | 49,9 | 37,4 | −0,90 | −0,41 | −0,38 |

- **Único modelo com R² positivo**: a estrutura ordena a AGB (R² +0,22) e reduz o RMSE em ~4×.
- O NDFI é **anti-correlacionado** (ρ=−0,48): confirma o ponto cego do óptico.
- O `combinado` piora: o NDFI adiciona ruído.

## 5. Sensibilidade — 100 m (n=21)

| Modelo | n | viés | RMSE | R² | Pearson | Spearman |
|---|---:|---:|---:|---:|---:|---:|
| mapa | 18 | +106,1 | 120,1 | −9,3 | −0,18 | 0,24 |
| NDFI | 21 | −3,8 | **44,1** | −0,13 | 0,18 | 0,26 |
| estrutura | 21 | −10,9 | 50,2 | −0,46 | 0,05 | 0,11 |

- Em raio maior, a footprint deixa de representar a parcela (suporte) e o ganho **dilui**; a
  estrutura empata com o NDFI.
- **O suporte importa:** o valor da estrutura aparece quando a footprint está dentro da parcela.

## 6. Sensibilidade — L2A `rh98` (n=6)

| Modelo | n | RMSE | R² | Spearman |
|---|---:|---:|---:|---:|
| mapa | 5 | 139,6 | −26,6 | 0,10 |
| NDFI | 6 | 214,3 | −43,5 | −0,71 |
| estrutura (`rh98`/`rh95`) | 6 | 49,5 | −1,37 | 0,37 |

- `rh98` sozinho já supera mapa/NDFI; n=6 é insuficiente para R² estável.

## 7. Leitura

1. **A estrutura funciona no suporte certo:** a 50 m, é o primeiro modelo a **ordenar** a AGB
   (R² +0,22) numa paisagem degradada; mapa e NDFI não ordenam.
2. **O ganho depende do suporte:** a 100 m dilui; a footprint precisa estar dentro da parcela.
3. **Amostra pequena (n=8):** exploratório. Para robustez, faltam mais footprints a 50 m ou ALS.
4. **NDFI não substitui estrutura** para degradação; combinar os dois piora (NDFI ruidoso).

## 8. Próximos passos

1. Mais grânulos L2B/L2A (e/ou ALS) para elevar o n a 50 m.
2. Testar estrutura como **challenger do modelo principal** com folds espaciais maiores e
   estratificação por estado de degradação.
3. Se houver ALS/CHM, métricas contínuas + ITD (indivíduos) e agregação a 30 m.

## 9. Arquivos

- `tools/structure_challenger.py`, `tools/extract_structure.py`;
- `data/reference/structure/par2018_structure_l2b_all.csv` (50 m), `_r100.csv`,
  `par2018_structure_l2a.csv`;
- `data/reference/structure/challenger_struct_l2b_all.csv`/`.json`,
  `challenger_struct_l2b_r100.*`, `challenger_struct_l2a.*`;
- `docs/figuras/challenger_struct_l2b_all.png`, `challenger_struct_l2b_r100.png`,
  `challenger_struct_l2a.png`.
