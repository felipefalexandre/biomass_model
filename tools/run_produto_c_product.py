"""Executa o Produto C experimental em mapa real (saida versionada *_v1)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biomass_model.produto_c import run_produto_c_product  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--map", required=True)
    ap.add_argument("--polygon", required=True)
    ap.add_argument("--contract", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--version", default="produto_c_paragominas_2018_v1")
    ap.add_argument("--year", type=int, default=2018)
    ap.add_argument("--value-band", type=int, default=1)
    ap.add_argument("--class-band", type=int, default=6)
    ap.add_argument("--degraded-band", type=int, default=5)
    ap.add_argument("--aoa-band", type=int, default=11)
    ap.add_argument("--block-size-m", type=float, default=1000.0)
    ap.add_argument("--n-boot", type=int, default=200)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)
    result = run_produto_c_product(
        args.map, args.polygon, args.contract, args.out,
        version=args.version, year=args.year,
        value_band=args.value_band, class_band=args.class_band,
        degraded_band=args.degraded_band, aoa_band=args.aoa_band,
        block_size_m=args.block_size_m, n_boot=args.n_boot, seed=args.seed,
    )
    summary = {
        "version": result["product_meta"]["version"],
        "experimental": result["product_meta"]["experimental"],
        "champion": result["product_meta"]["champion"],
        "polygon_area_ha": result["polygon_area_ha"],
        "raster_inside_area_ha": result["raster_inside_area_ha"],
        "outside_raster_ha": result["outside_raster_ha"],
        "area_analyzed_ha": result["area_analyzed_ha"],
        "mean_agbd_mg_ha": result["mean_agbd_mg_ha"],
        "total_mg": result["total_mg"],
        "stock_sum_check": result["stock_sum_check"],
        "zero_agb_area_ha": result["zero_agb_area_ha"],
        "excluded_by_reason_ha": result["excluded_by_reason_ha"],
        "supported_classes": result["supported_classes"],
        "unsupported_classes_nonzero": [
            d for d in result["unsupported_classes"] if d["area_ha"] > 0
        ],
        "by_class": result["by_class"],
        "by_fitofisionomia_status": result["by_fitofisionomia_status"],
        "fitofisionomia_substitute": result["fitofisionomia_substitute"],
        "uncertainty_covered": result["uncertainty"]["covered_components"],
        "uncertainty_not_covered": result["uncertainty"]["not_covered_components"],
        "uncertainty_combined": result["uncertainty"]["combined"],
        "qa_status": result["qa"]["status"],
        "qa_checks": result["qa"]["checks"],
        "product_meta": result["product_meta"],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
