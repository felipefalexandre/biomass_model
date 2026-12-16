"""Passo 15.1 — R-06/R-07: checklist, hashes, LOSO real e rascunho G2.

Processa as fontes reais ja obtidas/ingeridas na linha congelada pre-2017
(PLOS2018, CEDA_MANAUS, ORNL_MODERN_FN2015), aplica
``ceos_source_checklist_v1`` sobre o CSV versionado de elegibilidade, registra
SHA-256 dos artefatos locais, roda LOSO real (``validation/source_eval.py``)
com baseline RF e baseline de media sob protocolo identico, e grava o
rascunho G2. Nao fecha G2, nao promove modelo, nao altera registry/dados
historicos.

Comando:
  python tools/run_g2_draft.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from biomass_model.validation.ceos import screen_reference_plots, source_checklist
from biomass_model.validation.g2_draft import (
    G2_DRAFT_SCHEMA_VERSION,
    artifact_hashes,
    build_g2_draft,
    stratified_metrics,
)
from biomass_model.validation.source_eval import evaluate_leave_one_source_out

DEFAULT_OUT = Path("data/reference/validation")
SEED = 42
N_ESTIMATORS = 60
MIN_LEAF = 3
MAX_DEPTH = 12


class _MeanModel:
    def fit(self, X, y):
        self.mean = float(np.nanmean(y))
        return self

    def predict(self, X):
        return np.full(len(X), self.mean)


def _fit_features(frame: pd.DataFrame) -> list[str]:
    cols = [
        c for c in frame.columns
        if c.startswith(("ls_", "mb_"))
        and not c.startswith("mb_class_tm")
    ] + [c for c in ("elev", "slope", "aspect", "mapbiomas_class") if c in frame.columns]
    return cols


def _preprocess_factory(feature_cols: list[str]):
    def _preprocess(train: pd.DataFrame, test: pd.DataFrame):
        tr = train.copy()
        te = test.copy()
        for col in feature_cols:
            tr[col] = pd.to_numeric(tr[col], errors="coerce")
            te[col] = pd.to_numeric(te[col], errors="coerce")
            median = tr[col].median()
            fill = float(median) if np.isfinite(median) else 0.0
            tr[col] = tr[col].fillna(fill)
            te[col] = te[col].fillna(fill)
        return tr, te
    return _preprocess


def _rf_factory():
    return RandomForestRegressor(
        n_estimators=N_ESTIMATORS, min_samples_leaf=MIN_LEAF,
        max_depth=MAX_DEPTH, random_state=SEED, n_jobs=-1,
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run_loso(frame: pd.DataFrame, feature_cols: list[str], model_factory) -> dict[str, Any]:
    clean = frame.reset_index(drop=True).copy()
    report = evaluate_leave_one_source_out(
        clean, source_col="source", target_col="agb_mg_ha",
        feature_cols=feature_cols, model_factory=model_factory,
        preprocess_fn=_preprocess_factory(feature_cols),
        min_test=1, min_train=1, return_oof=True,
    )
    return report


def _oof_frame(frame: pd.DataFrame, report: dict[str, Any]) -> pd.DataFrame:
    clean = frame.reset_index(drop=True)
    rows = []
    for row in report["oof_rows"]:
        idx = int(row["index"])
        meta = clean.loc[idx]
        rows.append({
            "observation_id": str(meta["observation_id"]),
            "source": str(meta["source"]),
            "biome": str(meta.get("biome", "")),
            "region": str(meta.get("region", "")),
            "mapbiomas_class": meta.get("mapbiomas_class"),
            "year": meta.get("year"),
            "observed": row["observed"],
            "predicted": row["predicted"],
        })
    return pd.DataFrame(rows)


def _strip_for_json(report: dict[str, Any]) -> dict[str, Any]:
    out = dict(report)
    out.pop("oof_rows", None)
    return out


def _ceos_frame(
    features: pd.DataFrame, validation_base: pd.DataFrame | None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    frame = features.copy()
    filled_definition = 0
    filled_allometry = 0
    if validation_base is not None and len(validation_base):
        meta = validation_base.set_index("observation_id")
        for col in ("biomass_definition", "allometric_equation"):
            if col not in frame.columns:
                frame[col] = np.nan
        present = frame["observation_id"].astype(str).isin(meta.index.astype(str))
        for col, counter_name in (("biomass_definition", "definition"),
                                  ("allometric_equation", "allometry")):
            missing = frame[col].fillna("").astype(str).str.strip().isin(
                ["", "nan", "None", "<NA>"]
            )
            fill_mask = present & missing
            source_values = meta[col]
            values = frame.loc[fill_mask, "observation_id"].astype(str).map(source_values)
            frame.loc[fill_mask, col] = values
            n_filled = int(values.notna().sum())
            if counter_name == "definition":
                filled_definition = n_filled
            else:
                filled_allometry = n_filled
    frame["plot_id"] = frame["observation_id"].astype(str)
    frame["support_area_ha"] = pd.to_numeric(frame.get("parcel_area_ha"), errors="coerce")
    frame["independent"] = True
    info = {
        "support_area_ha_from": "parcel_area_ha (NaN em PLOS = area nao informada)",
        "biomass_definition_filled_from_validation_base": int(filled_definition),
        "allometric_equation_filled_from_validation_base": int(filled_allometry),
        "independent_source": "linha congelada pre-2017 fora do treino IFN/Maraca",
    }
    return frame, info


def _summarize_ceos(screened: pd.DataFrame) -> dict[str, Any]:
    by_source_level = (
        screened.groupby(["source", "ceos_level"]).size().reset_index(name="n")
        .to_dict(orient="records")
    )
    criteria = [
        "criterion_metadata", "criterion_allometry", "criterion_definition",
        "criterion_area", "criterion_coords", "criterion_temporal",
        "project_criterion_independent",
    ]
    pass_counts = {
        c: int(pd.to_numeric(screened[c], errors="coerce").fillna(False).astype(bool).sum())
        for c in criteria if c in screened.columns
    }
    return {
        "temporal_checked": bool(screened["temporal_checked"].iloc[0])
        if len(screened) else False,
        "temporal_note": "map_year=None na linha pre-2017 (anos distintos por sitio); "
                         "criterion_temporal nao avaliado",
        "n": int(len(screened)),
        "by_source_level": by_source_level,
        "by_level": screened["ceos_level"].value_counts().to_dict(),
        "n_fail_distribution": screened["n_fail"].value_counts().sort_index().to_dict(),
        "criteria_pass_counts": pass_counts,
        "n_fail_by_source": (
            screened.groupby("source")["n_fail"].sum().astype(int).to_dict()
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--frozen-features",
                    default="data/reference/validation/frozen_pre2017_features.csv")
    ap.add_argument("--proximity",
                    default="data/processed/frozen_pre2017/frozen_pre2017_proximity.csv")
    ap.add_argument("--validation-base",
                    default="data/processed/validation_base/validation_base_all.csv")
    ap.add_argument("--eligibility",
                    default="data/reference/validation/independent_inventory_eligibility.csv")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    features = pd.read_csv(args.frozen_features)
    proximity = pd.read_csv(args.proximity)[[
        "observation_id", "nearest_train_km", "near_training_primary",
        "validation_primary_kept",
    ]]
    frame = features.merge(proximity, on="observation_id", how="left")
    feature_cols = _fit_features(frame)
    if not feature_cols:
        raise SystemExit("nenhuma feature ls_/mb_/terreno encontrada")
    # fail-closed: fonte deve ser conhecida e nao pode vaziar o treino
    if frame["source"].nunique() < 2:
        raise SystemExit("LOSO exige >=2 fontes reais")

    # 1) checklist CEOS + hashes dos artefatos locais
    eligibility = pd.read_csv(args.eligibility)
    checklist = source_checklist(eligibility)
    artifacts_map: dict[str, list[str]] = {
        "PLOS2018": [
            "data/raw/inventarios/plos/plos_s3.xlsx",
        ],
        "CEDA_MANAUS": [
            "data/raw/inventarios/ceda/Manaus2014_Plots100x60m_AGB.shp",
            "data/raw/inventarios/ceda/Manaus2014_Plots100x60m_AGB.dbf",
            "data/raw/inventarios/ceda/Manaus2014_Plots100x60m_AGB.prj",
            "data/raw/inventarios/ceda/Manaus2014_Plots100x60m_AGB.shx",
            "data/raw/inventarios/ceda/00README_catalogue_and_licence.txt",
        ],
        "ORNL_MODERN_FN2015": [
            "data/raw/inventarios/ornl/FN_A01_2015_inventory_plots.zip",
            "data/raw/inventarios/ornl/FN_A01_2015_inventory_plots.zip.sha256",
            "data/raw/inventarios/ornl/bundle/extracted/Forest_Inventory_Brazil_2007/"
            "data/FN_A01_2015_Inventory.csv",
        ],
        "RAINFOR": [
            "data/raw/inventarios/rainfor/data/tree_data.csv",
            "data/raw/inventarios/rainfor/ro-crate-metadata.json",
            "data/reference/validation/rainfor_audit.json",
        ],
        "FROZEN_PRE2017": [
            "data/reference/validation/frozen_pre2017_features.csv",
            "data/reference/validation/frozen_pre2017_parcels.csv",
            "data/reference/validation/frozen_pre2017_manifest.json",
            "data/reference/validation/frozen_pre2017_proximity_summary.json",
        ],
    }
    # Maraca: nomes com acento nao sao confiaveis entre consoles/encodings;
    # resolver por glob no diretorio de origem, sem inventar caminho.
    maraca_biomass = sorted(Path("data/raw/inventarios/maraca/biomass").glob("*/*.xlsx"))
    pick = {}
    for item in maraca_biomass:
        name = item.name.lower()
        if "biomass_carbon" in name:
            pick["biomass_carbon"] = item
        elif "location_plot" in name:
            pick["location_plot"] = item
    if {"biomass_carbon", "location_plot"} - set(pick):
        raise FileNotFoundError("xlsx do Maraca ausentes")
    artifacts_map["MARACA_PPBIO"] = [
        pick["biomass_carbon"].as_posix(), pick["location_plot"].as_posix(),
    ]
    census_matches = sorted(Path("data/raw/inventarios/maraca/biometric").glob("*.xlsm"))
    if not census_matches:
        raise FileNotFoundError("xlsm do censo Maraca ausente")
    artifacts_map["MARACA_CENSO_ARVORE_I10"] = [census_matches[0].as_posix()]
    resolved: dict[str, list[str]] = {}
    for source, paths in artifacts_map.items():
        resolved[source] = []
        for raw_path in paths:
            p = Path(raw_path)
            if not p.exists():
                raise FileNotFoundError(f"artefato nao encontrado: {raw_path}")
            resolved[source].append(raw_path)
    hashes = artifact_hashes(resolved)

    # 2) auditar censo Maraca (I10) read-only, sem ingerir
    census_files = [Path(p) for p in resolved["MARACA_CENSO_ARVORE_I10"]]
    census_stats: dict[str, Any] = {"read_only": True, "ingested": False}
    try:
        census = pd.read_excel(census_files[0], sheet_name="Plan1")
        groups = census["group"].value_counts().to_dict() if "group" in census else {}
        census_stats.update({
            "path": str(census_files[0]),
            "rows": int(len(census)),
            "n_plots": int(census["plotID"].nunique()) if "plotID" in census else None,
            "columns": list(census.columns),
            "groups": {str(k): int(v) for k, v in groups.items()},
            "has_height": any("height" in str(c).lower() or "altura" in str(c).lower()
                              for c in census.columns),
            "has_species": any("species" in str(c).lower() or "especie" in str(c).lower()
                               for c in census.columns),
            "censuses": {
                c: str(pd.to_datetime(census[c], errors="coerce").max().date())
                for c in ("date_C1", "date_C2", "date_C3", "date_C4")
                if c in census.columns
            },
            "blocker": "sem altura e sem especie/WD por arvore; mesmo sitio de I08 "
                       "MARACA_PPBIO (nao independente do holdout); exige decisao de "
                       "alometria/imputacao e de independencia antes de uso",
        })
    except Exception as exc:  # noqa: BLE001
        census_stats["error"] = f"{type(exc).__name__}: {exc}"

    # 3) CEOS screening anexado (linha congelada)
    vb_path = Path(args.validation_base)
    validation_base = pd.read_csv(vb_path) if vb_path.exists() else None
    ceos_frame, ceos_meta = _ceos_frame(features, validation_base)
    if "validation_primary_kept" in frame.columns:
        flags = frame[["observation_id", "validation_primary_kept"]].copy()
        ceos_frame = ceos_frame.merge(flags, on="observation_id", how="left")
    screened = screen_reference_plots(ceos_frame, map_year=None, require_independent=True)
    ceos_summary = _summarize_ceos(screened)
    ceos_summary["metadata_handling"] = ceos_meta
    ceos_summary["interpretation"] = (
        "ceos_level e triagem automatica sobre os campos disponiveis, sem "
        "criterion_temporal (temporal_checked=false); 'full' nao significa "
        "validacao CEOS plena: CEDA tem equacao nao detalhada no shapefile, "
        "PLOS tem area/suporte desconhecido e equacao de sitio, FN tem ponto "
        "sem poligono e subparcela 0,025 ha; altura/WD por arvore sao parciais "
        "ou ausentes. A linha pre-2017 segue condicional (docs/125/docs/128) e "
        "nao fecha G2."
    )
    if "validation_primary_kept" in screened.columns:
        kept = screened[screened["validation_primary_kept"].astype(bool)]
        ceos_summary["primary_kept"] = {
            "n": int(len(kept)),
            "by_level": kept["ceos_level"].value_counts().to_dict(),
            "by_source_level": (
                kept.groupby(["source", "ceos_level"]).size().reset_index(name="n")
                .to_dict(orient="records")
            ),
        }

    # 4) LOSO real: RF baseline + media (mesmo protocolo)
    primary_mask = frame.get("validation_primary_kept", pd.Series(True, index=frame.index)).astype(bool)
    subsets = {
        "primary_kept": frame[primary_mask].copy(),
        "all": frame.copy(),
    }
    loso_reports: dict[str, Any] = {}
    oof_tables: dict[str, pd.DataFrame] = {}
    for tag, subset in subsets.items():
        rf = _run_loso(subset, feature_cols, _rf_factory)
        mean = _run_loso(subset, feature_cols, _MeanModel)
        oof = _oof_frame(subset, rf)
        oof = oof.merge(
            proximity[["observation_id", "validation_primary_kept", "nearest_train_km"]],
            on="observation_id", how="left",
        )
        oof_tables[tag] = oof
        strat = stratified_metrics(
            oof, target_col="observed", pred_col="predicted",
            strata=("source", "biome", "region", "mapbiomas_class"),
        )
        strat["oof_coverage"] = float(rf["oof_coverage"])
        loso_reports[tag] = {
            "rf_baseline": {
                "report": _strip_for_json(rf),
                "stratification": strat,
            },
            "mean_baseline": {
                "report": _strip_for_json(mean),
            },
        }

    # 5) blocos por fonte (docs/137 §5) + auditoria local
    blocks = [
        {"source_id": "I19", "source": "ForestPlots_network",
         "status": "bloqueado_acesso_por_registro",
         "what_is_missing": "registro/aceite de termos e download dos pacotes (CC-BY-SA; "
                            "ex. 10.5521/forestplots.net/2025_3)",
         "owner": "ciencia/dados", "deadline": "2027-01-27",
         "action": "solicitar registro e baixar pacote; deduplicar contra IFN/RAINFOR/PLOS"},
        {"source_id": "I22", "source": "BeltranAleman2021",
         "status": "bloqueado_dados_nao_baixados",
         "what_is_missing": "dados plot-level (RR), coords/altura/WD/periodo a verificar",
         "owner": "ciencia/dados", "deadline": "2027-01-27",
         "action": "localizar deposito publico/licenca e baixar; triagem CEOS por parcela"},
        {"source_id": "I23", "source": "ForestGEO_Manaus",
         "status": "bloqueado_acesso_registro",
         "what_is_missing": "acesso/registro ForestGEO; dados nao baixados",
         "owner": "ciencia/dados", "deadline": "2027-01-27",
         "action": "solicitar acesso; 1 parcela = 1 sitio (limite de independencia)"},
        {"source_id": "I10", "source": "MARACA_CENSO_ARVORE",
         "status": "bloqueado_ingerivel_para_G2",
         "what_is_missing": "altura e especie/WD por arvore ausentes; mesmo sitio de "
                            "I08 MARACA_PPBIO (nao independente do holdout); exige "
                            "decisao de alometria/imputacao e independencia",
         "owner": "ciencia/modelagem", "deadline": "2027-02-10",
         "action": "usar como auditoria alometrica/sensibilidade, nao como G2 independente",
         "local_artifacts": resolved["MARACA_CENSO_ARVORE_I10"],
         "audit": census_stats},
        {"source_id": "I07", "source": "RAINFOR",
         "status": "bloqueado_metadados",
         "what_is_missing": "area, altura, WD, especie, condicao e data ausentes; "
                            "coordenadas ~556 m; sem AGB/ha (T3)",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "action": "obter metadados de area/altura/WD ou manter apenas AGB total"},
        {"source_id": "I16", "source": "Zimbres2021",
         "status": "bloqueado_dados_plot_level_nao_publicados",
         "what_is_missing": "dados plot-level nao publicados",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "action": "solicitar aos autores dados com area/altura/WD/coords"},
        {"source_id": "I17", "source": "Costa2021",
         "status": "bloqueado_dados_nao_baixados",
         "what_is_missing": "dados plot-level nao baixados; coords/WD a verificar",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "action": "baixar e triar CEOS por parcela"},
        {"source_id": "I18", "source": "Sano2020",
         "status": "bloqueado_dados_nao_baixados",
         "what_is_missing": "dados plot-level nao baixados; area/coords/WD a verificar",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "action": "baixar (Cerrado, n=15) e triar; pode ser insuficiente sozinho"},
        {"source_id": "I20", "source": "Cunha2021_AFEX",
         "status": "bloqueado_dados_nao_baixados",
         "what_is_missing": "dados plot-level nao baixados; altura/WD ausentes; "
                            "documentar fertilizacao",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "action": "baixar e documentar controle de fertilizacao"},
        {"source_id": "I21", "source": "GEO_TREES",
         "status": "bloqueado_acesso_login",
         "what_is_missing": "acesso por login; dados nao baixados",
         "owner": "ciencia/dados", "deadline": "2027-02-10",
         "action": "solicitar acesso e baixar parcela-a-parcela"},
        {"source_id": "I03", "source": "PLOS2018",
         "status": "processado_condicional_frozen",
         "what_is_missing": "area/suporte nao informado; H/WD parciais; coords de sitio; "
                            "pre-2017 (condicional, nao G2 pleno)",
         "owner": "ciencia", "deadline": "revisao 2027-01-31",
         "action": "manter na linha congelada e no rascunho G2 como condicional"},
        {"source_id": "I04", "source": "CEDA_MANAUS",
         "status": "processado_condicional_frozen",
         "what_is_missing": "alometria nao detalhada no shapefile; H/WD parciais; "
                            "pre-2017 (condicional)",
         "owner": "ciencia", "deadline": "revisao 2027-01-31",
         "action": "manter na linha congelada e no rascunho G2 como condicional"},
        {"source_id": "I05", "source": "ORNL_SLB_2009_2016/FN2015",
         "status": "processado_condicional_frozen",
         "what_is_missing": "FN 2015: poligono ausente (ponto), subparcela 0,025 ha; "
                            "2018 excluido por decisao; pre-2017 (condicional)",
         "owner": "ciencia", "deadline": "revisao 2027-01-31",
         "action": "manter FN2015 como condicional; 2018 excluido"},
    ]

    # 6) gravar saidas versionaveis
    eligibility_hash = _sha256(Path(args.eligibility))
    checklist_payload = {
        "schema_version": "g2_source_checklist_v1",
        "protocol": checklist["protocol"],
        "generated_by": "tools/run_g2_draft.py",
        "eligibility_csv": {
            "path": args.eligibility,
            "sha256": eligibility_hash,
        },
        "sources_processed": ["PLOS2018", "CEDA_MANAUS", "ORNL_MODERN_FN2015"],
        "artifact_hashes": hashes,
        "source_checklist": checklist,
        "local_source_audit": {
            "maraca_census_i10": census_stats,
            "rainfor": "data/reference/validation/rainfor_audit.json "
                       "(8729 arvores, 29 parcelas, sem area/altura/WD/data; T3)",
            "ornl_inventory": "data/reference/validation/ornl_inventory_audit.json "
                              "(47 site-anos; 8 site-anos 2018 excluidos por decisao)",
        },
        "blocks": blocks,
    }
    checklist_path = out_dir / "g2_source_checklist_v1.json"
    checklist_path.write_text(
        json.dumps(checklist_payload, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    predictions = oof_tables["primary_kept"].rename(
        columns={"predicted": "pred_rf_primary_kept"}
    )
    preds_all = oof_tables["all"][["observation_id", "predicted"]].rename(
        columns={"predicted": "pred_rf_all"}
    )
    predictions = predictions.merge(preds_all, on="observation_id", how="left")
    predictions.to_csv(out_dir / "g2_loso_predictions_v1.csv", index=False, encoding="utf-8")

    loso_payload = {
        "schema_version": "loso_eval_v1",
        "generated_by": "tools/run_g2_draft.py",
        "protocol": {
            "model": "RandomForestRegressor",
            "n_estimators": N_ESTIMATORS,
            "min_samples_leaf": MIN_LEAF,
            "max_depth": MAX_DEPTH,
            "seed": SEED,
            "target": "agb_mg_ha (linha congelada pre-2017; alvo lenhoso documentado)",
            "features": feature_cols,
            "n_features": int(len(feature_cols)),
            "preprocess": "mediana ajustada apenas no treino de cada fold",
            "baseline_mean": "media do alvo no treino de cada fold",
            "folds": "leave-one-source-out (validation/source_eval.py)",
            "proximity": "flag validation_primary_kept (<=25 km do treino IFN excluido)",
            "model_status": "diagnostico_G2_draft_nao_promovido",
        },
        "loso": loso_reports,
        "ceos_check": ceos_summary,
    }
    loso_path = out_dir / "g2_loso_v1.json"
    loso_path.write_text(
        json.dumps(loso_payload, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    draft = build_g2_draft(
        source_checklist={
            "protocol": checklist["protocol"],
            "n_sources": checklist["n_sources"],
            "eligibility_csv_sha256": eligibility_hash,
            "checklist_file": "data/reference/validation/g2_source_checklist_v1.json",
        },
        artifact_hashes=hashes,
        loso_primary={
            "n": int(len(subsets["primary_kept"])),
            "n_oof": int(loso_reports["primary_kept"]["rf_baseline"]["report"]["n_oof"]),
            "oof_coverage": float(
                loso_reports["primary_kept"]["rf_baseline"]["report"]["oof_coverage"]
            ),
            "rf_baseline": loso_reports["primary_kept"]["rf_baseline"]["report"]["overall"],
            "mean_baseline": loso_reports["primary_kept"]["mean_baseline"]["report"]["overall"],
            "by_source": loso_reports["primary_kept"]["rf_baseline"]["report"]["by_source"],
            "folds": loso_reports["primary_kept"]["rf_baseline"]["report"]["folds"],
            "leakage_checks": loso_reports["primary_kept"]["rf_baseline"]["report"]["leakage_checks"],
            "mean_baseline_by_source": loso_reports["primary_kept"]["mean_baseline"]["report"]["by_source"],
            "stratification": loso_reports["primary_kept"]["rf_baseline"]["stratification"],
            "report_file": "data/reference/validation/g2_loso_v1.json",
        },
        loso_all={
            "n": int(len(subsets["all"])),
            "n_oof": int(loso_reports["all"]["rf_baseline"]["report"]["n_oof"]),
            "oof_coverage": float(loso_reports["all"]["rf_baseline"]["report"]["oof_coverage"]),
            "rf_baseline": loso_reports["all"]["rf_baseline"]["report"]["overall"],
            "mean_baseline": loso_reports["all"]["mean_baseline"]["report"]["overall"],
            "by_source": loso_reports["all"]["rf_baseline"]["report"]["by_source"],
            "leakage_checks": loso_reports["all"]["rf_baseline"]["report"]["leakage_checks"],
        },
        stratification_primary=loso_reports["primary_kept"]["rf_baseline"]["stratification"],
        ceos_check=ceos_summary,
        sources_processed=["PLOS2018", "CEDA_MANAUS", "ORNL_MODERN_FN2015"],
        blocks=blocks,
        notes=[
            "rascunho G2: contribui para R-06/R-07; nao fecha G2 nem autoriza promocao",
            "fontes reais processadas sao congeladas pre-2017 e condicionais (CEOS)",
            "sites held-out nunca entram no ajuste do fold (leave-one-source-out); "
            "filtro primary_kept exclui <=25 km do treino IFN",
            "dados de 2019+ (pos-2017) continuam ausentes; Maraca e holdout interno",
            "R-13/R-09: aceite 85-95% em sitios independentes permanece pendente; "
            "D-T17 bloqueia IC calibrado em biomassa alta",
            "R-24: camada IBGE de fitofisionomia segue bloqueada; substituto nomeado "
            "mapbiomas_groups_temporary_v1 (nao IBGE)",
            "nenhum retreino, nenhuma promocao, registry intacto (11 challengers, "
            "0 champion)",
        ],
    )
    draft["files"] = {
        "source_checklist": "data/reference/validation/g2_source_checklist_v1.json",
        "loso": "data/reference/validation/g2_loso_v1.json",
        "predictions": "data/reference/validation/g2_loso_predictions_v1.csv",
    }
    draft_path = out_dir / "g2_draft_v1.json"
    draft_path.write_text(
        json.dumps(draft, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    summary = {
        "draft": str(draft_path),
        "checklist": str(checklist_path),
        "loso": str(loso_path),
        "predictions": str(out_dir / "g2_loso_predictions_v1.csv"),
        "hashes": {
            str(p): _sha256(p) for p in (draft_path, checklist_path, loso_path,
                                         out_dir / "g2_loso_predictions_v1.csv")
        },
        "primary_kept": {
            "n": int(len(subsets["primary_kept"])),
            "rf_overall": loso_reports["primary_kept"]["rf_baseline"]["report"]["overall"],
            "rf_by_source": {
                k: {"n": v["n_test"], "r2": v["r2"], "rmse": v["rmse"], "bias": v["bias"]}
                for k, v in loso_reports["primary_kept"]["rf_baseline"]["report"]["by_source"].items()
            },
            "mean_overall": loso_reports["primary_kept"]["mean_baseline"]["report"]["overall"],
            "oof_coverage": loso_reports["primary_kept"]["rf_baseline"]["report"]["oof_coverage"],
        },
        "all": {
            "n": int(len(subsets["all"])),
            "rf_overall": loso_reports["all"]["rf_baseline"]["report"]["overall"],
            "by_source": {
                k: {"n": v["n_test"], "r2": v["r2"], "rmse": v["rmse"], "bias": v["bias"]}
                for k, v in loso_reports["all"]["rf_baseline"]["report"]["by_source"].items()
            },
            "mean_overall": loso_reports["all"]["mean_baseline"]["report"]["overall"],
        },
        "ceos": ceos_summary,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
