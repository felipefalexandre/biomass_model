"""Distância das parcelas de validação às amostras usadas no treinamento.

Sinaliza parcelas dentro de buffers configuráveis (default 1, 5, 10, 25 km) e
reporta por fonte/bioma. Implementa o requisito de excluir validação próxima do
treino sem fixar um limiar único (docs/125).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.validation.spatial import nearest_training_distance_km


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--validation", action="append", required=True,
                    help="CSV de validação (pode repetir); precisa lon/lat")
    ap.add_argument("--training", action="append", required=True,
                    help="CSV(s) de treino com lon/lat (pode repetir)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--summary", required=True)
    ap.add_argument("--buffers-km", default="5,10,25")
    ap.add_argument("--primary-buffer-km", type=float, default=25.0,
                    help="buffer principal de exclusão (default 25 km, decisão 2026-12-15)")
    ap.add_argument("--source-label", default=None)
    args = ap.parse_args()
    buffers = sorted({float(x) for x in args.buffers_km.split(",") if x.strip()}
                     | {float(args.primary_buffer_km)})

    train_frames = []
    for path in args.training:
        frame = pd.read_csv(path)
        frame["_train_file"] = Path(path).name
        if "observation_id" not in frame.columns:
            frame["observation_id"] = [f"row_{i}" for i in range(len(frame))]
        train_frames.append(frame[["observation_id", "lon", "lat", "_train_file"]])
    train = pd.concat(train_frames, ignore_index=True).dropna(subset=["lon", "lat"])
    train = train.drop_duplicates("observation_id").reset_index(drop=True)

    frames = []
    for i, path in enumerate(args.validation):
        frame = pd.read_csv(path)
        if "source" not in frame.columns:
            frame["source"] = args.source_label or Path(path).stem
        if "observation_id" not in frame.columns:
            frame["observation_id"] = [f"{Path(path).stem}:{j}" for j in range(len(frame))]
        frame["_validation_file"] = Path(path).name
        frames.append(frame)
    val = pd.concat(frames, ignore_index=True, sort=False)
    val = val.dropna(subset=["lon", "lat"]).reset_index(drop=True)

    dist, idx = nearest_training_distance_km(
        val["lon"].to_numpy(), val["lat"].to_numpy(),
        train["lon"].to_numpy(), train["lat"].to_numpy(),
    )
    val["nearest_train_km"] = dist
    ok = idx >= 0
    nearest_id = np.full(len(val), "", dtype=object)
    nearest_src = np.full(len(val), "", dtype=object)
    nearest_id[ok] = train["observation_id"].astype(str).to_numpy()[idx[ok]]
    nearest_src[ok] = train["_train_file"].astype(str).to_numpy()[idx[ok]]
    val["nearest_train_id"] = nearest_id
    val["nearest_train_source"] = nearest_src
    for b in buffers:
        tag = str(int(b)) if float(b).is_integer() else str(b).replace(".", "_")
        val[f"near_within_{tag}km"] = (val["nearest_train_km"] <= b).fillna(False)
    val["near_training_primary"] = (
        val["nearest_train_km"] <= float(args.primary_buffer_km)).fillna(False)
    val["validation_primary_kept"] = ~val["near_training_primary"]

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    val.to_csv(out, index=False, encoding="utf-8")

    summary = {
        "n_validation": int(len(val)),
        "n_training_points": int(len(train)),
        "primary_buffer_km": float(args.primary_buffer_km),
        "primary_excluded": int(val["near_training_primary"].sum()),
        "primary_kept": int((~val["near_training_primary"]).sum()),
        "buffers_km": buffers,
        "distance_km": {
            "min": float(val["nearest_train_km"].min()) if len(val) else None,
            "p25": float(val["nearest_train_km"].quantile(0.25)) if len(val) else None,
            "median": float(val["nearest_train_km"].median()) if len(val) else None,
            "p75": float(val["nearest_train_km"].quantile(0.75)) if len(val) else None,
            "max": float(val["nearest_train_km"].max()) if len(val) else None,
        },
        "by_source": {},
        "out": str(out),
    }
    for source, group in val.groupby("source", dropna=False):
        rec = {"n": int(len(group))}
        rec.update({f"within_{b}km": int((group["nearest_train_km"] <= b).sum())
                    for b in buffers})
        rec["excluded_primary"] = int(group["near_training_primary"].sum())
        rec["kept_primary"] = int((~group["near_training_primary"]).sum())
        rec["min_km"] = float(group["nearest_train_km"].min())
        rec["median_km"] = float(group["nearest_train_km"].median())
        summary["by_source"][str(source)] = rec
    if "biome" in val.columns:
        summary["by_biome"] = {
            str(k): int(v) for k, v in val["biome"].fillna("unknown").value_counts().items()
        }
    for region_col in ("region", "uf", "state"):
        if region_col in val.columns:
            summary[f"by_{region_col}"] = {
                str(k): int(v)
                for k, v in val[region_col].fillna("unknown").value_counts().items()
            }
            break
    summary_path = Path(args.summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                            encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
