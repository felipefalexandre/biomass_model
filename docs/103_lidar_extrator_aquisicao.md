# 103 — Extrator de métricas estruturais e aquisição LiDAR/GEDI L2

**Status:** extrator implementado e GEDI L2B adquirido. O GEDI L2A está em aquisição (803 MB).
Teste nas 40 parcelas do PAR: no suporte de 50 m, **`cover` GEDI correlaciona 0,89 com AGB**,
enquanto o **NDFI correlaciona 0,03** — evidência de que estrutura captura a degradação que o
óptico não vê. Amostra pequena (6 parcelas em 50 m); resultado **exploratório**.

## 1. Extrator

- `src/biomass_model/structure.py`:
  - `chm_metrics` — cobertura, fração de lacuna, p50/p75/p90/p95/p98, máximo e média de altura a
    partir de um **CHM** (LiDAR/ALS); zero conta como solo exposto.
  - `sample_chm_at_points` — amostra um CHM (GeoTIFF) em janela `half_m` nos pontos de campo.
  - `gedi_metrics_at_points` — agrega footprints GEDI num raio e devolve médias/contagem.
  - `clean_gedi_l2` — trata fill `-9999` e converte `rh*` de cm para m.
- `tools/extract_structure.py` — CLI: `--gedi-csv` e/ou `--chm`, `--points`, `--radius-m`,
  `--half-m`, `--out-csv/json`; reporta correlação de Spearman com o alvo.
- `src/biomass_model/datasets/gedi_l2.py` — busca (CMR/earthaccess), download e extração de
  **GEDI L2A/L2B**, com caminhos HDF5 corretos (`geolocation/…`, `cover`, `pai`, `fhd_normal`,
  `rh98/rh100`), filtro `quality_flag`/`surface_flag`/`sensitivity` e manifesto.

O extrator **não usa estrutura como target**; serve para avaliação, estratificação e challenger
(ADR-0022/0027).

## 2. Aquisição (aberta)

| Produto | Grânulo | Tamanho | Footprints na bbox | Métricas |
|---|---|---:|---:|---|
| **GEDI L2B** | `GEDI02_B_2019334024909_O05468_...` | 203 MB | **2.624** (561 na janela 5 km) | `cover`, `pai`, `fhd_normal`, `rh100` |
| **GEDI L2A** | `GEDI02_A_2019334024909_O05468_...` | 803 MB | (em aquisição) | `rh98`, `rh95`, `rh90`, `rh100` |

- Fonte: LP DAAC/ORNL, aberto (Earthdata). `GEDI02_B.002` e `GEDI02_A.002`.
- Sem LiDAR aerotransportado (ALS) no projeto (RF02); o extrator aceita um CHM GeoTIFF quando
  houver ALS, e nuvem de pontos se `laspy` estiver instalado.
- O GCA (Global Canopy Atlas) permanece como **validação estrutural**, não feature
  (`tools/gca_index_overlap.py`, ADR-0022/0027).

## 3. Resultado nas 40 parcelas do PAR (L2B)

Parcelas com footprint GEDI no raio, e Spearman com a AGB observada (mesmos pontos):

| Raio | n parcelas | AGB × `cover` | AGB × `pai` | AGB × `fhd` | AGB × NDFI |
|---:|---:|---:|---:|---:|---:|
| **50 m** | **6** | **0,89** | **0,89** | 0,60 | **0,03** |
| 100 m | 14 | 0,40 | 0,41 | 0,35 | 0,38 |
| 200 m | 27 | 0,30 | 0,20 | 0,20 | 0,29 |

- **No suporte mais consistente (50 m), a cobertura GEDI ordena a AGB (ρ=0,89) enquanto o NDFI
  não ordena (ρ=0,03)** — exatamente o ponto cego do óptico discutido em `docs/101`.
- Em raios maiores, o descasamento de suporte dilui a correlação (a footprint deixa de
  representar a parcela). O NDFI também sobe, mas a estrutura mantém vantagem no raio curto.
- **Amostra pequena (n=6)**: exploratório; não é validação.

## 4. Limitações

- GEDI é **produto de modelo** e **amostral** (não wall-to-wall); 6/40 parcelas a 50 m.
- Descompasso temporal: mapa 2018 × GEDI 2019–2023; footprint ~25 m × parcela 0,25 ha.
- Sem ALS; o CHM de ALS é o caminho para cobertura contínua e ITD (indivíduos).
- A estrutura é **auxiliar/avaliação**; para virar feature de produção exige challenger com
  folds espaciais e decisão explícita (ADR-0027/0033).

## 5. Próximos passos

1. Concluir a aquisição/extração do **L2A** (`rh98`/`rh95`) e repetir a análise.
2. Se houver **ALS/CHM**: `extract_structure.py --chm ... --points ...`, agregar a 30 m e testar
   como challenger estrutural, por estado de degradação.
3. Avaliar se `cover`/`rh98` melhoram o **ranking** do modelo (o que a calibração local, `docs/102`,
   não resolveu).

## 6. Arquivos

- `src/biomass_model/structure.py`, `src/biomass_model/datasets/gedi_l2.py`,
  `tools/extract_structure.py`, `tests/test_structure.py`;
- `data/processed/structure/gedi_l2b_par.csv` (local), `gedi_l2a_par.csv` (em aquisição);
- `data/reference/structure/par2018_structure_l2b.csv`/`.json`.
