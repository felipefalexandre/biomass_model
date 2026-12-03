"""CLI do feature store: prepara e reutiliza as bases de features por area.

Exemplos:
  python tools/feature_store.py --area par2018 init --observations par_2018_obs.csv
  python tools/feature_store.py --area par2018 ingest --layer static --csv par2018_features_30m.csv
  python tools/feature_store.py --area par2018 build-veg --composites "s2_annual_par*.tif"
  python tools/feature_store.py --area par2018 ingest --layer gedi --csv par2018_structure_l2b_all.csv
  python tools/feature_store.py --area par2018 ingest --layer als --csv par2018_structure_als.csv
  python tools/feature_store.py --area par2018 export --out ready.csv
  python tools/feature_store.py --area par2018 status
"""

from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import pandas as pd

from biomass_model.feature_store import FeatureStore
from biomass_model.vegetation import (annual_index_table, temporal_summary,
                                      year_from_path)


def _composites(spec: str) -> dict[int, str]:
    paths: list[str] = []
    for item in spec.split(","):
        item = item.strip()
        if not item:
            continue
        if any(ch in item for ch in "*?["):
            paths.extend(sorted(glob.glob(item)))
        else:
            paths.append(item)
    return {year_from_path(p): p for p in paths}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--area", required=True)
    ap.add_argument("--root", default="data/processed/feature_store")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init")
    p.add_argument("--observations", required=True)
    p = sub.add_parser("ingest")
    p.add_argument("--layer", required=True)
    p.add_argument("--csv", required=True)
    p.add_argument("--version", default="1")
    p = sub.add_parser("build-veg")
    p.add_argument("--composites", required=True)
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("export")
    p.add_argument("--out", required=True)
    p.add_argument("--layers", default=None)
    p = sub.add_parser("stale")
    p.add_argument("--expected", required=True, help="name=version,...")
    p = sub.add_parser("build-climate")
    p.add_argument("--nc", required=True)
    p.add_argument("--cache", required=True)
    p.add_argument("--start-year", type=int, default=2000)
    p.add_argument("--end-year", type=int, default=2025)
    p.add_argument("--force", action="store_true")
    sub.add_parser("status")
    args = ap.parse_args()

    store = FeatureStore(Path(args.root) / args.area)

    if args.cmd == "init":
        n = store.register_observations(pd.read_csv(args.observations))
        print("observations:", n)
    elif args.cmd == "ingest":
        n = store.upsert_layer(args.layer, pd.read_csv(args.csv), version=args.version)
        print(f"layer {args.layer}: {n} rows")
    elif args.cmd == "build-veg":
        comps = _composites(args.composites)
        if not comps:
            raise SystemExit("nenhum composto")
        obs = store.observations()
        todo = obs if args.force else obs[obs["observation_id"].isin(store.missing("veg"))]
        if len(todo):
            annual = annual_index_table(comps, todo["lon"].to_numpy(float),
                                        todo["lat"].to_numpy(float))
            summ = temporal_summary(annual, sorted(comps))
            frame = pd.concat([
                todo[["observation_id"]].reset_index(drop=True),
                annual.reset_index(drop=True), summ.reset_index(drop=True)], axis=1)
            n = store.upsert_layer("veg", frame,
                                   version="-".join(map(str, sorted(comps))),
                                   params={"n_years": len(comps)})
            print(f"veg: {n} rows")
        else:
            print("veg: nada a fazer (já completo)")
    elif args.cmd == "export":
        layers = [c.strip() for c in args.layers.split(",")] if args.layers else None
        out = store.export(layers)
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        out.to_csv(args.out, index=False, encoding="utf-8")
        print(f"export: {len(out)} rows, {out.shape[1]} cols -> {args.out}")
    elif args.cmd == "stale":
        expected = dict(item.split("=", 1) for item in args.expected.split(",") if item)
        print(json.dumps(store.stale_versions(expected), indent=2, ensure_ascii=False))
    elif args.cmd == "build-climate":
        from biomass_model.datasets.merge import add_multi_year_features, build_precip_cache

        obs = store.observations()
        todo = obs if args.force else obs[obs["observation_id"].isin(store.missing("climate"))]
        if len(todo):
            pts = todo[["observation_id", "lon", "lat"]].copy()
            cache = build_precip_cache(args.nc, pts, args.cache,
                                       start_year=args.start_year, end_year=args.end_year)
            annual = add_multi_year_features(cache, windows=(3, 5))
            annual = annual[annual["observation_id"].isin(todo["observation_id"])]
            if "reference_date" in todo.columns:
                years = pd.to_datetime(todo["reference_date"], errors="coerce").dt.year
            elif "year" in todo.columns:
                years = todo["year"]
            else:
                years = pd.Series([None] * len(todo))
            year_map = pd.Series(years.to_numpy(), index=todo["observation_id"].to_numpy())
            annual["_obs_year"] = annual["observation_id"].map(year_map)
            sel = annual[annual["year"] == annual["_obs_year"]].drop(columns=["_obs_year"])
            n = store.upsert_layer("climate", sel,
                                   version=f"{args.start_year}-{args.end_year}",
                                   params={"windows": [3, 5]})
            print(f"climate: {n} rows")
        else:
            print("climate: nada a fazer")
    elif args.cmd == "status":
        print(json.dumps(store.status(), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
