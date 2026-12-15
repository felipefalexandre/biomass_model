"""Exportacao versionada do alvo canonico ready_r04_v2 (D-T6 / R-04).

Le o `ready.csv` legado (AGB lenhosa), harmoniza para AGB total, marca
`agb_target_definition` por linha (`total_v1`/`woody_fallback`), exclui linhas
`woody_fallback` (listadas no manifesto), calcula plausibilidade com motivo e
grava CSV + manifesto deterministicos. Nunca sobrescreve `ready.csv` nem
`features_ready.csv`; os CSVs historicos dos bundles permanecem congelados.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .agb_total import harmonize_frame, plausibility_qa

TARGET_VERSION = "agb_target_v1"
MANIFEST_SCHEMA_VERSION = "ready_r04_v2_manifest_v1"
PROTECTED_NAMES = {"ready.csv", "features_ready.csv"}


def _sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect_historical_csv_inventory(root: str | Path) -> list[dict[str, Any]]:
    """Inventario read-only dos CSVs consumidos por bundles (escopo docs/136)."""
    import warnings

    import joblib

    warnings.filterwarnings("ignore")
    by_csv: dict[str, dict[str, Any]] = {}
    for bundle_path in sorted(Path(root).rglob("*.joblib")):
        bundle = joblib.load(bundle_path)
        if not isinstance(bundle, dict):
            continue
        csv = (bundle.get("metadata") or {}).get("csv")
        if not csv:
            continue
        key = str(Path(csv))
        entry = by_csv.setdefault(key, {
            "csv": key.replace("\\", "/"),
            "exists": Path(csv).exists(),
            "sha256": _sha256(csv) if Path(csv).exists() else None,
            "n_rows": (int(len(pd.read_csv(csv))) if Path(csv).exists() else None),
            "targets": set(),
            "bundles": [],
        })
        entry["targets"].add(str(bundle.get("target")))
        entry["bundles"].append(str(bundle_path).replace("\\", "/"))
    out = []
    for entry in sorted(by_csv.values(), key=lambda item: item["csv"]):
        item = dict(entry)
        item["targets"] = sorted(entry["targets"])
        item["n_bundles"] = len(item["bundles"])
        item["status"] = "frozen_historical_no_overwrite"
        out.append(item)
    return out


def build_ready_r04_v2(
    ready_csv: str | Path,
    output_csv: str | Path,
    manifest_path: str | Path,
    *,
    features_csv: str | Path | None = None,
    historical_csvs: list[dict[str, Any]] | None = None,
    generated_at: str | None = None,
    min_plausibility_mg_ha: float = 0.1,
    max_plausibility_mg_ha: float = 500.0,
    export_version: str = "ready_r04_v2",
    class_layer_csv: str | Path | None = None,
    extra_manifest: dict[str, Any] | None = None,
    forbidden_output_names: set[str] | None = None,
) -> dict[str, Any]:
    """Gera ready_r04_v2.csv + manifesto reprodutivel (sem sobrescrever legado)."""
    ready_path = Path(ready_csv)
    output_path = Path(output_csv)
    manifest_out = Path(manifest_path)
    protected = set(PROTECTED_NAMES) | set(forbidden_output_names or ())
    if export_version == "ready_r04_v3":
        protected = protected | {"ready_r04_v2.csv", "ready_r04_v2.manifest.json"}
    if output_path.name in protected:
        raise ValueError(f"nunca sobrescrever {output_path.name}")
    if manifest_out.name in protected:
        raise ValueError(f"nunca sobrescrever {manifest_out.name}")
    if output_path.resolve() == ready_path.resolve():
        raise ValueError("output_csv nao pode ser o ready.csv de origem")
    if features_csv is not None:
        feat_path = Path(features_csv)
        if feat_path.exists():
            if output_path.resolve() == feat_path.resolve():
                raise ValueError("output_csv nao pode ser features_ready.csv")
        else:
            raise FileNotFoundError(f"features_csv ausente: {feat_path}")
    else:
        feat_path = None

    frame = pd.read_csv(ready_path)
    if "agb_mg_ha" not in frame.columns:
        raise ValueError("ready.csv sem coluna agb_mg_ha (AGB lenhosa)")
    class_provenance = None
    if class_layer_csv is not None:
        layer_path = Path(class_layer_csv)
        if not layer_path.exists():
            raise FileNotFoundError(f"class_layer_csv ausente: {layer_path}")
        layer = pd.read_csv(layer_path)
        if not {"observation_id", "mapbiomas_class"}.issubset(layer.columns):
            raise ValueError("class_layer_csv exige observation_id e mapbiomas_class")
        if "mapbiomas_class" not in frame.columns:
            frame["mapbiomas_class"] = np.nan
        before_missing = int(frame["mapbiomas_class"].isna().sum())
        lookup = (layer.drop_duplicates("observation_id")
                  .set_index("observation_id")["mapbiomas_class"])
        if "observation_id" in frame.columns:
            fill = frame["observation_id"].astype(str).map(
                lookup.rename(index=str)
            )
            recovered_mask = frame["mapbiomas_class"].isna() & fill.notna()
            frame.loc[recovered_mask, "mapbiomas_class"] = fill[recovered_mask]
            recovered = int(recovered_mask.sum())
        else:
            recovered = 0
        class_provenance = {
            "path": str(layer_path),
            "sha256": _sha256(layer_path),
            "rows": int(len(layer)),
            "missing_before": before_missing,
            "missing_after": int(frame["mapbiomas_class"].isna().sum()),
            "recovered": recovered,
        }
    if "mapbiomas_class" not in frame.columns:
        frame["mapbiomas_class"] = np.nan
    frame = harmonize_frame(
        frame, class_col="mapbiomas_class", woody_col="agb_mg_ha",
    )
    total = pd.to_numeric(frame["agb_total_mg_ha"], errors="coerce")
    class_values = pd.to_numeric(frame["mapbiomas_class"], errors="coerce")
    total_ok = np.isfinite(total.to_numpy(dtype="float64"))
    reason = np.where(
        total_ok, "",
        np.where(class_values.isna().to_numpy(), "mapbiomas_class_missing",
                 "unknown_class"),
    )
    definition = np.where(total_ok, "total_v1", "woody_fallback")
    frame["agb_target_definition"] = definition
    frame["agb_fallback_reason"] = reason

    identity_col = next(
        (c for c in ("observation_id", "site", "ua") if c in frame.columns),
        None,
    )
    fallback_index = np.nonzero(~total_ok)[0]
    excluded = []
    for position in fallback_index:
        record: dict[str, Any] = {
            "row_index": int(position),
            "reason": str(reason[position]),
            "agb_woody_mg_ha": (
                float(frame["agb_mg_ha"].iloc[position])
                if pd.notna(frame["agb_mg_ha"].iloc[position]) else None
            ),
        }
        if identity_col is not None:
            record["id"] = str(frame[identity_col].iloc[position])
            record["id_column"] = identity_col
        excluded.append(record)

    kept = frame.loc[total_ok].reset_index(drop=True)
    if kept.empty:
        raise ValueError("ready_r04_v2: nenhuma linha com alvo total disponivel")
    kept, plausibility_report = plausibility_qa(
        kept, value_col="agb_total_mg_ha",
        min_mg_ha=min_plausibility_mg_ha, max_mg_ha=max_plausibility_mg_ha,
    )

    total_v = pd.to_numeric(kept["agb_total_mg_ha"], errors="coerce").to_numpy(float)
    woody_v = pd.to_numeric(kept["agb_woody_mg_ha"], errors="coerce").to_numpy(float)
    nonwoody_v = pd.to_numeric(kept["agb_nonwoody_mg_ha"], errors="coerce").to_numpy(float)
    low_v = pd.to_numeric(kept["agb_total_mg_ha_low"], errors="coerce").to_numpy(float)
    high_v = pd.to_numeric(kept["agb_total_mg_ha_high"], errors="coerce").to_numpy(float)
    eq_ok = bool(np.allclose(total_v, woody_v + nonwoody_v, rtol=1e-9, atol=1e-9))
    bounds_ok = bool(np.all(low_v <= total_v + 1e-9) and np.all(total_v <= high_v + 1e-9))
    if not eq_ok or not bounds_ok:
        raise ValueError(
            "ready_r04_v2: inconsistencia total = lenhosa + nao lenhosa "
            f"ou low<=total<=high (eq_ok={eq_ok}, bounds_ok={bounds_ok})"
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_out.parent.mkdir(parents=True, exist_ok=True)
    kept.to_csv(output_path, index=False, encoding="utf-8")
    output_sha = _sha256(output_path)
    timestamp = generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    definitions = kept["agb_target_definition"].value_counts().to_dict()
    manifest: dict[str, Any] = {
        "schema_version": (
            MANIFEST_SCHEMA_VERSION if export_version == "ready_r04_v2"
            else f"{export_version}_manifest_v1"
        ),
        "export_version": export_version,
        "generated_at": timestamp,
        "target_version": TARGET_VERSION,
        "policy": {
            "woody_fallback": "excluded_and_listed",
            "overwrite": "never_overwrite_ready_csv_or_features_ready_csv",
            "plausibility": "keep_with_reason_plausibility_flag_reason",
        },
        "source": {
            "ready_csv": str(ready_path),
            "sha256": _sha256(ready_path),
            "rows": int(len(frame)),
        },
        "features_csv": (
            {"path": str(feat_path), "sha256": _sha256(feat_path),
             "rows": int(len(pd.read_csv(feat_path)))}
            if feat_path is not None else None
        ),
        "class_provenance": class_provenance,
        "output": {
            "path": str(output_path),
            "sha256": output_sha,
            "rows": int(len(kept)),
            "columns": int(len(kept.columns)),
        },
        "target": {
            "version": TARGET_VERSION,
            "definitions": {str(k): int(v) for k, v in definitions.items()},
            "n_woody_fallback_excluded": int(len(excluded)),
            "excluded_woody_fallback": excluded,
        },
        "plausibility": plausibility_report,
        "consistency": {
            "total_eq_woody_plus_nonwoody": eq_ok,
            "low_le_total_le_high": bounds_ok,
            "max_abs_residual_total_minus_parts": float(
                np.max(np.abs(total_v - (woody_v + nonwoody_v)))
            ),
        },
        "training_use": {
            "new_training_input": str(output_path).replace("\\", "/"),
            "historical_csvs": (
                "30 CSVs historicos (docs/136) permanecem congelados; "
                "nao sobrescrever nem regenerar neste export"
            ),
            "historical_csvs_frozen": historical_csvs or [],
        },
    }
    if extra_manifest:
        for key, value in extra_manifest.items():
            manifest[key] = value
    manifest_out.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    return manifest


def build_ready_r04_v3(
    ready_csv: str | Path,
    output_csv: str | Path,
    manifest_path: str | Path,
    *,
    class_layer_csv: str | Path | None = None,
    features_csv: str | Path | None = None,
    historical_csvs: list[dict[str, Any]] | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Reemissao v3 apos corrigir FeatureStore (D-T13); nunca sobrescreve v2."""
    return build_ready_r04_v2(
        ready_csv, output_csv, manifest_path,
        features_csv=features_csv,
        historical_csvs=historical_csvs,
        generated_at=generated_at,
        export_version="ready_r04_v3",
        class_layer_csv=class_layer_csv,
        extra_manifest={
            "root_cause": (
                "mapbiomas_class removido em feature_store.register_observations "
                "(linha ~60) e ausente de META_COLUMNS; corrigido preservando "
                "a coluna em observations e META_COLUMNS"
            ),
            "population_decision_d_t13": (
                "coorte de treino mantido em 599 = 590 IFN + 9 Maraca, identico "
                "a train_611_temporal/total (UAs/alvo/classes 1:1); 6.865 "
                "observacoes fora do coorte de 611 extracoes permanecem "
                "excluidas por mapbiomas_class_missing ate reingestao"
            ),
        },
    )


__all__ = [
    "MANIFEST_SCHEMA_VERSION",
    "PROTECTED_NAMES",
    "TARGET_VERSION",
    "build_ready_r04_v2",
    "build_ready_r04_v3",
    "collect_historical_csv_inventory",
]
