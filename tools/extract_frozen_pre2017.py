"""Extração congelada pré-2017 (Landsat C2 L2) para PLOS/CEDA/FN.

Uso:
  python tools/extract_frozen_pre2017.py \
    --mapbiomas-dir "C:/.../Mapbiomas_Uso_do_Solo" \
    --cache-dir data/processed/frozen_pre2017/rasters \
    --out data/processed/frozen_pre2017/frozen_pre2017_features.csv \
    --manifest data/processed/frozen_pre2017/manifest.json \
    --jobs 8

O que já existia: PLOS Landsat (50 sítios; docs/31/diário) e CEDA/ORNL antigos
feitos em scripts separados (docs/51, 56), sem protocolo congelado único nem
resumo por área de parcela. Este script unifica PLOS+CEDA+FN, usa polígono
(CEDA) quando disponível e janela 3×3 (~90 m) declarada quando só há ponto,
e grava metadados/regra de AGB/incerteza por parcela (docs/125).
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.datasets.dem import fetch_dem
from biomass_model.datasets.landsat import fetch_landsat_window
from biomass_model.features import terrain_features
from biomass_model.frozen_validation import (
    landsat_feature_dict,
    mapbiomas_feature_dict,
    prepare_frozen_observations,
    raster_stats_parcel,
)


def _safe(text: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(text))[:120]


def _fetch_one(spec: dict) -> dict:
    cache = Path(spec["cache_dir"])
    ls_path = cache / f"{spec['stem']}_landsat.tif"
    dem_path = cache / f"{spec['stem']}_dem.tif"
    out = {"observation_id": spec["observation_id"], "ok": True}
    try:
        if not ls_path.exists():
            fetch_landsat_window(
                spec["lon"], spec["lat"], spec["date"], ls_path,
                half_m=spec["fetch_half_m"], days=spec["days"],
                max_items=spec["max_items"], manifest=False,
            )
        out["landsat_path"] = str(ls_path)
        if not dem_path.exists():
            fetch_dem(spec["lon"], spec["lat"], dem_path, half=0.02, manifest=False)
        out["dem_path"] = str(dem_path)
    except Exception as exc:  # noqa: BLE001
        out.update({"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:250]}"})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plos", default="data/raw/inventarios/plos/plos_s3.xlsx")
    ap.add_argument("--plos-sites", default="data/reference/plos2018_sites.csv")
    ap.add_argument("--ceda", default="data/raw/inventarios/ceda/Manaus2014_Plots100x60m_AGB.shp")
    ap.add_argument("--fn-obs", default="data/processed/validation_base/fn_2015_obs.csv")
    ap.add_argument("--fn-canonical", default="data/processed/validation_base/ornl_modern_plots.csv")
    ap.add_argument("--fn-inventory",
                    default="data/raw/inventarios/ornl/bundle/extracted/"
                            "Forest_Inventory_Brazil_2007/data/FN_A01_2015_Inventory.csv")
    ap.add_argument("--mapbiomas-dir", required=True)
    ap.add_argument("--cache-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--max-items", type=int, default=6)
    ap.add_argument("--days", type=int, default=45)
    ap.add_argument("--fetch-half-m", type=float, default=500.0)
    ap.add_argument("--point-half-m", type=float, default=15.0)
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    obs = prepare_frozen_observations(
        plos_path=args.plos, plos_sites_path=args.plos_sites,
        ceda_path=args.ceda, fn_obs_path=args.fn_obs,
        fn_canonical_path=args.fn_canonical,
        fn_inventory_path=args.fn_inventory,
    )
    if args.limit:
        obs = obs.head(args.limit).copy()
    cache = Path(args.cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    specs = []
    for _, row in obs.iterrows():
        specs.append({
            "observation_id": row["observation_id"],
            "stem": _safe(row["observation_id"]),
            "lon": float(row["lon"]), "lat": float(row["lat"]),
            "date": row["extraction_reference_date"],
            "cache_dir": str(cache),
            "max_items": args.max_items, "days": args.days,
            "fetch_half_m": args.fetch_half_m,
        })
    results: dict[str, dict] = {}
    if args.jobs > 1 and len(specs) > 1:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            futures = {pool.submit(_fetch_one, s): s for s in specs}
            for future in as_completed(futures):
                s = futures[future]
                try:
                    results[s["observation_id"]] = future.result()
                except Exception as exc:  # noqa: BLE001
                    results[s["observation_id"]] = {
                        "observation_id": s["observation_id"], "ok": False,
                        "error": f"{type(exc).__name__}: {str(exc)[:250]}"}
    else:
        for s in specs:
            results[s["observation_id"]] = _fetch_one(s)

    feature_rows = []
    errors = []
    for _, row in obs.iterrows():
        oid = row["observation_id"]
        res = results.get(oid, {"ok": False, "error": "missing"})
        if not res.get("ok"):
            errors.append({"observation_id": oid, "error": res.get("error", "")})
            continue
        lon, lat = float(row["lon"]), float(row["lat"])
        geom_wkt = row["geometry_wkt"] if row.get("geometry_available") else None
        ls_stats = raster_stats_parcel(
            res["landsat_path"], geom_wkt=geom_wkt, lon=lon, lat=lat,
            point_half_m=args.point_half_m,
        )
        ls_features = landsat_feature_dict(ls_stats)
        terrain = terrain_features(res["dem_path"], np.array([lon]), np.array([lat]))
        mb = mapbiomas_feature_dict(
            args.mapbiomas_dir, lon, lat, int(row["year"]), geom_wkt=geom_wkt)
        record = row.to_dict()
        record.update(ls_features)
        record.update({
            "elev": float(terrain["elev"].iloc[0]),
            "slope": float(terrain["slope"].iloc[0]),
            "aspect": float(terrain["aspect"].iloc[0]),
        })
        record.update(mb)
        record.update({
            "extraction_support_type": ls_stats["support_type"],
            "extraction_pixel_count": int(ls_stats["pixel_count"]),
            "extraction_valid_pixels": int(ls_stats["n_valid_pixels"]),
            "extraction_support_area_ha": float(ls_stats["support_area_ha"]),
            "extraction_all_touched": bool(ls_stats["all_touched_fallback"]),
            "landsat_items": str(res.get("landsat_path", "")),
            "landsat_date": row["extraction_reference_date"],
            "support_flags": (
                "polygon_parcel_geometry" if geom_wkt else "point_window_3x3_pixels"
            ),
        })
        feature_rows.append(record)

    table = pd.DataFrame(feature_rows)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out, index=False, encoding="utf-8")
    manifest = {
        "protocol": "frozen_pre2017_landsat_c2_l2",
        "composition": f"median ±{args.days} days, QA qa_pixel, max_items={args.max_items}",
        "fetch_window_half_m": args.fetch_half_m,
        "point_window_half_m": args.point_half_m,
        "pixel_support": "polygon_mask if parcel geometry; else 3x3 Landsat pixels (~90m)",
        "features": sorted([c for c in table.columns if c.startswith("ls_")]),
        "rows_requested": int(len(obs)),
        "rows_ok": int(len(table)),
        "errors": errors,
        "by_source": {
            str(k): int(v) for k, v in table["source"].value_counts().items()
        } if len(table) else {},
        "out": str(out),
    }
    Path(args.manifest).parent.mkdir(parents=True, exist_ok=True)
    Path(args.manifest).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "features"},
                     indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
