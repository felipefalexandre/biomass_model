"""Trava de ambiente para reprodutibilidade G5 (D-T50, Passo 28).

Politica (a): o hash logico/autoritativo (record_hash + hashes de dados/
features + versoes de ambiente) e a referencia de reproducao; blobs .joblib
nao sao prometidos como byte-reproduziveis. Gera o lock a partir de
``environment_versions()`` e compara runtime vs lock (``ok|drift``).
"""

from __future__ import annotations

from typing import Any

from .reproducibility import environment_versions

ENVIRONMENT_LOCK_SCHEMA_VERSION = "environment_lock_v1"
ENVIRONMENT_LOCK_CHECK_SCHEMA_VERSION = "environment_lock_check_v1"
POLICY_DECISION = "D-T50"


def build_environment_lock(
    *, date: str = "2026-12-18", environment: dict[str, Any] | None = None,
) -> dict[str, Any]:
    env = dict(environment) if environment is not None else environment_versions()
    return {
        "schema_version": ENVIRONMENT_LOCK_SCHEMA_VERSION,
        "date": date,
        "ticket": "G5/D-T50 (Passo 28)",
        "policy": {
            "decision": POLICY_DECISION,
            "selected": "hash_logico_autoritativo_e_trava_de_ambiente",
            "blob_joblib_byte_reproducible": False,
            "note": "reproducibilidade = mesmo record_hash + mesmos hashes de "
                    "dados/features + mesmas versoes de ambiente; .joblib e "
                    "reportado como not_byte_reproducible (joblib/sklearn)",
        },
        "origin": "biomass_model.reproducibility.environment_versions()",
        "environment": env,
        "checker": "tools/check_environment_lock.py",
        "fields_compared": ["python", "platform", "packages.*"],
    }


def check_environment_lock(
    lock: dict[str, Any],
    *,
    current: dict[str, Any] | None = None,
    date: str = "2026-12-18",
) -> dict[str, Any]:
    """Compara runtime vs lock; status=ok se identico, drift com divergencias."""
    env_current = dict(current) if current is not None else environment_versions()
    env_lock = dict((lock or {}).get("environment") or {})
    divergences: list[dict[str, Any]] = []

    def _cmp(field: str, expected: Any, actual: Any) -> None:
        if expected != actual:
            divergences.append({
                "field": field, "expected": expected, "actual": actual,
            })

    _cmp("python", env_lock.get("python"), env_current.get("python"))
    _cmp("platform", env_lock.get("platform"), env_current.get("platform"))
    lock_pkgs = dict(env_lock.get("packages") or {})
    cur_pkgs = dict(env_current.get("packages") or {})
    for pkg in sorted(lock_pkgs):
        _cmp(f"packages.{pkg}", lock_pkgs.get(pkg), cur_pkgs.get(pkg))
    if not lock_pkgs:
        divergences.append({
            "field": "packages", "expected": "lock com packages",
            "actual": lock_pkgs or None,
        })
    status = "ok" if not divergences else "drift"
    return {
        "schema_version": ENVIRONMENT_LOCK_CHECK_SCHEMA_VERSION,
        "date": date,
        "ticket": "G5/D-T50 (Passo 28)",
        "status": status,
        "n_divergences": len(divergences),
        "divergences": divergences,
        "lock_schema_version": (lock or {}).get("schema_version"),
        "current_environment": env_current,
        "note": "Drift exige atualizacao do lock por decisao explicita e nova "
                "versao; nunca silenciar divergencia.",
    }


__all__ = [
    "ENVIRONMENT_LOCK_SCHEMA_VERSION",
    "ENVIRONMENT_LOCK_CHECK_SCHEMA_VERSION",
    "POLICY_DECISION",
    "build_environment_lock",
    "check_environment_lock",
]
