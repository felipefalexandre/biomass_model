"""Paridade treino (tabular) x mapa (raster) no mesmo ponto, suporte e ano.

Compara as features de `build_observation_features` (tabular, janela half_m) com as de
`build_features_30m` (raster 30 m) no pixel mais proximo do ponto. Reporta deltas e ausencias.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.inference.map import build_features_30m
from biomass_model.observation_features import build_observation_features


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--annual", required=True)
    ap.add_argument("--dem", required=True)
    ap.add_argument("--mapbiomas-dir", required=True)
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--half-m", type=float, default=10.0)
    ap.add_argument("--out-csv", required=True)
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args()

    tmp_tab = Path(tempfile.mkdtemp(prefix="parity_")) / "tabular_parity.csv"
    obs = pd.DataFrame([{
        "observation_id": "parity:1", "site": "parity", "source": "parity",
        "source_version": str(args.year), "observation_type": "field",
        "reference_date": f"{args.year}-01-01", "lon": args.lon, "lat": args.lat,
        "agb_mg_ha": 0.0, "license": "test", "model_status": "validation",
        "biome": "Amazônia", "fitofisionomia_group": "forest",
    }])
    build_observation_features(
        obs, tmp_tab, optical_path=args.annual, dem_path=args.dem,
        mapbiomas_dir=args.mapbiomas_dir, half_m=args.half_m,
        history=True, history_start=2007, history_end=args.year, texture=False,
    )
    tab = pd.read_csv(tmp_tab).iloc[0]

    cells, _ = build_features_30m(args.annual, args.dem, None, args.mapbiomas_dir,
                                 args.year, res_m=30.0)
    dist = ((cells["lon"] - args.lon) ** 2 + (cells["lat"] - args.lat) ** 2)
    ras = cells.loc[dist.idxmin()]

    meta_cols = {"observation_id", "site", "source", "source_version", "observation_type",
                 "reference_date", "year", "lon", "lat", "biome", "fitofisionomia",
                 "fitofisionomia_group", "model_status", "feature_na", "mapbiomas_class"}
    tab_cols = set(tab.index)
    ras_cols = set(ras.index)
    common = sorted(c for c in tab_cols & ras_cols if c not in meta_cols)
    rows = []
    for c in common:
        a, b = tab[c], ras[c]
        try:
            a, b = float(a), float(b)
            delta = b - a
            rel = delta / abs(a) if a not in (0.0,) and np.isfinite(a) else np.nan
            rows.append({"feature": c, "tabular": a, "raster": b,
                         "delta": delta, "rel_delta": rel})
        except (TypeError, ValueError):
            rows.append({"feature": c, "tabular": a, "raster": b,
                         "delta": np.nan, "rel_delta": np.nan})
    table = pd.DataFrame(rows)
    out_csv = Path(args.out_csv); out_csv.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_csv, index=False, encoding="utf-8")

    summary = {
        "year": args.year, "lon": args.lon, "lat": args.lat, "half_m": args.half_m,
        "mapbiomas_class_tabular": float(tab.get("mapbiomas_class", np.nan)),
        "mapbiomas_class_raster": float(ras.get("mapbiomas_class", np.nan)),
        "fitofisionomia_group_tabular": str(tab.get("fitofisionomia_group", "")),
        "fitofisionomia_group_raster_derived": "forest" if float(ras.get("mapbiomas_class", np.nan)) == 3 else "savanna" if float(ras.get("mapbiomas_class", np.nan)) == 4 else "unknown",
        "n_common": len(common),
        "only_tabular": sorted(c for c in tab_cols - ras_cols if c not in meta_cols),
        "only_raster": sorted(c for c in ras_cols - tab_cols if c not in meta_cols),
        "features_nonzero_delta": table.loc[table["delta"].abs() > 1e-9, "feature"].tolist(),
        "out_csv": str(out_csv),
    }
    Path(args.out_json).write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                                   encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(table.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
