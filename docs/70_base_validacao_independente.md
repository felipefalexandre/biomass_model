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
| **Total** | **105** | — | **0 full, 103 conditional, 2 fail** |

Arquivos:

- `data/processed/validation_base/validation_base_all.csv` (105);
- `validation_base_full.csv` (0);
- `validation_base_conditional.csv` (103);
- `validation_base_fail.csv` (2);
- `validation_base_usable.csv` (103);
- `validation_base_report.json`.

## 2. O que a triagem encontrou

| Critério CEOS | Passam | Observação |
|---|---:|---|
| Metadados | 105/105 | definição, equação declarada e ano presentes |
| Alometria | 103/105 | JAM (ORNL) não tem equação enquadrada |
| Definição AGB | 105/105 | “aboveground woody” |
| Área | **23/105** | só CEDA tem área no dado; PLOS/ORNL não |
| Coordenada | 105/105 | PLOS/ORNL 5 casas (~1 m); CEDA 30 m |
| Temporal | não avaliado | será avaliado contra o ano do mapa |
| Independência | 105/105 | nenhuma é IFN |

**Nenhuma fonte é CEOS-full.** As duas causas são objetivas:

1. **Área ausente** em PLOS e ORNL — sem área, não há como provar a
   representatividade do pixel nem calcular Mg/ha de forma rastreável.
2. **Alometria não documentada** em CEDA e PLOS — o dado existe, mas o metadado
   mínimo do CEOS não está no arquivo.

## 3. O problema temporal

As fontes independentes são **históricas**:

| Fonte | Período |
|---|---|
| PLOS | 1988–2014 |
| CEDA | 2014 |
| ORNL | 2009–2011 |

O modelo S2/S1 atual foi treinado com dados de **2015+**. Portanto:

- a base **não pode validar pointwise o mapa S2 atual**;
- ela pode validar um **mapa histórico Landsat** para o ano correspondente;
- ou esperar fontes modernas independentes: RAINFOR (2017–2019, após área),
  Maracá (censo 4), Vourlitis (2011–2018), GEDI (2019+).

Essa é uma conclusão importante: a base está pronta em padronização, mas ainda
**não está alinhada no tempo** com o produto que temos.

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
| ORNL | obter área por transecto e allometria do JAM | +5 full/conditional |
| RAINFOR | obter área por parcela (0,25/1 ha) e H/WD | +29 T3→T2 |
| Maracá | baixar dataset de biomassa (Mendeley) | +129 T2 |
| Vourlitis | baixar e confirmar área | +T2 |

Se CEDA + PLOS + ORNL forem resolvidos, a base passa de **0** para **105 full** e
o produto pode pleitear **estágio CEOS 2** (desde que a validação seja publicada e
o mapa tenha ano compatível).

## 5. O que já está pronto para uso

- Base padronizada no esquema canônico, com:
  - `support_type`, `spatial_use`, `evidence_tier`, `fit_for_use`;
  - `biomass_definition`, `independent`;
  - `ceos_level`, critérios por linha, `n_fail`.
- `ceos-check` para reaplicar a triagem a qualquer subconjunto/ano.
- `field-validation` para executar equações em inventários árvore-a-árvore
  (RAINFOR já executado: 8.729 árvores, 29 parcelas, sem densidade).
- Separação explícita entre:
  - **full** (0) — ainda não existe;
  - **conditional** (103) — uso com ressalvas, distribucional;
  - **fail** (2) — não usar.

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
