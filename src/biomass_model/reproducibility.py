"""Registro de reprodutibilidade de treino (R-14): hashes, ambiente, seed, commit."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable

from .feature_catalog import feature_columns_hash

PACKAGES = ("numpy", "pandas", "scikit-learn", "rasterio", "scipy", "joblib")


def _sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def environment_versions() -> dict[str, Any]:
    versions: dict[str, str | None] = {}
    for package in PACKAGES:
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": versions,
    }


def git_commit() -> str | None:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10, check=False,
        )
        if completed.returncode == 0:
            return completed.stdout.strip() or None
    except Exception:  # noqa: BLE001
        pass
    return None


def reproducibility_record(
    csv_path: str | Path,
    features: Iterable[str],
    *,
    seed: int,
    command: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Registro deterministico para metrics/registry (R-14)."""
    names = list(features)
    record: dict[str, Any] = {
        "schema_version": "reproducibility_v1",
        "data_sha256": _sha256_file(csv_path),
        "features_sha256": feature_columns_hash(names),
        "n_features": len(names),
        "seed": int(seed),
        "commit": git_commit(),
        "command": str(command),
        "environment": environment_versions(),
    }
    if extra:
        record.update(extra)
    return record


def record_hash(record: dict[str, Any]) -> str:
    """Hash canonico do registro (para comparar reproducoes)."""
    payload = json.dumps(
        record, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


__all__ = [
    "environment_versions",
    "git_commit",
    "record_hash",
    "reproducibility_record",
]
