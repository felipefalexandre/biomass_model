# 73 — E8/E9: modelo por bioma, por classe e partial pooling (2026-12-01)

**Status:** experimento executado. O melhor desenho é **modelo por bioma**, mas ele
ainda não resolve a biomassa alta. O problema continua sendo dado/feature, não a
arquitetura de estratificação.

## 1. Desenho

- Treino: 58 UAs IFN, 26 features (S2 + terreno + histórico).
- Holdout: 9 células Maracá 2019 (nunca usadas no treino).
- CV: blocos espaciais 200 km / buffer 25 km no IFN (18 pontos de teste).
- Estratos: Amazônia classe 3 (29), Cerrado classe 3 (9), Cerrado classe 4 (20).
- Hiperparâmetros fixos (RF 400 árvores, `min_samples_leaf=3`), sem tuning.

Cenários:

| Cenário | Descrição |
|---|---|
| `global_cat` | modelo global atual, com bioma e grupo como categóricas |
| `global_nocat` | global apenas com features físicas |
| `per_biome` | um modelo por bioma |
| `per_class` | um modelo por classe MapBiomas (3/4) |
| `hierarchical_prior` | global + prior de estrato (bioma×classe) encolhido |
| `per_stratum` | um modelo por bioma×classe, com fallback global |

O prior do cenário hierárquico é calculado **somente no treino de cada fold**:

`prior = (n × média_estrato + k × média_global) / (n + k)`, com `k = 10`.

## 2. Resultados

| Cenário | CV R² | CV RMSD | CV viés | CV Amazônia R² | Holdout viés | Holdout RMSD | Holdout R² |
|---|---:|---:|---:|---:|---:|---:|---:|
| **per_biome** | **0,796** | **40,6** | −4,0 | −0,436 | **−65,8** | **95,7** | −0,89 |
| per_stratum | 0,784 | 41,7 | +0,0 | −0,436 | −65,8 | 95,7 | −0,89 |
| hierarchical_prior | 0,776 | 42,5 | −1,8 | −0,510 | −93,4 | 117,7 | −1,86 |
| per_class | 0,748 | 45,0 | +0,6 | −0,549 | −94,3 | 118,3 | −1,89 |
| global_cat | 0,774 | 42,6 | −1,6 | −0,507 | −96,2 | 120,5 | −2,00 |
| global_nocat | 0,775 | 42,5 | −5,8 | −0,550 | −190,1 | 208,8 | −8,00 |

![E8/E9](figuras/e8_e9.png)

## 3. Leitura

1. **Modelo por bioma é o melhor** entre os testados: CV R² 0,796/RMSD 40,6 e holdout
   com viés −65,8/RMSD 95,7. Ainda é ruim, mas melhor que o global (−96,2/120,5).
2. **Per-stratum empata com per-bioma** porque, na prática, o estrato que domina o
   holdout é Amazônia classe 3; não há ganho em separar mais.
3. **Partial pooling via prior não ajudou.** O prior de estrato não carrega informação
   suficiente para corrigir a cauda alta; o RF continua comprimindo.
4. **Classe sozinha não basta.** `per_class` é pior que `per_biome`; o bioma carrega
   mais sinal que a classe 3/4.
5. **Sem a categórica de bioma, o holdout colapsa** (−190 Mg/ha). Isso confirma que a
   identidade do bioma é uma informação essencial; o modelo global atual depende dela.
6. **Dentro da Amazônia, todos os cenários têm CV R² negativo.** O modelo não ordena
   bem dentro do bioma; o ganho de CV global vem sobretudo do contraste entre biomas.

## 4. O que isso responde

- **“O modelo já era por bioma?”** Não; o piloto era global com categóricas. E8 mostra
  que separar por bioma melhora, mas não resolve.
- **“Treinar por classe 3/4 e montar o mosaico?”** É viável, mas pior que por bioma no
  estado atual; a classe sozinha não carrega o sinal necessário.
- **“Treinar por fitofisionomia?”** Só faz sentido com **n mínimo por estrato** e
  partial pooling. Hoje, separar mais fragmentaria o treino; o prior hierárquico testado
  não trouxe ganho.
- **“Usar inventários de espécies?”** Sim, para **WD/composição/estrato**, não como
  feature de pixel. Isso pode melhorar a equação e a plausibilidade, não o ranking
  espectral diretamente.

## 5. Decisão recomendada

1. **Adotar modelo por bioma** (Amazônia e Cerrado) como arquitetura oficial, com
   pré-processamento e validação separados.
2. Manter o global com categóricas como **baseline**; não promover.
3. Não adotar per-class/per-stratum nem prior hierárquico agora: sem ganho consistente.
4. Reavaliar fitofisionomia fina apenas quando houver **≥20–30 UAs por estrato**.
5. O próximo ganho real é **dado de alta biomassa** (ORNL moderno com WSD, RAINFOR,
   Maracá) e **features de estrutura**, não mais estratificação.

## 6. CEOS e separação de Maracá

- Maracá continua **holdout externo**.
- Se for usado para treino/calibração, reserve **trilhas/células inteiras** como holdout
  espacial, com buffer; isso é validação **interna**, não independência CEOS.
- O desenho correto para o futuro: **outer leave-one-site-out** (Maracá, ORNL, RAINFOR)
  e **inner spatial CV** para hiperparâmetros/calibração.

## 7. Limitações

- 58 UAs, 18 pontos de CV, 9 células de holdout; resultados têm incerteza grande.
- Um único sítio moderno (Maracá); não é validação nacional.
- Features fixas; sem tuning; sem WSD/ORNL moderno.
- Suporte do holdout é cluster de 0,25–0,35 ha dentro de 1 km, não a célula inteira.

## 8. Próximos passos

1. Implementar o **modelo por bioma** no pipeline (`train-field --biome`), com model card.
2. Adicionar **ORNL moderno com WSD** e **RAINFOR** ao treino de alta biomassa.
3. Repetir E8/E9 com a amostra expandida e validação leave-one-site-out.
4. Só então testar fitofisionomia fina com n mínimo.

### 8.1 Execução seguinte (docs/74)

O primeiro modelo por bioma com Maracá no treino foi executado: split por trilha
(6 células treino / 3 holdout). `amazon_maraca` reduz o viés do holdout de −59,8 para
−3,0 Mg/ha (RMSD 84,0 → 63,7), mas a CV da Amazônia piora (−0,10 → −0,33) e o holdout é
espacial interno, não independente de sítio. **Não promovido.** Detalhes: `docs/74`.
