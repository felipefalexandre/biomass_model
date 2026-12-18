"""Passo 34 — sensibilidade alometrica em amostras de campo (R-16/D-T56).

Le somente os brutos AFEX (tree_census.csv) e Maraca (xlsm Plan1, censo C4)
em data/raw/ (read-only), valida o registry de equacoes e grava
``data/reference/validation/alometric_sensitivity_field_v1.json``. Nao altera
brutos, nao e validacao/acuracia, nao inventa coeficientes/H/WD.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.allometry.protocol import load_equation_registry
from biomass_model.allometry.sensitivity import (
    classify_registry_equations,
    run_tree_sensitivity,
)

REF = Path("data/reference/validation")
OUT = REF / "alometric_sensitivity_field_v1.json"
AFEX_CSV = Path("data/raw/inventarios/afex_2021/afex_tree_census/data/tree_census.csv")
AFEX_TREATMENTS = Path("data/raw/inventarios/afex_2021/AFEX2.0_Treatments.csv")
MARACA_XLSM = Path(
    "data/raw/inventarios/maraca/biometric/maracá_data_base_forest-inventory.xlsm"
)
DEAD_OR_LOST = {"death", "lost", "pendent"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_info(path: Path) -> dict:
    return {
        "path": path.as_posix(),
        "exists": path.exists(),
        "bytes": int(path.stat().st_size) if path.exists() else None,
        "sha256": _sha256(path) if path.exists() else None,
    }


def _afex_frame() -> tuple[pd.DataFrame, dict]:
    raw = pd.read_csv(AFEX_CSV, sep=";", encoding="latin-1")
    obs = raw["OBS"].fillna("").astype(str).str.strip().str.lower()
    alive = ~obs.isin(DEAD_OR_LOST)
    dap = pd.to_numeric(raw["DBH_3"], errors="coerce")
    valid = alive & dap.notna() & (dap >= 10.0)
    family = raw["Family"].fillna("").astype(str).str.strip().str.lower()
    frame = pd.DataFrame({
        "plot_id": raw.loc[valid, "PlotID"].astype(str).str.strip().to_numpy(),
        "dap_cm": pd.to_numeric(raw.loc[valid, "DBH_3"], errors="coerce").to_numpy(),
        "group": np.where(family.loc[valid].to_numpy() == "arecaceae",
                          "palm", "tree"),
        "area_ha": 0.25,
    })
    summary = {
        "raw_rows": int(len(raw)),
        "alive_rows": int(alive.sum()),
        "valid_rows_alive_dap_ge_10": int(valid.sum()),
        "palms_valid": int((frame["group"] == "palm").sum()),
        "trees_valid": int((frame["group"] == "tree").sum()),
        "lianas_identified": 0,
        "height_total_available": False,
        "height_note": "MH_1..3 e altura de medicao/POM, nao altura total da arvore",
        "census": "censo 3 (DBH_3), 2019",
    }
    return frame, summary


def _maraca_frame() -> tuple[pd.DataFrame, dict]:
    raw = pd.read_excel(MARACA_XLSM, sheet_name="Plan1")
    dap = pd.to_numeric(raw["diameter_C4"], errors="coerce")
    group = raw["group"].astype(str).str.strip().str.lower()
    valid = dap.notna() & (dap >= 10.0)
    frame = pd.DataFrame({
        "plot_id": raw.loc[valid, "plotID"].astype(str).str.strip().to_numpy(),
        "dap_cm": dap.loc[valid].to_numpy(),
        "group": np.where(group.loc[valid].to_numpy() == "palm",
                          "palm", "tree"),
    })
    summary = {
        "raw_rows": int(len(raw)),
        "valid_rows_dap_ge_10": int(valid.sum()),
        "palms_valid": int((frame["group"] == "palm").sum()),
        "trees_valid": int((frame["group"] == "tree").sum()),
        "lianas_identified": 0,
        "n_plots": int(frame["plot_id"].nunique()),
        "census": "C4 (2019-01-17), diameter_C4",
        "height_total_available": False,
        "height_note": "POM_mm e ponto de medicao, nao altura total; sem altura",
        "area_note": "Plan1 nao traz area da parcela; totais por parcela em Mg "
                     "e nao Mg/ha",
    }
    return frame, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)
    registry_path = None
    # localizar registry via helper do protocolo
    from biomass_model.allometry.protocol import default_equation_registry_path

    registry_path = default_equation_registry_path()
    registry = load_equation_registry(registry_path)
    registry_plan = classify_registry_equations(registry)
    afex_frame, afex_summary = _afex_frame()
    maraca_frame, maraca_summary = _maraca_frame()
    afex_sens = run_tree_sensitivity(
        afex_frame, dap_col="dap_cm", group_col="group", plot_col="plot_id",
        area_col="area_ha", min_dap_cm=10.0, dataset_label="AFEX_2021",
    )
    maraca_sens = run_tree_sensitivity(
        maraca_frame, dap_col="dap_cm", group_col="group", plot_col="plot_id",
        area_col=None, min_dap_cm=10.0, dataset_label="MARACA_C4_2019",
    )
    strong_flags = []
    for label, sens in (("AFEX_2021", afex_sens), ("MARACA_C4_2019", maraca_sens)):
        df = sens.get("delta_fraction")
        palm_share = sens.get("palm_share_primary_agb") or 0.0
        if df is not None and abs(float(df)) >= 0.10:
            strong_flags.append(f"{label}:delta_primary_vs_all_moist_{df:.3f}")
        if palm_share >= 0.10:
            strong_flags.append(f"{label}:palm_share_{palm_share:.3f}")
    report = {
        "schema_version": "alometric_sensitivity_field_v1",
        "date": args.date,
        "ticket": "R-16/D-T56 (Passo 34)",
        "scope": "sensibilidade diagnostica em amostras de campo; sem validacao "
                 "de campo, sem acuracia, sem interpolacao de H/WD",
        "accuracy_or_validation_claim": False,
        "inputs": {
            "equation_registry": _file_info(Path(registry_path)),
            "afex_tree_census": _file_info(AFEX_CSV),
            "afex_treatments": _file_info(AFEX_TREATMENTS),
            "maraca_xlsm": _file_info(MARACA_XLSM),
        },
        "equation_registry": {
            "validation": registry_plan["validation"],
            "n_executable": registry_plan["n_executable"],
            "n_blocked": registry_plan["n_blocked"],
            "executable": registry_plan["executable"],
            "blocked_sample": registry_plan["blocked"][:20],
            "note": "222 SFB_painel catalogo + pendentes/nao vetadas bloqueadas; "
                    "somente equacoes executaveis com status padrao e unidade "
                    "Mg/arvore executadas",
        },
        "datasets": {
            "AFEX_2021": {"source_summary": afex_summary, "sensitivity": afex_sens},
            "MARACA_C4_2019": {
                "source_summary": maraca_summary, "sensitivity": maraca_sens,
            },
        },
        "ifn": {
            "in_scope": False,
            "reason": "IFN sem dados por arvore (tree_reproducible=false); "
                      "fora do escopo desta sensibilidade",
        },
        "wd_dependency": {
            "wd_used_in_executed_equations": False,
            "note": "Chave 2005 moist e ORNL nao usam WD; 3-var/Chave 2014 "
                    "(que usam H e WD) bloqueadas por ausencia de altura total; "
                    "dependencia de WD nao e avalialvel com estes brutos",
        },
        "flags": {
            "strong_dependency": bool(strong_flags),
            "reasons": strong_flags,
            "threshold_abs_delta_fraction": 0.10,
            "palm_share_threshold": 0.10,
        },
        "limitations": [
            "Nao e validacao; sensibilidade diagnostica de equacoes executaveis.",
            "AFEX: sem altura total (MH e altura de medicao/POM) e sem coords; "
            "32 parcelas de 0,25 ha; desenho de fertilizacao nao usado.",
            "Maraca: Plan1 sem area de parcela; totais por parcela em Mg; "
            "censo C4 2019; 129 parcelas; sem altura total.",
            "Palmeiras identificadas por grupo/familia (Arecaceae); lianas nao "
            "identificadas nos brutos -> equacao de liana nao executada.",
            "IFN fora do escopo (sem dados por arvore).",
            "Nenhum valor de H/WD/coeficiente foi imputado ou inventado.",
        ],
        "note": "R-16 executado com limitacoes: sensibilidade entre equacoes "
                "executaveis sobre AFEX e Maraca; nenhum numero de validacao ou "
                "aceite; G2/G3/G4 permanecem bloqueados/parciais.",
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str),
                   encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "afex_valid": afex_summary["valid_rows_alive_dap_ge_10"],
        "afex_palms": afex_summary["palms_valid"],
        "afex_delta_fraction": afex_sens["delta_fraction"],
        "afex_palm_share": afex_sens["palm_share_primary_agb"],
        "afex_blocked_equations": afex_sens["blocked_equations"],
        "maraca_valid": maraca_summary["valid_rows_dap_ge_10"],
        "maraca_palms": maraca_summary["palms_valid"],
        "maraca_delta_fraction": maraca_sens["delta_fraction"],
        "maraca_palm_share": maraca_sens["palm_share_primary_agb"],
        "maraca_blocked_equations": maraca_sens["blocked_equations"],
        "n_executable_equations": registry_plan["n_executable"],
        "n_blocked_equations": registry_plan["n_blocked"],
        "strong_dependency": report["flags"]["strong_dependency"],
        "strong_reasons": report["flags"]["reasons"],
    }, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
