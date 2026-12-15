"""Inferência com modelo campo-first salvo (bundle joblib)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ..applicability import score_aoa
from ..contract import (
    check_features,
    contract_domain,
    contract_supported_classes,
    resolve_contract,
)
from ..feature_catalog import validate_feature_columns
from .field import _metrics


def predict_field_model(
    model_path: str | Path,
    features: str | Path | pd.DataFrame,
    out: str | Path | None = None,
    *,
    target_col: str = "agb_mg_ha",
    allow_legacy_contract: bool = False,
    contract_path: str | Path | None = None,
) -> dict[str, Any]:
    """Prediz AGB em tabela usando bundle campo-first.

    Precedencia de contrato (fail-closed): o contrato embutido no bundle e o
    padrao; ``contract_path`` ou sidecar adjacente ``<modelo>.contract.json`` so
    prevalece se for identico ao embutido (ver ``contract.resolve_contract``);
    divergencia levanta ValueError. O resumo reporta ``contract_source``,
    ``contract_sha256``, ``dropped_outside_domain``, ``n_nodata``,
    ``n_outside_domain`` e ``n_unsupported_class``.
    """
    import joblib

    bundle = joblib.load(model_path)
    model = bundle["model"]
    feature_names = list(bundle["features"])
    feature_validation = validate_feature_columns(
        feature_names, context="predict_field_model",
    )
    levels = bundle.get("categorical_levels", {}) or {}
    contract, contract_info = resolve_contract(
        bundle, model_path=model_path, contract_path=contract_path,
    )
    metadata = bundle.get("metadata") or {}
    clip = contract.get("prediction_clip", [0.0, 600.0])
    domain_info = contract_domain(contract, allow_legacy=allow_legacy_contract)
    domain_classes = domain_info["domain_classes"]
    supported_classes = contract_supported_classes(contract, domain_classes)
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
    unsupported = np.zeros(len(df), dtype=bool)
    if domain_classes:
        if "mapbiomas_class" not in df.columns:
            raise ValueError(
                "predict_field_model: domínio do contrato exige coluna "
                "'mapbiomas_class' (fail-closed)"
            )
        cls = pd.to_numeric(
            df["mapbiomas_class"], errors="coerce"
        ).to_numpy(dtype="float64")
        cls_finite = np.isfinite(cls)
        nodata = nodata | ~cls_finite
        in_domain = cls_finite & np.isin(cls, list(domain_classes))
        outside = cls_finite & ~in_domain
        if supported_classes is not None:
            unsupported = in_domain & ~np.isin(cls, list(supported_classes))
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
    result["unsupported_class_flag"] = unsupported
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
        "n_unsupported_class": (int(unsupported.sum())
                                if supported_classes is not None else None),
        "dropped_outside_domain": (
            metadata.get("dropped_outside_domain")
            if metadata.get("dropped_outside_domain") is not None
            else (metadata.get("reissue") or {}).get("dropped_outside_domain")
        ),
        "contract_source": contract_info["source"],
        "contract_sha256": contract_info.get("sha256"),
        "feature_validation": feature_validation,
        "domain_classes": list(domain_classes) if domain_classes else None,
        "domain_kind": domain_info["domain_kind"],
        "legacy_contract": bool(domain_info["legacy_contract"]),
        "supported_classes": (None if supported_classes is None
                              else list(supported_classes)),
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
