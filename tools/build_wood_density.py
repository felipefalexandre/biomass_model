"""Gera o lookup de densidade da madeira (GWDD) por especie e genero.

Fonte: Zanne et al. (2009), Global Wood Density Database, Dryad
doi:10.5061/dryad.234; arquivo Darwin Core baixado do Zenodo 13322441.

Saida: data/reference/wood_density.csv
  taxon, rank (species|genus|global), n, wd_mean_g_cm3, wd_sd_g_cm3
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

OCC = Path("data/raw/references/gwdd/occurrences.txt")
MEAS = Path("data/raw/references/gwdd/measurements or facts.txt")
OUT = Path("data/reference/wood_density.csv")


def main() -> int:
    occ = pd.read_csv(OCC, sep="\t", low_memory=False)
    meas = pd.read_csv(MEAS, sep="\t", low_memory=False)
    meas = meas.rename(columns={"Occurrence ID": "OccurrenceID"})
    meas["Measurement Value"] = pd.to_numeric(
        meas["Measurement Value"], errors="coerce"
    )
    data = meas.merge(
        occ[["OccurrenceID", "TaxonID"]], on="OccurrenceID", how="inner"
    )
    data = data[data["Measurement Value"].between(0.05, 1.5)].copy()
    data["species"] = data["TaxonID"].astype(str).str.strip()
    data["genus"] = data["species"].str.split().str[0]

    rows = []
    for rank, column in (("species", "species"), ("genus", "genus")):
        grouped = data.groupby(column)["Measurement Value"].agg(
            n="size", wd_mean="mean", wd_sd="std"
        ).reset_index().rename(columns={column: "taxon"})
        grouped["rank"] = rank
        rows.append(grouped)
    table = pd.concat(rows, ignore_index=True)
    global_row = pd.DataFrame([{
        "taxon": "__global__", "rank": "global", "n": len(data),
        "wd_mean": data["Measurement Value"].mean(),
        "wd_sd": data["Measurement Value"].std(),
    }])
    table = pd.concat([table, global_row], ignore_index=True)
    table = table.rename(columns={
        "wd_mean": "wd_mean_g_cm3", "wd_sd": "wd_sd_g_cm3",
    })
    table = table[["taxon", "rank", "n", "wd_mean_g_cm3", "wd_sd_g_cm3"]]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT, index=False, encoding="utf-8")
    print(f"linhas: {len(table)} -> {OUT}")
    print(f"especies: {int((table['rank']=='species').sum())}; "
          f"generos: {int((table['rank']=='genus').sum())}; "
          f"global: {global_row['wd_mean'].iloc[0]:.3f} g/cm3")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
