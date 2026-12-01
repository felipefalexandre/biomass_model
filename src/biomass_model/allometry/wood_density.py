"""Lookup de densidade da madeira (WD) por especie/genero.

Fonte: `data/reference/wood_density.csv`, gerado do GWDD (Zanne et al. 2009).
O lookup prioriza especie > genero > media global > fallback, e registra a
origem da WD (`wd_rank`, `wd_n`, `wd_sd_g_cm3`) para auditoria.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_PATH = Path("data/reference/wood_density.csv")
GLOBAL_TAXON = "__global__"


def load_wood_density(path: str | Path = DEFAULT_PATH) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    table = pd.read_csv(path)
    required = {"taxon", "rank", "n", "wd_mean_g_cm3", "wd_sd_g_cm3"}
    missing = sorted(required - set(table.columns))
    if missing:
        raise ValueError(f"wood_density sem colunas: {missing}")
    table = table.copy()
    table["taxon_key"] = table["taxon"].astype(str).str.strip().str.casefold()
    return table


def _genus(name: str | None) -> str:
    if name is None or (isinstance(name, float) and np.isnan(name)):
        return ""
    parts = str(name).strip().split()
    return parts[0].casefold() if parts else ""


def lookup(
    table: pd.DataFrame,
    *,
    species: str | None = None,
    genus: str | None = None,
    fallback: float = 0.6,
) -> dict[str, object]:
    species_key = str(species).strip().casefold() if species is not None else ""
    genus_key = _genus(genus or species)
    for key, rank in ((species_key, "species"), (genus_key, "genus")):
        if not key:
            continue
        match = table[(table["rank"] == rank) & (table["taxon_key"] == key)]
        if len(match):
            row = match.iloc[0]
            return {
                "wd_g_cm3": float(row["wd_mean_g_cm3"]),
                "wd_rank": rank,
                "wd_n": int(row["n"]),
                "wd_sd_g_cm3": float(row["wd_sd_g_cm3"])
                if pd.notna(row["wd_sd_g_cm3"]) else np.nan,
            }
    global_match = table[table["taxon_key"] == GLOBAL_TAXON]
    if len(global_match):
        row = global_match.iloc[0]
        return {
            "wd_g_cm3": float(row["wd_mean_g_cm3"]),
            "wd_rank": "global",
            "wd_n": int(row["n"]),
            "wd_sd_g_cm3": float(row["wd_sd_g_cm3"]),
        }
    return {
        "wd_g_cm3": float(fallback), "wd_rank": "fallback",
        "wd_n": 0, "wd_sd_g_cm3": np.nan,
    }


def enrich(
    frame: pd.DataFrame,
    *,
    species_col: str = "species",
    genus_col: str | None = None,
    table: pd.DataFrame | None = None,
    path: str | Path = DEFAULT_PATH,
    fallback: float = 0.6,
) -> pd.DataFrame:
    """Adiciona WD por especie/genero, sem imputacao silenciosa."""
    wd = load_wood_density(path) if table is None else table
    out = frame.copy()
    values = []
    for _, row in out.iterrows():
        species = row.get(species_col)
        genus = row.get(genus_col) if genus_col else None
        values.append(lookup(wd, species=species, genus=genus, fallback=fallback))
    out["wd_g_cm3"] = [v["wd_g_cm3"] for v in values]
    out["wd_rank"] = [v["wd_rank"] for v in values]
    out["wd_n"] = [v["wd_n"] for v in values]
    out["wd_sd_g_cm3"] = [v["wd_sd_g_cm3"] for v in values]
    return out
