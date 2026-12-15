"""Benchmark diagnostico de arquiteturas (R-17) sob protocolo unico.

Candidatos (todos diagnosticos; nenhum vencedor sem G2/R-06; sem registry):
- baseline_rf: RandomForest sobre features base (referencia R-08);
- shared_biome_fito: RF compartilhado com bioma e fitofisionomia one-hot;
- hierarchical_pooling: RF global + offset de residual por bioma ( pooling
  parcial encolhido alpha=0.5, ajustado apenas no treino do fold);
- specialist_by_class: modelo por classe quando n_treino >= min_class_n,
  fallback global para classes raras;
- two_stage: classificador de estrado (biome/fitofisionomia_group) e
  regressores por estrado predito, com fallback global.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer

from .uncertainty.conformal import cross_conformal

from .calibration_study import (
    _compute_folds,
    _fit_predict_base,
    _metrics,
    _metrics_breakdown,
    select_features,
)

BENCHMARK_SCHEMA_VERSION = "architecture_benchmark_v1"
CANDIDATES = (
    "baseline_rf", "shared_biome_fito", "hierarchical_pooling",
    "specialist_by_class", "two_stage",
)


def _rf(seed: int, n_estimators: int):
    return RandomForestRegressor(
        n_estimators=int(n_estimators), min_samples_leaf=3, max_depth=12,
        random_state=int(seed), n_jobs=-1,
    )


def _one_hot(train: pd.DataFrame, test: pd.DataFrame, cols: tuple[str, ...]):
    train_parts, test_parts = [train], [test]
    for col in cols:
        if col not in train.columns:
            continue
        levels = sorted(train[col].dropna().astype(str).unique())
        tr_series = train[col].astype(str)
        te_series = test[col].astype(str)
        for level in levels:
            safe = "".join(ch if ch.isalnum() else "_" for ch in level)
            name = f"__cat_{col}_{safe}"
            train_parts.append(pd.DataFrame(
                {name: (tr_series == level).astype(float).to_numpy()},
                index=train.index,
            ))
            test_parts.append(pd.DataFrame(
                {name: (te_series == level).astype(float).to_numpy()},
                index=test.index,
            ))
    return pd.concat(train_parts, axis=1), pd.concat(test_parts, axis=1)


def _prepare_fold(frame, train_idx, test_idx, *, target_col):
    train = frame.loc[train_idx].copy()
    test = frame.loc[test_idx].copy()
    if set(test_idx.tolist()) & set(train_idx.tolist()):
        raise AssertionError("vazamento de indices no fold")
    feats = select_features(train)
    Xtr = train[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = test[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    imp = SimpleImputer(strategy="median")
    Xtr = imp.fit_transform(Xtr)
    Xte = imp.transform(Xte)
    ytr = pd.to_numeric(train[target_col], errors="coerce").to_numpy(float)
    yte = pd.to_numeric(test[target_col], errors="coerce").to_numpy(float)
    return train, test, Xtr, Xte, ytr, yte, feats


def _predict_candidate(
    candidate: str, train: pd.DataFrame, test: pd.DataFrame,
    Xtr: np.ndarray, Xte: np.ndarray, ytr: np.ndarray, *,
    seed: int, n_estimators: int, min_class_n: int = 10,
) -> np.ndarray:
    if candidate == "baseline_rf":
        return _fit_predict_base(
            Xtr, ytr, Xte, mode_y="raw", weighting="none",
            seed=seed, n_estimators=n_estimators,
        )
    if candidate == "shared_biome_fito":
        tr, te = _one_hot(train, test, ("biome", "fitofisionomia_group"))
        cols_tr = [c for c in tr.columns if c not in train.columns]
        cols_te = [c for c in te.columns if c not in test.columns]
        A = np.hstack([Xtr, tr[cols_tr].to_numpy(float)])
        B = np.hstack([Xte, te[cols_te].to_numpy(float)])
        model = _rf(seed, n_estimators)
        model.fit(A, ytr)
        return model.predict(B)
    if candidate == "hierarchical_pooling":
        base_pred_tr = _fit_predict_base(
            Xtr, ytr, Xtr, mode_y="raw", weighting="none",
            seed=seed, n_estimators=n_estimators,
        )
        base_pred_te = _fit_predict_base(
            Xtr, ytr, Xte, mode_y="raw", weighting="none",
            seed=seed, n_estimators=n_estimators,
        )
        residuals = ytr - base_pred_tr
        offsets = {}
        if "biome" in train.columns:
            for biome in sorted(train["biome"].dropna().astype(str).unique()):
                mask = train["biome"].astype(str).to_numpy() == biome
                offsets[biome] = 0.5 * float(residuals[mask].mean()) if mask.any() else 0.0
        if "biome" in test.columns:
            adj = np.array([
                offsets.get(str(b), 0.0) for b in test["biome"].astype(str)
            ])
        else:
            adj = np.zeros(len(test))
        return base_pred_te + adj
    if candidate == "specialist_by_class":
        global_pred = _fit_predict_base(
            Xtr, ytr, Xte, mode_y="raw", weighting="none",
            seed=seed, n_estimators=n_estimators,
        )
        pred = global_pred.copy()
        if "mapbiomas_class" in train.columns and "mapbiomas_class" in test.columns:
            tr_cls = pd.to_numeric(train["mapbiomas_class"], errors="coerce").to_numpy()
            te_cls = pd.to_numeric(test["mapbiomas_class"], errors="coerce").to_numpy()
            for cls in sorted(pd.Series(tr_cls).dropna().unique()):
                mask_tr = tr_cls == cls
                if int(mask_tr.sum()) < int(min_class_n):
                    continue
                model = _rf(seed, n_estimators)
                model.fit(Xtr[mask_tr], ytr[mask_tr])
                mask_te = te_cls == cls
                if mask_te.any():
                    pred[mask_te] = model.predict(Xte[mask_te])
        return pred
    if candidate == "two_stage":
        stratum_col = ("biome" if "biome" in train.columns
                       else ("fitofisionomia_group"
                             if "fitofisionomia_group" in train.columns else None))
        if stratum_col is None:
            return _fit_predict_base(
                Xtr, ytr, Xte, mode_y="raw", weighting="none",
                seed=seed, n_estimators=n_estimators,
            )
        strata = train[stratum_col].astype(str).to_numpy()
        clf = RandomForestClassifier(
            n_estimators=max(10, n_estimators // 2), max_depth=8,
            random_state=seed, n_jobs=-1,
        )
        clf.fit(Xtr, strata)
        pred_group = clf.predict(Xte)
        global_pred = _fit_predict_base(
            Xtr, ytr, Xte, mode_y="raw", weighting="none",
            seed=seed, n_estimators=n_estimators,
        )
        out = global_pred.copy()
        for group in sorted(set(strata)):
            mask_tr = strata == group
            mask_pred = pred_group == group
            if int(mask_tr.sum()) < 3 or not mask_pred.any():
                continue
            model = _rf(seed, n_estimators)
            model.fit(Xtr[mask_tr], ytr[mask_tr])
            out[mask_pred] = model.predict(Xte[mask_pred])
        return out
    raise KeyError(f"candidato desconhecido: {candidate}")


def _evaluate_candidate(
    frame: pd.DataFrame, folds: list[dict[str, Any]], *, target_col: str,
    candidate: str, seed: int, n_estimators: int, min_class_n: int = 10,
) -> dict[str, Any]:
    oof = np.full(len(frame), np.nan)
    fold_id = np.full(len(frame), -1)
    fold_rows = []
    for fi, fold in enumerate(folds):
        train, test, Xtr, Xte, ytr, yte, feats = _prepare_fold(
            frame, np.asarray(fold["train_idx"]), np.asarray(fold["test_idx"]),
            target_col=target_col,
        )
        pred = _predict_candidate(
            candidate, train, test, Xtr, Xte, ytr, seed=seed,
            n_estimators=n_estimators, min_class_n=min_class_n,
        )
        oof[test.index] = pred
        fold_id[test.index] = fi
        m = _metrics(yte, pred)
        fold_rows.append({"fold": fi, "n_train": int(len(train)),
                          "n_test": int(len(test)), **m})
    out = frame.copy()
    out["pred"] = oof
    out["fold"] = fold_id
    out["lo"] = np.nan
    out["hi"] = np.nan
    out, conformal_summary = cross_conformal(
        out, target_col=target_col, pred_col="pred", fold_col="fold",
        coverage=0.90,
    )
    breakdown = _metrics_breakdown(out, target_col=target_col)
    breakdown["conformal_cross"] = conformal_summary["overall"]
    by_group = []
    for col in ("biome", "fitofisionomia_group"):
        if col not in out.columns:
            continue
        values = out[col].astype(str)
        for value in sorted(values.unique()):
            mask = (values == value).to_numpy()
            sub = _metrics(out.loc[mask, target_col], out.loc[mask, "pred"])
            sub.update({"group_col": col, "group": value,
                        "metrics_status": "ok" if mask.sum() >= 3 else
                        "not_reported_n_lt_3"})
            by_group.append(sub)
    breakdown["by_group"] = by_group
    breakdown["by_fold"] = fold_rows
    breakdown["oof_coverage"] = float(np.isfinite(oof).mean())
    breakdown["n_features"] = int(len(select_features(frame)))
    return breakdown


def run_architecture_benchmark(
    csv_path: str | Path,
    *,
    out_json: str | Path | None = None,
    target_col: str = "agb_total_mg_ha",
    seed: int = 42,
    n_estimators: int = 60,
    candidates: tuple[str, ...] = CANDIDATES,
    fold_schemes: tuple[str, ...] = ("spatial", "loso"),
) -> dict[str, Any]:
    frame = pd.read_csv(csv_path).reset_index(drop=True)
    frame = frame[np.isfinite(pd.to_numeric(frame[target_col], errors="coerce"))].reset_index(drop=True)
    schemes = {}
    for scheme in fold_schemes:
        if scheme == "loso" and "source" not in frame.columns:
            continue
        folds = _compute_folds(frame, fold_scheme=scheme)
        schemes[scheme] = {
            "n_folds": len(folds),
            "candidates": {
                cand: _evaluate_candidate(
                    frame, folds, target_col=target_col, candidate=cand,
                    seed=seed, n_estimators=n_estimators,
                )
                for cand in candidates
            },
        }
    report = {
        "schema_version": BENCHMARK_SCHEMA_VERSION,
        "csv": str(csv_path),
        "target_col": target_col,
        "n": int(len(frame)),
        "seed": int(seed),
        "n_estimators": int(n_estimators),
        "candidates": list(candidates),
        "candidate_versions": {c: f"{c}_v1" for c in candidates},
        "fold_schemes": schemes,
        "winner": None,
        "decision": (
            "nenhum vencedor declarado: benchmark diagnostico sob protocolo "
            "unico; promocao/retreino dependem de G2/R-06 e D-T7; registry "
            "nao alterado"
        ),
        "registry_changed": False,
        "limitations": [
            "OOF interno (espacial/LOSO) sem validacao externa independente.",
            "Candidatos sao diagnosticos versionados; nenhum champion/promocao.",
            "Custo computacional nao e metrica de selecao neste relatorio.",
        ],
    }
    if out_json is not None:
        Path(out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(out_json).write_text(
            json.dumps(report, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
    return report


__all__ = [
    "BENCHMARK_SCHEMA_VERSION",
    "CANDIDATES",
    "run_architecture_benchmark",
]
