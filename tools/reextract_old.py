"""Re-extrai as parcelas antigas (IFN 58 + Maraca 9) com o pipeline do composto anual.

Objetivo: uniformizar a base — as 58 antigas vinham de rasters por sitio (sem percentis); o
pipeline operacional usa o composto anual S2 + DEM + MapBiomas. O resultado substitui as
features antigas para treino, mantendo AGB/bioma/site.

Saidas em `--out-dir`: `features_ready_annual.csv`, `maraca_features_annual.csv`,
`reextract_summary.json`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from biomass_model.feature_prep import prepare_static_features
from biomass_model.feature_store import FeatureStore
from biomass_model.validation_base import attach_maraca_metadata


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ifn", default="data/processed/features/features_ready_30m.csv")
    ap.add_argument("--maraca", default="data/processed/validation_base/maraca_features_30m.csv")
    ap.add_argument("--maraca-canonical",
                    default="data/processed/validation_base/maraca_canonical.csv",
                    help="metadados CEOS/suporte/equacao das celulas de Maraca")
    ap.add_argument("--out-dir", default="data/processed/feature_store/rebuild")
    ap.add_argument("--mapbiomas-dir", required=True)
    ap.add_argument("--work-dir", default="data/processed/batch_features_rebuild")
    ap.add_argument("--size", type=int, default=64)
    ap.add_argument("--half-m", type=float, default=15.0)
    ap.add_argument("--max-cloud", type=int, default=40)
    args = ap.parse_args()

    out = Path(args.out_dir)
    store = FeatureStore(out)
    ifn = pd.read_csv(args.ifn)
    mar = pd.read_csv(args.maraca).copy()
    mar["observation_id"] = "maraca:" + mar["site"].astype(str)
    mar = attach_maraca_metadata(mar, args.maraca_canonical)
    both = pd.concat([ifn, mar], ignore_index=True)
    store.register_observations(both)

    result = prepare_static_features(
        store, mapbiomas_dir=args.mapbiomas_dir, work_dir=args.work_dir,
        size=args.size, half_m=args.half_m, max_cloud=args.max_cloud,
    )
    ready = store.export()
    ifn_out = ready[ready["observation_id"].astype(str).str.startswith("target:")].copy()
    mar_out = ready[ready["observation_id"].astype(str).str.startswith("maraca:")].copy()
    ifn_out.to_csv(out / "features_ready_annual.csv", index=False, encoding="utf-8")
    mar_out.to_csv(out / "maraca_features_annual.csv", index=False, encoding="utf-8")

    summary = {
        "todo": result.get("todo"), "ok": result.get("ok"), "failed": result.get("failed"),
        "errors": result.get("errors", [])[:30],
        "ifn_rows": int(len(ifn_out)), "maraca_rows": int(len(mar_out)),
        "ifn_feature_year": ifn_out.get("feature_year", pd.Series(dtype=float)).value_counts().to_dict()
        if "feature_year" in ifn_out else {},
        "out_dir": str(out),
    }
    (out / "reextract_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
