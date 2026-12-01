# 74 — Modelo por bioma com Maracá no treino (2026-12-01)

**Status:** primeira implementação do modelo por bioma com high-biomass no treino.
O holdout de Maracá melhora muito, mas é **espacial interno**, não independente de
sítio. Não é promoção.

## 1. Split de Maracá

Split por trilha, sem célula misturando treino e validação:

| Conjunto | Trilhas | Células 1 km | n parcelas | AGBD (Mg/ha) |
|---|---|---|---:|---:|
| **Treino** | L1–L4 | 6 | 32 | 134–374 |
| **Holdout** | L5–L6 | 3 | 20 | 199–329 |

O holdout é um **bloco espacial interno** dentro de Maracá. Para CEOS estágio 2, ainda
são necessários sítios externos.

## 2. Modelos

| Modelo | Treino | n |
|---|---|---:|
| `amazon_baseline` | IFN Amazônia | 29 |
| `amazon_maraca` | IFN Amazônia + Maracá treino | 35 |
| `cerrado` | IFN Cerrado | 29 |

Features: 26 (S2 + terreno + histórico), mesmas do piloto.
CV: blocos espaciais 200 km / buffer 25 km. Holdout: 3 células Maracá L5/L6.

## 3. Resultados

| Modelo | CV R² | CV RMSD | Holdout viés | Holdout RMSD | Holdout R² |
|---|---:|---:|---:|---:|---:|
| amazon_baseline | −0,099 | 60,6 | **−59,8** | 84,0 | −1,21 |
| **amazon_maraca** | −0,329 | 86,7 | **−3,0** | **63,7** | −0,27 |
| cerrado | 0,038 | 8,0 | — | — | — |

![Modelo por bioma](figuras/biome_models.png)

## 4. Leitura

1. **Adicionar Maracá ao treino reduz o viés no holdout de −60 para −3 Mg/ha** e o
   RMSD de 84 para 64. Isso confirma que **dado de alta biomassa ajuda**.
2. **A CV da Amazônia piora** (−0,10 → −0,33): Maracá é um cluster pequeno e espacialmente
   concentrado; a CV fica instável e o modelo ganha viés local.
3. **O holdout é interno.** As 3 células vêm do mesmo sítio; o ganho não prova
   generalização para outra floresta amazônica.
4. **Cerrado continua fraco** (CV R² 0,04); não há holdout externo moderno para ele.
5. **Não promover** `amazon_maraca`; ele é um challenger com viés local e CV pior.

## 5. Sobre “outros dados de alta biomassa”

- **Maracá** foi o único dataset moderno (2019) com AGBD, área e coordenada que entrou
  no treino.
- **ORNL moderno** (2015–2018) está baixado, mas os CSVs não têm AGB/WSD; precisa de
  WSD por espécie/gênero e execução de equação. Não foi adicionado para não inventar
  biomassa.
- **RAINFOR** (2017–2019) continua sem área por parcela; não entra.
- **Vourlitis** (2011–2018) não tem coordenadas; serve para T3, não para treino espacial.

## 6. CEOS e o split

O CEOS exige que a validação não tenha participado de treino/calibração/seleção. Aqui:

- Maracá **treino** (L1–L4) e **holdout** (L5–L6) são separados por trilha, sem
  sobreposição de célula;
- o holdout não foi usado para escolher hiperparâmetro nem feature;
- ainda assim, é **independência espacial interna**, não de sítio. Para estágio 2,
  precisamos de Maracá inteiro de fora ou de outros sítios.

## 7. Próximos passos

1. **WSD por espécie/gênero** para o ORNL moderno; adicionar 2015–2018 ao treino.
2. **Mais sítios de alta biomassa** (RAINFOR após área, novos inventários).
3. **Validação externa** em sítio que nunca entrou no treino; manter um holdout final.
4. **Modelo por bioma como padrão** (`train-field --biome`), com model card.
5. Só promover quando o viés cair em sítio externo e a CV não degradar.

## 8. Implementado nesta rodada

- **`train-field --biome`**: filtro de bioma no treino, com `biome_filter` no
  bundle/métricas; teste de fumaça na suíte.
- **WSD por espécie/gênero**: `data/reference/wood_density.csv` gerado do GWDD
  (8.224 espécies, 1.673 gêneros, média global 0,613 g/cm³) e módulo
  `allometry/wood_density.py` com lookup espécie → gênero → global → fallback,
  registrando `wd_rank`, `wd_n` e `wd_sd`.
- **ORNL moderno**: o bundle foi baixado; o QC (`docs/75`) mostra que apenas
  **FN 2015** e **PAR 2018** passam em plausibilidade; DUC/TAP_A03/SAN_A01b têm AGBD
  impossível e TAC tem layout não reconhecido. Os sítios aprovados ainda precisam de
  features e de um split por sítio antes de entrar no treino/validação.

## 9. Arquivos

- `data/processed/features/biome_models/amazon_baseline.joblib`;
- `amazon_maraca.joblib`; `cerrado.joblib`;
- `biome_models.csv` e `biome_models.json`;
- `maraca_validation.csv`;
- `docs/figuras/biome_models.png`;
- ferramenta `tools/train_biome_models.py`;
- `data/reference/wood_density.csv` e `src/biomass_model/allometry/wood_density.py`.
