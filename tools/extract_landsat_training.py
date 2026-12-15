"""Extração Landsat C2 L2 para o treino `strict` (517 IFN + 9 Maracá).

Usa o mesmo protocolo da linha congelada pré-2017 (mediana ±45 dias,
``qa_pixel``, grade 30 m, janela 3×3 no ponto). Como as IFN só têm ano de
referência, usa-se uma data nominal de estação seca 15/08/ano (premissa
declarada); Maracá usa 15/01/2019 (censo 4 documentado). Idempotente por cache
de rasters; retomável. Gera tabela de features `ls_*`, terreno e MapBiomas para
testar ganho de desempenho e treinar eventuais modelos de referência.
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
    raster_stats_parcel,
)


def _safe(text: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(text))[:120]


def _fetch_one(spec: dict) -> dict:
    cache = Path(spec["cache_dir"])
    ls_path = cache / f"{spec['stem']}_landsat.tif"
    dem_path = cache / f"{spec['stem']}_dem.tif"
    out = {"observation_id": spec["observation_id"], "ok": True}
    used_date = spec["date"]
    try:
        if not ls_path.exists():
            last_error = None
            for candidate_date in spec.get("dates", [spec["date"]]):
                try:
                    fetch_landsat_window(
                        spec["lon"], spec["lat"], candidate_date, ls_path,
                        half_m=spec["fetch_half_m"], days=spec["days"],
                        max_items=spec["max_items"], manifest=False,
                    )
                    used_date = candidate_date
                    last_error = None
                    break
                except Exception as exc:  # noqa: BLE001
                    last_error = exc
                    if ls_path.exists():
                        ls_path.unlink()
            if last_error is not None:
                raise last_error
        out["landsat_path"] = str(ls_path)
        out["used_date"] = used_date
        if not dem_path.exists():
            fetch_dem(spec["lon"], spec["lat"], dem_path, half=0.02, manifest=False)
        out["dem_path"] = str(dem_path)
    except Exception as exc:  # noqa: BLE001
        out.update({"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:250]}"})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ifn", default="data/processed/features/train_611_temporal/total_strict/ifn_features_total.csv")
    ap.add_argument("--maraca", default="data/processed/features/train_611_temporal/total_strict/maraca_features_total.csv")
    ap.add_argument("--mapbiomas-dir", required=True)
    ap.add_argument("--cache-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--max-items", type=int, default=6)
    ap.add_argument("--days", type=int, default=45)
    ap.add_argument("--fetch-half-m", type=float, default=500.0)
    ap.add_argument("--point-half-m", type=float, default=15.0)
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    ifn = pd.read_csv(args.ifn)
    mar = pd.read_csv(args.maraca)
    frames = []
    for name, frame in (("IFN", ifn), ("MARACA", mar)):
        f = frame[["observation_id", "lon", "lat", "year"]].copy()
        f["training_source"] = name
        frames.append(f)
    obs = pd.concat(frames, ignore_index=True).dropna(subset=["lon", "lat", "year"])
    obs["year"] = pd.to_numeric(obs["year"], errors="coerce").astype(int)
    obs["extraction_reference_date"] = obs.apply(
        lambda r: "2019-01-15" if str(r["observation_id"]).startswith("maraca:")
        else f"{int(r['year'])}-08-15", axis=1,
    )
    obs["date_source"] = obs.apply(
        lambda r: "maraca_census4_2019-01-15" if str(r["observation_id"]).startswith("maraca:")
        else "year_only_fallback_dry_season_Aug15", axis=1,
    )
    if args.limit:
        obs = obs.head(args.limit).copy()
    cache = Path(args.cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    def _dates_for(r) -> list[str]:
        if str(r.observation_id).startswith("maraca:"):
            return [r.extraction_reference_date]
        year = int(r.year)
        return [f"{year}-08-15", f"{year}-09-15", f"{year}-07-15"]

    specs = [{
        "observation_id": r.observation_id,
        "stem": _safe(r.observation_id),
        "lon": float(r.lon), "lat": float(r.lat),
        "date": r.extraction_reference_date,
        "dates": _dates_for(r),
        "cache_dir": str(cache),
        "max_items": args.max_items, "days": args.days,
        "fetch_half_m": args.fetch_half_m,
    } for r in obs.itertuples(index=False)]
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

    feature_rows, errors = [], []
    for row in obs.itertuples(index=False):
        res = results.get(row.observation_id, {"ok": False, "error": "missing"})
        if not res.get("ok"):
            errors.append({"observation_id": row.observation_id,
                           "error": res.get("error", "")})
            continue
        lon, lat = float(row.lon), float(row.lat)
        stats = raster_stats_parcel(
            res["landsat_path"], geom_wkt=None, lon=lon, lat=lat,
            point_half_m=args.point_half_m,
        )
        feats = landsat_feature_dict(stats)
        terrain = terrain_features(res["dem_path"], np.array([lon]), np.array([lat]))
        mb = mapbiomas_feature_dict(
            args.mapbiomas_dir, lon, lat, int(row.year), geom_wkt=None)
        used_date = res.get("used_date", row.extraction_reference_date)
        date_source = row.date_source
        if used_date != row.extraction_reference_date:
            date_source = f"{date_source};cloud_fallback_{used_date}"
        record = {
            "observation_id": row.observation_id,
            "training_source": row.training_source,
            "lon": lon, "lat": lat, "year": int(row.year),
            "extraction_reference_date": used_date,
            "date_source": date_source,
            "extraction_support_type": stats["support_type"],
            "extraction_pixel_count": int(stats["pixel_count"]),
            "extraction_support_area_ha": float(stats["support_area_ha"]),
        }
        record.update(feats)
        record.update({
            "elev": float(terrain["elev"].iloc[0]),
            "slope": float(terrain["slope"].iloc[0]),
            "aspect": float(terrain["aspect"].iloc[0]),
        })
        record.update(mb)
        feature_rows.append(record)
    table = pd.DataFrame(feature_rows)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out, index=False, encoding="utf-8")
    manifest = {
        "protocol": "landsat_c2_l2_train_strict_v1",
        "composition": f"median ±{args.days} days, QA qa_pixel, max_items={args.max_items}",
        "dates": "IFN fallback Aug 15 (year only); Maracá census4 2019-01-15",
        "fetch_window_half_m": args.fetch_half_m,
        "point_window_half_m": args.point_half_m,
        "rows_requested": int(len(obs)), "rows_ok": int(len(table)),
        "by_source": {str(k): int(v)
                      for k, v in table["training_source"].value_counts().items()}
        if len(table) else {},
        "errors": errors, "out": str(out),
    }
    Path(args.manifest).parent.mkdir(parents=True, exist_ok=True)
    Path(args.manifest).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "features"},
                     indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
