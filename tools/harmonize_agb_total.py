"""Harmoniza AGB lenhosa -> AGB total e aplica a máscara de vegetação.

Uso:
  python tools/harmonize_agb_total.py \
    --ifn data/processed/features/train_611/ifn_features.csv \
    --maraca data/processed/features/train_611/maraca_features.csv \
    --out-dir data/processed/features/train_611/total

Gera `ifn_features_total.csv`, `maraca_features_total.csv` e `summary.json`.
A coluna `agb_mg_ha` (lenhosa) é preservada; o alvo novo é `agb_total_mg_ha`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from biomass_model.agb_total import harmonize_frame, plausibility_qa
from biomass_model.vegetation_mask import class_name, vegetation_mask


def _prepare(frame: pd.DataFrame, *, filter_vegetation: bool) -> tuple[pd.DataFrame, dict]:
    frame = frame.copy()
    frame["mapbiomas_class"] = pd.to_numeric(frame["mapbiomas_class"], errors="coerce")
    frame = harmonize_frame(frame)
    if filter_vegetation:
        keep = vegetation_mask(frame["mapbiomas_class"].fillna(-1))
        excluded = frame[~keep]
        frame = frame[keep].copy()
    else:
        excluded = frame.iloc[0:0]
    frame_qa, qa_report = plausibility_qa(frame, value_col="agb_total_mg_ha")
    summary = {
        "rows": int(len(frame)),
        "excluded_non_vegetation": int(len(excluded)),
        "excluded_by_class": {
            str(int(k)): {
                "name": class_name(k),
                "n": int(v),
            }
            for k, v in excluded["mapbiomas_class"].value_counts().items()
        },
        "total_mean": float(pd.to_numeric(frame["agb_total_mg_ha"], errors="coerce").mean()),
        "woody_mean": float(pd.to_numeric(frame["agb_mg_ha"], errors="coerce").mean()),
        "nonwoody_mean": float(pd.to_numeric(frame["agb_nonwoody_mg_ha"], errors="coerce").mean()),
        "quality": frame["agb_total_quality"].value_counts().to_dict(),
        "plausibility": qa_report,
    }
    return frame_qa, summary


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ifn", required=True)
    ap.add_argument("--maraca", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--no-vegetation-filter", action="store_true",
                    help="mantem classes fora da mascara (nao recomendado)")
    args = ap.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    filter_vegetation = not args.no_vegetation_filter

    ifn = pd.read_csv(args.ifn)
    maraca = pd.read_csv(args.maraca)
    ifn_total, ifn_summary = _prepare(ifn, filter_vegetation=filter_vegetation)
    maraca_total, maraca_summary = _prepare(maraca, filter_vegetation=filter_vegetation)

    ifn_total.to_csv(out / "ifn_features_total.csv", index=False, encoding="utf-8")
    maraca_total.to_csv(out / "maraca_features_total.csv", index=False, encoding="utf-8")

    import hashlib

    def _sha(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        return digest.hexdigest()

    summary = {
        "ifn": ifn_summary,
        "maraca": maraca_summary,
        "target": "agb_total_mg_ha",
        "woody_column": "agb_mg_ha",
        "method": "woody + nonwoody_default_v1",
        "vegetation_filter": filter_vegetation,
        "artifacts": {
            "ifn_features_total.csv": _sha(out / "ifn_features_total.csv"),
            "maraca_features_total.csv": _sha(out / "maraca_features_total.csv"),
        },
    }
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
