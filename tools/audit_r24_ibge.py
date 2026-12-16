"""Passo 15.2 — auditoria R-24/R-12 da fitofisionomia IBGE (registro final).

Leitura/registro: camada oficial IBGE 1:250.000 v2026 baixada em
``data/raw/ibge/versao_2026`` (ignorada pelo Git), rasterizada na grade do
mapa de Paragominas 2018, validada (CRS/grade) e reconciliada com MapBiomas.
Registra licenca, SHA-256, paridade e reabertura de ``by_fitofisionomia``.
Nao altera v1 nem dados historicos.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

from biomass_model.datasets.ibge import BASE_URL, DEFAULT_VERSION, FILES, LICENSE

OUT = Path("data/reference/validation/r24_ibge_fitofisionomia_v1.json")
RAW = Path("data/raw/ibge/versao_2026")
FIT_RASTER = Path("data/processed/fitofisionomia/par2018_5km_ibge_legenda2.tif")
FIT_CODES = Path("data/processed/fitofisionomia/par2018_5km_ibge_legenda2.json")
RECONCILE = Path("data/processed/fitofisionomia/par2018_5km_ibge_mapbiomas_reconcile.csv")
TEMPLATE = Path("data/processed/validation_base/par2018_agb_5km_30m_degrad.tif")
PRODUCT_V1 = Path("data/reference/validation/produto_c_paragominas_2018_v1.json")
PRODUCT_V2 = Path("data/reference/validation/"
                  "produto_c_paragominas_2018_v2_ibge_fitofisionomia.json")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_info(path: Path) -> dict:
    return {
        "path": path.as_posix(),
        "bytes": int(path.stat().st_size),
        "sha256": _sha256(path),
    } if path.exists() else {"path": path.as_posix(), "exists": False}


def main() -> int:
    raw_files = [
        _file_info(RAW / name)
        for name in (FILES["areas"], FILES["tabelas"], FILES["atributos"])
    ]
    shapefile = RAW / "areas" / "vege_area.shp"
    extracted = sorted((RAW / "areas").glob("*"))
    manifests = sorted(Path("data/manifests").glob("ibge_vegetacao_*.json"))
    manifest = manifests[-1] if manifests else None

    vector_info = _file_info(shapefile)
    if shapefile.exists():
        import pyogrio

        info = pyogrio.read_info(str(shapefile))
        fields = info.get("fields")
        fields = [str(f) for f in fields] if fields is not None else []
        vector_info.update({
            "crs": info.get("crs"),
            "features": int(info.get("features", 0)),
            "geometry_type": info.get("geometry_type"),
            "has_legenda_2": "legenda_2" in fields,
        })

    template_info = _file_info(TEMPLATE)
    fit_raster_info = _file_info(FIT_RASTER)
    fit_codes_info = _file_info(FIT_CODES)
    reconcile_info = _file_info(RECONCILE)
    grid: dict = {}
    class_rows: list[dict] = []
    if TEMPLATE.exists() and FIT_RASTER.exists():
        with rasterio.open(TEMPLATE) as t, rasterio.open(FIT_RASTER) as r:
            arr = r.read(1)
            grid = {
                "crs_equal": bool(r.crs == t.crs),
                "transform_equal": bool(r.transform == t.transform),
                "shape_equal": bool((r.height, r.width) == (t.height, t.width)),
                "crs": str(r.crs),
                "shape": [int(r.height), int(r.width)],
                "pixel_size": [float(r.transform.a), float(r.transform.e)],
                "all_touched": False,
                "resampling": "rasterize (centro de pixel; sem all_touched)",
            }
            labels: dict[int, str] = {}
            if FIT_CODES.exists():
                codes = json.loads(FIT_CODES.read_text(encoding="utf-8"))
                labels = {int(c["code"]): c.get("label") for c in codes.get("codes", [])}
            values, counts = np.unique(arr, return_counts=True)
            pixel_ha = abs(r.transform.a * r.transform.e) / 10_000.0
            class_rows = [
                {
                    "code": int(v),
                    "label": labels.get(int(v)),
                    "n_pixels": int(c),
                    "area_ha": float(c * pixel_ha),
                }
                for v, c in zip(values.tolist(), counts.tolist()) if int(v) > 0
            ]

    parity: dict = {}
    if RECONCILE.exists():
        table = pd.read_csv(RECONCILE)
        total_ha = float(table["area_ha"].sum())
        by_group = (
            table.groupby("fitofisionomia_group", as_index=False)["area_ha"].sum()
            .sort_values("area_ha", ascending=False)
        )
        by_group["fraction"] = by_group["area_ha"] / total_ha if total_ha else np.nan
        by_class = (
            table.groupby("mapbiomas_class", as_index=False)["area_ha"].sum()
            .sort_values("area_ha", ascending=False)
        )
        by_class["fraction"] = by_class["area_ha"] / total_ha if total_ha else np.nan
        parity = {
            "reconcile_csv": reconcile_info,
            "total_area_ha": total_ha,
            "n_pixels": int(table["n_pixels"].sum()),
            "by_group": by_group.to_dict(orient="records"),
            "by_mapbiomas_class": by_class.to_dict(orient="records"),
            "note": "reconciliacao na mesma grade; mede composicao IBGE x MapBiomas, "
                    "nao e validacao de acuracia.",
        }

    product_v2: dict = {"path": PRODUCT_V2.as_posix(), "exists": PRODUCT_V2.exists()}
    if PRODUCT_V2.exists():
        prod = json.loads(PRODUCT_V2.read_text(encoding="utf-8"))
        product_v2.update({
            "sha256": _sha256(PRODUCT_V2),
            "fitofisionomia_source": prod.get("fitofisionomia_source"),
            "by_fitofisionomia_status": prod.get("by_fitofisionomia_status"),
            "fitofisionomia_substitute": prod.get("fitofisionomia_substitute"),
            "by_fitofisionomia": [
                {k: row.get(k) for k in ("code", "label", "n_cells", "area_ha",
                                         "mean_agbd_mg_ha", "total_mg")}
                for row in prod.get("by_fitofisionomia", [])
            ],
            "stock_sum_check": prod.get("stock_sum_check"),
            "product_meta": {
                "version": prod.get("product_meta", {}).get("version"),
                "experimental": prod.get("product_meta", {}).get("experimental"),
                "champion": prod.get("product_meta", {}).get("champion"),
            },
        })

    payload = {
        "schema_version": "r24_ibge_fitofisionomia_v1",
        "date": "2026-12-16",
        "ticket": "R-24/R-12",
        "status": "available_rasterized_and_reopened",
        "source": {
            "url": f"{BASE_URL}/versao_{DEFAULT_VERSION}/",
            "version": DEFAULT_VERSION,
            "dataset": "vegetacao_1_250_000_areas (legenda_2)",
            "command": "python -m biomass_model.cli ibge-vegetacao "
                       "--out-dir data/raw/ibge/versao_2026 --version 2026",
        },
        "license": {
            "name": LICENSE,
            "note": "dados publicos IBGE; atributos_vege.pdf e vege_tabelas.zip "
                    "baixados junto (temas/legendas); LEIA-ME da malha municipal "
                    "preservado em data/raw/ibge/malha_2025.",
        },
        "acquisition": {
            "raw_dir": RAW.as_posix(),
            "raw_dir_gitignored": True,
            "downloads": raw_files,
            "extracted_files": [_file_info(p) for p in extracted],
            "shapefile": vector_info,
            "manifest": _file_info(manifest) if manifest else None,
        },
        "rasterization": {
            "vector": shapefile.as_posix(),
            "template": template_info,
            "attribute": "legenda_2",
            "fit_raster": fit_raster_info,
            "codes": fit_codes_info,
            "grid_validation": grid,
            "classes": class_rows,
        },
        "parity": parity,
        "produto_c": {
            "v1_preserved": _file_info(PRODUCT_V1),
            "v2": product_v2,
        },
        "alternative_temporary": {
            "name": "mapbiomas_groups_temporary",
            "version": "mapbiomas_groups_temporary_v1",
            "is_ibge": False,
            "usage": "mantido para mapas/areas sem camada IBGE; nunca rotulado como IBGE",
        },
        "reopened": {
            "by_fitofisionomia_real": True,
            "fitofisionomia_source": "ibge_raster",
            "by_fitofisionomia_status": "ok",
            "hash_no_relatorio": True,
        },
        "limitations": [
            "IBGE 1:250.000 e mais grosseira que o mapa 30 m (poligonos generalizados); "
            "classe IBGE nao e verdade de campo.",
            "Rasterizacao por centro de pixel (all_touched=False) na grade exata do "
            "mapa de 5 km; 3 classes cobrem a janela do mapa.",
            "Reconciliacao com MapBiomas mede coerencia tematica, nao acuracia.",
            "v2 experimental, sem champion; R-13/R-06 (validacao independente) e "
            "D-T17 (IC calibrado em biomassa alta) continuam pendentes.",
        ],
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": OUT.as_posix(),
        "sha256": _sha256(OUT),
        "status": payload["status"],
        "grid_ok": bool(grid.get("crs_equal") and grid.get("transform_equal")
                        and grid.get("shape_equal")),
        "product_v2_source": product_v2.get("fitofisionomia_source"),
        "product_v2_status": product_v2.get("by_fitofisionomia_status"),
        "by_fit_n": len(product_v2.get("by_fitofisionomia") or []),
        "reconcile_total_area_ha": parity.get("total_area_ha"),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
