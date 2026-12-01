# 79 — Feature estrutural (S1 + GLCM) e alta biomassa — FN 2015

**Status:** executado. As features estruturais têm sinal univariado moderado, mas **não
melhoram o modelo**: o challenger `amazon_s1tex` piora a CV espacial e a validação externa.
A separação de alta biomassa **não foi resolvida** por essa via.

## 1. Sinal univariado (30 m, domínio classe 3, n = 28)

Correlação de cada feature com a AGBD observada (Spearman; alta = ≥ 200 Mg/ha, 9 de 28):

| Feature | Spearman | p | AUC alta |
|---|---:|---:|---:|
| s2_swir16 | **−0,535** | 0,003 | 0,28 |
| s1_vv_db | **−0,460** | 0,014 | 0,38 |
| s1_vh_db | **−0,448** | 0,017 | 0,34 |
| s2_swir22 | −0,418 | 0,027 | 0,35 |
| s2_nir | −0,380 | 0,046 | 0,23 |
| s1_tex_contrast | +0,348 | 0,070 | 0,68 |

Há sinal estrutural/súmido (mais biomassa → **menos SWIR/VV/VH**; mais contraste S1), mas
**nenhuma feature sobrevive à correção de múltiplas comparações** (α/38 ≈ 0,0013). Boa parte
do sinal (SWIR/NIR) **já está** no conjunto de features do modelo.

## 2. Experimento: challenger com S1 + textura

- Tabela de treino `amazon_maraca_s1tex.csv`: 35 linhas (29 UAs + 6 células de Maracá), com
  S1 (VV/VH/VH−VV/RVI) e GLCM (S2 e S1) — todas completas.
- Mesmo protocolo do `amazon_maraca`: RF 400 árvores, blocos 200 km, buffer 25 km, seed 42.
- Features: 41 (as 22 base + 16 de S1/textura + 3 categóricas).

| Modelo | CV R² (bloco) | FN domínio: viés | RMSE | MAE | R² | AOA |
|---|---:|---:|---:|---:|---:|---:|
| `amazon_maraca` (base) | ~−0,33 | −6,2 | 67,1 | 53,2 | −0,054 | 26/28 |
| `amazon_s1tex` (challenger) | **−0,37** | −9,7 | 70,5 | 56,3 | **−0,166** | 19/28 |

O challenger piora **em tudo**: CV, viés, RMSE, R² e AOA.

## 3. Leitura

1. O sinal estrutural existe, mas é **fraco a moderado** e em grande parte redundante com
   SWIR/NIR (já no modelo).
2. Com apenas **35 linhas de treino**, adicionar 16 features **overfitta** e degrada a
   generalização.
3. Portanto, a falta de separação de alta biomassa **não é ausência de feature estrutural**:
   é **tamanho/diversidade do treino** e **mudança de domínio** (FN nunca visto).
4. Alta biomassa segue subestimada; o modelo continua regredindo à média.

## 4. Decisão e próximos passos

- **Não promover** o `amazon_s1tex`.
- Para atacar alta biomassa de verdade, são necessários **mais sítios de alta biomassa**
  independentes no treino (não apenas uma feature nova), e/ou um preditor estrutural de outra
  natureza (LiDAR/GEDI como calibração, não feature bruta).
- O item (3) do plano — segundo sítio externo — esbarra na **falta de alturas do PAR 2018**
  (14%); a alternativa é uma **imputação H–D explícita e documentada** (a partir do PAR 2013,
  690 pares DBH–H), nunca silenciosa. Decisão pendente.

## 5. Arquivos

- `data/processed/features/biome_models/amazon_maraca_s1tex.csv` (treino);
- `data/processed/features/biome_models/amazon_s1tex.joblib` (+ métricas);
- `data/processed/validation_base/fn_2015_features_struct30m.csv` (30 m, S1+textura);
- `data/processed/validation_base/fn_2015_features_s1tex.csv` (1 km, S1+textura);
- `data/processed/validation_base/fn_2015_preds_s1tex.csv`; artefatos locais (fora do Git).
