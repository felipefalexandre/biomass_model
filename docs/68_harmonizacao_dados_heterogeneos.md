# 68 — Harmonização de inventários heterogêneos e suporte espacial (2026-12-01)

**Status:** princípio e primeiros contratos implementados. Complementa `docs/66`
(evidência/equações) e `docs/67` (piloto).

## 1. O problema real

Os produtos espacialmente explícitos — GEDI, LiDAR aerotransportado, mapas abertos de AGB —
são **fáceis de padronizar**: já vêm em grade, com unidade, data e suporte declarados.
Os inventários de campo são o oposto: desenhos amostrais diferentes, unidades diferentes,
variáveis diferentes, suportes diferentes e lacunas de área/data/coordenada.

O desafio não é “transformar tudo em pixel”. É fazer os dados **conversarem sem mentir**:
cada um mantém o seu suporte, e a comparação só ocorre no nível em que ela é científica e
estatisticamente válida.

## 2. Regra central

> Dado espacial é espacial; dado pontual é pontual; dado sem localização precisa é usado
> sem localização precisa.

Consequências operacionais:

1. **Nunca promover suporte.** Ponto não vira pixel; parcela não vira célula de 1 km;
   transecto não vira ponto; espécie não vira AGB.
2. **Nunca inventar geometria.** Sem coordenada, o registro fica sem geometria e só pode
   ser usado em análise distribucional/contexto.
3. **Nunca inventar densidade.** Sem área, a AGB fica em Mg total por parcela; não vira
   Mg/ha.
4. **Conversão é explícita.** Unidade, data, área, equação e imputação ficam registradas.
5. **Comparação declara o nível.** A mesma evidência pode ser “point” em 1 km e
   “distribution” em 30 m.

## 3. Camadas canônicas

| Camada | Conteúdo | Regra |
|---|---|---|
| **L0 — bruto** | arquivo original, licença, versão, citação | imutável; hash/manifesto |
| **L1 — observação nativa** | uma linha por observação, com suporte/geometria/erro nativos | não converte suporte |
| **L2 — harmonizada** | campos comuns + flags de conversão/imputação | conversão explícita e reversível |
| **L3 — model-ready** | tabela no suporte do modelo, com pesos e partições | só entra o que é apto para aquele suporte |

O erro clássico é pular de L0 para L3. A cadeia L0→L1→L2→L3 é o que permite auditar
qual informação foi medida, qual foi convertida e qual foi inferida.

## 4. Dimensões de harmonização

| Dimensão | Exemplos | Regra |
|---|---|---|
| **Espaço** | ponto, parcela, transecto, célula, polígono administrativo | preservar suporte; comparar com buffer/agregação |
| **Tempo** | data exata, ano, intervalo, desconhecido | não afirmar mapa anual sem data |
| **Biologia** | árvore, palmeira, liana, espécie, parcela | equação e unidade por forma de vida |
| **Unidade** | DAP cm/mm, área m²/ha, AGB kg/Mg/t, H m/cm | converter com fator e flag |
| **Alometria** | equação, domínio DAP, H/WD, compartimento | registro e domínio obrigatórios |
| **Incerteza** | medição, alometria, posição, tempo, modelo | declarar componentes |
| **Desenho** | inclusão, expansão, repetição, pseudo-réplica | peso/efeito de fonte, não pool ingênuo |

## 5. Matriz de operações por suporte

| Evidência | Contra pixel 30 m | Contra célula 1 km | Contra polígono | Uso permitido |
|---|---|---|---|---|
| **Ponto preciso** (≤15 m) | point | point | point-in-polygon | target/validação pontual |
| **Ponto ~100 m** | buffer | point | point-in-polygon | validação com buffer |
| **Ponto ~1 km** | distribution | buffer | point-in-polygon | validação em 1 km; nunca 30 m |
| **Parcela 0,4/0,8 ha** | aggregate (se área ≥ pixel) | buffer | interseção de área | validar 1 km; 30 m só com ressalva |
| **Transecto** | aggregate por área | aggregate | interseção | nunca ponto |
| **Polígono administrativo** | distribution/estratificação | distribution | interseção | contexto, não target |
| **Sem localização** | no_location | no_location | no_location | distribuição/contexto |

A função `support.spatial_use` implementa essa classificação para 30 m e 1 km e é
testada; `spatial_summary` devolve os dois níveis para evitar ambiguidade.

## 6. Como os inventários podem “conversar”

### 6.1 Núcleo comum + extensões nativas

Toda observação canônica tem:

`observation_id, source, source_version, observation_type, reference_date, geometry_wkt,
crs, lon, lat, location_accuracy_m, support_type, support_area_ha, spatial_use,
biome, fitofisionomia, fitofisionomia_group, mapbiomas_class, agb_mg_ha,
agb_uncertainty_mg_ha, uncertainty_type, method, allometric_equation, quality_flags,
license, citation, model_status, evidence_tier, fit_for_use`.

Extensões (árvore, espécie, volume, DAP, H, WD) ficam em tabelas próprias, ligadas por
`observation_id`/`plot_id`, sem serem achatadas na tabela canônica.

### 6.2 Cartões de fonte

`data/reference/inventarios_esquema.csv` descreve, por fonte, o dado nativo, o suporte,
a geometria, as variáveis, a equação, a limitação e o tier. É a “tabela de tradução”:
antes de qualquer join, consulta-se o cartão.

### 6.3 Regras de conversão

- DAP: mm→cm (/10), m→cm (×100); flag `dap_unit_convertido`.
- Área: m²→ha (/10.000); se ausente, `area_missing` e sem Mg/ha.
- AGB: kg→Mg (/1.000), t→Mg (×1); flag `agb_unit_convertido`.
- H: cm→m (/100).
- WD: kg/m³→g/cm³ (/1.000).
- Data: ano→`YYYY-01-01` com flag `reference_date_year_only`; nunca inventar mês/dia.
- Coordenada: precisão derivada das casas decimais; não “melhorar” a coordenada.

### 6.4 Equações e variáveis faltantes

- 230 equações catalogadas (`data/reference/equacoes_alometricas.csv`).
- Somente equações vetadas são executadas (`AGB_Chave_2014`, `AGB_Chave_2005_moist`,
  `AGB_Chave_2005_3var`, `AGB_palmeira_ORNL`, `AGB_liana_ORNL`).
- Sem H/WD, a árvore é marcada (`altura_ausente`, `wd_ausente`); nada é imputado
  silenciosamente.
- Sem área, a parcela fica em Mg total; o campo `agb_mg_ha` é NaN e o flag
  `no_density_without_area` é gravado.
- Coordenada de parcela **não** é copiada para a árvore.

## 7. Estratégia para o modelo aprender com heterogeneidade

1. **Não empilhar tudo como se fosse a mesma coisa.** Fonte, suporte e tier entram como
   efeitos/estratos/pesos.
2. **Modelo hierárquico/multi-fonte:** efeito de fonte/região, erro de medição,
   heterocedasticidade por suporte; quando o n não permite, usar pesos e validação
   leave-one-source-out.
3. **Alvo intervalar:** mediana + faixa de equações + IC conformal; não só ponto.
4. **Calibração local e modelo por bioma:** a transferência entre biomas falhou
   (`docs/67`), então isso é requisito, não preferência.
5. **Produtos padronizados como régua, não como verdade:** GEDI/LiDAR/mapas globais
   entram como benchmark/validação auxiliar; GEDI/LiDAR não são features.
6. **Validação por nível de suporte:** point-to-point com buffer; plot-to-cell por
   agregação; distribuição quando não há posição precisa. Métricas por fonte e por tier.

## 8. Antipadrões proibidos

- Centroide de município como coordenada de parcela.
- Ponto de espécie tratado como árvore medida.
- Parcela de 0,4 ha tratada como pixel de 30 m.
- Célula de 1 km tratada como point.
- AGB total dividida por área “provável” sem metadado.
- Equação aplicada fora do domínio DAP/bioma.
- Imputação de H/WD sem flag e sem incerteza.
- Misturar treino/validação/benchmark na mesma tabela sem rótulo.
- R² único agregando fontes/suportes diferentes.

## 9. Implementação atual

- `inventory/schema.py`: `evidence_tier`, `fit_for_use`, `support_type`, `spatial_use`.
- `evidence.py`: classificação T1–T5.
- `support.py`: uso espacial em 30 m e 1 km.
- `allometry/execution.py`: execução vetada de equações com flags.
- `field_validation.py` + comando `field-validation`: árvore→parcela, sem promover suporte.
- `data/reference/inventarios_esquema.csv`: 14 fontes/produtos com suporte e limitações.
- `data/reference/equacoes_alometricas.csv`: 230 equações.
- `docs/66`, `docs/67`, `docs/68`.

## 10. Próximos passos

1. `harmonization-audit`: comando que lê os cartões de fonte e reporta quantos registros
   são T1/T2/T3/T4/T5, com suporte e lacunas.
2. Pesos/efeitos de fonte no treino e validação leave-one-source-out.
3. Executar equações nas fontes T3 (RAINFOR já executado; Maracá/Vourlitis após download)
   e comparar com o modelo no suporte correto.
4. Modelo hierárquico por bioma com erro de medição e alvo intervalar.
5. Relatório de harmonização por fonte antes de qualquer novo pool de treino.
