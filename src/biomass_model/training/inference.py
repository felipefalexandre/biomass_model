"""Inferência com modelo campo-first salvo (bundle joblib)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ..applicability import score_aoa
from .field import _metrics


def predict_field_model(
    model_path: str | Path,
    features: str | Path | pd.DataFrame,
    out: str | Path | None = None,
    *,
    target_col: str = "agb_mg_ha",
) -> dict[str, Any]:
    import joblib

    from ..contract import check_features

    bundle = joblib.load(model_path)
    model = bundle["model"]
    feature_names = list(bundle["features"])
    levels = bundle.get("categorical_levels", {}) or {}
    contract = bundle.get("contract", {}) or {}
    clip = contract.get("prediction_clip", [0.0, 600.0])
    domain_classes = contract.get("domain_classes")
    df = pd.read_csv(features) if not isinstance(features, pd.DataFrame) else features.copy()
    for col, categories in levels.items():
        if col not in df.columns:
            continue
        values = df[col].fillna("unknown").astype(str)
        for category in categories:
            df[f"cat_{col}_{category}"] = (values == category).astype("float64")

    X, finite, report = check_features(df, feature_names, context="predict_field_model")
    nodata = ~finite
    if "feature_na" in df.columns:
        nodata = nodata | df["feature_na"].astype(bool).to_numpy()
    outside = np.zeros(len(df), dtype=bool)
    if domain_classes and "mapbiomas_class" in df.columns:
        cls = pd.to_numeric(df["mapbiomas_class"], errors="coerce")
        outside = ~cls.isin(list(domain_classes)).to_numpy()
    valid = ~nodata & ~outside
    pred = np.full(len(df), np.nan, dtype="float64")
    if valid.any():
        pred[valid] = model.predict(X[valid])
    pred = np.clip(pred, clip[0], clip[1])

    aoa = bundle.get("aoa")
    aoa_distance = np.full(len(df), np.nan, dtype="float64")
    aoa_inside = np.zeros(len(df), dtype=bool)
    if aoa and valid.any():
        d, inside = score_aoa(aoa, X[valid])
        aoa_distance[valid] = d
        aoa_inside[valid] = inside

    cols = [c for c in ("observation_id", "site", "source", "lon", "lat", "biome",
                        "fitofisionomia", "fitofisionomia_group") if c in df.columns]
    result = df[cols].copy()
    result["pred"] = pred
    result["nodata_flag"] = nodata
    result["outside_domain_flag"] = outside
    result["aoa_distance"] = aoa_distance
    result["aoa_inside"] = aoa_inside
    result["extrapolation_flag"] = valid & ~aoa_inside
    if target_col in df.columns:
        result["observed"] = df[target_col].to_numpy(dtype="float64")
        result["residual"] = result["pred"] - result["observed"]
    if out:
        out_path = Path(out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        result.to_csv(out_path, index=False, encoding="utf-8")

    finite_pred = np.isfinite(pred)
    summary = {
        "model": str(model_path),
        "n": int(len(result)),
        "n_pred": int(finite_pred.sum()),
        "n_nodata": int(nodata.sum()),
        "n_outside_domain": int(outside.sum()),
        "n_features": len(feature_names),
        "pred_mean": float(np.mean(pred[finite_pred])) if finite_pred.any() else None,
        "pred_min": float(np.min(pred[finite_pred])) if finite_pred.any() else None,
        "pred_max": float(np.max(pred[finite_pred])) if finite_pred.any() else None,
        "feature_report": report,
    }
    if aoa is not None:
        summary["aoa_fraction"] = float(np.mean(aoa_inside[valid])) if valid.any() else None
        summary["aoa_threshold"] = float(aoa["threshold"])
    if target_col in df.columns:
        summary["metrics"] = _metrics(df[target_col].to_numpy(dtype="float64"), pred)
    if out:
        summary["out"] = str(out)
        Path(out).with_suffix(".json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    return summary
