"""Passo 35 — relatorio de divergencia R-24 (IBGE x substituto x MapBiomas).

Le rasters/artefatos existentes read-only (2 templates: 5 km e map42) e grava
``data/reference/validation/r24_divergence_v1.json``. Nao altera rasters,
mapas, Produto C ou IBGE; nao fecha R-24 por decreto; D-T26 mantido (IBGE
nao e preditor).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import rasterio

from biomass_model.r24_divergence import (
    DIVERGENCE_HIGH_THRESHOLD,
    compute_divergence_from_arrays,
)
from biomass_model.vegetation_mask import class_group

REF = Path("data/reference/validation")
OUT = REF / "r24_divergence_v1.json"
TEMPLATES = [
    {
        "label": "par2018_agb_5km_30m_degrad",
        "raster": Path("data/processed/validation_base/par2018_agb_5km_30m_degrad.tif"),
        "ibge_raster": Path("data/processed/fitofisionomia/par2018_5km_ibge_legenda2.tif"),
        "ibge_codes": Path("data/processed/fitofisionomia/par2018_5km_ibge_legenda2.json"),
        "mapbiomas_raster": Path("data/processed/fitofisionomia/par2018_5km_mapbiomas_class.tif"),
        "reconcile_csv": Path("data/processed/fitofisionomia/par2018_5km_ibge_mapbiomas_reconcile.csv"),
        "r24_report": REF / "r24_ibge_fitofisionomia_v1.json",
        "product_c_v2": REF / "produto_c_paragominas_2018_v2_ibge_fitofisionomia.json",
        "product_c_v1": REF / "produto_c_paragominas_2018_v1.json",
    },
    {
        "label": "par2018_agb_map_42",
        "raster": Path("data/processed/validation_base/par2018_agb_map.tif"),
        "ibge_raster": Path("data/processed/fitofisionomia/par2018_map42_ibge_legenda2.tif"),
        "ibge_codes": Path("data/processed/fitofisionomia/par2018_map42_ibge_legenda2.json"),
        "mapbiomas_raster": Path("data/processed/fitofisionomia/par2018_map42_mapbiomas_class.tif"),
        "reconcile_csv": Path("data/processed/fitofisionomia/par2018_map42_ibge_mapbiomas_reconcile.csv"),
        "r24_report": REF / "r24_ibge_par2018_map42_v1.json",
        "product_c_v2": None,
        "product_c_v1": None,
    },
]


def _sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_info(path: Path | None) -> dict:
    if path is None:
        return {"exists": False, "path": None, "sha256": None}
    return {
        "path": path.as_posix(), "exists": path.exists(),
        "bytes": int(path.stat().st_size) if path.exists() else None,
        "sha256": _sha256(path),
    }


def _ibge_labels(path: Path) -> dict[int, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {int(c["code"]): str(c.get("label")) for c in data.get("codes", [])}


def _ibge_groups(reconcile_csv: Path) -> dict[int, str]:
    import pandas as pd

    frame = pd.read_csv(reconcile_csv)
    out: dict[int, str] = {}
    for _, row in frame.iterrows():
        out[int(row["fitofisionomia_code"])] = str(row["fitofisionomia_group"])
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)
    template_reports = []
    any_high = False
    for spec in TEMPLATES:
        with rasterio.open(spec["raster"]) as ds:
            agb = ds.read(1).astype("float64")
            domain_mask = ds.read(2).astype("float64") if ds.count >= 2 else 1.0
            transform = ds.transform
            crs = str(ds.crs)
            shape = [int(ds.height), int(ds.width)]
        area_per_cell = abs(float(transform.a) * float(transform.e)) / 10000.0
        with rasterio.open(spec["ibge_raster"]) as ds:
            ibge = ds.read(1).astype("int64")
        with rasterio.open(spec["mapbiomas_raster"]) as ds:
            mb = ds.read(1).astype("int64")
            mb_full = ds.read(1).astype("int64")
        if agb.shape != ibge.shape or agb.shape != mb.shape:
            raise SystemExit(f"shape divergente no template {spec['label']}")
        mask = np.isfinite(agb) & np.isfinite(domain_mask) & (domain_mask == 1)
        labels = _ibge_labels(spec["ibge_codes"])
        groups = _ibge_groups(spec["reconcile_csv"])
        mb_groups = {int(c): class_group(c) for c in np.unique(mb_full) if c > 0}
        div = compute_divergence_from_arrays(
            agb_mg_ha=agb, ibge_codes=ibge, mapbiomas_codes=mb,
            area_per_cell_ha=area_per_cell, ibge_labels=labels,
            ibge_groups=groups, mapbiomas_class_group=mb_groups,
            eligible_mask=mask, threshold=DIVERGENCE_HIGH_THRESHOLD,
            template_label=spec["label"],
        )
        # distribuicao MapBiomas no template inteiro (referencia de composicao)
        full_rows = []
        valid_mb = (mb_full > 0)
        total_cells = int(valid_mb.sum())
        for code in sorted(int(c) for c in np.unique(mb_full[valid_mb])):
            cells = int((mb_full == code).sum())
            full_rows.append({
                "mapbiomas_class": code,
                "class_group": class_group(code),
                "n_cells": cells,
                "area_ha": float(cells * area_per_cell),
                "area_fraction": (cells / total_cells) if total_cells else None,
            })
        div["mapbiomas_class_distribution_full_template"] = full_rows
        div["grid"] = {
            "crs": crs, "shape": shape, "area_per_cell_ha": area_per_cell,
        }
        div["inputs"] = {
            "raster": _file_info(spec["raster"]),
            "ibge_raster": _file_info(spec["ibge_raster"]),
            "ibge_codes": _file_info(spec["ibge_codes"]),
            "mapbiomas_raster": _file_info(spec["mapbiomas_raster"]),
            "reconcile_csv": _file_info(spec["reconcile_csv"]),
            "r24_report": _file_info(spec["r24_report"]),
            "product_c_v2": _file_info(spec["product_c_v2"]),
            "product_c_v1": _file_info(spec["product_c_v1"]),
        }
        if spec["product_c_v2"] is not None and spec["product_c_v2"].exists():
            v2 = json.loads(spec["product_c_v2"].read_text(encoding="utf-8"))
            by_fit = {int(r["code"]): r for r in v2.get("by_fitofisionomia", [])}
            computed = {}
            for row in div.get("by_fitofisionomia_ibge", []):
                code = int(str(row["label"]).split(":", 1)[0])
                computed[code] = {
                    "area_ha": row["area_ha"], "total_mg": row["total_mg"],
                }
            matches = all(
                code in by_fit
                and abs(computed[code]["area_ha"] - float(by_fit[code]["area_ha"])) < 1e-6
                and abs(computed[code]["total_mg"] - float(by_fit[code]["total_mg"])) < 1e-3
                for code in computed
            )
            div["matches_product_c_v2_by_fitofisionomia"] = bool(matches)
        else:
            div["matches_product_c_v2_by_fitofisionomia"] = None
        div["limitations"] = [
            "IBGE 1:250.000 e mais grosseira que o mapa 30 m (poligonos generalizados); "
            "classes IBGE nao sao verdade de campo e nao tem atribuicao anual.",
            "Substituto mapbiomas_groups_temporary_v1 usa crosswalk class_group "
            "(MapBiomas -> grupo) e nao e fitofisionomia IBGE.",
            "Comparacao sobre celulas elegiveis (AGB finito, domain_mask=1 e "
            "classes validas); nao e validacao de acuracia.",
            "IBGE permanece estratificacao oficial/reporte; nao e preditor "
            "(D-T26); R-24 permanece parcial (licenca/cobertura por template) "
            "e nao e fechado por decreto.",
        ]
        if div.get("divergence", {}).get("divergence_high"):
            any_high = True
        template_reports.append(div)
    report = {
        "schema_version": "r24_divergence_v1",
        "date": args.date,
        "ticket": "R-24/D-T57 (Passo 35)",
        "method": {
            "metric": "total_variation_distance (0.5*sum|p_ibge - p_sub|)",
            "threshold_divergence_high": DIVERGENCE_HIGH_THRESHOLD,
            "categories": "IBGE coarse (forest->forest, anthropogenic->pasture, "
                          "secondary->secondary) vs MapBiomas class_group",
            "scope": "2 templates (par2018 5 km 30 m e par2018 map42); celulas "
                     "elegiveis comuns; area/AGB/estoque por categoria",
        },
        "n_templates": len(template_reports),
        "overall_divergence_high": any_high,
        "decision": {
            "ibge_role": "estratificacao/reporte oficial (D-T24); nao preditor (D-T26)",
            "substitute_role": "fallback nomeado mapbiomas_groups_temporary_v1 "
                               "com aviso quando nao ha IBGE; nunca rotulado IBGE",
            "r24_status": "parcial (nao fechado por decreto; depende de licenca/"
                          "cobertura por template e validacao)",
            "recommendation": (
                "Divergencia material detectada: manter IBGE como estratificacao "
                "oficial e usar mapbiomas_groups_temporary apenas como fallback "
                "com aviso; nao fechar R-24 por decreto."
                if any_high else
                "Sem divergencia material acima do limiar nos 2 templates; manter "
                "IBGE como estratificacao oficial e substituto como fallback com "
                "aviso; nao fechar R-24 por decreto."
            ),
        },
        "templates": template_reports,
        "limitations": [
            "Apenas 2 templates locais (Paragominas); nao representa todos os "
            "biomas/mapas do projeto.",
            "Divergencia mede composicao tematica, nao acuracia de campo.",
            "MapBiomas class_group pode ser grosseiro (ex.: forest agrega 3/6; "
            "agriculture agrega 39/41).",
            "Nenhum raster/mapa/Produto C/IBGE foi alterado.",
        ],
        "note": "Relatorio read-only D-T57; nenhuma promocao/aceite; D-T17/G3/G4 "
                "permanecem parciais; G2 blocked.",
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str),
                   encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "overall_divergence_high": any_high,
        "templates": [
            {
                "template": t.get("template"),
                "n_eligible_cells": t.get("n_eligible_cells"),
                "area_ha": t.get("area_ha"),
                "divergence": t.get("divergence"),
                "matches_product_c_v2_by_fitofisionomia": t.get(
                    "matches_product_c_v2_by_fitofisionomia"
                ),
                "ibge_areas": {
                    r["label"]: round(float(r["area_ha"]), 2)
                    for r in t.get("by_fitofisionomia_ibge", [])
                },
            }
            for t in template_reports
        ],
        "decision": report["decision"],
    }, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
