"""Auditoria da amostragem de classe MapBiomas: ponto x buffer (~1 km).

Usa o ano da parcela (``year``) e compara a classe amostrada no ponto com a
composição de um buffer quadrado (``--half-m``). Útil para coordenadas IFN de
~11 km e para sinalizar baixa confiança (docs/120 §2.5, docs/123).

Uso:
  python tools/audit_class_buffer.py \
    --ready data/processed/feature_store/biome/ready.csv \
    --mapbiomas-dir "C:/.../Mapbiomas_Uso_do_Solo" \
    --out-csv data/processed/class_buffer_audit/audit.csv \
    --summary-json data/processed/class_buffer_audit/summary.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.land_context import mapbiomas_buffer_composition
from biomass_model.vegetation_mask import (class_group, class_name,
                                            is_vegetation)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ready", required=True)
    ap.add_argument("--mapbiomas-dir", required=True)
    ap.add_argument("--out-csv", required=True)
    ap.add_argument("--summary-json", default=None)
    ap.add_argument("--half-m", type=float, default=500.0)
    args = ap.parse_args()

    data = pd.read_csv(args.ready)
    if "feature_year" in data.columns:
        data = data[data["feature_year"].notna()].copy()
    data["year"] = pd.to_numeric(data["year"], errors="coerce")
    data = data.dropna(subset=["year", "lon", "lat"]).reset_index(drop=True)
    data["point_class"] = pd.to_numeric(data.get("mapbiomas_class"), errors="coerce")

    frames = []
    for year, group in data.groupby(data["year"].astype(int)):
        comp = mapbiomas_buffer_composition(
            args.mapbiomas_dir, int(year),
            group["lon"].to_numpy(float), group["lat"].to_numpy(float),
            half_m=args.half_m,
        )
        comp.insert(0, "observation_id", group["observation_id"].to_numpy())
        frames.append(comp)
    buffer = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["observation_id"])

    out = data.merge(buffer, on="observation_id", how="left")
    out["majority_matches_point"] = (
        out["buf_majority_class"] == out["point_class"])
    out["point_is_vegetation"] = out["point_class"].map(is_vegetation)
    out["majority_is_vegetation"] = out["buf_majority_class"].map(is_vegetation)
    out["point_group"] = out["point_class"].map(class_group)
    out["majority_group"] = out["buf_majority_class"].map(class_group)
    out["low_confidence"] = (
        (~out["majority_matches_point"])
        | (out["buf_majority_frac"] < 0.5)
        | (out["buf_valid_frac"] < 0.5)
    )

    out_csv = Path(args.out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_csv, index=False, encoding="utf-8")

    mism = out[~out["majority_matches_point"]]
    summary = {
        "n": int(len(out)),
        "half_m": float(args.half_m),
        "year_source": "parcel year (observations)",
        "majority_matches_point": int(out["majority_matches_point"].sum()),
        "majority_mismatch": int(len(mism)),
        "majority_mismatch_frac": float(len(mism) / len(out)) if len(out) else None,
        "low_confidence": int(out["low_confidence"].sum()),
        "low_confidence_frac": float(out["low_confidence"].mean()) if len(out) else None,
        "point_not_vegetation": int((~out["point_is_vegetation"].astype(bool)).sum()),
        "valid_frac_median": float(out["buf_valid_frac"].median()),
        "majority_frac_median": float(out["buf_majority_frac"].median()),
        "mismatch_by_biome": mism.groupby("biome").size().to_dict(),
        "mismatch_by_point_class": {
            str(int(k)): {"name": class_name(k), "n": int(v)}
            for k, v in mism["point_class"].value_counts().items()
        },
        "low_confidence_by_class": {
            str(int(k)): {"name": class_name(k), "n": int(v)}
            for k, v in out.loc[out["low_confidence"], "point_class"]
            .value_counts().items()
        },
    }
    if args.summary_json:
        path = Path(args.summary_json)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                        encoding="utf-8")

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("CSV:", out_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
