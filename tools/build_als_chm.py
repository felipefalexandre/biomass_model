"""Constroi CHM 30 m (e densidade de vegetacao) a partir de LAZ do ALS, na grade do mapa.

Duas passadas:
1. solo (classe 2): DTM por celula (media de Z) e preenchimento de vazios;
2. vegetacao (classes 3/4/5): altura = Z - DTM; CHM = max altura por celula; densidade.

Saida alinhada a grade do mapa (mesmo CRS/transform), pronta para `annual-map`/modelo local.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import laspy
import numpy as np
import rasterio
from pyproj import Transformer


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--laz-glob", required=True)
    ap.add_argument("--grid", required=True, help="raster cuja grade/CRS serao usados")
    ap.add_argument("--out-chm", required=True)
    ap.add_argument("--out-density", required=True)
    ap.add_argument("--src-crs", default="EPSG:32723")
    ap.add_argument("--ground-class", type=int, default=2)
    ap.add_argument("--veg-classes", default="3,4,5")
    args = ap.parse_args()

    import glob
    files = sorted(glob.glob(args.laz_glob))
    if not files:
        raise SystemExit("nenhum LAZ encontrado")
    veg_classes = tuple(int(v) for v in args.veg_classes.split(","))

    with rasterio.open(args.grid) as ds:
        transform, crs = ds.transform, ds.crs
        h, w = ds.height, ds.width
        profile = ds.profile.copy()
    inv = ~transform
    to_dst = Transformer.from_crs(args.src_crs, crs, always_xy=True)

    gsum = np.zeros((h, w), dtype="float64")
    gcount = np.zeros((h, w), dtype="float64")
    for f in files:
        las = laspy.read(f)
        x = np.asarray(las.x); y = np.asarray(las.y); z = np.asarray(las.z)
        cls = np.asarray(las.classification) if "classification" in las.point_format.dimension_names else np.zeros(len(x))
        tx, ty = to_dst.transform(x, y)
        col, row = inv * (tx, ty)
        col = np.floor(col).astype(np.int32); row = np.floor(row).astype(np.int32)
        m = (col >= 0) & (col < w) & (row >= 0) & (row < h) & (cls == args.ground_class)
        np.add.at(gsum, (row[m], col[m]), z[m])
        np.add.at(gcount, (row[m], col[m]), 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        dtm = np.where(gcount > 0, gsum / gcount, np.nan)
    global_ground = float(np.nanmedian(dtm))
    dtm = np.where(np.isfinite(dtm), dtm, global_ground)

    chm = np.zeros((h, w), dtype="float32")
    vcount = np.zeros((h, w), dtype="float64")
    for f in files:
        las = laspy.read(f)
        x = np.asarray(las.x); y = np.asarray(las.y); z = np.asarray(las.z)
        cls = np.asarray(las.classification) if "classification" in las.point_format.dimension_names else np.zeros(len(x))
        tx, ty = to_dst.transform(x, y)
        col, row = inv * (tx, ty)
        col = np.floor(col).astype(np.int32); row = np.floor(row).astype(np.int32)
        m = (col >= 0) & (col < w) & (row >= 0) & (row < h) & np.isin(cls, veg_classes)
        rc, cc = row[m], col[m]
        heights = (z[m] - dtm[rc, cc]).astype("float32")
        np.maximum.at(chm, (rc, cc), heights)
        np.add.at(vcount, (rc, cc), 1)

    cell_area = abs(transform.a * transform.e)
    density = (vcount / cell_area).astype("float32")

    for path, arr, name in ((args.out_chm, chm, "als_chm_m"), (args.out_density, density, "als_veg_density")):
        prof = profile.copy()
        prof.update(count=1, dtype="float32", nodata=None, compress="deflate")
        out = Path(path); out.parent.mkdir(parents=True, exist_ok=True)
        with rasterio.open(out, "w", **prof) as dst:
            dst.write(arr, 1)
            dst.set_band_description(1, name)

    summary = {"n_tiles": len(files), "grid": args.grid, "crs": str(crs),
               "global_ground": global_ground,
               "chm_median": float(np.nanmedian(chm)), "chm_p98": float(np.nanpercentile(chm, 98)),
               "chm_max": float(np.nanmax(chm)),
               "density_median": float(np.nanmedian(density)),
               "out_chm": args.out_chm, "out_density": args.out_density}
    Path(args.out_chm).with_suffix(".json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
