"""Auditoria do pacote RAINFOR/EIDC (2017-2019): campos e limitações.

Verifica o que o CSV público fornece (Plot_number, Tree_ID, Tag_No, DBH,
Latitude, Longitude) e o que falta para AGB/ha (área por parcela, altura,
densidade da madeira, espécie, condição viva/morta e data por parcela).
Não calcula AGB/ha nem imputa campos ausentes.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--trees", default="data/raw/inventarios/rainfor/data/tree_data.csv")
    ap.add_argument("--ro-crate", default="data/raw/inventarios/rainfor/ro-crate-metadata.json")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-plots", required=True)
    args = ap.parse_args()
    trees = pd.read_csv(args.trees)
    cols = list(trees.columns)
    required_by_use = {
        "plot_id": ["Plot_number"],
        "tree_id": ["Tree_ID", "Tag_No"],
        "dbh": ["DBH"],
        "coordinate": ["Latitude", "Longitude"],
        "height": ["height", "H", "Htot", "Hcom", "height_m"],
        "plot_area": ["area_ha", "plot_area_ha", "area", "plot_size"],
        "wood_density": ["wd_g_cm3", "wood_density", "WSD"],
        "species": ["species", "scientific_name", "Species"],
        "condition_dead": ["dead", "status", "condition", "alive"],
        "date": ["date", "year", "census_date"],
    }
    presence = {
        use: [c for c in candidates if c in cols]
        for use, candidates in required_by_use.items()
    }
    decimal_places = []
    for col in ("Latitude", "Longitude"):
        if col in trees.columns:
            vals = trees[col].dropna().astype(str)
            dec = vals.str.split(".").str[-1].str.len()
            decimal_places.append(int(dec.max()) if len(dec) else 0)
    precision_m = None
    if decimal_places:
        from biomass_model.support import location_accuracy_from_decimals
        precision_m = location_accuracy_from_decimals(min(decimal_places))
    dbh = pd.to_numeric(trees.get("DBH"), errors="coerce")
    plots = []
    if "Plot_number" in trees.columns:
        for plot, group in trees.groupby("Plot_number"):
            d = pd.to_numeric(group["DBH"], errors="coerce")
            plots.append({
                "plot_number": int(plot),
                "n_trees": int(len(group)),
                "n_dbh_valid": int((d > 0).sum()),
                "n_dbh_le_zero": int((d <= 0).sum()),
                "dbh_min_mm": float(d.min()) if len(d) else np.nan,
                "dbh_median_mm": float(d.median()) if len(d) else np.nan,
                "dbh_max_mm": float(d.max()) if len(d) else np.nan,
                "latitude": float(group["Latitude"].iloc[0])
                if "Latitude" in group else np.nan,
                "longitude": float(group["Longitude"].iloc[0])
                if "Longitude" in group else np.nan,
                "area_ha": np.nan,
                "height_available": False,
                "wood_density_available": False,
            })
    plots_table = pd.DataFrame(plots)
    out_plots = Path(args.out_plots)
    out_plots.parent.mkdir(parents=True, exist_ok=True)
    plots_table.to_csv(out_plots, index=False, encoding="utf-8")

    crate_text = Path(args.ro_crate).read_text(encoding="utf-8") if Path(args.ro_crate).exists() else ""
    summary = {
        "source": "RAINFOR / NERC EIDC",
        "doi": "10.5285/63d4b774-4e03-4db2-95ad-dcca18f0d681",
        "license": "OGL-UK-3.0" if "OGL-UK-3.0" in crate_text else "unknown",
        "temporal_coverage": "2017-2019" if "2017-01-01/2019-12-31" in crate_text else "",
        "n_rows": int(len(trees)),
        "columns": cols,
        "missing_columns": sorted(
            set(["area_ha", "height_m", "wood_density", "species", "condition", "date"])
            - set(cols)
        ),
        "field_presence": presence,
        "n_plots": int(plots_table["plot_number"].nunique()) if len(plots_table) else 0,
        "n_dbh_valid": int((dbh > 0).sum()),
        "n_dbh_zero_or_negative": int((dbh <= 0).sum()),
        "dbh_unit_documented": "mm (metadata)",
        "coord_decimal_places": decimal_places,
        "coord_accuracy_m_approx": precision_m,
        "area_available": False,
        "height_available": False,
        "wood_density_available": False,
        "species_available": False,
        "condition_available": False,
        "date_per_plot_available": False,
        "agb_mg_ha_computable": False,
        "agb_total_mg_existing_equation": 9461.695075096555,
        "agb_total_note": (
            "AGB_Chave_2005_moist (DAP apenas) por arvore, sem Mg/ha; ver "
            "data/processed/field_validation/rainfor_report.json"
        ),
        "plots_out": str(out_plots),
    }
    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                        encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
