# 107 — Feature store: base única e reutilizável por área

**Status:** implementado e demonstrativo no PAR. As bases (estático, multi-ano, GEDI, ALS) são
preparadas **uma vez** por área, versionadas e reutilizadas; a exportação do PAR tem **40
observações × 262 colunas**. Atualização incremental: novas features cobrem todos os pontos;
novos inventários calculam só o que falta.

## 1. Motivação

As features (S2/MapBiomas/terreno, índices multi-ano, clima, GEDI, ALS) são caras de recalcular e
serão reutilizadas muitas vezes. O store evita recomputar, versiona as bases e permite:

- **novas features** → calcula para todos os pontos da área (uma vez);
- **novos inventários** → registra as observações e calcula **só** as camadas que faltam;
- **reprodutibilidade** → manifesto por camada (versão, parâmetros, data).

## 2. Desenho

- `src/biomass_model/feature_store.py` — `FeatureStore`:
  - `register_observations` (upsert dos metadados/alvo);
  - `upsert_layer(name, frame, version, params)` (upsert por `observation_id`);
  - `missing(name)` (quem ainda não tem a camada);
  - `export(layers)` (merge das camadas na tabela pronta);
  - `status()` + manifesto (`manifest.json`).
- `tools/feature_store.py` — CLI: `init`, `ingest`, `build-veg`, `export`, `status`.
- Armazenamento: `data/processed/feature_store/<area>/` (dados, fora do Git); manifesto
  copiado para `data/reference/feature_store/<area>/manifest.json`.

Camadas previstas/típicas: `observations`, `static` (S2+MapBiomas+terreno), `veg` (multi-ano),
`climate`, `gedi`, `als`, e futuras (`gca`, textura, etc.).

## 3. Uso (exemplo PAR)

```powershell
python tools/feature_store.py --area par2018 init --observations par_2018_obs.csv
python tools/feature_store.py --area par2018 ingest --layer static --csv par2018_features_30m.csv
python tools/feature_store.py --area par2018 build-veg --composites "s2_annual_par*.tif"
python tools/feature_store.py --area par2018 ingest --layer gedi --csv par2018_structure_l2b_all.csv
python tools/feature_store.py --area par2018 ingest --layer als  --csv par2018_structure_als.csv
python tools/feature_store.py --area par2018 export --out ready.csv
python tools/feature_store.py --area par2018 status
```

Resultado no PAR: **40 observações**, camadas `static`/`veg`/`gedi`/`als` (40 cada), export com
**262 colunas** (inclui 90 features temporais de índices + 80 séries anuais).

## 4. Atualização incremental

- **Nova feature** (ex.: clima): `ingest`/`build` cobre todos os `observation_id` registrados; as
  já calculadas são mantidas (upsert).
- **Novo inventário/região**: `init` registra; `missing(layer)` indica o que falta; `build` calcula
  apenas esses pontos.
- **Reprocessamento**: `--force` recalcula a camada para todos (ex.: mudança de parâmetro/coleção).
- O manifesto registra versão/parâmetros por camada, permitindo detectar bases desatualizadas.

## 5. Limitações e próximos passos

- Dados ficam em `data/processed` (fora do Git); somente o manifesto é versionado.
- Ainda não há detecção automática de "stale" (ex.: mudou o MapBiomas) — pode ser adicionada
  comparando a versão/coleção no manifesto.
- Camadas de clima e de CHM no store são o próximo passo; depois, treinar o **modelo por bioma**
  a partir da tabela exportada, com validação espacial/temporal.

## 6. Arquivos

- `src/biomass_model/feature_store.py`, `tools/feature_store.py`, `tests/test_feature_store.py`;
- `data/reference/feature_store/par2018/manifest.json`.
