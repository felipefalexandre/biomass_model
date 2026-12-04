"""Modelo local por poligono: treina nas parcelas da area e espacializa a AGB.

Fluxo:
1. le o poligono e seleciona as parcelas de inventario dentro (ou num buffer);
2. treina um modelo campo-first local com validacao espacial (blocos);
3. preve o mapa de AGB da area com as features do ano-alvo;
4. mascara fora do poligono e reporta area/estoque/acuracia OOF.

O mapa e local (treinado nas parcelas da area), nao um modelo de bioma. A avaliacao
espacial OOF e a metrica honesta; nao substitui validacao independente.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from rasterio.features import geometry_mask

from biomass_model.features import sample_raster
from biomass_model.inference.map import predict_map_30m
from biomass_model.training.field import train_field_model


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--polygon", required=True)
    ap.add_argument("--features", required=True,
                    help="tabela de features (lon/lat/alvo + s2_*/mb_*/terreno)")
    ap.add_argument("--annual", required=True)
    ap.add_argument("--dem", required=True)
    ap.add_argument("--mapbiomas-dir", required=True)
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--buffer-km", type=float, default=0.0)
    ap.add_argument("--min-plots", type=int, default=8)
    ap.add_argument("--block-size-m", type=float, default=1000.0)
    ap.add_argument("--buffer-m", type=float, default=200.0)
    ap.add_argument("--max-folds", type=int, default=5)
    ap.add_argument("--n-estimators", type=int, default=400)
    ap.add_argument("--target-col", default="agb_mg_ha")
    ap.add_argument("--ndfi-raster", default=None)
    ap.add_argument("--structure-rasters", default=None,
                    help="name=path,... (ex.: als_chm=.../als_chm_30m.tif)")
    args = ap.parse_args()

    structure_rasters: dict[str, str] = {}
    if args.structure_rasters:
        for item in args.structure_rasters.split(","):
            name, path = item.split("=", 1)
            structure_rasters[name.strip()] = path.strip()

    gdf = gpd.read_file(args.polygon)
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    gdf = gdf.to_crs("EPSG:4326")
    geom = gdf.geometry.union_all()

    obs = pd.read_csv(args.features)
    pts = gpd.GeoSeries(gpd.points_from_xy(obs["lon"], obs["lat"]), crs="EPSG:4326")
    if args.buffer_km > 0:
        sel = pts.intersects(geom.buffer(args.buffer_km / 111.0))
    else:
        sel = pts.within(geom)
    local = obs[sel].copy().reset_index(drop=True)
    if args.target_col not in local.columns:
        raise SystemExit(f"alvo ausente: {args.target_col}")
    if len(local) < args.min_plots:
        raise SystemExit(f"poucas parcelas no poligono: {len(local)} < {args.min_plots}")

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if structure_rasters:
        for name, path in structure_rasters.items():
            local[name] = sample_raster(path, local["lon"].to_numpy(float),
                                        local["lat"].to_numpy(float), indexes=[1],
                                        resampling=Resampling.nearest)[:, 0]
    local_csv = out / "local_training.csv"
    local.to_csv(local_csv, index=False, encoding="utf-8")

    train = train_field_model(
        local_csv, out / "local_model", target=args.target_col,
        n_estimators=args.n_estimators, min_samples_leaf=2,
        block_size_m=args.block_size_m, buffer_m=args.buffer_m,
        max_folds=args.max_folds,
    )
    importance = train.get("importance") or []
    print("ranking de features (top 12):")
    for feat, value in importance[:12]:
        print(f"  {feat:32s} {value:.4f}")
    info = predict_map_30m(
        out / "local_model.joblib", args.annual, args.dem, None, args.mapbiomas_dir,
        args.year, out / "local_map.tif", ndfi_raster=args.ndfi_raster,
        structure_rasters=structure_rasters or None,
    )

    with rasterio.open(out / "local_map.tif") as ds:
        arr = ds.read()
        meta = ds.meta.copy()
    geom_map = gdf.to_crs(meta["crs"]).geometry.union_all()
    inside = geometry_mask([geom_map], out_shape=(meta["height"], meta["width"]),
                           transform=meta["transform"], invert=True)
    arr[:, ~inside] = np.nan
    meta.update(nodata=np.nan)
    with rasterio.open(out / "local_map_masked.tif", "w", **meta) as dst:
        dst.write(arr)

    agb = arr[0]
    valid = np.isfinite(agb)
    px_ha = abs(meta["transform"].a * meta["transform"].e) / 10_000.0
    summary = {
        "polygon": str(args.polygon), "year": args.year,
        "n_plots": int(len(local)),
        "n_valid_pixels": int(valid.sum()),
        "agb_mean": float(np.nanmean(agb)) if valid.any() else None,
        "agb_median": float(np.nanmedian(agb)) if valid.any() else None,
        "area_ha": float(valid.sum() * px_ha),
        "stock_mg": float(np.nansum(agb) * px_ha) if valid.any() else None,
        "cv": {k: train.get(k) for k in ("cv_mode", "oof_coverage", "promotion_ready",
                                         "overall")},
        "map": {k: info.get(k) for k in ("n_valid", "agbd_mean", "ndfi_reference_intact",
                                         "n_degraded_estimated")},
        "feature_importance": [{"feature": f, "importance": float(v)}
                               for f, v in importance[:20]],
        "caveat": ("modelo local treinado nas parcelas do poligono; OOF espacial e a metrica "
                   "honesta; nao e validacao independente"),
    }
    (out / "local_model.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                                          encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("mapa:", out / "local_map_masked.tif")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
