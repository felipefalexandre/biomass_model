"""Pre-validador read-only de coordenadas/dados recebidos pos-M1 (D-T63).

Nunca grava ledger nem ingere dados e nunca define ``g2_closed=true``. Checa
presenca de coordenadas, faixa plausivel da Amazonia Legal (caixa envolvente
registrada em D-T63), area minima, ano pos-2017, H/WD presentes, SHA-256 dos
arquivos e flag explicita ``real_data_confirmed``. Emite
``ready_for_intake=true|false`` com falhas fail-closed.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

PREFLIGHT_SCHEMA_VERSION = "coords_preflight_v1"
AMAZON_LEGAL_BOUNDS = {
    "lat_min": -18.5,
    "lat_max": 5.5,
    "lon_min": -74.5,
    "lon_max": -43.0,
    "note": "caixa envolvente aproximada da Amazonia Legal (D-T63); "
            "plausibilidade geografica, nao valida bioma/limite oficial",
}
MIN_AREA_HA = 0.25
MIN_YEAR_EXCLUSIVE = 2017


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _num(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def validate_records(
    records: list[dict[str, Any]],
    *,
    bounds: dict[str, Any] | None = None,
    min_area_ha: float = MIN_AREA_HA,
    min_year_exclusive: int = MIN_YEAR_EXCLUSIVE,
) -> tuple[list[dict[str, Any]], list[str], dict[str, bool]]:
    bounds_used = dict(bounds or AMAZON_LEGAL_BOUNDS)
    failures: list[str] = []
    results: list[dict[str, Any]] = []
    if not records:
        failures.append("no_records")
    for i, record in enumerate(records):
        rec = record if isinstance(record, dict) else {}
        rid = str(rec.get("record_id") or rec.get("parcel_id") or f"row_{i}")
        rec_failures: list[str] = []
        lat = _num(rec.get("lat"))
        lon = _num(rec.get("lon"))
        if lat is None or lon is None:
            rec_failures.append("missing_coordinates")
        elif not (
            float(bounds_used["lat_min"]) <= lat <= float(bounds_used["lat_max"])
            and float(bounds_used["lon_min"]) <= lon <= float(bounds_used["lon_max"])
        ):
            rec_failures.append("coordinates_out_of_bounds")
        area = _num(rec.get("area_ha"))
        if area is None:
            rec_failures.append("area_missing")
        elif area < float(min_area_ha):
            rec_failures.append("area_below_min_ha")
        year = _num(rec.get("year"))
        if year is None:
            rec_failures.append("year_missing")
        elif year <= float(min_year_exclusive) or not float(year).is_integer():
            rec_failures.append("year_not_post_2017")
        height = _num(rec.get("height_m"))
        if height is None or height <= 0:
            rec_failures.append("height_missing_or_invalid")
        wd = _num(rec.get("wd_g_cm3"))
        if wd is None or wd <= 0:
            rec_failures.append("wd_missing_or_invalid")
        results.append({
            "record_id": rid,
            "checks": {
                "coordinates_present": lat is not None and lon is not None,
                "coordinates_in_bounds": bool(
                    lat is not None and lon is not None
                    and float(bounds_used["lat_min"]) <= lat <= float(bounds_used["lat_max"])
                    and float(bounds_used["lon_min"]) <= lon <= float(bounds_used["lon_max"])
                ),
                "area_ok": bool(area is not None and area >= float(min_area_ha)),
                "year_ok": bool(
                    year is not None and year > float(min_year_exclusive)
                    and float(year).is_integer()
                ),
                "height_present": bool(height is not None and height > 0),
                "wd_present": bool(wd is not None and wd > 0),
            },
            "failures": rec_failures,
            "ready": len(rec_failures) == 0,
        })
        failures.extend(f"{rid}:{code}" for code in rec_failures)
    checks = {
        "has_records": len(records) > 0,
        "all_coordinates_valid": bool(results) and all(
            r["checks"]["coordinates_present"] and r["checks"]["coordinates_in_bounds"]
            for r in results
        ),
        "all_areas_ok": bool(results) and all(r["checks"]["area_ok"] for r in results),
        "all_years_ok": bool(results) and all(r["checks"]["year_ok"] for r in results),
        "all_hw_present": bool(results) and all(
            r["checks"]["height_present"] and r["checks"]["wd_present"]
            for r in results
        ),
    }
    return results, failures, checks


def run_preflight(
    input_path: str | Path,
    *,
    root: str | Path = ".",
    date: str = "2026-12-18",
    real_data_confirmed: bool = False,
    fixture_mode: bool = False,
) -> dict[str, Any]:
    root_p = Path(root)
    input_abs = Path(input_path)
    if not input_abs.is_absolute():
        input_abs = root_p / input_abs
    payload = json.loads(input_abs.read_text(encoding="utf-8"))
    records = list(payload.get("records") or payload.get("parcels") or [])
    results, failures, checks = validate_records(records)
    raw_files_spec = payload.get("raw_files") or payload.get("files") or []
    file_entries: list[dict[str, Any]] = []
    if not raw_files_spec:
        failures.append("missing_file_hash")
    for entry in raw_files_spec:
        rel = entry.get("path") if isinstance(entry, dict) else str(entry)
        rel = str(rel or "")
        path = Path(rel)
        if not path.is_absolute():
            path = root_p / path
        exists = path.exists() and path.is_file()
        sha = _sha256(path) if exists else None
        file_entries.append({
            "path": rel.replace("\\", "/"),
            "exists": bool(exists),
            "bytes": int(path.stat().st_size) if exists else None,
            "sha256": sha,
        })
        if not exists:
            failures.append(f"{rel}:raw_file_missing")
        elif not sha or len(sha) != 64:
            failures.append(f"{rel}:missing_file_hash")
    files_hashed = bool(file_entries) and all(
        e["exists"] and e.get("sha256") for e in file_entries
    )
    checks["files_hashed"] = files_hashed
    checks["real_data_confirmed_flag"] = bool(real_data_confirmed)
    checks["fixture_mode"] = bool(fixture_mode)
    if fixture_mode:
        failures.append("fixture_mode_not_real_data")
    if not real_data_confirmed:
        failures.append("real_data_not_confirmed")
    checks["all_checks_ok"] = bool(
        checks["has_records"] and checks["all_coordinates_valid"]
        and checks["all_areas_ok"] and checks["all_years_ok"]
        and checks["all_hw_present"] and checks["files_hashed"]
        and checks["real_data_confirmed_flag"] and not checks["fixture_mode"]
    )
    ready = bool(checks["all_checks_ok"])
    unique_codes = sorted({
        code.split(":", 1)[1] if ":" in code else code
        for code in failures
    })
    input_sha = _sha256(input_abs)
    return {
        "schema_version": PREFLIGHT_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T63 (Passo 42)",
        "mode": "preflight_read_only",
        "fixture_mode": bool(fixture_mode),
        "inputs": {
            "input": {
                "path": str(input_path).replace("\\", "/"),
                "bytes": int(input_abs.stat().st_size),
                "sha256": input_sha,
            },
            "raw_files": file_entries,
        },
        "bounds": dict(AMAZON_LEGAL_BOUNDS),
        "rules": {
            "min_area_ha": float(MIN_AREA_HA),
            "min_year_exclusive": int(MIN_YEAR_EXCLUSIVE),
            "required_fields": ["lat", "lon", "area_ha", "year", "height_m",
                                "wd_g_cm3"],
        },
        "real_data_confirmed": bool(real_data_confirmed),
        "ready_for_intake": ready,
        "checks": checks,
        "n_records": len(records),
        "records": results,
        "failures": failures,
        "failure_codes": unique_codes,
        "no_ledger_written": True,
        "never_writes_ledger": True,
        "ingests": False,
        "g2_closed": False,
        "next_step": (
            "ready_for_intake=true: somente no Passo 47 (M1) executar intake "
            "real com ledger v3/v4 sem sobrescrever v2; nunca simular."
            if ready else
            "ready_for_intake=false: nao executar intake; corrigir falhas ou "
            "aguardar dado real pos-2017 com coordenadas (M1)."
        ),
        "limitations": [
            "Pre-validador read-only: nao grava ledger, nao ingere, nao "
            "define g2_closed=true.",
            "Faixa de coordenadas e caixa envolvente plausivel da Amazonia "
            "Legal registrada em D-T63; nao valida bioma/limite oficial.",
            "real_data_confirmed somente via flag explicita; fixture nunca "
            "produz ready_for_intake=true.",
            "H/WD ausentes sao fail-closed (D-T25 exige H/WD); nenhum valor "
            "imputado.",
        ],
        "note": "D-T63 preflight; nenhum dado real recebido (M1 pendente); "
                "nenhum ledger novo; nenhum champion.",
    }


__all__ = [
    "AMAZON_LEGAL_BOUNDS",
    "MIN_AREA_HA",
    "MIN_YEAR_EXCLUSIVE",
    "PREFLIGHT_SCHEMA_VERSION",
    "run_preflight",
    "validate_records",
]
