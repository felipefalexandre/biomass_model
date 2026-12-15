# 136 — Inventário read-only dos bundles de treino e CSVs consumidos (Passo 11.0.4)

**Data:** 2026-12-15 · **Natureza:** leitura somente (sem escrita em data/, sem retreino).
**Comando:** varredura `joblib.load` de `data/processed/features/train_611_temporal/**/*.joblib`, lendo `target`, `metadata.csv`, contagem de linhas e `sha256` do CSV quando existe.

**Resumo observado:** 41 bundles joblib; targets={"agb_total_mg_ha": 35, "agb_total_mg_ha_high": 3, "agb_total_mg_ha_low": 3}; CSVs únicos=30; CSVs ausentes=0.

| bundle | target | CSV consumido | existe | n linhas | sha256 CSV (16) |
|---|---|---|---:|---:|---|
| `data/processed/features/train_611_temporal/models_all/amazon_baseline.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_all/amazon_baseline.csv` | sim | 223 | `31aec4c4a347dbc5` |
| `data/processed/features/train_611_temporal/models_all/amazon_maraca.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_all/amazon_maraca.csv` | sim | 229 | `f92e4731f6cdc157` |
| `data/processed/features/train_611_temporal/models_all/cerrado.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_all/cerrado.csv` | sim | 362 | `4e58ed34349406e2` |
| `data/processed/features/train_611_temporal/models_landsat_ref/amazon_baseline.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_landsat_ref/amazon_baseline.csv` | sim | 151 | `fbc5d39f46daef34` |
| `data/processed/features/train_611_temporal/models_landsat_ref/amazon_maraca.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_landsat_ref/amazon_maraca.csv` | sim | 157 | `36cfa824b7ca58c8` |
| `data/processed/features/train_611_temporal/models_landsat_ref/cerrado.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_landsat_ref/cerrado.csv` | sim | 363 | `449715bb8bb6445f` |
| `data/processed/features/train_611_temporal/models_strict/amazon_baseline.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict/amazon_baseline.csv` | sim | 151 | `fb3600cdf14ef0ec` |
| `data/processed/features/train_611_temporal/models_strict/amazon_maraca.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict/amazon_maraca.csv` | sim | 157 | `a20e9c6866b77e34` |
| `data/processed/features/train_611_temporal/models_strict/cerrado.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict/cerrado.csv` | sim | 361 | `57b058809aaedbd1` |
| `data/processed/features/train_611_temporal/models_strict_clean/amazon_baseline.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_clean/amazon_baseline.csv` | sim | 119 | `8aaaa58d28b9df97` |
| `data/processed/features/train_611_temporal/models_strict_clean/amazon_maraca.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_clean/amazon_maraca.csv` | sim | 125 | `3a4fc62ef267a23b` |
| `data/processed/features/train_611_temporal/models_strict_clean/cerrado.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_clean/cerrado.csv` | sim | 214 | `ea49f2b2070b50cb` |
| `data/processed/features/train_611_temporal/models_strict_high/amazon_baseline.joblib` | `agb_total_mg_ha_high` | `data/processed/features/train_611_temporal/models_strict_high/amazon_baseline.csv` | sim | 151 | `af2f7fae275ea541` |
| `data/processed/features/train_611_temporal/models_strict_high/amazon_maraca.joblib` | `agb_total_mg_ha_high` | `data/processed/features/train_611_temporal/models_strict_high/amazon_maraca.csv` | sim | 157 | `b0cbc26125fe9601` |
| `data/processed/features/train_611_temporal/models_strict_high/cerrado.joblib` | `agb_total_mg_ha_high` | `data/processed/features/train_611_temporal/models_strict_high/cerrado.csv` | sim | 361 | `6413d41d77be7b52` |
| `data/processed/features/train_611_temporal/models_strict_low/amazon_baseline.joblib` | `agb_total_mg_ha_low` | `data/processed/features/train_611_temporal/models_strict_low/amazon_baseline.csv` | sim | 151 | `af2f7fae275ea541` |
| `data/processed/features/train_611_temporal/models_strict_low/amazon_maraca.joblib` | `agb_total_mg_ha_low` | `data/processed/features/train_611_temporal/models_strict_low/amazon_maraca.csv` | sim | 157 | `b0cbc26125fe9601` |
| `data/processed/features/train_611_temporal/models_strict_low/cerrado.joblib` | `agb_total_mg_ha_low` | `data/processed/features/train_611_temporal/models_strict_low/cerrado.csv` | sim | 361 | `6413d41d77be7b52` |
| `data/processed/features/train_611_temporal/models_strict_ls/amazon_baseline.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_ls/amazon_baseline.csv` | sim | 148 | `ad14268f31b5f5af` |
| `data/processed/features/train_611_temporal/models_strict_ls/amazon_maraca.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_ls/amazon_maraca.csv` | sim | 154 | `1334b6874eb29c93` |
| `data/processed/features/train_611_temporal/models_strict_ls/cerrado.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_ls/cerrado.csv` | sim | 361 | `b70d96198e394d88` |
| `data/processed/features/train_611_temporal/models_strict_ls_matched/amazon_baseline.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_ls_matched/amazon_baseline.csv` | sim | 148 | `c4d0ab0ff35b7465` |
| `data/processed/features/train_611_temporal/models_strict_ls_matched/amazon_maraca.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_ls_matched/amazon_maraca.csv` | sim | 154 | `97a74715df5af769` |
| `data/processed/features/train_611_temporal/models_strict_ls_matched/cerrado.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_ls_matched/cerrado.csv` | sim | 361 | `6413d41d77be7b52` |
| `data/processed/features/train_611_temporal/models_strict_traj/amazon_baseline.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_traj/amazon_baseline.csv` | sim | 151 | `662c2aa3044ef1f8` |
| `data/processed/features/train_611_temporal/models_strict_traj/amazon_maraca.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_traj/amazon_maraca.csv` | sim | 157 | `d08fb2318fd1eb7c` |
| `data/processed/features/train_611_temporal/models_strict_traj/cerrado.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_traj/cerrado.csv` | sim | 361 | `7002a6b3cc5305e9` |
| `data/processed/features/train_611_temporal/models_strict_traj_cat/amazon_baseline.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_traj_cat/amazon_baseline.csv` | sim | 151 | `3b71a4b07c328d8c` |
| `data/processed/features/train_611_temporal/models_strict_traj_cat/amazon_maraca.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_traj_cat/amazon_maraca.csv` | sim | 157 | `dd8afac15fa051af` |
| `data/processed/features/train_611_temporal/models_strict_traj_cat/cerrado.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_traj_cat/cerrado.csv` | sim | 361 | `e5710f2cb71e20f4` |
| `data/processed/features/train_611_temporal/reissue_v1/landsat_ref_amazon_baseline.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_landsat_ref/amazon_baseline.csv` | sim | 151 | `fbc5d39f46daef34` |
| `data/processed/features/train_611_temporal/reissue_v1/landsat_ref_amazon_maraca.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_landsat_ref/amazon_maraca.csv` | sim | 157 | `36cfa824b7ca58c8` |
| `data/processed/features/train_611_temporal/reissue_v1/landsat_ref_cerrado.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_landsat_ref/cerrado.csv` | sim | 363 | `449715bb8bb6445f` |
| `data/processed/features/train_611_temporal/reissue_v1/s2_landsat_amazon_baseline.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_ls/amazon_baseline.csv` | sim | 148 | `ad14268f31b5f5af` |
| `data/processed/features/train_611_temporal/reissue_v1/s2_landsat_amazon_maraca.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_ls/amazon_maraca.csv` | sim | 154 | `1334b6874eb29c93` |
| `data/processed/features/train_611_temporal/reissue_v1/s2_landsat_cerrado.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_ls/cerrado.csv` | sim | 361 | `b70d96198e394d88` |
| `data/processed/features/train_611_temporal/reissue_v1/s2_strict_amazon_baseline.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict/amazon_baseline.csv` | sim | 151 | `fb3600cdf14ef0ec` |
| `data/processed/features/train_611_temporal/reissue_v1/s2_strict_amazon_maraca.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict/amazon_maraca.csv` | sim | 157 | `a20e9c6866b77e34` |
| `data/processed/features/train_611_temporal/reissue_v1/s2_strict_cerrado.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict/cerrado.csv` | sim | 361 | `57b058809aaedbd1` |
| `data/processed/features/train_611_temporal/reissue_v1/s2_strict_matched_amazon_baseline.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_ls_matched/amazon_baseline.csv` | sim | 148 | `c4d0ab0ff35b7465` |
| `data/processed/features/train_611_temporal/reissue_v1/s2_strict_matched_amazon_maraca.joblib` | `agb_total_mg_ha` | `data/processed/features/train_611_temporal/models_strict_ls_matched/amazon_maraca.csv` | sim | 154 | `97a74715df5af769` |

## CSVs únicos e escopo de D-T6

| CSV | n linhas | bundles que usam | sha256 (16) |
|---|---:|---|---|
| `data/processed/features/train_611_temporal/models_all/amazon_baseline.csv` | 223 | 1 | `31aec4c4a347dbc5` |
| `data/processed/features/train_611_temporal/models_all/amazon_maraca.csv` | 229 | 1 | `f92e4731f6cdc157` |
| `data/processed/features/train_611_temporal/models_all/cerrado.csv` | 362 | 1 | `4e58ed34349406e2` |
| `data/processed/features/train_611_temporal/models_landsat_ref/amazon_baseline.csv` | 151 | 2 | `fbc5d39f46daef34` |
| `data/processed/features/train_611_temporal/models_landsat_ref/amazon_maraca.csv` | 157 | 2 | `36cfa824b7ca58c8` |
| `data/processed/features/train_611_temporal/models_landsat_ref/cerrado.csv` | 363 | 2 | `449715bb8bb6445f` |
| `data/processed/features/train_611_temporal/models_strict/amazon_baseline.csv` | 151 | 2 | `fb3600cdf14ef0ec` |
| `data/processed/features/train_611_temporal/models_strict/amazon_maraca.csv` | 157 | 2 | `a20e9c6866b77e34` |
| `data/processed/features/train_611_temporal/models_strict/cerrado.csv` | 361 | 2 | `57b058809aaedbd1` |
| `data/processed/features/train_611_temporal/models_strict_clean/amazon_baseline.csv` | 119 | 1 | `8aaaa58d28b9df97` |
| `data/processed/features/train_611_temporal/models_strict_clean/amazon_maraca.csv` | 125 | 1 | `3a4fc62ef267a23b` |
| `data/processed/features/train_611_temporal/models_strict_clean/cerrado.csv` | 214 | 1 | `ea49f2b2070b50cb` |
| `data/processed/features/train_611_temporal/models_strict_high/amazon_baseline.csv` | 151 | 1 | `af2f7fae275ea541` |
| `data/processed/features/train_611_temporal/models_strict_high/amazon_maraca.csv` | 157 | 1 | `b0cbc26125fe9601` |
| `data/processed/features/train_611_temporal/models_strict_high/cerrado.csv` | 361 | 1 | `6413d41d77be7b52` |
| `data/processed/features/train_611_temporal/models_strict_low/amazon_baseline.csv` | 151 | 1 | `af2f7fae275ea541` |
| `data/processed/features/train_611_temporal/models_strict_low/amazon_maraca.csv` | 157 | 1 | `b0cbc26125fe9601` |
| `data/processed/features/train_611_temporal/models_strict_low/cerrado.csv` | 361 | 1 | `6413d41d77be7b52` |
| `data/processed/features/train_611_temporal/models_strict_ls/amazon_baseline.csv` | 148 | 2 | `ad14268f31b5f5af` |
| `data/processed/features/train_611_temporal/models_strict_ls/amazon_maraca.csv` | 154 | 2 | `1334b6874eb29c93` |
| `data/processed/features/train_611_temporal/models_strict_ls/cerrado.csv` | 361 | 2 | `b70d96198e394d88` |
| `data/processed/features/train_611_temporal/models_strict_ls_matched/amazon_baseline.csv` | 148 | 2 | `c4d0ab0ff35b7465` |
| `data/processed/features/train_611_temporal/models_strict_ls_matched/amazon_maraca.csv` | 154 | 2 | `97a74715df5af769` |
| `data/processed/features/train_611_temporal/models_strict_ls_matched/cerrado.csv` | 361 | 1 | `6413d41d77be7b52` |
| `data/processed/features/train_611_temporal/models_strict_traj/amazon_baseline.csv` | 151 | 1 | `662c2aa3044ef1f8` |
| `data/processed/features/train_611_temporal/models_strict_traj/amazon_maraca.csv` | 157 | 1 | `d08fb2318fd1eb7c` |
| `data/processed/features/train_611_temporal/models_strict_traj/cerrado.csv` | 361 | 1 | `7002a6b3cc5305e9` |
| `data/processed/features/train_611_temporal/models_strict_traj_cat/amazon_baseline.csv` | 151 | 1 | `3b71a4b07c328d8c` |
| `data/processed/features/train_611_temporal/models_strict_traj_cat/amazon_maraca.csv` | 157 | 1 | `dd8afac15fa051af` |
| `data/processed/features/train_611_temporal/models_strict_traj_cat/cerrado.csv` | 361 | 1 | `e5710f2cb71e20f4` |

**Escopo D-T6:** 30 CSVs únicos precisam de nova exportação versionada (com `agb_target_definition`/`target_version` e hashes) antes de qualquer retreino; os 41 bundles atuais permanecem como histórico e não são sobrescritos.