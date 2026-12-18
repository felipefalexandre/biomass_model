"""Passo 36 — diagnosticos G3/G4 read-only sem aceite (D-T58).

Le ready_r04_v3.csv + rasters/produto ja gerados; recomputa OOF/AOA/conformal
para diagnostico (sem salvar modelo/alterar dados), monta tabela de classes
sem suporte nos 2 templates IBGE e lista as 13 classes sem observacao no
treino; grava g3_g4_diagnostics_v1.json e notas g3/g4_assessment_v2.json
(v1 preservados). Nenhum numero de aceitacao; D-T17 ativo.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer

from biomass_model.applicability.aoa import characterize_aoa, fit_aoa, score_aoa
from biomass_model.calibration_study import (
    _compute_folds,
    _fit_predict_base,
    select_features,
)
from biomass_model.g3_g4_diagnostics import (
    aoa_rows,
    agb_bin_labels,
    ic_by_agb_bin,
    unsupported_class_rows,
)
from biomass_model.uncertainty.conformal import cross_conformal, cv_plus
from biomass_model.vegetation_mask import (
    canonical_domain_classes,
    class_name,
)

REF = Path("data/reference/validation")
READY_V3 = Path("data/processed/feature_store/biome/ready_r04_v3.csv")
OUT = REF / "g3_g4_diagnostics_v1.json"
PRODUTO_C_V2 = REF / "produto_c_paragominas_2018_v2_ibge_fitofisionomia.json"
R24_MAP42 = REF / "r24_ibge_par2018_map42_v1.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _compute_oof(frame: pd.DataFrame, *, trees: int = 60, seed: int = 42):
    target = "agb_total_mg_ha"
    folds = _compute_folds(frame, fold_scheme="spatial")
    pred = np.full(len(frame), np.nan)
    fold_id = np.full(len(frame), -1)
    aoa_dist = np.full(len(frame), np.nan)
    aoa_inside = np.zeros(len(frame), dtype=bool)
    for fi, fold in enumerate(folds):
        train = frame.loc[fold["train_idx"]]
        test = frame.loc[fold["test_idx"]]
        feats = select_features(train)
        Xtr = train[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        Xte = test[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        imp = SimpleImputer(strategy="median")
        Xtr = imp.fit_transform(Xtr)
        Xte = imp.transform(Xte)
        ytr = pd.to_numeric(train[target], errors="coerce").to_numpy(float)
        pred[test.index] = _fit_predict_base(
            Xtr, ytr, Xte, mode_y="raw", weighting="none",
            seed=seed, n_estimators=trees,
        )
        fold_id[test.index] = fi
        aoa = fit_aoa(Xtr, quantile=0.95)
        d, inside = score_aoa(aoa, Xte)
        aoa_dist[test.index] = d
        aoa_inside[test.index] = inside
    out = frame.copy()
    out["pred"] = pred
    out["fold"] = fold_id
    out["aoa_distance"] = aoa_dist
    out["aoa_inside"] = aoa_inside
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--trees", type=int, default=60)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)
    raw = pd.read_csv(READY_V3, low_memory=False).reset_index(drop=True)
    target = "agb_total_mg_ha"
    frame = raw[np.isfinite(pd.to_numeric(raw[target], errors="coerce"))].reset_index(drop=True)
    out = _compute_oof(frame, trees=args.trees, seed=args.seed)
    errors = np.abs(out["pred"].to_numpy(float) - out[target].to_numpy(float))
    agb = pd.to_numeric(out[target], errors="coerce").to_numpy(float)
    agb_bins = agb_bin_labels(agb)
    aoa_overall = characterize_aoa(
        out["aoa_distance"].to_numpy(float),
        out["aoa_inside"].to_numpy(bool),
        errors=errors,
    )
    aoa_overall.update({
        "flags": [],
        "flag": "ok",
        "reason": None,
    })
    if aoa_overall["coverage_fraction"] < 0.5:
        aoa_overall["flags"] = ["aoa_extrapolacao"]
        aoa_overall["flag"] = "aoa_extrapolacao"
        aoa_overall["reason"] = (
            f"cobertura AOA {aoa_overall['coverage_fraction']:.3f} < 0.5"
        )
    aoa_strat = {
        "overall": aoa_overall,
        "by_biome": aoa_rows(
            out["aoa_distance"], out["aoa_inside"], errors,
            out["biome"].astype(str),
        ),
        "by_mapbiomas_class": aoa_rows(
            out["aoa_distance"], out["aoa_inside"], errors,
            out["mapbiomas_class"].astype(str),
        ),
        "by_agb_range": aoa_rows(
            out["aoa_distance"], out["aoa_inside"], errors, agb_bins,
        ),
    }
    _, cross_summary = cross_conformal(
        out, target_col=target, pred_col="pred", fold_col="fold",
        coverage=0.90,
    )
    cross_df = out.copy()
    # recomputar lo/hi explicitamente para binagem (mesma funcao retorna df)
    from biomass_model.uncertainty.conformal import cross_conformal as _cc

    cross_df, cross_summary = _cc(
        out, target_col=target, pred_col="pred", fold_col="fold",
        coverage=0.90,
    )
    cv_df, cv_summary = cv_plus(
        out, target_col=target, pred_col="pred", fold_col="fold",
        coverage=0.90,
    )
    ic_bins = {
        "cross_conformal": ic_by_agb_bin(
            agb, cross_df["lo"], cross_df["hi"], method="cross_conformal",
        ),
        "cv_plus": ic_by_agb_bin(
            agb, cv_df["lo"], cv_df["hi"], method="cv_plus",
        ),
    }
    v2 = json.loads(PRODUTO_C_V2.read_text(encoding="utf-8"))
    observed_classes = sorted(
        int(c) for c in pd.to_numeric(raw["mapbiomas_class"], errors="coerce")
        .dropna().astype(int).unique()
    )
    canonical = sorted(int(c) for c in canonical_domain_classes())
    unsupported_entries = list(v2.get("unsupported_classes") or [])
    template_rows = unsupported_class_rows(
        unsupported_entries, template="par2018_agb_5km_30m_degrad",
        observed_training_classes=set(observed_classes),
    )
    map42 = json.loads(R24_MAP42.read_text(encoding="utf-8"))
    map42_classes = map42.get("rasterization", {}).get("classes", [])
    map42_unsupported = []
    template2_rows = unsupported_class_rows(
        [], template="par2018_agb_map_42",
        observed_training_classes=set(observed_classes),
    )
    classes_without_observation = [
        {
            "code": code,
            "label": class_name(code),
            "observed_in_training": code in observed_classes,
            "area_ha_template_5km": next(
                (float(e.get("area_ha") or 0.0)
                 for e in unsupported_entries if int(e.get("code")) == code),
                0.0,
            ),
            "area_ha_template_map42": 0.0,
            "status": "sem_observacao_no_treino",
            "flag": "sem_observacao_e_sem_calculo",
            "reason": (
                f"classe {code} ({class_name(code)}) sem observacao no treino "
                f"(ready_r04_v3) e sem calculo no Produto C v2"
            ),
        }
        for code in canonical if code not in observed_classes
    ]
    report = {
        "schema_version": "g3_g4_diagnostics_v1",
        "date": args.date,
        "ticket": "G3/G4/D-T58 (Passo 36)",
        "no_acceptance_number": True,
        "d_t17_active": True,
        "inputs": {
            READY_V3.as_posix(): {
                "sha256": _sha256(READY_V3), "rows": int(len(raw)),
                "rows_finite_target": int(len(frame)),
            },
            PRODUTO_C_V2.as_posix(): {"sha256": _sha256(PRODUTO_C_V2)},
            R24_MAP42.as_posix(): {"sha256": _sha256(R24_MAP42)},
        },
        "aoa_oof": {
            "method": "idem r09_conformal_aoa (RF 60 arvores, OOF espacial, AOA q95)",
            "n": int(len(out)),
            "trees": int(args.trees),
            "seed": int(args.seed),
            "overall": aoa_overall,
            "by_biome": aoa_strat["by_biome"],
            "by_mapbiomas_class": aoa_strat["by_mapbiomas_class"],
            "by_agb_range": aoa_strat["by_agb_range"],
            "note": "AOA sinaliza extrapolacao no espaco de features; nao e "
                    "validacao nem garante acuracia (R-06); erro usa |pred-obs| OOF.",
        },
        "ic_by_agb_range": {
            "nominal_coverage": 0.90,
            "cross_conformal": ic_bins["cross_conformal"],
            "cv_plus": ic_bins["cv_plus"],
            "no_correction_proposed": True,
            "note": "Confirma/dimensiona D-T17 por faixa; nenhuma proporcao de "
                    "correcao; IC nao inclui erro de referencia/alometria.",
        },
        "unsupported_classes": {
            "templates": [
                {
                    "template": "par2018_agb_5km_30m_degrad",
                    "product_c_v2": PRODUTO_C_V2.as_posix(),
                    "rows": template_rows,
                    "nonzero_rows": [r for r in template_rows if r["area_ha"] > 0],
                },
                {
                    "template": "par2018_agb_map_42",
                    "r24_report": R24_MAP42.as_posix(),
                    "classes_raster": map42_classes,
                    "rows": template2_rows,
                    "note": "template map42 so contem classe 3 (IBGE 1); nenhuma "
                            "classe sem suporte com area > 0 neste template",
                },
            ],
            "classes_without_observation": classes_without_observation,
            "n_classes_without_observation": len(classes_without_observation),
            "observed_training_classes": observed_classes,
            "biome_wide_area_note": "area relevante por bioma nao esta disponivel "
                                    "localmente (apenas 2 templates de Paragominas); "
                                    "nao inventar area biome-wide",
        },
        "limitations": [
            "Diagnostico interno OOF; nao e validacao independente nem aceite.",
            "Nenhum numero de aceitacao; D-T17 permanece ativo; G3/G4 parciais.",
            "AOA e conformal usam o mesmo OOF surrogate; erro de referencia/"
            "alometria nao incluido.",
            "Area relevante por bioma para as 13 classes sem observacao nao "
            "esta disponivel localmente; tabela cobre os 2 templates IBGE.",
            "Nenhum dado/rastar/produto foi alterado.",
        ],
        "note": "D-T58: diagnostico G3/G4 sem aceite; assessments v1 preservados; "
                "notas de resultado em g3/g4_assessment_v2.json (mesmo status).",
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str),
                        encoding="utf-8")
    diag_sha = _sha256(out_path)
    # notas de resultado em novas versoes dos assessments (v1 preservados)
    for gate, src, dst in (
        ("G3", REF / "g3_assessment_v1.json", REF / "g3_assessment_v2.json"),
        ("G4", REF / "g4_assessment_v1.json", REF / "g4_assessment_v2.json"),
    ):
        payload = json.loads(src.read_text(encoding="utf-8"))
        v2_payload = copy.deepcopy(payload)
        v2_payload["result_note"] = {
            "passo": 36,
            "decision": "D-T58",
            "diagnostic_report": {
                "path": out_path.as_posix(), "sha256": diag_sha,
            },
            "status_effect": "nenhum; permanece parcial",
            "summary": (
                "Diagnostico G3/G4 sem aceite: AOA estratificada/OOF, IC por "
                "faixa de AGB (D-T17 confirmado/dimensionado) e classes sem "
                "suporte/observacao nos 2 templates; nenhum numero de aceitacao."
            ),
        }
        v2_payload["evidence"] = list(v2_payload.get("evidence", [])) + [{
            "ref": out_path.as_posix(), "sha256": diag_sha,
            "bytes": int(out_path.stat().st_size),
        }]
        dst.write_text(json.dumps(v2_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out_path.as_posix(),
        "sha256": diag_sha,
        "aoa_overall": {
            "n": aoa_overall["n"],
            "coverage_fraction": aoa_overall["coverage_fraction"],
            "error_inside_mean_abs": aoa_overall["error_inside_mean_abs"],
            "error_outside_mean_abs": aoa_overall["error_outside_mean_abs"],
            "error_ratio_outside_inside": aoa_overall["error_ratio_outside_inside"],
            "flag": aoa_overall["flag"],
        },
        "ic_by_agb_range": {
            method: rows for method, rows in ic_bins.items()
        },
        "unsupported_nonzero": [r for r in template_rows if r["area_ha"] > 0],
        "n_classes_without_observation": len(classes_without_observation),
        "g3_assessment_v2_sha256": _sha256(REF / "g3_assessment_v2.json"),
        "g4_assessment_v2_sha256": _sha256(REF / "g4_assessment_v2.json"),
    }, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
