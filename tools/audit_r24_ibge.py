"""Passo 15/16 — auditoria R-24/R-12 da fitofisionomia IBGE (generalizada).

Generaliza o registro de licenca/hash/CRS/grade/paridade para qualquer mapa
template: ``--template`` (raster de referencia), ``--fit-raster`` (raster IBGE
ja rasterizado na grade), ``--codes``, ``--reconcile-csv`` e ``--out``. Por
padrao reproduz o mapa de Paragominas 2018 (Passo 15). Para outros mapas,
use a CLI ``fitofisionomia`` para gerar o raster na grade do template e
``fitofisionomia-reconcile`` para paridade opcional, depois rode esta
auditoria; o relatorio registra licenca, SHA-256, versao, validacao de
CRS/transform/shape e classes.

D-T24: IBGE 1:250.000 v2026 (`legenda_2`) e a fonte oficial para
estratificacao/reporte por mapa; nao e preditor (D-T26), nao e verdade de
campo e nao tem atribuicao anual. Mantem `mapbiomas_groups_temporary_v1`
(is_ibge=false) para mapas sem raster IBGE. Nao altera v1 nem dados
historicos.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

from biomass_model.datasets.ibge import BASE_URL, DEFAULT_VERSION, FILES, LICENSE

RAW = Path("data/raw/ibge/versao_2026")
DEFAULT_TEMPLATE = Path("data/processed/validation_base/par2018_agb_5km_30m_degrad.tif")
DEFAULT_FIT_RASTER = Path("data/processed/fitofisionomia/par2018_5km_ibge_legenda2.tif")
DEFAULT_FIT_CODES = Path("data/processed/fitofisionomia/par2018_5km_ibge_legenda2.json")
DEFAULT_RECONCILE = Path(
    "data/processed/fitofisionomia/par2018_5km_ibge_mapbiomas_reconcile.csv"
)
DEFAULT_PRODUCT_V1 = Path("data/reference/validation/produto_c_paragominas_2018_v1.json")
DEFAULT_PRODUCT_V2 = Path(
    "data/reference/validation/produto_c_paragominas_2018_v2_ibge_fitofisionomia.json"
)
DEFAULT_OUT = Path("data/reference/validation/r24_ibge_fitofisionomia_v1.json")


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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--template", default=str(DEFAULT_TEMPLATE))
    ap.add_argument("--fit-raster", default=str(DEFAULT_FIT_RASTER))
    ap.add_argument("--codes", default=str(DEFAULT_FIT_CODES))
    ap.add_argument("--reconcile-csv", default=str(DEFAULT_RECONCILE))
    ap.add_argument("--product-json", default=str(DEFAULT_PRODUCT_V2),
                    help="produto C com by_fitofisionomia real (vazio = nao ha)")
    ap.add_argument("--product-v1", default=str(DEFAULT_PRODUCT_V1))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--map-label", default=None)
    args = ap.parse_args(argv)

    template = Path(args.template) if args.template else None
    fit_raster = Path(args.fit_raster) if args.fit_raster else None
    codes = Path(args.codes) if args.codes else None
    reconcile = Path(args.reconcile_csv) if args.reconcile_csv else None
    def _optional_path(value: str) -> Path | None:
        if value is None or str(value).strip().lower() in {"", "none", "null"}:
            return None
        return Path(value)

    product_json = _optional_path(args.product_json)
    product_v1 = _optional_path(args.product_v1)
    out = Path(args.out)
    map_label = args.map_label or (template.stem if template else "unknown")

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

    template_info = _file_info(template) if template else {"exists": False}
    fit_raster_info = (
        _file_info(fit_raster) if fit_raster else {"exists": False}
    )
    fit_codes_info = _file_info(codes) if codes else {"exists": False}
    reconcile_info = (
        _file_info(reconcile) if reconcile else {"exists": False}
    )
    grid: dict = {}
    class_rows: list[dict] = []
    if template and template.exists() and fit_raster and fit_raster.exists():
        with rasterio.open(template) as t, rasterio.open(fit_raster) as r:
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
            if codes and codes.exists():
                code_table = json.loads(codes.read_text(encoding="utf-8"))
                labels = {int(c["code"]): c.get("label") for c in code_table.get("codes", [])}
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
    if reconcile and reconcile.exists():
        table = pd.read_csv(reconcile)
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
    else:
        parity = {"available": False, "note": "sem reconcile-csv para este mapa"}

    product_v2: dict = {"exists": False}
    if product_json and product_json.exists():
        prod = json.loads(product_json.read_text(encoding="utf-8"))
        product_v2 = {
            "path": product_json.as_posix(),
            "sha256": _sha256(product_json),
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
        }

    grid_ok = bool(
        grid.get("crs_equal") and grid.get("transform_equal") and grid.get("shape_equal")
    )
    reopened = bool(
        product_v2.get("fitofisionomia_source") == "ibge_raster"
        and product_v2.get("by_fitofisionomia_status") == "ok"
    )
    payload = {
        "schema_version": "r24_ibge_fitofisionomia_v1",
        "date": "2026-12-17",
        "ticket": "R-24/R-12",
        "map_id": map_label,
        "status": (
            "available_rasterized_map_templates" if grid_ok and not reopened
            else "available_rasterized_and_reopened" if grid_ok and reopened
            else "raster_not_validated"
        ),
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
            "fitofisionomia_source": "ibge_raster" if grid_ok else None,
        },
        "parity": parity,
        "produto_c": {
            "v1_preserved": (
                _file_info(product_v1) if product_v1 and product_v1.exists() else None
            ),
            "v2": product_v2 if product_json and product_json.exists() else None,
        },
        "alternative_temporary": {
            "name": "mapbiomas_groups_temporary",
            "version": "mapbiomas_groups_temporary_v1",
            "is_ibge": False,
            "usage": "mantido para mapas/areas sem camada IBGE; nunca rotulado como IBGE",
        },
        "reopened": {
            "by_fitofisionomia_real": reopened,
            "fitofisionomia_source": "ibge_raster" if grid_ok else None,
            "by_fitofisionomia_status": (
                product_v2.get("by_fitofisionomia_status") if reopened
                else "raster_validated_no_product_for_this_map" if grid_ok
                else "not_available"
            ),
            "hash_no_relatorio": bool(fit_raster_info.get("sha256")),
        },
        "limitations": [
            "IBGE 1:250.000 e mais grosseira que o mapa 30 m (poligonos generalizados); "
            "classe IBGE nao e verdade de campo e nao tem atribuicao anual.",
            "Rasterizacao por centro de pixel (all_touched=False) na grade exata do "
            "template; validar CRS/transform/shape por mapa.",
            "Reconciliacao com MapBiomas mede coerencia tematica, nao acuracia.",
            "Produto C permanece experimental, sem champion; R-13/R-06 e D-T17 "
            "continuam pendentes; IBGE nao e preditor (D-T26).",
        ],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "map_id": map_label,
        "status": payload["status"],
        "grid_ok": grid_ok,
        "fitofisionomia_source": payload["reopened"]["fitofisionomia_source"],
        "by_fitofisionomia_status": payload["reopened"]["by_fitofisionomia_status"],
        "by_fit_n": len(product_v2.get("by_fitofisionomia") or [])
        if isinstance(product_v2, dict) else 0,
        "reconcile_total_area_ha": parity.get("total_area_ha"),
        "n_classes": len(class_rows),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
