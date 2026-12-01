import pandas as pd

from biomass_model.allometry.wood_density import enrich, lookup


def _table():
    return pd.DataFrame([
        {"taxon": "Abarema jupunba", "rank": "species", "n": 4,
         "wd_mean_g_cm3": 0.78, "wd_sd_g_cm3": 0.05},
        {"taxon": "Abarema", "rank": "genus", "n": 10,
         "wd_mean_g_cm3": 0.72, "wd_sd_g_cm3": 0.08},
        {"taxon": "__global__", "rank": "global", "n": 100,
         "wd_mean_g_cm3": 0.61, "wd_sd_g_cm3": 0.15},
    ]).assign(taxon_key=lambda d: d["taxon"].str.casefold())


def test_lookup_prefers_species_then_genus_then_global():
    table = _table()
    species = lookup(table, species="Abarema jupunba")
    assert species["wd_rank"] == "species"
    assert species["wd_g_cm3"] == 0.78

    genus = lookup(table, species="Abarema sp.")
    assert genus["wd_rank"] == "genus"
    genus_only = lookup(table, species="Abarema unknownii")
    assert genus_only["wd_rank"] == "genus"
    assert genus_only["wd_g_cm3"] == 0.72

    unknown = lookup(table, species="Desconhecida sp.")
    assert unknown["wd_rank"] == "global"
    assert unknown["wd_g_cm3"] == 0.61

    fallback = lookup(_table().iloc[0:0], species="X", fallback=0.55)
    assert fallback["wd_rank"] == "fallback"
    assert fallback["wd_g_cm3"] == 0.55


def test_enrich_flags_wd_source():
    frame = pd.DataFrame({
        "species": ["Abarema jupunba", "Abarema unknownii", "Desconhecida"],
    })
    out = enrich(frame, table=_table())
    assert list(out["wd_rank"]) == ["species", "genus", "global"]
    assert out["wd_g_cm3"].notna().all()
    assert out["wd_n"].tolist() == [4, 10, 100]
