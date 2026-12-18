"""Monitor de integridade/deriva de dados (D-T72, Passo 52).

Checagens read-only: hashes de ready_r04_v3.csv/manifesto/dataset card,
contagens/faixas do card contra CSV, rasters de produto e artefatos de
data/reference referenciados no indice mestre v2, e registry 99d8ce3c com
11 challengers/0 champion. Saida so regrava em mudanca real (mesmo estado ->
no_change_no_new_status, espelho D-T53).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd

INTEGRITY_SCHEMA_VERSION = "data_integrity_monitor_v1"
READY_CSV = "data/processed/feature_store/biome/ready_r04_v3.csv"
MANIFEST = "data/reference/validation/ready_r04_v3.manifest.json"
DATASET_CARD = "data/reference/dataset_card_ready_r04_v3_v1.json"
REGISTRY = "data/reference/model_registry/registry.json"
MASTER_V2 = "data/reference/validation/master_traceability_index_v2.json"

EXPECTED = {
    "ready_csv_sha256":
        "29ed02f28a59d45969277b8500f610cb0ab8779f140edc66648ca2abed702460",
    "manifest_sha256":
        "b4ad7a34ea08187a6268e9f9a202b8828ea8aca90c981aaeb0cd06d56ec14154",
    "dataset_card_sha256":
        "ef8d18f46dd90d28b522257b743c8654c2419c00bfd686f06d3516665ea149c2",
    "registry_sha256":
        "99d8ce3c4315a78dc4f9efd26c302b98846209c0d71b6349287637c8e1b7231d",
    "n_rows": 599,
    "n_columns": 142,
    "source_counts": {"IFN_SFB": 590, "MARACA_PPBIO": 9},
    "n_models": 11,
    "n_champion": 0,
}
PRODUCT_RASTERS = {
    "data/processed/validation_base/par2018_agb_5km_30m_degrad.tif":
        "4c03cebd5a96a5a0a7e297766cf88670c265810ecef1edd5ea8ff7e89df86e15",
    "data/processed/validation_base/par2018_agb_map.tif":
        "df2f4056c0427c052466bf80d01d6038f508de933427810130f49b1a65bb44f2",
    "data/processed/fitofisionomia/par2018_5km_ibge_legenda2.tif":
        "8aa0082b9bb93a815cba5c1369beb04975b60c7eeb859458d128ab1b1decd8fc",
    "data/processed/fitofisionomia/par2018_map42_ibge_legenda2.tif":
        "3ef46d42fb2a8fcdfea882353190478caf293058619ffcb61c4c323b0489ac2a",
}


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_sha(payload: Any) -> str:
    data = json.dumps(
        payload, sort_keys=True, ensure_ascii=False, default=str,
    ).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def build_integrity_report(
    root: str | Path = ".", *, date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root)
    divergences: list[dict[str, Any]] = []
    observed: dict[str, Any] = {}

    def add_div(check: str, path: str, expected: Any, actual: Any,
                detail: str | None = None) -> None:
        divergences.append({
            "check": check, "path": path, "expected": expected,
            "actual": actual, "detail": detail,
        })

    checks: dict[str, bool] = {}
    csv_path = root_p / READY_CSV
    manifest_path = root_p / MANIFEST
    card_path = root_p / DATASET_CARD
    registry_path = root_p / REGISTRY
    master_path = root_p / MASTER_V2

    csv_sha = _sha256(csv_path)
    manifest_sha = _sha256(manifest_path)
    card_sha = _sha256(card_path)
    registry_sha = _sha256(registry_path)
    master_sha = _sha256(master_path)
    observed.update({
        "ready_csv_sha256": csv_sha,
        "manifest_sha256": manifest_sha,
        "dataset_card_sha256": card_sha,
        "registry_sha256": registry_sha,
        "master_v2_sha256": master_sha,
    })

    checks["ready_csv_hash"] = csv_sha == EXPECTED["ready_csv_sha256"]
    if not checks["ready_csv_hash"]:
        add_div("ready_csv_hash", READY_CSV, EXPECTED["ready_csv_sha256"],
                csv_sha)
    checks["manifest_hash"] = manifest_sha == EXPECTED["manifest_sha256"]
    if not checks["manifest_hash"]:
        add_div("manifest_hash", MANIFEST, EXPECTED["manifest_sha256"],
                manifest_sha)
    checks["dataset_card_hash"] = card_sha == EXPECTED["dataset_card_sha256"]
    if not checks["dataset_card_hash"]:
        add_div("dataset_card_hash", DATASET_CARD,
                EXPECTED["dataset_card_sha256"], card_sha)

    # contagens/faixas do card contra CSV
    counts: dict[str, Any] = {}
    if csv_path.exists() and card_path.exists():
        frame = pd.read_csv(csv_path, low_memory=False)
        card = json.loads(card_path.read_text(encoding="utf-8"))
        source_counts = (
            {str(k): int(v) for k, v in
             frame["source"].astype(str).value_counts().items()}
            if "source" in frame.columns else {}
        )
        counts = {
            "n_rows": int(len(frame)),
            "n_columns": int(len(frame.columns)),
            "source_counts": source_counts,
            "card_n_rows": int((card.get("scope") or {}).get("n_rows") or -1),
            "card_n_columns": int(
                (card.get("scope") or {}).get("n_columns") or -1
            ),
            "card_source_counts": (card.get("scope") or {}).get(
                "source_counts"
            ),
            "lat_min": float(pd.to_numeric(frame["lat"], errors="coerce").min())
            if "lat" in frame.columns else None,
            "lat_max": float(pd.to_numeric(frame["lat"], errors="coerce").max())
            if "lat" in frame.columns else None,
            "lon_min": float(pd.to_numeric(frame["lon"], errors="coerce").min())
            if "lon" in frame.columns else None,
            "lon_max": float(pd.to_numeric(frame["lon"], errors="coerce").max())
            if "lon" in frame.columns else None,
        }
        checks["card_counts_match"] = bool(
            counts["n_rows"] == EXPECTED["n_rows"]
            and counts["n_columns"] == EXPECTED["n_columns"]
            and counts["card_n_rows"] == counts["n_rows"]
            and counts["card_n_columns"] == counts["n_columns"]
            and source_counts == EXPECTED["source_counts"]
            and counts["card_source_counts"] == source_counts
        )
        if not checks["card_counts_match"]:
            add_div("card_counts_match", READY_CSV + " x " + DATASET_CARD,
                    {"rows": EXPECTED["n_rows"],
                     "columns": EXPECTED["n_columns"],
                     "sources": EXPECTED["source_counts"]}, counts)
    else:
        checks["card_counts_match"] = False
        add_div("card_counts_match", READY_CSV + " x " + DATASET_CARD,
                "arquivos presentes", "ausente")

    if manifest_path.exists() and csv_path.exists() and manifest_sha is not None:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        out = manifest.get("output") or {}
        checks["manifest_output_matches_csv"] = bool(
            out.get("sha256") == csv_sha
            and int(out.get("rows") or -1) == EXPECTED["n_rows"]
        )
        if not checks["manifest_output_matches_csv"]:
            add_div("manifest_output_matches_csv", MANIFEST,
                    {"sha256": csv_sha, "rows": EXPECTED["n_rows"]}, out)
    else:
        checks["manifest_output_matches_csv"] = False
        add_div("manifest_output_matches_csv", MANIFEST, "presente", "ausente")

    observed["artifact_hashes"] = {}
    if master_path.exists():
        master = json.loads(master_path.read_text(encoding="utf-8"))
        ref_paths: set[str] = set()
        for entry in master.get("entries") or []:
            for ev in entry.get("evidence") or []:
                rel = str(ev.get("path") or "").replace("\\", "/")
                if rel.startswith("data/reference/"):
                    ref_paths.add(rel)
        missing: list[str] = []
        mismatches: list[dict[str, Any]] = []
        for entry in master.get("entries") or []:
            for ev in entry.get("evidence") or []:
                rel = str(ev.get("path") or "").replace("\\", "/")
                if not rel.startswith("data/reference/"):
                    continue
                expected = ev.get("sha256")
                actual = _sha256(root_p / rel)
                observed["artifact_hashes"][rel] = actual
                if actual is None:
                    missing.append(rel)
                    mismatches.append({
                        "path": rel, "expected": expected, "actual": None,
                    })
                elif expected and actual != expected:
                    mismatches.append({
                        "path": rel, "expected": expected, "actual": actual,
                    })
        checks["reference_vs_master_v2"] = not mismatches and not missing
        if mismatches:
            for m in mismatches:
                add_div("reference_vs_master_v2", m["path"], m["expected"],
                        m["actual"], "hash divergente vs indice mestre v2")
        if not mismatches and not ref_paths:
            checks["reference_vs_master_v2"] = False
            add_div("reference_vs_master_v2", MASTER_V2, "artefatos ref", "vazio")
    else:
        checks["reference_vs_master_v2"] = False
        add_div("reference_vs_master_v2", MASTER_V2, "presente", "ausente")

    raster_hashes: dict[str, str | None] = {}
    raster_ok = True
    for rel, expected in PRODUCT_RASTERS.items():
        actual = _sha256(root_p / rel)
        raster_hashes[rel] = actual
        if actual != expected:
            raster_ok = False
            add_div("product_rasters", rel, expected, actual,
                    "raster de produto ausente/alterado")
    observed["product_rasters"] = raster_hashes
    checks["product_rasters"] = raster_ok

    registry_ok = registry_sha == EXPECTED["registry_sha256"]
    registry_info: dict[str, Any] = {}
    if registry_ok and registry_path.exists():
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        models = list(registry.get("models") or [])
        statuses: dict[str, int] = {}
        champions = 0
        for model in models:
            status = str(model.get("status") or "")
            statuses[status] = statuses.get(status, 0) + 1
            if status == "champion" or bool(model.get("champion")):
                champions += 1
        registry_info = {"n_models": len(models), "statuses": statuses,
                         "n_champion": champions}
        registry_ok = bool(
            len(models) == EXPECTED["n_models"]
            and champions == EXPECTED["n_champion"]
        )
        if not registry_ok:
            add_div("registry", REGISTRY,
                    {"n_models": EXPECTED["n_models"], "champion": 0},
                    registry_info)
    elif not registry_ok:
        add_div("registry", REGISTRY, EXPECTED["registry_sha256"],
                registry_sha)
    observed["registry"] = registry_info
    checks["registry_ok"] = registry_ok

    observed["counts"] = counts
    fingerprint = _canonical_sha(observed)
    status = "ok" if all(checks.values()) else "drift"
    report = {
        "schema_version": INTEGRITY_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T72 (Passo 52)",
        "mode": "read_only_integrity_monitor",
        "status": status,
        "checks": checks,
        "divergences": divergences,
        "observed": observed,
        "state_fingerprint": fingerprint,
        "no_change_rule": "mesmo state_fingerprint e status -> "
                          "no_change_no_new_status (nao regrava)",
        "inputs": {
            "ready_csv": READY_CSV, "manifest": MANIFEST,
            "dataset_card": DATASET_CARD, "registry": REGISTRY,
            "master_v2": MASTER_V2,
        },
        "note": "D-T72 monitor read-only; nenhum dado alterado; drift exige "
                "acao humana/dono; nenhum aceite/champion.",
    }
    return report


def run_integrity_monitor(
    root: str | Path = ".", *, out_path: str | Path | None = None,
    write: bool = True, date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root)
    report = build_integrity_report(root_p, date=date)
    if not write:
        return {
            **report,
            "status_action": "check_only",
            "wrote": False,
            "out_path": None,
        }
    out = Path(out_path) if out_path is not None else (
        root_p / "data/reference/validation/data_integrity_monitor_v1.json"
    )
    if not out.is_absolute():
        out = root_p / out
    if out.exists():
        try:
            old = json.loads(out.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            old = {}
        if (
            old.get("state_fingerprint") == report["state_fingerprint"]
            and old.get("status") == report["status"]
        ):
            return {
                **report,
                "status_action": "no_change_no_new_status",
                "wrote": False,
                "out_path": out.as_posix(),
                "out_sha256": _sha256(out),
            }
        report["status_action"] = "update_status_new_version"
    else:
        report["status_action"] = "initial_status"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    report["wrote"] = True
    report["out_path"] = out.as_posix()
    report["out_sha256"] = _sha256(out)
    return report


__all__ = [
    "DATASET_CARD",
    "EXPECTED",
    "INTEGRITY_SCHEMA_VERSION",
    "MANIFEST",
    "MASTER_V2",
    "PRODUCT_RASTERS",
    "READY_CSV",
    "REGISTRY",
    "build_integrity_report",
    "run_integrity_monitor",
]
