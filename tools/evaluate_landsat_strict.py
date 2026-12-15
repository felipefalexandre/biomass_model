"""Testa ganho incremental do Landsat e treina modelo Landsat de referência.

1. Monta `strict_ls` (features S2/clima/etc do strict + `ls_*` Landsat) e roda o
   mesmo treino `train_biome_models.py` para comparar com `models_strict`.
2. Monta `strict_lsref` (somente `ls_*`, terreno e MapBiomas/`mb_traj` — as
   mesmas features disponíveis na tabela congelada pré-2017) e treina o modelo
   de referência Landsat.
3. Aplica os modelos Landsat a PLOS/CEDA/FN (tabela congelada), filtra
   validação dentro de 25 km do treino (decisão 2026-12-15) e reporta por fonte
   e região, além do agregado.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.training.field import _metrics
from biomass_model.training.inference import predict_field_model

BASE = Path("data/processed/features/train_611_temporal")
STRICT = BASE / "total_strict"
FROZEN = Path("data/reference/validation/frozen_pre2017_features.csv")
PROX = Path("data/processed/frozen_pre2017/frozen_pre2017_proximity.csv")


def _train(csv_ifn: Path, csv_mar: Path, out_dir: Path, target: str) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = "src"
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "train.log", "w", encoding="utf-8") as log:
        subprocess.run(
            [sys.executable, "tools/train_biome_models.py",
             "--ifn", str(csv_ifn), "--maraca", str(csv_mar),
             "--cells", "data/processed/validation_base/maraca_cells.csv",
             "--out-dir", str(out_dir), "--target", target],
            env=env, check=True, stdout=log, stderr=subprocess.STDOUT,
        )
    return json.loads((out_dir / "biome_models.json").read_text(encoding="utf-8"))


def _metrics_block(pred: pd.DataFrame, target: str = "agb_mg_ha") -> dict:
    y = pred["observed"].to_numpy(float) if "observed" in pred.columns \
        else pred[target].to_numpy(float)
    out = _metrics(y, pred["pred"].to_numpy(float))
    if "aoa_inside" in pred.columns:
        out["aoa_frac"] = float(pred["aoa_inside"].mean())
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--landsat", default="data/processed/landsat_training/landsat_train_features.csv")
    ap.add_argument("--buffer-km", type=float, default=25.0)
    args = ap.parse_args()
    landsat = pd.read_csv(args.landsat)
    ifn_base = pd.read_csv(STRICT / "ifn_features_total.csv")
    mar_base = pd.read_csv(STRICT / "maraca_features_total.csv")
    ls_cols = [c for c in landsat.columns if c.startswith("ls_")]
    if not ls_cols:
        raise SystemExit("tabela Landsat sem colunas ls_*")
    ls_by_id = landsat.set_index("observation_id")

    # 1) ganho incremental: baseline strict + ls_* (e baseline nas MESMAS linhas
    # válidas de Landsat, para não confundir perda de linhas com ganho)
    valid_ids = set(landsat.dropna(subset=ls_cols)["observation_id"])
    inc_dir = BASE / "strict_ls"
    matched_dir = BASE / "strict_ls_matched"
    inc_dir.mkdir(parents=True, exist_ok=True)
    matched_dir.mkdir(parents=True, exist_ok=True)
    for name, base in (("ifn_features_total.csv", ifn_base),
                       ("maraca_features_total.csv", mar_base)):
        frame = base.copy()
        extra = ls_by_id.reindex(frame["observation_id"])[ls_cols].reset_index(drop=True)
        missing = extra.isna().all(axis=1).sum()
        if missing:
            raise SystemExit(f"{missing} linhas sem Landsat em {name}")
        base_matched = frame[frame["observation_id"].isin(valid_ids)].copy()
        base_matched.to_csv(matched_dir / name, index=False, encoding="utf-8")
        for col in ls_cols:
            frame[col] = extra[col].to_numpy()
        frame.to_csv(inc_dir / name, index=False, encoding="utf-8")
    print("treinando baseline matched ...")
    matched_res = _train(matched_dir / "ifn_features_total.csv",
                         matched_dir / "maraca_features_total.csv",
                         BASE / "models_strict_ls_matched", "agb_total_mg_ha")
    print("treinando strict_ls ...")
    inc_res = _train(inc_dir / "ifn_features_total.csv",
                     inc_dir / "maraca_features_total.csv",
                     BASE / "models_strict_ls", "agb_total_mg_ha")

    # 2) modelo de referência Landsat (features comuns à tabela congelada)
    frozen = pd.read_csv(FROZEN)
    # `mb_class_tm*` históricos não existem para os anos antigos do PLOS (só
    # há histórico MapBiomas a partir de 2007); removê-los evita NoData em
    # massa na validação sem alterar a parte óptica/terreno/histórico básico.
    drop_from_ref = {"mb_class_tm1", "mb_class_tm2", "mb_class_tm3", "mb_class_tm5"}
    common_features = [
        c for c in frozen.columns
        if c not in drop_from_ref
        and (c.startswith(("ls_", "mb_")) or c in {"elev", "slope", "aspect",
                                                    "mapbiomas_class"})
        and c in landsat.columns
    ]
    ref_dir = BASE / "strict_lsref"
    ref_dir.mkdir(parents=True, exist_ok=True)
    meta_keep = ["observation_id", "source", "site", "source_version",
                 "observation_type", "reference_date", "geometry_wkt", "crs",
                 "lon", "lat", "biome", "mapbiomas_class", "agb_mg_ha",
                 "agb_total_mg_ha", "license", "citation"]
    for name, base in (("ifn_features_total.csv", ifn_base),
                       ("maraca_features_total.csv", mar_base)):
        meta = base[[c for c in meta_keep if c in base.columns]].copy()
        # `mapbiomas_class` vem da tabela Landsat para paridade exata com a validação
        extra = ls_by_id.reindex(meta["observation_id"])[common_features].reset_index(drop=True)
        for col in common_features:
            meta[col] = extra[col].to_numpy()
        meta.to_csv(ref_dir / name, index=False, encoding="utf-8")
    print("treinando strict_lsref ...")
    ref_res = _train(ref_dir / "ifn_features_total.csv",
                     ref_dir / "maraca_features_total.csv",
                     BASE / "models_landsat_ref", "agb_total_mg_ha")

    # 3) avaliação na linha congelada (filtra proximidade principal 25 km)
    prox = pd.read_csv(PROX)[["observation_id", "nearest_train_km",
                              "near_training_primary"]]
    frozen = frozen.merge(prox, on="observation_id", how="left")
    eval_rows = []
    eval_dir = BASE / "landsat_ref_eval"
    eval_dir.mkdir(parents=True, exist_ok=True)
    models = {
        "cerrado": ("cerrado", ["PLOS2018"]),
        "amazon_baseline": ("amazon", ["CEDA_MANAUS", "ORNL_MODERN_FN2015"]),
        "amazon_maraca": ("amazon", ["CEDA_MANAUS", "ORNL_MODERN_FN2015"]),
    }
    for model_name, (pred_target, sources) in models.items():
        model_path = BASE / "models_landsat_ref" / f"{model_name}.joblib"
        subset = frozen[frozen["source"].isin(sources)].copy()
        if not len(subset):
            continue
        for tag, sel in (("all", subset),
                         ("primary_kept", subset[~subset["near_training_primary"].astype(bool)])):
            if not len(sel):
                continue
            sel = sel.reset_index(drop=True)
            out_csv = eval_dir / f"{model_name}_{tag}_preds.csv"
            res = predict_field_model(model_path, sel, out_csv, target_col="agb_mg_ha")
            pred = pd.read_csv(out_csv)
            pred = pred.merge(
                sel[["observation_id", "source", "region", "biome", "mapbiomas_class",
                     "nearest_train_km", "inventory_date"]],
                on="observation_id", how="left", suffixes=("", "_meta"),
            )
            pred.to_csv(out_csv, index=False, encoding="utf-8")
            for stratum, group in [("all", pred)] + [
                (f"source:{k}", g) for k, g in pred.groupby("source")
            ] + [
                (f"region:{k}", g) for k, g in pred.groupby("region")
            ]:
                if not len(group):
                    continue
                row = {"model": model_name, "subset": tag, "stratum": stratum,
                       "nearest_train_buffer_km": args.buffer_km}
                row.update(_metrics_block(group))
                eval_rows.append(row)

    # comparação baseline strict vs strict_ls
    def _flat(res: dict, key: str) -> dict:
        m = res["models"][key]
        hold = next((h for h in res["holdout"] if h["model"] == key), {})
        return {
            "n": m["n_train"], "cv_r2": m["cv_r2"], "cv_rmsd": m["cv_rmsd"],
            "val_bias": hold.get("val_bias"), "val_rmsd": hold.get("val_rmsd"),
            "val_r2": hold.get("val_r2"),
        }
    baseline = json.loads((BASE / "models_strict" / "biome_models.json").read_text(encoding="utf-8"))
    comparison = {}
    for label, res in (("baseline_strict", baseline),
                       ("baseline_strict_matched", matched_res),
                       ("strict_plus_landsat", inc_res),
                       ("landsat_reference", ref_res)):
        comparison[label] = {
            k: _flat(res, k) for k in ("amazon_baseline", "amazon_maraca", "cerrado")
        }
    eval_table = pd.DataFrame(eval_rows)
    eval_table.to_csv(BASE / "landsat_ref_metrics.csv", index=False, encoding="utf-8")
    summary = {
        "incremental_comparison": comparison,
        "frozen_evaluation_rows": int(len(eval_table)),
        "frozen_evaluation": eval_rows,
        "landsat_features": ls_cols,
        "reference_features": common_features,
        "proximity_filter": {
            "primary_buffer_km": args.buffer_km,
            "excluded_frozen": int(frozen["near_training_primary"].sum()),
            "kept_frozen": int((~frozen["near_training_primary"].astype(bool)).sum()),
        },
    }
    (BASE / "landsat_evaluation_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"comparison": comparison,
                      "eval_rows": len(eval_table)}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
