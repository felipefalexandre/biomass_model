"""Teste pareado diagnóstico R-12/D-T26: fitofisionomia_group como preditor.

Compara ``baseline_rf`` (mesmas features de ``calibration_study``) contra
``baseline_plus_fitofisionomia_group`` (baseline + one-hot de
``fitofisionomia_group`` ajustado apenas no treino do fold), sob os mesmos
folds espaciais/LOSO, seed e protocolo de R-08/benchmark. Sem retreino
definitivo, sem registry e sem champion; decisão de adoção pré-registrada em
D-T28 (docs/135 §11): somente candidato a challenger se ganho pareado
consistente em OOF espacial (R² maior, RMSE menor, sem piorar |viés|/cobertura
IC90/largura, ganho em ambos os biomas) e LOSO não degradado.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.model_selection import KFold

from .calibration_study import (
    _compute_folds,
    _fit_predict_base,
    _metrics,
    _metrics_breakdown,
    select_features,
)
from .uncertainty.conformal import conformal_quantile_finite

PAIRED_SCHEMA_VERSION = "fitofisionomia_paired_v1"
CANDIDATES = ("baseline_rf", "baseline_plus_fitofisionomia_group")
GROUP_COL = "fitofisionomia_group"


def _sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _one_hot_group(
    train: pd.DataFrame, test: pd.DataFrame, *, col: str = GROUP_COL,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One-hot de grupo com níveis ajustados SOMENTE no treino do fold."""
    tr_values = train[col].fillna("unknown").astype(str)
    te_values = test[col].fillna("unknown").astype(str)
    levels = sorted(tr_values.unique().tolist())
    tr_cols: dict[str, np.ndarray] = {}
    te_cols: dict[str, np.ndarray] = {}
    for level in levels:
        safe = "".join(ch if ch.isalnum() else "_" for ch in level)
        name = f"cat_{col}_{safe}"
        tr_cols[name] = (tr_values == level).astype(float).to_numpy()
        te_cols[name] = (te_values == level).astype(float).to_numpy()
    tr_out = pd.DataFrame(tr_cols, index=train.index)
    te_out = pd.DataFrame(te_cols, index=test.index)
    return tr_out, te_out


def _evaluate_candidate(
    frame: pd.DataFrame,
    folds: list[dict[str, Any]],
    *,
    target_col: str,
    candidate: str,
    seed: int,
    n_estimators: int,
) -> dict[str, Any]:
    oof_pred = np.full(len(frame), np.nan, dtype="float64")
    oof_lo = np.full(len(frame), np.nan, dtype="float64")
    oof_hi = np.full(len(frame), np.nan, dtype="float64")
    oof_fold = np.full(len(frame), -1, dtype="int64")
    fold_diag: list[dict[str, Any]] = []
    use_group = candidate == "baseline_plus_fitofisionomia_group"
    if candidate not in CANDIDATES:
        raise KeyError(f"candidato desconhecido: {candidate}")
    for fi, fold in enumerate(folds):
        train_idx = np.asarray(fold["train_idx"])
        test_idx = np.asarray(fold["test_idx"])
        if set(train_idx.tolist()) & set(test_idx.tolist()):
            raise AssertionError("vazamento de indices no fold")
        train = frame.loc[train_idx]
        test = frame.loc[test_idx]
        features = select_features(train)
        if not features:
            raise ValueError("nenhuma feature com cobertura minima no treino do fold")
        X_train = train[features].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        X_test = test[features].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        y_train = pd.to_numeric(train[target_col], errors="coerce").to_numpy(float)
        y_test = pd.to_numeric(test[target_col], errors="coerce").to_numpy(float)
        imputer = SimpleImputer(strategy="median")
        X_train = imputer.fit_transform(X_train)
        X_test = imputer.transform(X_test)
        extra_cols: list[str] = []
        if use_group:
            if GROUP_COL not in frame.columns:
                raise KeyError(f"{GROUP_COL} ausente para candidato com fitofisionomia")
            tr_group, te_group = _one_hot_group(train, test)
            extra_cols = list(tr_group.columns)
            if extra_cols:
                X_train = np.hstack([X_train, tr_group.to_numpy(float)])
                X_test = np.hstack([X_test, te_group.to_numpy(float)])
        # conformal interno (mesmo protocolo de calibration_study/R-08)
        inner_kf = KFold(n_splits=2, shuffle=True, random_state=seed + fi)
        inner_abs = []
        for itr, iva in inner_kf.split(X_train):
            pred_va = _fit_predict_base(
                X_train[itr], y_train[itr], X_train[iva],
                mode_y="raw", weighting="none", seed=seed,
                n_estimators=n_estimators,
            )
            inner_abs.append(np.abs(y_train[iva] - pred_va))
        q90 = conformal_quantile_finite(np.concatenate(inner_abs), 0.90)
        pred_test = _fit_predict_base(
            X_train, y_train, X_test,
            mode_y="raw", weighting="none", seed=seed,
            n_estimators=n_estimators,
        )
        oof_pred[test_idx] = pred_test
        oof_lo[test_idx] = pred_test - q90
        oof_hi[test_idx] = pred_test + q90
        oof_fold[test_idx] = fi
        m = _metrics(y_test, pred_test)
        fold_diag.append({
            "fold": fi, "n_train": int(len(train_idx)),
            "n_test": int(len(test_idx)),
            "n_features": int(len(features) + len(extra_cols)),
            "n_features_base": int(len(features)),
            "n_group_levels": int(len(extra_cols)),
            "features_basis": "train_only",
            "group_one_hot_basis": "train_only" if use_group else "not_used",
            "q90": float(q90), **m,
        })
    out = frame.copy()
    out["pred"] = oof_pred
    out["lo"] = oof_lo
    out["hi"] = oof_hi
    out["fold"] = oof_fold
    breakdown = _metrics_breakdown(out, target_col=target_col)
    # por grupo (bioma/fitofisionomia) com n explícito
    by_group = []
    for col in ("biome", "fitofisionomia_group"):
        if col not in out.columns:
            continue
        values = out[col].fillna("unknown").astype(str)
        for value in sorted(values.unique()):
            mask = (values == value).to_numpy()
            sub = _metrics(
                out.loc[mask, target_col], out.loc[mask, "pred"],
                out.loc[mask, "lo"], out.loc[mask, "hi"],
            )
            sub.update({
                "group_col": col, "group": value,
                "metrics_status": "ok" if int(mask.sum()) >= 3
                else "not_reported_n_lt_3",
            })
            by_group.append(sub)
    breakdown["by_group"] = by_group
    breakdown["folds"] = fold_diag
    breakdown["oof_coverage"] = float(np.isfinite(oof_pred).mean())
    breakdown["leakage_checks"] = {
        "train_test_disjoint": True,
        "preprocess_fit_on_train_only": True,
        "group_levels_fit_on_train_only": True,
        "conformal_residuals_inner_train_only": True,
        "test_target_not_used": True,
    }
    return breakdown


def _metric_subset(metrics: dict[str, Any]) -> dict[str, Any]:
    keys = ("n", "r2", "rmse", "mae", "bias", "slope", "sd_ratio",
            "ic90_coverage", "ic90_width")
    return {k: metrics.get(k) for k in keys}


def _delta(base: dict[str, Any], cand: dict[str, Any]) -> dict[str, Any]:
    out = {
        "baseline": _metric_subset(base),
        "candidate": _metric_subset(cand),
        "paired_n": int(base.get("n") or 0),
    }
    for key in ("r2", "rmse", "mae", "bias", "slope", "sd_ratio",
                "ic90_coverage", "ic90_width"):
        b = base.get(key)
        c = cand.get(key)
        out[f"{key}_delta"] = (
            float(c) - float(b)
            if b is not None and c is not None and np.isfinite(b) and np.isfinite(c)
            else None
        )
    b_bias = base.get("bias")
    c_bias = cand.get("bias")
    out["bias_abs_delta"] = (
        float(abs(c_bias) - abs(b_bias))
        if b_bias is not None and c_bias is not None
        and np.isfinite(b_bias) and np.isfinite(c_bias) else None
    )
    return out


def _by_group_map(breakdown: dict[str, Any], group_col: str) -> dict[str, dict]:
    return {
        str(item["group"]): item
        for item in breakdown.get("by_group", [])
        if item.get("group_col") == group_col
    }


def _scheme_comparison(
    baseline: dict[str, Any], candidate: dict[str, Any],
) -> dict[str, Any]:
    overall = _delta(baseline["overall"], candidate["overall"])
    by_biome = {}
    base_biome = _by_group_map(baseline, "biome")
    cand_biome = _by_group_map(candidate, "biome")
    for key in sorted(set(base_biome) | set(cand_biome)):
        if key in base_biome and key in cand_biome:
            by_biome[key] = _delta(base_biome[key], cand_biome[key])
    by_group = {}
    base_group = _by_group_map(baseline, "fitofisionomia_group")
    cand_group = _by_group_map(candidate, "fitofisionomia_group")
    for key in sorted(set(base_group) | set(cand_group)):
        if key in base_group and key in cand_group:
            by_group[key] = _delta(base_group[key], cand_group[key])
    base_range = {str(x["range"]): x for x in baseline.get("by_range", [])}
    cand_range = {str(x["range"]): x for x in candidate.get("by_range", [])}
    by_range = {}
    for key in sorted(set(base_range) & set(cand_range)):
        by_range[key] = _delta(base_range[key], cand_range[key])
    return {
        "overall": overall,
        "by_biome": by_biome,
        "by_fitofisionomia_group": by_group,
        "by_range": by_range,
        "paired_rows": int(overall["paired_n"]),
    }


def decide_adoption(comparison: dict[str, Any]) -> dict[str, Any]:
    """Aplica o critério pré-registrado D-T28 sem promover nada."""
    failed: list[str] = []
    spatial = comparison.get("spatial", {})
    overall = spatial.get("overall", {})
    if not (overall.get("r2_delta") is not None and overall["r2_delta"] > 0):
        failed.append("spatial_r2_not_higher")
    if not (overall.get("rmse_delta") is not None and overall["rmse_delta"] < 0):
        failed.append("spatial_rmse_not_lower")
    if not (overall.get("bias_abs_delta") is not None
            and overall["bias_abs_delta"] <= 0):
        failed.append("bias_worse")
    coverage_delta = overall.get(
        "ic90_coverage_delta", overall.get("coverage_delta")
    )
    width_delta = overall.get(
        "ic90_width_delta", overall.get("width_delta")
    )
    if not (coverage_delta is not None and coverage_delta >= 0):
        failed.append("coverage_worse")
    if not (width_delta is not None and width_delta <= 0):
        failed.append("width_worse")
    by_biome = spatial.get("by_biome", {})
    for biome in ("Amazônia", "Cerrado"):
        entry = by_biome.get(biome)
        if not entry:
            failed.append(f"biome_{biome}_missing")
            continue
        if not (entry.get("r2_delta") is not None and entry["r2_delta"] > 0
                and entry.get("rmse_delta") is not None
                and entry["rmse_delta"] < 0):
            failed.append(f"biome_{biome}_no_paired_gain")
    loso_overall = comparison.get("loso", {}).get("overall", {})
    if not (loso_overall.get("r2_delta") is not None
            and loso_overall["r2_delta"] >= 0):
        failed.append("loso_r2_degraded")
    if not (loso_overall.get("rmse_delta") is not None
            and loso_overall["rmse_delta"] <= 0):
        failed.append("loso_rmse_degraded")
    status = (
        "candidato_a_challenger_com_G2" if not failed
        else "avaliado_mantido_bloqueado"
    )
    return {
        "status": status,
        "failed_criteria": failed,
        "promotion_ready": False,
        "champion": False,
        "registry_changed": False,
        "note": (
            "D-T26/D-T28: diagnostico pareado sem retreino/registry/champion; "
            "candidato_a_challenger_com_G2 ainda exigiria G2 final/D-T25 e "
            "decisao explicita antes de qualquer retreino; enquanto F1 "
            "(treino IBGE x mapa MapBiomas) nao for resolvido, "
            "cat_fitofisionomia_* segue bloqueado para retreino"
        ),
    }


def run_fitofisionomia_paired(
    csv_path: str | Path,
    *,
    out_json: str | Path | None = None,
    target_col: str = "agb_total_mg_ha",
    seed: int = 42,
    n_estimators: int = 60,
    fold_schemes: tuple[str, ...] = ("spatial", "loso"),
) -> dict[str, Any]:
    """Executa o teste pareado diagnóstico e devolve relatório JSON-serializável."""
    frame = pd.read_csv(csv_path).reset_index(drop=True)
    required = [target_col, "lon", "lat", GROUP_COL]
    missing = [c for c in required if c not in frame.columns]
    if missing:
        raise KeyError(f"fitofisionomia_paired sem colunas: {missing}")
    frame = frame[
        np.isfinite(pd.to_numeric(frame[target_col], errors="coerce"))
    ].reset_index(drop=True)
    schemes: dict[str, Any] = {}
    comparisons: dict[str, Any] = {}
    for scheme in fold_schemes:
        if scheme == "loso" and "source" not in frame.columns:
            continue
        folds = _compute_folds(frame, fold_scheme=scheme)
        candidate_results = {
            candidate: _evaluate_candidate(
                frame, folds, target_col=target_col, candidate=candidate,
                seed=seed, n_estimators=n_estimators,
            )
            for candidate in CANDIDATES
        }
        comparison = _scheme_comparison(
            candidate_results["baseline_rf"],
            candidate_results["baseline_plus_fitofisionomia_group"],
        )
        comparisons[scheme] = comparison
        schemes[scheme] = {
            "n_folds": len(folds),
            "candidates": candidate_results,
            "comparison": comparison,
        }
    # matriz de confusão/estrato: n de fitofisionomia_group no frame
    group_counts = {
        str(k): int(v)
        for k, v in frame[GROUP_COL].fillna("unknown").astype(str)
        .value_counts().items()
    }
    decision = decide_adoption(comparisons)
    report = {
        "schema_version": PAIRED_SCHEMA_VERSION,
        "csv": str(csv_path),
        "csv_sha256": _sha256_file(csv_path),
        "target_col": target_col,
        "n": int(len(frame)),
        "seed": int(seed),
        "n_estimators": int(n_estimators),
        "protocol": {
            "candidates": list(CANDIDATES),
            "feature_selection": "select_features(train) (s2_/clim_/era5_/mb_ + "
                                 "elev/slope/aspect; sem cat_*)",
            "fitofisionomia_feature": "one-hot de fitofisionomia_group ajustado "
                                      "somente no treino do fold (cat_fitofisionomia_group_*)",
            "folds": "calibration_study._compute_folds (spatial 200 km/25 km buffer, "
                     "max_folds=5; LOSO por source)",
            "conformal": "residuos OOF internos do treino (KFold 2) por fold; IC90",
            "preprocess_fit_on_train_only": True,
            "target_not_used_in_test": True,
        },
        "fitofisionomia_group_counts": group_counts,
        "fold_schemes": schemes,
        "decision": decision,
        "registry_changed": False,
        "retrain_executed": False,
        "champion": False,
        "limitations": [
            "Diagnostico OOF interno (sem validacao externa G2/D-T25); nao e retreino.",
            "Proxy de fitofisionomia via fitofisionomia_group do treino (F1 treino "
            "IBGE x mapa MapBiomas ainda nao resolvido); nao usar como preditor de mapa "
            "enquanto paridade/IBGE oficial nao forem demonstradas.",
            "Mesmo protocolo/seed/folds de R-08/benchmark; nenhum registro/promocao.",
        ],
    }
    if out_json is not None:
        out_path = Path(out_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
    return report


__all__ = [
    "PAIRED_SCHEMA_VERSION",
    "CANDIDATES",
    "decide_adoption",
    "run_fitofisionomia_paired",
]
