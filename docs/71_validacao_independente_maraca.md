# 71 — Primeira validação independente moderna: Maracá 2019

**Status:** validação independente executada em 9 células de 1 km (Maracá, censo 4,
2019). O resultado é **negativo**: o modelo S2 subestima fortemente a biomassa alta.
Isso é exatamente o que a validação independente deve revelar.

## 1. Base usada

- Fonte: Maracá/PPBio, censo 4 (2019), 129 parcelas de 10 × 50 m (0,05 ha), AGB por
  classe (P. gracilipes, outras árvores, palmeiras).
- Equação: Chave 2014 + Goodman 2013 (palmeiras), documentada na fonte.
- Agregação: células de 1 km com **≥5 parcelas** (≥0,25 ha), conforme CEOS.
- Resultado: **9 células CEOS-full**, AGBD de 134 a 374 Mg/ha (média 259).
- **Nota (docs/118 §3.1):** as 9 células usam **52 das 129 parcelas** — 7 são descartadas por
  plausibilidade (>500 Mg/ha) e 70 caem em células com <5 parcelas. A regra é reproduzível em
  `maraca_cell_table` / `tools/build_maraca_cells.py --check`.
- Coordenada de 6 casas; data 2019; independente do IFN.

Arquivos:

- `data/processed/validation_base/validation_base_full.csv` (9 células Maracá);
- `data/processed/validation_base/maraca_features.csv`;
- `data/processed/validation_base/maraca_preds.csv`.

## 2. Modelo aplicado

Modelo: `e3_58_200km.joblib` (RandomForest treinado em 58 UAs IFN, S2+terreno+histórico,
1 km). Features extraídas no mesmo suporte (S2/S1/DEM/MapBiomas 2019, `half_m=500`).

| Métrica | Valor |
|---|---:|
| n | 9 |
| AGBD observada média | 259,3 Mg/ha |
| AGBD predita média | 163,1 Mg/ha |
| Desvio sistemático | **−96,2 Mg/ha** |
| RMSD | 120,5 Mg/ha |
| MAE | 109,7 Mg/ha |
| R² | **−2,00** |
| Inclinação | −0,012 |
| AOA dentro | **3/9** |

Por classe de biomassa:

| Classe (Mg/ha) | n | Desvio | RMSD |
|---|---:|---:|---:|
| 100–200 | 2 | +11,7 | 50,3 |
| 200–300 | 4 | −97,7 | 98,9 |
| ≥300 | 3 | **−166,2** | 169,9 |

## 3. Leitura

1. **O modelo não generaliza para Maracá.** Ele subestima a floresta ecotonal de alta
   biomassa em ~96 Mg/ha; nas células ≥300 Mg/ha, o erro médio é −166 Mg/ha.
2. **A AOA acerta o alerta:** 6/9 células estão fora da área de aplicabilidade. Isso é
   consistente com o fato de o treino IFN ter pouca representação de biomassa muito alta.
3. **R² negativo e inclinação ~0** mostram que, dentro do intervalo 134–374, o modelo
   praticamente não ordena as células; ele comprime a predição para ~160.
4. **Não é falha de código; é falta de dados/representatividade.** O modelo aprendeu
   principalmente o contraste entre biomas e níveis médios, não a cauda alta da Amazônia.

## 4. Limitações

- n=9, um único sítio (Maracá); não é uma validação nacional.
- As células agregam 0,25–0,35 ha de parcelas dentro de 1 km; o alvo é um cluster de
  parcelas, não a média do pixel inteiro. O suporte é menor que a célula.
- O modelo foi treinado em UAs IFN de 0,4/0,8 ha; há descompasso de suporte.
- S2 de 2019 (mesmo ano), mas uma única data; nuvens podem afetar NDVI.
- Não houve recalibração local; o modelo é aplicado “como está”.

## 5. Implicações

1. **Não promover o modelo atual.** A validação independente mostra viés grande e AOA
   baixa; ele permanece challenger/experimental.
2. **Adicionar dados de alta biomassa** (Maracá, RAINFOR, ORNL moderno, sítios
   amazônicos) ao treino ou a uma calibração local.
3. **Modelo por bioma e por estrato de biomassa**, com peso para a cauda alta.
4. **Manter Maracá como holdout** até o modelo ser retreinado sem ele; depois usar
   validação leave-one-site-out.
5. **ORNL moderno:** o bundle foi baixado via `earthaccess`; os CSVs 2015–2018 têm
   DBH/H/espécie, mas não AGB/WSD. Precisa de WSD por espécie/gênero para virar
   validação (ver `docs/72`).
6. **Transformações de alvo não resolvem:** `log`, `sqrt` e pesos pioraram ou não
   mudaram o viés; o gargalo é dado, não função de perda (`docs/72`).

## 6. Conclusão

A primeira validação independente moderna foi **bem-sucedida como diagnóstico** e
**negativa como produto**: o mapa atual não representa a biomassa alta de Maracá. Esse é
o tipo de evidência que o CEOS exige — e que um R² de CV na mesma fonte não revelaria.
