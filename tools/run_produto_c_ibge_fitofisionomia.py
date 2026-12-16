"""Passo 15.2 — Produto C experimental com fitofisionomia IBGE real (v2).

Reabre ``by_fitofisionomia`` com o raster IBGE 1:250.000 (versao 2026,
``legenda_2``) na grade exata do mapa de Paragominas 2018, registrando
licenca, SHA-256, validacao de CRS/grade e reconciliacao com MapBiomas.
Mantem o v1 intacto; saida nova e experimental, sem champion.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import rasterio

from biomass_model.aggregation.polygon import polygon_raster_stats
from biomass_model.contract import contract_digest
from biomass_model.datasets.ibge import BASE_URL, DEFAULT_VERSION, FILES, LICENSE


def _sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _grid_check(template: str, raster: str) -> dict:
    with rasterio.open(template) as t, rasterio.open(raster) as r:
        values = r.read(1)
        codes = sorted(int(v) for v in np.unique(values) if int(v) > 0)
        return {
            "crs_equal": bool(r.crs == t.crs),
            "transform_equal": bool(r.transform == t.transform),
            "shape_equal": bool((r.height, r.width) == (t.height, t.width)),
            "crs": str(r.crs),
            "width": int(r.width),
            "height": int(r.height),
            "pixel_size": [float(r.transform.a), float(r.transform.e)],
            "n_codes": len(codes),
            "codes": codes,
            "n_pixels_nonzero": int((values > 0).sum()),
        }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--map",
                    default="data/processed/validation_base/par2018_agb_5km_30m_degrad.tif")
    ap.add_argument("--polygon",
                    default="data/processed/produto_c/inputs/paragominas_municipio_ibge2025.gpkg")
    ap.add_argument("--contract",
                    default="data/processed/features/train_611_temporal/reissue_v2/"
                            "s2_strict_amazon_baseline.contract.json")
    ap.add_argument("--fitofisionomia-raster",
                    default="data/processed/fitofisionomia/par2018_5km_ibge_legenda2.tif")
    ap.add_argument("--fitofisionomia-codes",
                    default="data/processed/fitofisionomia/par2018_5km_ibge_legenda2.json")
    ap.add_argument("--reconcile-csv",
                    default="data/processed/fitofisionomia/"
                            "par2018_5km_ibge_mapbiomas_reconcile.csv")
    ap.add_argument("--vector",
                    default="data/raw/ibge/versao_2026/areas/vege_area.shp")
    ap.add_argument("--out",
                    default="data/processed/produto_c/"
                            "produto_c_paragominas_2018_v2_ibge_fitofisionomia.json")
    ap.add_argument("--version", default="produto_c_paragominas_2018_v2")
    ap.add_argument("--year", type=int, default=2018)
    ap.add_argument("--block-size-m", type=float, default=1000.0)
    ap.add_argument("--n-boot", type=int, default=200)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    contract = json.loads(Path(args.contract).read_text(encoding="utf-8"))
    result = polygon_raster_stats(
        args.map, args.polygon,
        value_band=1, class_band=6, degraded_band=5, aoa_band=11,
        fitofisionomia_raster=args.fitofisionomia_raster,
        fitofisionomia_codes=args.fitofisionomia_codes,
        contract=contract,
        require_domain=True,
        block_size_m=args.block_size_m,
        n_boot=args.n_boot,
        seed=args.seed,
        year=args.year,
    )
    grid = _grid_check(args.map, args.fitofisionomia_raster)
    total_mg = float(result.get("total_mg") or 0.0)
    area_ha = float(result.get("area_analyzed_ha") or 0.0)
    mean = float(result.get("mean_agbd_mg_ha") or 0.0)
    result["stock_sum_check"] = {
        "method": "soma celula a celula de agb (Mg/ha) * area elegivel (ha)",
        "total_mg": total_mg,
        "mean_times_area_mg": float(mean * area_ha),
        "matches": bool(np.isclose(total_mg, mean * area_ha, rtol=1e-9, atol=1e-6)),
    }
    result["fitofisionomia_ibge"] = {
        "source": f"{BASE_URL}/versao_{DEFAULT_VERSION}/",
        "version": DEFAULT_VERSION,
        "dataset": "vegetacao_1_250_000_areas",
        "license": LICENSE,
        "raster": {
            "path": args.fitofisionomia_raster,
            "sha256": _sha256(args.fitofisionomia_raster),
        },
        "codes": {
            "path": args.fitofisionomia_codes,
            "sha256": _sha256(args.fitofisionomia_codes),
        },
        "vector": {
            "path": args.vector,
            "sha256": _sha256(args.vector),
        },
        "grid_validation": grid,
        "reconcile_csv": {
            "path": args.reconcile_csv,
            "sha256": _sha256(args.reconcile_csv) if Path(args.reconcile_csv).exists() else None,
        },
        "note": "by_fitofisionomia real com legenda_2 IBGE; substitute temporario "
                "nao usado nesta saida v2; v1 preservado.",
    }
    result["product_meta"] = {
        "version": args.version,
        "product": "produto_c",
        "experimental": True,
        "champion": False,
        "model_status": "experimental_sem_champion",
        "map": {"path": args.map, "sha256": _sha256(args.map)},
        "polygon": {"path": args.polygon, "sha256": _sha256(args.polygon)},
        "contract": {
            "path": args.contract,
            "sha256": _sha256(args.contract),
            "contract_digest": contract_digest(contract),
            "domain_kind": contract.get("domain_kind"),
            "supported_classes": contract.get("supported_classes"),
        },
        "notes": [
            "Produto experimental; nenhum champion/promocao; nao e base MRV.",
            "Fitofisionomia IBGE 1:250.000 v2026 (legenda_2) rasterizada na grade "
            "do mapa; by_fitofisionomia real (fitofisionomia_source=ibge_raster).",
            "Validacao de campo independente insuficiente no poligono (R-13/R-06).",
            "v1 (substituto nomeado mapbiomas_groups_temporary) preservado.",
        ],
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str),
                   encoding="utf-8")
    result["product_meta"]["json_path"] = str(out)
    result["product_meta"]["json_sha256"] = _sha256(out)
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "fitofisionomia_source": result.get("fitofisionomia_source"),
        "by_fitofisionomia_status": result.get("by_fitofisionomia_status"),
        "area_analyzed_ha": area_ha,
        "total_mg": total_mg,
        "by_fitofisionomia": [
            {k: row.get(k) for k in ("code", "label", "n_cells", "area_ha",
                                     "mean_agbd_mg_ha", "total_mg")}
            for row in result.get("by_fitofisionomia", [])
        ],
        "grid_validation": grid,
        "stock_sum_check": result["stock_sum_check"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
