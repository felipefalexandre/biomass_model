"""Treina modelos por bioma e testa a adicao de Maraca ao treino da Amazonia.

Desenho:
- Maraca: split por trilha. L5+L6 (3 celulas) = holdout espacial; L1-L4
  (6 celulas) = treino.
- Amazonia: IFN Amazonia + Maraca treino; holdout = Maraca validacao.
- Cerrado: IFN Cerrado apenas; sem holdout externo moderno.
- Baseline: Amazonia apenas IFN, avaliado no mesmo holdout.

O holdout de Maraca e **espacial interno**, nao um sitio independente. Para
CEOS 2, ainda faltam sitios externos.

Uso:
  python tools/train_biome_models.py \
    --ifn data/processed/features/features_ready.csv \
    --maraca data/processed/validation_base/maraca_features.csv \
    --cells data/processed/validation_base/maraca_cells.csv \
    --out-dir data/processed/features/biome_models
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from biomass_model.training.field import train_field_model  # noqa: E402
from biomass_model.training.inference import predict_field_model  # noqa: E402
from biomass_model.validation.ceos import ceos_metrics  # noqa: E402

META = ["observation_id", "site", "source", "source_version", "observation_type",
        "reference_date", "geometry_wkt", "crs", "lon", "lat", "biome",
        "fitofisionomia", "fitofisionomia_group", "mapbiomas_class",
        "agb_mg_ha", "agb_total_mg_ha", "agb_total_mg_ha_low",
        "agb_total_mg_ha_high", "agb_woody_mg_ha", "agb_nonwoody_mg_ha",
        "agb_total_uncertainty_mg_ha", "agb_total_quality", "agb_total_method",
        "agb_total_source", "agb_target_definition", "agb_fallback_reason",
        "license", "citation", "model_status", "evidence_tier",
        "fit_for_use", "support_type", "spatial_use", "notes"]

LEGACY_WOODY_TARGETS = {"agb_mg_ha", "agbd"}


def resolve_target(target: str, *, allow_woody_target: bool = False) -> str:
    """Fail-fast contra treino silencioso em alvo lenhoso legado (D-T8)."""
    if target in LEGACY_WOODY_TARGETS and not allow_woody_target:
        raise SystemExit(
            f"alvo lenhoso legado {target!r} exige opt-in explicito "
            "--allow-woody-target; use o default agb_total_mg_ha (D-T8/D-T6)"
        )
    return target


def _feature_columns(ifn: pd.DataFrame) -> list[str]:
    candidates = [
        c for c in ifn.columns
        if (c.startswith(("s2_", "s1_", "ls_", "era5_", "mb_", "clim_", "als_", "veg_"))
            and "_tex_" not in c)
        or c in {"elev", "slope", "aspect", "mapbiomas_class"}
    ]
    # mantem apenas features com cobertura suficiente (evita colunas de extracoes diferentes)
    return [c for c in candidates if ifn[c].notna().mean() >= 0.9]


def _select(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    keep = [c for c in META if c in frame.columns] + [
        c for c in columns if c in frame.columns and c not in META
    ]
    return frame[keep].copy()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ifn", required=True)
    ap.add_argument("--maraca", required=True)
    ap.add_argument("--cells", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--block-size-m", type=float, default=200000.0)
    ap.add_argument("--buffer-m", type=float, default=25000.0)
    ap.add_argument("--trees", type=int, default=400)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--target", default="agb_total_mg_ha",
                    help="coluna-alvo (default: agb_total_mg_ha; alvo lenhoso legado exige --allow-woody-target)")
    ap.add_argument("--allow-woody-target", action="store_true",
                    help="opt-in explicito para alvo lenhoso legado (agb_mg_ha/agbd)")
    args = ap.parse_args()
    resolve_target(args.target, allow_woody_target=args.allow_woody_target)

    ifn = pd.read_csv(args.ifn)
    maraca = pd.read_csv(args.maraca)
    cells = pd.read_csv(args.cells)
    if "feature_na" in ifn:
        ifn = ifn[~ifn["feature_na"].astype(bool)]
    if "feature_na" in maraca:
        maraca = maraca[~maraca["feature_na"].astype(bool)]

    features = _feature_columns(ifn)
    ifn = ifn.dropna(subset=features).reset_index(drop=True)
    maraca = maraca.dropna(subset=[c for c in features if c in maraca.columns]).reset_index(drop=True)
    missing = [c for c in features if c not in maraca.columns]
    if missing:
        raise SystemExit(f"Maraca sem features: {missing}")

    validation_sites = set(cells.loc[cells["split"] == "validation", "site"])
    train_sites = set(cells.loc[cells["split"] == "train", "site"])
    maraca_train = maraca[maraca["site"].isin(train_sites)].copy()
    maraca_valid = maraca[maraca["site"].isin(validation_sites)].copy()
    if not len(maraca_train) or not len(maraca_valid):
        raise SystemExit("split de Maraca vazio; confira --cells")

    ifn_amazon = ifn[ifn["biome"].astype(str).eq("Amazônia")].copy()
    ifn_cerrado = ifn[ifn["biome"].astype(str).eq("Cerrado")].copy()
    amazon_train = pd.concat(
        [_select(ifn_amazon, features), _select(maraca_train, features)],
        ignore_index=True, sort=False,
    )
    # baseline sem Maraca
    amazon_baseline = _select(ifn_amazon, features)
    cerrado_train = _select(ifn_cerrado, features)
    valid = _select(maraca_valid, features)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    amazon_train.to_csv(out_dir / "amazon_maraca.csv", index=False, encoding="utf-8")
    amazon_baseline.to_csv(out_dir / "amazon_baseline.csv", index=False, encoding="utf-8")
    cerrado_train.to_csv(out_dir / "cerrado.csv", index=False, encoding="utf-8")
    valid.to_csv(out_dir / "maraca_validation.csv", index=False, encoding="utf-8")

    for label, frame in (("IFN", ifn), ("Maraca", maraca)):
        if args.target not in frame.columns:
            raise SystemExit(f"{label} sem a coluna-alvo {args.target!r}")
    config = dict(
        target=args.target, block_size_m=args.block_size_m,
        buffer_m=args.buffer_m, n_estimators=args.trees,
        seed=args.seed, min_test=3, max_folds=20,
    )
    reports = {}
    for name, frame in (
        ("amazon_baseline", amazon_baseline),
        ("amazon_maraca", amazon_train),
        ("cerrado", cerrado_train),
    ):
        result = train_field_model(
            out_dir / f"{name}.csv", out_dir / name, **config,
        )
        reports[name] = {
            "n_train": int(result["n"]),
            "cv_r2": result["overall"]["r2"],
            "cv_rmsd": result["overall"]["rmse"],
            "cv_bias": result["overall"]["bias"],
            "cv_mode": result["cv_mode"],
            "by_class": result.get("by_class", []),
        }
        importance = result.get("importance") or []
        print(f"\n[{name}] ranking de features (top 12):")
        for feat, value in importance[:12]:
            print(f"  {feat:32s} {value:.4f}")
        print(f"[{name}] metricas OOF por classe:")
        for metrics in result.get("by_class", []):
            print(f"  classe {metrics.get('mapbiomas_class')}  "
                  f"n={metrics.get('n', 0):3d}  "
                  f"R2={metrics.get('r2', float('nan')):+.3f}  "
                  f"RMSE={metrics.get('rmse', float('nan')):.1f}  "
                  f"bias={metrics.get('bias', float('nan')):+.1f}")

    rows = []
    for name in ("amazon_baseline", "amazon_maraca"):
        pred = predict_field_model(
            out_dir / f"{name}.joblib", valid,
            out_dir / f"{name}_maraca_predictions.csv",
        )
        metrics = pred.get("metrics", {})
        rows.append({
            "model": name,
            "n_train": reports[name]["n_train"],
            "cv_r2": reports[name]["cv_r2"],
            "cv_rmsd": reports[name]["cv_rmsd"],
            "val_bias": metrics.get("bias"),
            "val_rmsd": metrics.get("rmse"),
            "val_r2": metrics.get("r2"),
        })
    rows.append({
        "model": "cerrado",
        "n_train": reports["cerrado"]["n_train"],
        "cv_r2": reports["cerrado"]["cv_r2"],
        "cv_rmsd": reports["cerrado"]["cv_rmsd"],
        "val_bias": np.nan, "val_rmsd": np.nan, "val_r2": np.nan,
    })
    table = pd.DataFrame(rows)
    table.to_csv(out_dir / "biome_models.csv", index=False, encoding="utf-8")
    (out_dir / "biome_models.json").write_text(
        json.dumps({"models": reports, "holdout": rows}, indent=2,
                   ensure_ascii=False),
        encoding="utf-8",
    )

    fig, ax = plt.subplots(figsize=(8, 4.5))
    sub = table[table["model"].str.startswith("amazon")]
    ax.bar(sub["model"], sub["val_rmsd"], color="#c53030", alpha=0.85)
    ax.set_ylabel("RMSD no holdout Maracá (Mg/ha)")
    ax.set_title("Modelo Amazônia: IFN vs IFN + Maracá")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_dir / "biome_models.png", dpi=180, facecolor="white")
    plt.close(fig)
    print(table.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
