# 70 — Base de validação independente (2026-12-01)

**Status:** base construída e triada; **0 CEOS-full**, 103 condicionais e 2 não
utilizáveis. Estágio CEOS 1. O próximo bloqueio não é código: é metadado de área e
alometria nas fontes.

## 1. O que foi construído

Comando:

```bash
python -m biomass_model.cli validation-base \
  --plos data/raw/inventarios/plos/plos_s3.xlsx \
  --ceda data/raw/inventarios/ceda/Manaus2014_Plots100x60m_AGB.shp \
  --ornl-agb data/reference/ornl_agb_sites.csv \
  --ornl-coords data/reference/ornl_sites_coords.csv \
  --out-dir data/processed/validation_base
```

| Fonte | Registros | Suporte nativo | Situação CEOS |
|---|---:|---|---|
| PLOS 2018 | 77 sítios | sítio/parcela, AGBD publicada | conditional: área ausente e alometria a documentar |
| CEDA/NCEO Manaus 2014 | 23 parcelas | 100 × 60 m (0,6 ha), AGB | conditional: alometria não detalhada no shapefile |
| ORNL SLB | 5 sítios-ano | transectos, AGBD e SE | 3 conditional; 2 fail (JAM: alometria não enquadrada + área) |
| **Maracá/PPBio 2019** | **9 células 1 km** | 129 parcelas de 0,05 ha agregadas (≥0,25 ha) | **9 full** (censo 4, 2019) |
| **Total** | **114** | — | **9 full, 103 conditional, 2 fail** |

Arquivos:

- `data/processed/validation_base/validation_base_all.csv` (114);
- `validation_base_full.csv` (9);
- `validation_base_conditional.csv` (103);
- `validation_base_fail.csv` (2);
- `validation_base_usable.csv` (112);
- `validation_base_report.json`.

## 2. O que a triagem encontrou

| Critério CEOS | Passam | Observação |
|---|---:|---|
| Metadados | 114/114 | definição, equação declarada e ano presentes |
| Alometria | 112/114 | JAM (ORNL) não tem equação enquadrada |
| Definição AGB | 114/114 | “aboveground woody” |
| Área | **32/114** | CEDA (23) + Maracá (9); PLOS/ORNL não |
| Coordenada | 114/114 | PLOS/ORNL 5 casas; CEDA 30 m; Maracá 6 casas |
| Temporal | não avaliado | será avaliado contra o ano do mapa |
| Independência | 114/114 | nenhuma é IFN |

**As 9 células de Maracá são CEOS-full** (área ≥0,25 ha, coordenada de 6 casas, 2019,
alometria documentada). PLOS/CEDA/ORNL continuam condicionais ou fail:

1. **Área ausente** em PLOS e ORNL — sem área, não há como provar a
   representatividade do pixel nem calcular Mg/ha de forma rastreável.
2. **Alometria não documentada** em CEDA e PLOS — o dado existe, mas o metadado
   mínimo do CEOS não está no arquivo.
3. **ORNL moderno:** o 403 era redirect (303) para URL assinada; via `earthaccess`
   o bundle de 13,9 MB foi baixado (31 sítios/anos, 2015–2018). Porém os CSVs modernos
   não têm AGB nem WSD; precisam de WSD por espécie/gênero e execução de equação
   (ver `docs/72`).
4. **Vourlitis:** baixado (árvore-a-árvore, 2011–2018), mas sem coordenadas no
   arquivo; serve para execução de equação (T3), não para validação espacial.

## 3. O problema temporal

As fontes independentes são majoritariamente **históricas**, mas agora há uma fonte
moderna full:

| Fonte | Período | Uso |
|---|---|---|
| PLOS | 1988–2014 | histórico |
| CEDA | 2014 | histórico |
| ORNL (5 antigos) | 2009–2011 | histórico |
| **Maracá** | **2019** | **moderno; valida S2** |

O modelo S2/S1 atual foi treinado com dados de **2015+**. Portanto:

- PLOS/CEDA/ORNL antigos **não validam pointwise o mapa S2 atual**; servem para um
  mapa histórico Landsat ou comparação distribucional;
- **Maracá 2019 valida o mapa S2 atual** (dentro de ±2 anos), com a ressalva de ser
  um único sítio e de o suporte ser um cluster de 0,25–0,35 ha dentro da célula de 1 km;
- RAINFOR (2017–2019) e ORNL moderno (2015–2018) entram quando área/autorização forem
  resolvidas.

A primeira validação independente com Maracá está em **`docs/71`**: o modelo subestima
a biomassa alta em ~96 Mg/ha e 6/9 células ficam fora da AOA.

Teste de disponibilidade: para CEDA (Manaus, 2014), a primeira cena S2 L2A encontrada
foi de **2017** (3 anos de defasagem). Portanto, o modelo S2 atual **não pode validar
CEDA dentro de ±2 anos**. Para usar CEDA/PLOS/ORNL, o caminho é um modelo histórico
Landsat no ano da fonte; para validar o mapa S2 atual, precisamos de fontes 2015+
(RAINFOR, Maracá, Vourlitis, GEDI).

## 4. O que falta para virar CEOS-full

| Fonte | Ação | Ganho |
|---|---|---|
| CEDA | documentar equação alométrica e parâmetros (paper/catalogação) | +23 full |
| PLOS | obter área por sítio e equação usada (S3/contato) | +77 full |
| ORNL | autorizar app ORNL DAAC e baixar medições 2015–2018; obter área/allometria | +modernos |
| RAINFOR | obter área por parcela (0,25/1 ha) e H/WD | +29 T3→T2 |
| **Maracá** | **feito**: censo 4 (2019), 129 parcelas → 9 células 1 km | **+9 full** |
| Vourlitis | obter coordenadas das parcelas; área | +T2/T3 |

Se CEDA + PLOS + ORNL moderno forem resolvidos, a base pode passar de **9** para
**>100 full** e pleitear **estágio CEOS 2** (desde que a validação seja publicada e o
mapa tenha ano compatível).

## 5. O que já está pronto para uso

- Base padronizada no esquema canônico, com:
  - `support_type`, `spatial_use`, `evidence_tier`, `fit_for_use`;
  - `biomass_definition`, `independent`;
  - `ceos_level`, critérios por linha, `n_fail`.
- `ceos-check` para reaplicar a triagem a qualquer subconjunto/ano.
- `field-validation` para executar equações em inventários árvore-a-árvore
  (RAINFOR já executado: 8.729 árvores, 29 parcelas, sem densidade).
- Separação explícita entre:
  - **full** (9) — Maracá 2019;
  - **conditional** (103) — PLOS/CEDA/ORNL antigos;
  - **fail** (2) — JAM/ORNL.

## 6. Como seguir com o modelo

1. **Não rodar validação pointwise do mapa S2 atual contra PLOS/CEDA/ORNL**: o
   descompasso temporal invalida a comparação.
2. Para validar o mapa atual, buscar fontes **2015+** independentes:
   RAINFOR (após área), Maracá (após download), Vourlitis, GEDI (como benchmark).
3. Para usar PLOS/CEDA/ORNL, construir um **mapa histórico Landsat** no ano de cada
   fonte e validar contra ele, com o mesmo protocolo CEOS.
4. Em paralelo, resolver os metadados de área/alometria para subir a base de
   conditional para full.
5. Reportar sempre: `full`, `conditional`, `fail`, ano do mapa e componentes de
   incerteza.

## 7. Limitações declaradas

- PLOS: AGB por sítio, área desconhecida; alguns anos são intervalos.
- CEDA: área e coordenada boas, mas alometria não documentada no shapefile.
- ORNL: AGB/SE por sítio-ano, área derivada de transectos; JAM sem equação enquadrada.
- Nenhuma fonte cobre o ano de 2020+; a base é histórica.
- A triagem não substitui revisão científica da fonte; é um filtro de metadados.
