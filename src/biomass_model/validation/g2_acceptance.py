"""G2 acceptance runner (``g2_acceptance_runner_v1``, D-T33).

Valida D-T25 a partir de observações candidatas + ``ceos-check`` + relatório
LOSO. Saída ``status=closed|blocked`` com falhas por fonte/estrato. **Nunca**
retorna ``g2_closed=True`` sem ``real_data_confirmed=True`` explícito; o
conjunto atual (sem flag) é dry-run/blocked. Não promove modelo nem altera
registry.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

G2_ACCEPTANCE_SCHEMA_VERSION = "g2_acceptance_runner_v1"
HOULDOUT_I08_SOURCES = {"MARACA_PPBIO", "MARACA_CENSO_ARVORE", "I08"}


def _as_bool(value: Any) -> bool:
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if value is None:
        return False
    try:
        if pd.isna(value):
            return False
    except (TypeError, ValueError):
        pass
    text = str(value).strip().lower()
    return text in {"true", "1", "yes", "sim", "y"}


def _finite_positive(value: Any) -> bool:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return False
    return bool(np.isfinite(out) and out > 0)


def _loso_failures(loso_report: dict[str, Any] | None) -> list[str]:
    failures: list[str] = []
    if not isinstance(loso_report, dict) or not loso_report:
        return ["loso_missing"]
    if loso_report.get("schema_version") not in (None, "loso_eval_v1"):
        failures.append("loso_schema_version_unexpected")
    n_oof = loso_report.get("n_oof")
    if n_oof is None or int(n_oof) <= 0:
        failures.append("loso_n_oof_missing")
    coverage = loso_report.get("oof_coverage")
    if coverage is None or not np.isfinite(float(coverage)) or float(coverage) <= 0:
        failures.append("loso_oof_coverage_missing")
    overall = loso_report.get("overall")
    if not isinstance(overall, dict) or int(overall.get("n") or 0) <= 0:
        failures.append("loso_overall_missing")
    by_source = loso_report.get("by_source")
    if not isinstance(by_source, dict) or len(by_source) == 0:
        failures.append("loso_by_source_missing")
    folds = loso_report.get("folds")
    if not isinstance(folds, list) or len(folds) == 0:
        failures.append("loso_folds_missing")
    else:
        for i, fold in enumerate(folds):
            if not isinstance(fold, dict):
                failures.append(f"loso_fold_{i}_invalid")
                continue
            train_sources = set(map(str, fold.get("train_sources") or []))
            test_sources = set(map(str, fold.get("test_sources") or []))
            held = fold.get("held_out_source")
            if held is not None and str(held) in train_sources:
                failures.append(f"loso_fold_{i}_heldout_in_train")
            if train_sources and test_sources and train_sources & test_sources:
                failures.append(f"loso_fold_{i}_source_overlap")
            if int(fold.get("n_test") or 0) <= 0:
                failures.append(f"loso_fold_{i}_n_test_missing")
    leakage = loso_report.get("leakage_checks")
    if not isinstance(leakage, dict):
        failures.append("loso_leakage_checks_missing")
    else:
        if leakage.get("sources_disjoint") is not True:
            failures.append("loso_leakage_sources_not_disjoint")
        if leakage.get("preprocess_fit_on_train_only") is not True:
            failures.append("loso_preprocess_not_train_only")
    return failures


def evaluate_g2_acceptance(
    observations: pd.DataFrame,
    ceos_check: pd.DataFrame,
    loso_report: dict[str, Any] | None,
    *,
    required_strata: tuple[str, ...] = ("Amazônia", "Cerrado"),
    stratum_col: str = "biome",
    min_per_stratum: int = 30,
    min_year: int = 2018,
    min_area_ha: float = 0.25,
    max_coord_accuracy_m: float = 30.0,
    min_coord_decimals: int = 4,
    real_data_confirmed: bool = False,
) -> dict[str, Any]:
    """Aplica D-T25 e devolve status closed|blocked com falhas por fonte."""
    if not isinstance(observations, pd.DataFrame):
        raise ValueError("observations deve ser DataFrame")
    required = ["plot_id", "source", stratum_col, "independent",
                "used_in_fit", "support_area_ha"]
    if "year" not in observations.columns and "reference_date" not in observations.columns:
        required.append("year")
    missing = [c for c in required if c not in observations.columns]
    if missing:
        raise ValueError(f"g2_acceptance sem colunas: {missing}")
    if not isinstance(ceos_check, pd.DataFrame) or "plot_id" not in ceos_check.columns:
        raise ValueError("ceos_check deve ser DataFrame com plot_id")

    obs = observations.copy().reset_index(drop=True)
    if "year" not in obs.columns:
        obs["year"] = pd.to_datetime(
            obs["reference_date"], errors="coerce"
        ).dt.year
    for col in (
        "location_accuracy_m", "coord_decimals", "has_height",
        "has_wood_density", "tree_reproducible", "is_holdout_i08",
    ):
        if col not in obs.columns:
            obs[col] = np.nan if col in {"location_accuracy_m", "coord_decimals"} else False

    ceos = ceos_check.drop_duplicates("plot_id").set_index("plot_id")
    rows: list[dict[str, Any]] = []
    all_temporal = True
    any_holdout = False
    for _, row in obs.iterrows():
        plot_id = str(row["plot_id"])
        source = str(row["source"])
        reasons: list[str] = []
        if _as_bool(row.get("is_holdout_i08")) or source.upper() in HOULDOUT_I08_SOURCES:
            reasons.append("holdout_i08")
            any_holdout = True
        year = row.get("year")
        try:
            year_ok = np.isfinite(float(year)) and int(float(year)) >= int(min_year)
        except (TypeError, ValueError):
            year_ok = False
        if not year_ok:
            reasons.append("period_pre_min_year")
        if not _as_bool(row.get("independent")) or _as_bool(row.get("used_in_fit")):
            reasons.append("used_in_fit_or_not_independent")
        area = row.get("support_area_ha")
        if not _finite_positive(area) or float(area) < float(min_area_ha):
            reasons.append("area_lt_min")
        accuracy = row.get("location_accuracy_m")
        decimals = row.get("coord_decimals")
        acc_ok = False
        dec_ok = False
        try:
            acc_ok = np.isfinite(float(accuracy)) and float(accuracy) <= float(max_coord_accuracy_m)
        except (TypeError, ValueError):
            acc_ok = False
        try:
            dec_ok = np.isfinite(float(decimals)) and float(decimals) >= int(min_coord_decimals)
        except (TypeError, ValueError):
            dec_ok = False
        if not (acc_ok or dec_ok):
            reasons.append("coords_missing_or_coarse")
        has_h = _as_bool(row.get("has_height"))
        has_wd = _as_bool(row.get("has_wood_density"))
        tree_rep = _as_bool(row.get("tree_reproducible"))
        if not (tree_rep or (has_h and has_wd)):
            reasons.append("height_wd_missing")

        if plot_id not in ceos.index:
            reasons.append("ceos_missing")
            all_temporal = False
        else:
            crow = ceos.loc[plot_id]
            if isinstance(crow, pd.DataFrame):
                crow = crow.iloc[0]
            temporal_checked = _as_bool(crow.get("temporal_checked"))
            map_year = crow.get("map_year")
            map_year_ok = False
            try:
                map_year_ok = map_year is not None and np.isfinite(float(map_year))
            except (TypeError, ValueError):
                map_year_ok = False
            criterion_temporal = _as_bool(crow.get("criterion_temporal"))
            if not (temporal_checked and map_year_ok and criterion_temporal):
                reasons.append("temporal_not_evaluated")
                all_temporal = False
            level = str(crow.get("ceos_level", "")).strip().lower()
            if level == "fail":
                reasons.append("ceos_fail")
            for criterion in (
                "criterion_metadata", "criterion_allometry",
                "criterion_definition", "criterion_area", "criterion_coords",
            ):
                if criterion in crow.index and not _as_bool(crow.get(criterion)):
                    reasons.append(f"ceos_{criterion}")
        rows.append({
            "plot_id": plot_id,
            "source": source,
            "stratum": str(row[stratum_col]),
            "eligible": len(reasons) == 0,
            "reasons": reasons,
        })

    detail = pd.DataFrame(rows)
    failures: list[str] = []
    if not all_temporal:
        failures.append("temporal_not_evaluated")
    if any_holdout:
        failures.append("holdout_i08_present")
    loso_failures = _loso_failures(loso_report)
    failures.extend(loso_failures)
    loso_ok = len(loso_failures) == 0

    strata = list(required_strata)
    for value in sorted(detail["stratum"].dropna().astype(str).unique()):
        if value not in strata:
            strata.append(value)
    by_stratum: dict[str, Any] = {}
    counts: dict[str, int] = {}
    for stratum in strata:
        sub = detail[detail["stratum"].astype(str) == str(stratum)]
        n_total = int(len(sub))
        n_eligible = int(sub["eligible"].sum()) if n_total else 0
        counts[str(stratum)] = n_eligible
        by_stratum[str(stratum)] = {
            "n_total": n_total,
            "n_eligible": n_eligible,
            "n_missing": int(max(0, int(min_per_stratum) - n_eligible)),
            "required": int(min_per_stratum),
        }
        if str(stratum) in required_strata and n_eligible < int(min_per_stratum):
            failures.append(
                f"stratum_{stratum}_count_{n_eligible}_lt_{min_per_stratum}"
            )

    failures_by_source: dict[str, Any] = {}
    for source in sorted(detail["source"].astype(str).unique()):
        sub = detail[detail["source"].astype(str) == source]
        reasons_count: dict[str, int] = {}
        for reasons in sub["reasons"]:
            for reason in reasons:
                reasons_count[reason] = reasons_count.get(reason, 0) + 1
        failures_by_source[source] = {
            "n_total": int(len(sub)),
            "n_eligible": int(sub["eligible"].sum()),
            "reasons": reasons_count,
        }

    eligible_total = int(detail["eligible"].sum()) if len(detail) else 0
    criteria_ok = len(failures) == 0
    if criteria_ok and not real_data_confirmed:
        failures.append("real_data_not_confirmed")
        criteria_ok = False
    status = "closed" if criteria_ok else "blocked"
    return {
        "schema_version": G2_ACCEPTANCE_SCHEMA_VERSION,
        "status": status,
        "g2_closed": bool(status == "closed"),
        "promotion_eligible": False,
        "registry_changed": False,
        "champion": False,
        "n_observations": int(len(obs)),
        "n_eligible": eligible_total,
        "required_per_stratum": int(min_per_stratum),
        "min_year": int(min_year),
        "min_area_ha": float(min_area_ha),
        "max_coord_accuracy_m": float(max_coord_accuracy_m),
        "min_coord_decimals": int(min_coord_decimals),
        "by_stratum": by_stratum,
        "eligible_counts": counts,
        "failures": failures,
        "failures_by_source": failures_by_source,
        "checks": {
            "temporal_evaluated": bool(all_temporal),
            "holdout_i08_excluded": not any_holdout,
            "loso_ok": bool(loso_ok),
            "real_data_confirmed": bool(real_data_confirmed),
            "criteria_met": bool(len(failures) == 0),
        },
        "note": (
            "D-T33: runner valida D-T25; closed exige real_data_confirmed=true e "
            "todos os criterios; nunca fecha sem dados reais; nao promove modelo"
        ),
    }


__all__ = [
    "G2_ACCEPTANCE_SCHEMA_VERSION",
    "HOULDOUT_I08_SOURCES",
    "evaluate_g2_acceptance",
]
