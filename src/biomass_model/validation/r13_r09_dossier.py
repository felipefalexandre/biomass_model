"""Dossie de aceite R-13/R-09 (D-T49, Passo 26).

Monta um artefato versionado que, quando houver dados reais, coleta:
- saida do ``g2_acceptance_runner_v1`` (closed + real_data_confirmed=true);
- metricas R-09 (cobertura IC90 85-95% por bioma/estrato com n/largura,
  cv_plus/grouped_conformal, sitios independentes, sem I08);
- validacao R-13 do Produto C (estoque/IC em sitios independentes,
  Sigma densidade x area conferindo, componentes D-T10, n>=30, sem I08);
- ``d_t7_acceptance_v1`` opcional.

Sem dados reais o status e ``blocked_without_real_data`` e nenhum numero de
aceitacao e produzido. Nada e assinado/promovido. Fixture completa permite
``ready_for_signoff`` (apenas pronto para assinatura do dono).
"""

from __future__ import annotations

import math
from typing import Any

DOSSIER_SCHEMA_VERSION = "r13_r09_dossier_v1"
REQUIRED_STRATA = ("Amazônia", "Cerrado")
MIN_INDEPENDENT_PLOTS = 30
COVERAGE_RANGE = (0.85, 0.95)
VALID_METHODS = {"cv_plus", "grouped_conformal"}


def _finite(value: Any) -> bool:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return False
    return bool(math.isfinite(out))


def _validate_g2(g2_runner: dict[str, Any] | None) -> tuple[bool, list[str], dict]:
    g2 = dict(g2_runner or {})
    checks = dict(g2.get("checks") or {})
    pending: list[str] = []
    closed = (
        g2.get("status") == "closed"
        and g2.get("g2_closed") is True
        and checks.get("real_data_confirmed") is True
        and checks.get("temporal_evaluated") is True
        and bool(g2.get("by_stratum"))
    )
    if not closed:
        pending.append("g2_final_closed_real_data")
    if g2.get("status") != "closed" or g2.get("g2_closed") is not True:
        pending.append("g2_closed_false")
    if checks.get("real_data_confirmed") is not True:
        pending.append("g2_real_data_not_confirmed")
    if checks.get("temporal_evaluated") is not True:
        pending.append("g2_temporal_not_evaluated")
    by_stratum = dict(g2.get("by_stratum") or {})
    for stratum in REQUIRED_STRATA:
        info = dict(by_stratum.get(stratum) or {})
        if int(info.get("n_eligible") or 0) < MIN_INDEPENDENT_PLOTS:
            pending.append(f"g2_stratum_{stratum}_lt_{MIN_INDEPENDENT_PLOTS}")
    if g2.get("failures"):
        pending.append("g2_has_failures")
    return closed, sorted(set(pending)), g2


def _validate_r09(r09_metrics: dict[str, Any] | None) -> tuple[bool, list[str]]:
    pending: list[str] = []
    if not isinstance(r09_metrics, dict):
        return False, ["r09_metrics_missing"]
    if r09_metrics.get("independent_sites") is not True:
        pending.append("r09_independent_sites_not_confirmed")
    if r09_metrics.get("holdout_i08_excluded") is not True:
        pending.append("r09_holdout_i08_excluded_not_confirmed")
    methods = set(str(m) for m in (r09_metrics.get("methods") or []))
    if not methods or not methods <= VALID_METHODS:
        pending.append("r09_methods_not_cv_plus_or_grouped_conformal")
    by_stratum = r09_metrics.get("by_stratum")
    if not isinstance(by_stratum, dict):
        pending.append("r09_by_stratum_missing")
        return False, sorted(set(pending))
    for stratum in REQUIRED_STRATA:
        if stratum not in by_stratum:
            pending.append(f"r09_stratum_{stratum}_missing")
            continue
        info = by_stratum.get(stratum)
        if not isinstance(info, dict):
            pending.append(f"r09_stratum_{stratum}_invalid")
            continue
        if int(info.get("n") or 0) < MIN_INDEPENDENT_PLOTS:
            pending.append(f"r09_stratum_{stratum}_n_lt_{MIN_INDEPENDENT_PLOTS}")
        coverage = info.get("coverage_ic90")
        if not _finite(coverage) or not (
            COVERAGE_RANGE[0] <= float(coverage) <= COVERAGE_RANGE[1]
        ):
            pending.append(f"r09_stratum_{stratum}_coverage_out_of_85_95")
        if not _finite(info.get("width_mean")) or float(info.get("width_mean")) <= 0:
            pending.append(f"r09_stratum_{stratum}_width_missing")
        method = str(info.get("method") or "")
        if method not in VALID_METHODS:
            pending.append(f"r09_stratum_{stratum}_method_invalid")
    return len(pending) == 0, sorted(set(pending))


def _validate_r13(r13_product: dict[str, Any] | None) -> tuple[bool, list[str]]:
    pending: list[str] = []
    if not isinstance(r13_product, dict):
        return False, ["r13_product_validation_missing"]
    if int(r13_product.get("n_independent_plots") or 0) < MIN_INDEPENDENT_PLOTS:
        pending.append(f"r13_n_independent_plots_lt_{MIN_INDEPENDENT_PLOTS}")
    if r13_product.get("independent_sites") is not True:
        pending.append("r13_independent_sites_not_confirmed")
    if r13_product.get("holdout_i08_excluded") is not True:
        pending.append("r13_holdout_i08_excluded_not_confirmed")
    if r13_product.get("stock_sum_check_matches") is not True:
        pending.append("r13_stock_sum_check_not_matched")
    if not _finite(r13_product.get("stock_total_mg")):
        pending.append("r13_stock_total_missing")
    ci90 = r13_product.get("ic90_total_mg")
    ci_ok = (
        isinstance(ci90, (list, tuple)) and len(ci90) == 2
        and _finite(ci90[0]) and _finite(ci90[1])
        and float(ci90[0]) <= float(ci90[1])
    )
    if not ci_ok:
        pending.append("r13_ic90_total_invalid")
    components = r13_product.get("components_d_t10")
    if not isinstance(components, dict) or not components:
        pending.append("r13_components_d_t10_missing")
    else:
        used = components.get("used")
        excluded = components.get("excluded")
        if not isinstance(used, (list, tuple)) or len(used) == 0:
            pending.append("r13_components_d_t10_used_missing")
        if not isinstance(excluded, (list, tuple)):
            pending.append("r13_components_d_t10_excluded_missing")
        if components.get("declared") is not True:
            pending.append("r13_components_d_t10_not_declared")
    return len(pending) == 0, sorted(set(pending))


def build_r13_r09_dossier(
    *,
    g2_runner: dict[str, Any] | None,
    r09_metrics: dict[str, Any] | None = None,
    r13_product: dict[str, Any] | None = None,
    d_t7_acceptance: dict[str, Any] | None = None,
    source_hashes: dict[str, Any] | None = None,
    date: str = "2026-12-18",
) -> dict[str, Any]:
    """Gera o dossie bloqueado/sem aceite (D-T49); nao assina nada."""
    g2_ready, pending_g2, g2 = _validate_g2(g2_runner)
    r09_ok, pending_r09 = _validate_r09(r09_metrics)
    r13_ok, pending_r13 = _validate_r13(r13_product)
    pending = sorted(set(pending_g2 + pending_r09 + pending_r13))
    if not g2_ready:
        status = "blocked_without_real_data"
    elif pending:
        status = "pending_requirements"
    else:
        status = "ready_for_signoff"
    ready = status == "ready_for_signoff"
    d7 = None
    if isinstance(d_t7_acceptance, dict):
        d7 = {
            "provided": True,
            "schema_version": d_t7_acceptance.get("schema_version"),
            "signed_by": d_t7_acceptance.get("signed_by"),
            "signed_at": d_t7_acceptance.get("signed_at"),
            "note": "opcional; o dossie nao assina nem decide",
        }
    return {
        "schema_version": DOSSIER_SCHEMA_VERSION,
        "date": date,
        "ticket": "R-13/R-09/D-T49 (Passo 26)",
        "status": status,
        "ready_for_signoff": ready,
        "signed": False,
        "acceptance_decision_taken": False,
        "no_acceptance_number_produced": True,
        "d_t17_active": True,
        "inputs": dict(source_hashes or {}),
        "pending_fields": pending,
        "checks": {
            "g2_ready": g2_ready,
            "r09_ready": r09_ok,
            "r13_ready": r13_ok,
            "d_t7_acceptance_provided": bool(d7),
            "acceptance_metrics_complete": bool(r09_ok and r13_ok),
        },
        "g2": {
            "status": g2.get("status"),
            "g2_closed": bool(g2.get("g2_closed")),
            "real_data_confirmed": bool(
                (g2.get("checks") or {}).get("real_data_confirmed")
            ),
            "temporal_evaluated": bool(
                (g2.get("checks") or {}).get("temporal_evaluated")
            ),
            "n_eligible": int(g2.get("n_eligible") or 0),
            "by_stratum": dict(g2.get("by_stratum") or {}),
            "failures": list(g2.get("failures") or []),
        },
        "r09": {
            "ready": r09_ok,
            "criterion": "cobertura IC90 85-95% por bioma/estrato em sitios "
                         "independentes com n/largura; cv_plus/grouped_conformal",
            "provided": isinstance(r09_metrics, dict),
            "metrics": r09_metrics if r09_ok else None,
            "pending": pending_r09,
        },
        "r13": {
            "ready": r13_ok,
            "criterion": "estoque/IC do Produto C em sitios independentes "
                         "(Sigma densidade x area conferindo; componentes D-T10; "
                         "n>=30; sem I08)",
            "provided": isinstance(r13_product, dict),
            "product_validation": r13_product if r13_ok else None,
            "pending": pending_r13,
        },
        "d_t7_acceptance_optional": d7,
        "gates": {
            "retrain_allowed": False,
            "promotion_possible": False,
            "r17_reevaluation_allowed": bool(g2_ready),
            "note": "retreino/promocao exigem G2 final + aceite R-13/R-09 + "
                    "decisao do dono d_t7_acceptance_v1 (marcos M1-M4); "
                    "R-17 reavaliacao so apos M2 (G2 final); D-T17 ativo",
        },
        "note": "Dossie de aceite D-T49: sem dados reais permanece "
                "blocked_without_real_data; nenhum numero de aceitacao e "
                "produzido; nada e assinado; fixture completa apenas fica "
                "ready_for_signoff para decisao do dono.",
    }


__all__ = [
    "DOSSIER_SCHEMA_VERSION",
    "MIN_INDEPENDENT_PLOTS",
    "COVERAGE_RANGE",
    "build_r13_r09_dossier",
]
