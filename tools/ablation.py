"""Ablacao de grupos de features no piloto E3 (mesmos folds espaciais).

Conjuntos:
  s2            bandas e indices S2 (+ textura S2)
  s2_terrain    S2 + elevacao/declividade/aspecto
  s2_history    S2 + historico MapBiomas
  s2_s1         S2 + S1 (VV/VH/RVI + textura S1)
  all           S2 + S1 + terreno + historico
  all_nobiome   all, sem a categorica de bioma
  s2_nocat      S2 puro, sem categoricas

Uso:
  python tools/ablation.py --csv data/processed/features/features_ready_s1.csv \
    --out-dir data/processed/features/ablation
"""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from biomass_model.training.field import train_field_model  # noqa: E402

META = ["observation_id", "site", "source", "lon", "lat", "agb_mg_ha",
        "biome", "fitofisionomia_group", "mapbiomas_class"]


def _columns(df: pd.DataFrame, groups: tuple[str, ...]) -> list[str]:
    cols: list[str] = []
    if "s2" in groups:
        cols += [c for c in df.columns if c.startswith("s2_")]
    if "s1" in groups:
        cols += [c for c in df.columns if c.startswith("s1_")]
    if "terrain" in groups:
        cols += [c for c in ("elev", "slope", "aspect") if c in df.columns]
    if "history" in groups:
        cols += [c for c in df.columns if c.startswith("mb_")]
    return cols


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--block-size-m", type=float, default=200000.0)
    ap.add_argument("--buffer-m", type=float, default=25000.0)
    ap.add_argument("--trees", type=int, default=400)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    df = pd.read_csv(args.csv)
    df = df[[c for c in df.columns if not c.startswith("prov_")]]
    sets = {
        "s2": ("s2",),
        "s2_terrain": ("s2", "terrain"),
        "s2_history": ("s2", "history"),
        "s2_terrain_history": ("s2", "terrain", "history"),
        "s1": ("s1",),
        "s2_s1": ("s2", "s1"),
        "all": ("s2", "s1", "terrain", "history"),
        "all_nobiome": ("s2", "s1", "terrain", "history"),
        "s2_nocat": ("s2",),
    }
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, groups in sets.items():
        features = _columns(df, groups)
        if not features:
            rows.append({"set": name, "error": "sem features"})
            continue
        subset = df[[c for c in META if c in df.columns] + features].copy()
        if name == "all_nobiome":
            subset = subset.drop(columns=["biome"])
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            csv_path = tmp / "set.csv"
            subset.to_csv(csv_path, index=False, encoding="utf-8")
            try:
                result = train_field_model(
                    csv_path, tmp / "model", target="agb_mg_ha",
                    block_size_m=args.block_size_m, buffer_m=args.buffer_m,
                    n_estimators=args.trees, seed=args.seed,
                    min_test=3, max_folds=20,
                    use_categoricals=name != "s2_nocat",
                )
                overall, baseline = result["overall"], result["baseline"]
                rows.append({
                    "set": name,
                    "n_features": result["n_features"],
                    "n_test": overall["n"],
                    "r2": overall["r2"],
                    "rmse": overall["rmse"],
                    "bias": overall["bias"],
                    "baseline_r2": baseline["r2"],
                    "baseline_rmse": baseline["rmse"],
                    "cv_mode": result["cv_mode"],
                })
            except Exception as exc:  # noqa: BLE001
                rows.append({"set": name, "n_features": len(features),
                             "error": str(exc)})
            shutil.rmtree(tmp / "model", ignore_errors=True)

    table = pd.DataFrame(rows)
    table.to_csv(out_dir / "ablation.csv", index=False, encoding="utf-8")
    (out_dir / "ablation.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    ok = (table[table["rmse"].notna()] if "rmse" in table.columns
          else table.iloc[0:0])
    if not ok.empty:
        fig, axes = plt.subplots(1, 2, figsize=(13, 5))
        axes[0].barh(ok["set"], ok["rmse"], color="#2b6cb0", alpha=0.85)
        axes[0].barh(ok["set"], ok["baseline_rmse"], color="#c05621",
                     alpha=0.35, label="baseline")
        axes[0].set_xlabel("RMSE (Mg/ha)")
        axes[0].set_title("Ablacao: RMSE")
        axes[0].legend()
        axes[1].barh(ok["set"], ok["r2"], color="#2f855a", alpha=0.85)
        axes[1].set_xlabel("R²")
        axes[1].set_title("Ablacao: R²")
        for ax in axes:
            ax.grid(axis="x", alpha=0.25)
        fig.tight_layout()
        fig.savefig(out_dir / "ablation.png", dpi=180, facecolor="white")
        plt.close(fig)
    print(table.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
