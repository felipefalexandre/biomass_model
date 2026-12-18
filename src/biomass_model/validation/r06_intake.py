"""Orquestrador de intake R-06 (D-T40) — um comando reproduzivel por fonte.

Etapas (todas com hash registrado):
1. SHA-256 dos arquivos brutos recebidos;
2. ``ceos_source_checklist_v1`` (via ``validation.ceos.source_checklist``);
3. ingestao canonica: valida ``tree_source_v1`` e so concede
   ``tree_reproducible=true`` com metadados completos (sem inventar
   coeficientes); monta o ``ceos_check`` por parcela;
4. LOSO real via ``validation.source_eval.evaluate_leave_one_source_out``
   (pre-processamento ajustado apenas no treino do fold);
5. ``g2_acceptance_runner_v1`` (``evaluate_g2_acceptance``): nunca fecha G2
   sem ``real_data_confirmed=true`` explicito; ``dry_run`` forca false.

Nao simula acesso/login; nao promove modelo nem altera registry. Ao ingerir
uma fonte real (fora de dry-run), atualiza o bloco correspondente em
``r06_block_ledger_v3.json`` preservando v2.
"""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from ..inventory.tree_sources import validate_tree_source_metadata
from .ceos import screen_reference_plots, source_checklist
from .g2_acceptance import evaluate_g2_acceptance
from .source_eval import evaluate_leave_one_source_out

INTAKE_SCHEMA_VERSION = "r06_intake_v1"
LEDGER_V3_SCHEMA_VERSION = "r06_block_ledger_v3"
CEOS_CRITERIA = (
    "criterion_metadata", "criterion_allometry", "criterion_definition",
    "criterion_area", "criterion_coords", "criterion_temporal",
)


def _sha256_file(path: str | Path) -> str | None:
    p = Path(path)
    if not p.exists() or not p.is_file():
        return None
    digest = hashlib.sha256()
    with p.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_sha256(payload: Any) -> str:
    data = json.dumps(
        payload, sort_keys=True, ensure_ascii=False, default=str,
    ).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def build_ceos_check(
    observations: pd.DataFrame,
    *,
    map_year: int | None,
) -> pd.DataFrame:
    """Monta o ``ceos_check`` por parcela para o runner a partir das observacoes."""
    frame = observations.copy()
    if "plot_id" not in frame.columns and "observation_id" in frame.columns:
        frame["plot_id"] = frame["observation_id"].astype(str)
    if "support_area_ha" not in frame.columns and "parcel_area_ha" in frame.columns:
        frame["support_area_ha"] = frame["parcel_area_ha"]
    required = {"plot_id", "agb_mg_ha", "support_area_ha",
                "allometric_equation", "biomass_definition"}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"build_ceos_check: colunas ausentes {missing}")
    if not ({"reference_date", "year"} & set(frame.columns)):
        raise ValueError("build_ceos_check: reference_date/year ausentes")
    frame["plot_id"] = frame["plot_id"].astype(str)
    screened = screen_reference_plots(
        frame, map_year=map_year, require_independent=True,
    )
    ceos = pd.DataFrame({
        "plot_id": screened["plot_id"].astype(str).to_numpy(),
        "source": (screened["source"].astype(str).to_numpy()
                   if "source" in screened.columns else ""),
        "ceos_level": screened["ceos_level"].astype(str).to_numpy(),
        "temporal_checked": bool(map_year is not None),
        "map_year": map_year,
    })
    for col in CEOS_CRITERIA:
        ceos[col] = screened[col].fillna(False).astype(bool).to_numpy()
    return ceos


def compute_loso(
    observations: pd.DataFrame,
    *,
    feature_cols: tuple[str, ...] | list[str],
    target_col: str = "agb_mg_ha",
    source_col: str = "source",
    seed: int = 0,
    n_estimators: int = 20,
) -> dict[str, Any]:
    """LOSO real via ``source_eval`` com pre-processamento ajustado no treino."""
    cols = list(feature_cols)
    missing = [c for c in [*cols, target_col, source_col]
               if c not in observations.columns]
    if missing:
        raise KeyError(f"compute_loso: colunas ausentes {missing}")
    if not cols:
        raise ValueError("compute_loso: feature_cols vazio")
    frame = observations.copy()
    for col in [*cols, target_col]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")

    def _train_only_preprocess(train: pd.DataFrame,
                               test: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        train = train.copy()
        test = test.copy()
        for col in cols:
            median = train[col].median()
            if not np.isfinite(median):
                median = 0.0
            train[col] = train[col].fillna(float(median))
            test[col] = test[col].fillna(float(median))
        return train, test

    def _model_factory() -> Any:
        return RandomForestRegressor(
            n_estimators=int(n_estimators), random_state=int(seed), n_jobs=1,
        )

    return evaluate_leave_one_source_out(
        frame, source_col=source_col, target_col=target_col,
        feature_cols=cols, model_factory=_model_factory,
        preprocess_fn=_train_only_preprocess, min_test=1, min_train=1,
        return_oof=True,
    )


def _loso_summary(report: dict[str, Any] | None) -> dict[str, Any] | None:
    if report is None:
        return None
    return {
        "schema_version": report.get("schema_version"),
        "n": report.get("n"),
        "n_oof": report.get("n_oof"),
        "oof_coverage": report.get("oof_coverage"),
        "overall": report.get("overall"),
        "by_source": report.get("by_source"),
        "n_folds": int(len(report.get("folds") or [])),
        "leakage_checks": report.get("leakage_checks"),
    }


def build_ledger_v3(
    ledger_v2_path: str | Path,
    source_id: str,
    intake_report: dict[str, Any],
    *,
    date: str | None = None,
) -> dict[str, Any]:
    """Atualiza o bloco da fonte e o ``g2_state`` em ledger v3 (v2 preservado)."""
    v2_path = Path(ledger_v2_path)
    v2 = json.loads(v2_path.read_text(encoding="utf-8"))
    v3 = copy.deepcopy(v2)
    v3["schema_version"] = LEDGER_V3_SCHEMA_VERSION
    v3["date"] = date or intake_report.get("date")
    v3["previous_version"] = {
        "path": v2_path.as_posix(),
        "sha256": _sha256_file(v2_path),
    }
    runner_stage = (intake_report.get("stages") or {}).get(
        "g2_acceptance_runner_v1", {}
    )
    runner = runner_stage.get("result") or {}
    updated = False
    for block in v3.get("blocks", []):
        if str(block.get("source_id")) != str(source_id):
            continue
        updated = True
        stages = intake_report.get("stages") or {}
        raw_stage = stages.get("raw_sha256") or {}
        checklist_stage = stages.get("ceos_source_checklist_v1") or {}
        ingestion_stage = stages.get("canonical_ingestion_tree_source_v1") or {}
        loso_stage = stages.get("loso_source_eval") or {}
        block["status"] = (
            "ingerido_validado_g2_closed"
            if intake_report.get("status") == "closed"
            else "ingerido_bloqueado"
        )
        block["intake"] = {
            "date": intake_report.get("date"),
            "intake_status": intake_report.get("status"),
            "g2_closed": bool(intake_report.get("g2_closed")),
            "dry_run": bool(intake_report.get("dry_run")),
            "real_data_confirmed": bool(
                intake_report.get("real_data_confirmed_effective")
            ),
            "checklist_sha256": checklist_stage.get("sha256"),
            "checklist_payload_sha256": checklist_stage.get("payload_sha256"),
            "raw_files": raw_stage.get("files", []),
            "tree_source": ingestion_stage.get("tree_source"),
            "screening_levels": ingestion_stage.get("screening_levels"),
            "loso": {
                "report_sha256": loso_stage.get("report_sha256"),
                "summary": loso_stage.get("summary"),
            },
            "runner": {
                "status": runner.get("status"),
                "g2_closed": bool(runner.get("g2_closed")),
                "n_eligible": int(runner.get("n_eligible") or 0),
                "result_sha256": runner_stage.get("result_sha256"),
                "failures": runner.get("failures", []),
            },
            "stage_hashes": intake_report.get("stage_hashes", {}),
        }
        break
    if not updated:
        raise KeyError(f"source_id {source_id!r} ausente no ledger v2")
    closed = bool(
        runner.get("status") == "closed"
        and runner.get("g2_closed") is True
        and intake_report.get("status") == "closed"
    )
    checks = runner.get("checks") or {}
    v3["g2_state"] = {
        "status": "closed" if closed else "draft",
        "g2_closed": closed,
        "promotion_eligible": False,
        "n_eligible": int(runner.get("n_eligible") or 0),
        "temporal_not_evaluated": not bool(checks.get("temporal_evaluated", False)),
        "source_report": {
            "path": f"intake:{source_id}",
            "sha256": runner_stage.get("result_sha256"),
        },
    }
    v3["note"] = (
        "v3 atualiza o bloco da fonte ingerida e o g2_state a partir do runner; "
        "v2 preservado integralmente; nenhum modelo promovido; g2_closed so com "
        "real_data_confirmed=true e runner closed"
    )
    return v3


def run_intake(
    *,
    source_id: str,
    observations_path: str | Path,
    map_year: int | None = None,
    raw_files: list[str | Path] | tuple[str | Path, ...] = (),
    checklist_csv: str | Path | None = None,
    tree_metadata: dict[str, Any] | str | Path | None = None,
    tree_level: bool | None = None,
    feature_cols: tuple[str, ...] | list[str] = ("f1", "f2"),
    target_col: str = "agb_mg_ha",
    source_col: str = "source",
    real_data_confirmed: bool = False,
    dry_run: bool = False,
    ledger_v2_path: str | Path | None = None,
    ledger_v3_path: str | Path | None = None,
    report_path: str | Path | None = None,
    date: str | None = None,
    seed: int = 0,
    n_estimators: int = 20,
) -> dict[str, Any]:
    """Executa o intake orquestrado de uma fonte (dry-run ou real)."""
    date = date or datetime.now(timezone.utc).date().isoformat()
    stage_failures: list[str] = []
    stage_hashes: dict[str, str] = {}

    # 1) brutos
    raw_records = []
    for raw in raw_files:
        p = Path(raw)
        sha = _sha256_file(p)
        if sha is None:
            stage_failures.append(f"raw_missing:{p.as_posix()}")
        raw_records.append({
            "path": p.as_posix(),
            "exists": sha is not None,
            "sha256": sha,
            "bytes": int(p.stat().st_size) if sha is not None else None,
        })
    raw_stage = {"files": raw_records, "n_files": len(raw_records)}
    stage_hashes["raw_sha256"] = _canonical_sha256(raw_stage)

    # 2) checklist CEOS
    checklist_stage: dict[str, Any]
    if checklist_csv is None:
        stage_failures.append("checklist_missing")
        checklist_stage = {"path": None, "sha256": None, "payload_sha256": None,
                           "payload": None}
    else:
        cpath = Path(checklist_csv)
        frame = pd.read_csv(cpath)
        payload = source_checklist(frame)
        checklist_stage = {
            "path": cpath.as_posix(),
            "sha256": _sha256_file(cpath),
            "bytes": int(cpath.stat().st_size) if cpath.exists() else None,
            "payload_sha256": _canonical_sha256(payload),
            "payload": payload,
        }
    stage_hashes["ceos_source_checklist_v1"] = _canonical_sha256({
        "path": checklist_stage.get("path"),
        "sha256": checklist_stage.get("sha256"),
        "payload_sha256": checklist_stage.get("payload_sha256"),
    })

    # 3) ingestao canonica / tree_source_v1
    obs_path = Path(observations_path)
    if not obs_path.exists():
        raise FileNotFoundError(f"observations ausente: {obs_path.as_posix()}")
    obs_sha = _sha256_file(obs_path)
    obs = pd.read_csv(obs_path)
    if "plot_id" not in obs.columns and "observation_id" in obs.columns:
        obs["plot_id"] = obs["observation_id"].astype(str)
    if "plot_id" in obs.columns:
        obs["plot_id"] = obs["plot_id"].astype(str)
    if "support_area_ha" not in obs.columns and "parcel_area_ha" in obs.columns:
        obs["support_area_ha"] = obs["parcel_area_ha"]

    tree_info: dict[str, Any] = {
        "provided": tree_metadata is not None,
        "valid": False,
        "schema_version": None,
        "metadata_sha256": None,
        "error": None,
    }
    metadata: dict[str, Any] | None = None
    if tree_metadata is not None:
        if isinstance(tree_metadata, (str, Path)):
            tpath = Path(tree_metadata)
            tree_info["path"] = tpath.as_posix()
            tree_info["metadata_sha256"] = _sha256_file(tpath)
            text = tpath.read_text(encoding="utf-8")
            metadata = json.loads(text)
        elif isinstance(tree_metadata, dict):
            metadata = copy.deepcopy(tree_metadata)
            tree_info["metadata_sha256"] = _canonical_sha256(metadata)
        else:
            stage_failures.append("tree_source_v1_invalid_type")
        if metadata is not None:
            try:
                validated = validate_tree_source_metadata(metadata)
                tree_info["valid"] = True
                tree_info["schema_version"] = validated.get("schema_version")
                tree_info["tree_reproducible"] = bool(
                    validated.get("tree_reproducible")
                )
                tree_info["validated"] = validated
            except ValueError as exc:
                tree_info["error"] = str(exc)
                stage_failures.append("tree_source_v1_invalid")
    if tree_level is True and tree_metadata is None:
        stage_failures.append("tree_source_v1_metadata_missing")

    existing_tree_rep = False
    if "tree_reproducible" in obs.columns:
        existing_tree_rep = bool(
            obs["tree_reproducible"].astype(str).str.lower()
            .isin({"true", "1", "yes", "sim", "y"}).any()
        )
    if tree_info["valid"]:
        obs["tree_reproducible"] = True
    else:
        if existing_tree_rep:
            stage_failures.append("tree_reproducible_sem_tree_source_v1_valido")
        obs["tree_reproducible"] = False

    ceos = build_ceos_check(obs, map_year=map_year)
    screening_levels = (
        ceos["ceos_level"].astype(str).value_counts().to_dict()
        if len(ceos) else {}
    )
    ingestion_stage = {
        "observations": {
            "path": obs_path.as_posix(),
            "sha256": obs_sha,
            "bytes": int(obs_path.stat().st_size),
            "n_rows": int(len(obs)),
        },
        "tree_source": tree_info,
        "tree_reproducible_rows": int(
            obs["tree_reproducible"].astype(bool).sum()
        ) if len(obs) else 0,
        "screening_levels": {str(k): int(v) for k, v in screening_levels.items()},
        "map_year": map_year,
        "note": "tree_reproducible=true somente com tree_source_v1 valido; "
                "nenhum coeficiente inventado",
    }
    stage_hashes["canonical_ingestion_tree_source_v1"] = _canonical_sha256({
        "observations_sha256": obs_sha,
        "tree_source": {k: v for k, v in tree_info.items() if k != "validated"},
        "screening_levels": ingestion_stage["screening_levels"],
    })

    # 4) LOSO real
    loso_report: dict[str, Any] | None = None
    loso_error = None
    try:
        loso_report = compute_loso(
            obs, feature_cols=feature_cols, target_col=target_col,
            source_col=source_col, seed=seed, n_estimators=n_estimators,
        )
    except Exception as exc:  # noqa: BLE001
        loso_error = f"{type(exc).__name__}: {str(exc)[:300]}"
        stage_failures.append("loso_failed")
    loso_stage = {
        "report_sha256": _canonical_sha256(loso_report) if loso_report else None,
        "summary": _loso_summary(loso_report),
        "error": loso_error,
        "feature_cols": list(feature_cols),
        "target_col": target_col,
        "source_col": source_col,
        "seed": int(seed),
        "n_estimators": int(n_estimators),
    }
    stage_hashes["loso_source_eval"] = _canonical_sha256({
        "report_sha256": loso_stage["report_sha256"],
        "summary": loso_stage["summary"],
        "error": loso_error,
    })

    # 5) runner G2
    effective_confirmed = bool(real_data_confirmed and not dry_run)
    runner = evaluate_g2_acceptance(
        obs, ceos, loso_report,
        required_strata=("Amazônia", "Cerrado"),
        stratum_col="biome", min_per_stratum=30, min_year=2018,
        min_area_ha=0.25, max_coord_accuracy_m=30.0,
        min_coord_decimals=4, real_data_confirmed=effective_confirmed,
    )
    if stage_failures:
        runner["status_before_stage_override"] = runner.get("status")
        runner["status"] = "blocked"
        runner["g2_closed"] = False
        failures = list(runner.get("failures") or [])
        if "intake_stage_failure" not in failures:
            failures.append("intake_stage_failure")
        runner["failures"] = failures
        runner["intake_stage_failures"] = list(stage_failures)
    runner_stage = {
        "result_sha256": _canonical_sha256(runner),
        "result": runner,
    }
    stage_hashes["g2_acceptance_runner_v1"] = runner_stage["result_sha256"]

    closed = bool(
        runner.get("status") == "closed"
        and runner.get("g2_closed") is True
        and not stage_failures
    )
    status = "closed" if closed else "blocked"

    ledger_info: dict[str, Any] = {
        "v2_path": None,
        "v2_sha256": None,
        "v3_written": False,
        "v3_path": None,
        "v3_sha256": None,
    }
    if ledger_v2_path is not None:
        v2p = Path(ledger_v2_path)
        ledger_info["v2_path"] = v2p.as_posix()
        ledger_info["v2_sha256"] = _sha256_file(v2p)

    report: dict[str, Any] = {
        "schema_version": INTAKE_SCHEMA_VERSION,
        "date": date,
        "ticket": "R-06/D-T40 (Passo 21)",
        "mode": "dry_run" if dry_run else "intake",
        "source_id": source_id,
        "dry_run": bool(dry_run),
        "real_data_confirmed_requested": bool(real_data_confirmed),
        "real_data_confirmed_effective": bool(effective_confirmed),
        "status": status,
        "g2_closed": bool(closed),
        "stage_failures": stage_failures,
        "stage_hashes": stage_hashes,
        "stages": {
            "raw_sha256": raw_stage,
            "ceos_source_checklist_v1": checklist_stage,
            "canonical_ingestion_tree_source_v1": ingestion_stage,
            "loso_source_eval": loso_stage,
            "g2_acceptance_runner_v1": runner_stage,
        },
        "ledger": ledger_info,
        "note": "D-T40: dry_run nao escreve ingestao/ledger e forca "
                "real_data_confirmed=false; runner nunca fecha G2 sem "
                "real_data_confirmed=true; sem login/simulacao de acesso",
    }

    if (not dry_run) and ledger_v2_path is not None and ledger_v3_path is not None:
        v3_payload = build_ledger_v3(
            ledger_v2_path, source_id, report, date=date,
        )
        v3p = Path(ledger_v3_path)
        v3p.parent.mkdir(parents=True, exist_ok=True)
        v3p.write_text(
            json.dumps(v3_payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        ledger_info["v3_written"] = True
        ledger_info["v3_path"] = v3p.as_posix()
        ledger_info["v3_sha256"] = _sha256_file(v3p)
        report["ledger"] = ledger_info

    if report_path is not None:
        rp = Path(report_path)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    return report


def build_dryrun_pre_intake_report(
    *,
    ledger_v2_path: str | Path = "data/reference/validation/r06_block_ledger_v2.json",
    loso_path: str | Path = "data/reference/validation/g2_loso_v1.json",
    acceptance_path: str | Path = "data/reference/validation/g2_acceptance_current_v1.json",
    date: str | None = None,
    report_path: str | Path | None = None,
) -> dict[str, Any]:
    """Dry-run do orquestrador sem fonte nova (estado atual bloqueado)."""
    date = date or datetime.now(timezone.utc).date().isoformat()
    ledger_path = Path(ledger_v2_path)
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    acceptance_file = Path(acceptance_path)
    acceptance = json.loads(acceptance_file.read_text(encoding="utf-8"))
    stages: dict[str, Any] = {
        "raw_sha256": {"files": [], "n_files": 0},
        "ceos_source_checklist_v1": {
            "status": "not_available",
            "note": "nenhuma fonte nova recebida; templates/prefilled_ceos_checklist "
                    "por fonte ficam no ledger v2",
        },
        "canonical_ingestion_tree_source_v1": {
            "status": "not_available",
            "note": "sem dados brutos/observacoes de fonte nova; nenhuma "
                    "coordenada ou coeficiente inventado",
        },
        "loso_source_eval": {
            "status": "reference_only",
            "report_path": Path(loso_path).as_posix(),
            "report_sha256": _sha256_file(Path(loso_path)),
            "note": "LOSO real por fonte so roda quando houver fonte nova; "
                    "referencia atual preservada",
        },
        "g2_acceptance_runner_v1": {
            "status": "reference_only",
            "result_path": acceptance_file.as_posix(),
            "result_sha256": _sha256_file(acceptance_file),
            "result": {
                "status": acceptance.get("status"),
                "g2_closed": bool(acceptance.get("g2_closed")),
                "promotion_eligible": bool(acceptance.get("promotion_eligible")),
                "n_eligible": int(acceptance.get("n_eligible") or 0),
                "failures": acceptance.get("failures", []),
            },
        },
    }
    stage_hashes = {
        "raw_sha256": _canonical_sha256(stages["raw_sha256"]),
        "ceos_source_checklist_v1": _canonical_sha256(stages["ceos_source_checklist_v1"]),
        "canonical_ingestion_tree_source_v1": _canonical_sha256(
            stages["canonical_ingestion_tree_source_v1"]
        ),
        "loso_source_eval": stages["loso_source_eval"]["report_sha256"],
        "g2_acceptance_runner_v1": stages["g2_acceptance_runner_v1"]["result_sha256"],
    }
    report = {
        "schema_version": INTAKE_SCHEMA_VERSION,
        "date": date,
        "ticket": "R-06/D-T40 (Passo 21)",
        "mode": "dry_run_pre_intake_sem_fonte",
        "source_id": None,
        "dry_run": True,
        "real_data_confirmed_requested": False,
        "real_data_confirmed_effective": False,
        "status": "blocked",
        "g2_closed": False,
        "stage_failures": ["no_new_source_data_received"],
        "stage_hashes": stage_hashes,
        "stages": stages,
        "ledger": {
            "v2_path": ledger_path.as_posix(),
            "v2_sha256": _sha256_file(ledger_path),
            "n_blocks": int(len(ledger.get("blocks", []))),
            "v3_written": False,
            "v3_path": None,
            "v3_sha256": None,
            "note": "ledger v3 somente ao ingerir fonte real; v2 preservado",
        },
        "g2_state": {
            "status": "draft",
            "g2_closed": False,
            "promotion_eligible": False,
            "n_eligible": 0,
            "temporal_not_evaluated": True,
        },
        "note": "Dry-run D-T40 sem fonte nova: nenhuma simulacao de acesso/login; "
                "etapas existentes referenciadas por hash; runner atual blocked; "
                "G2 nao fecha; fixture tests cobrem blocked->blocked e "
                "D-T25+real_data_confirmed->closed",
    }
    if report_path is not None:
        rp = Path(report_path)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    return report


CONTACT_REQUIRED_FIELDS: list[dict[str, str]] = [
    {"field": "coords", "ledger_key": "coords",
     "rule": "<=30 m ou 4-6 casas decimais; latitude/longitude explicitos"},
    {"field": "area_ha", "ledger_key": "area_ha",
     "rule": "area de suporte >=0.25 ha por parcela (ou upscaled declarado)"},
    {"field": "height", "ledger_key": "height",
     "rule": "altura documentada/metodo declarado (tree_source_v1 se tree-level)"},
    {"field": "wood_density", "ledger_key": "wood_density",
     "rule": "WD documentada ou lookup GWDB com rank/source"},
    {"field": "period", "ledger_key": "period",
     "rule": "pos-2017 (>=2018); map_year avaliado no ceos-check"},
    {"field": "license", "ledger_key": "license",
     "rule": "licenca e proveniencia documentadas"},
    {"field": "independent", "ledger_key": "independent",
     "rule": "nunca usado em ajuste/hiperparametro/calibracao; fora do "
             "buffer de 25 km; nunca holdout I08"},
]


def build_contact_packets(
    ledger_v2_path: str | Path = "data/reference/validation/r06_block_ledger_v2.json",
    *,
    date: str | None = None,
) -> dict[str, Any]:
    """Pacotes de pedido prontos por bloco do ledger R-06 v2 (D-T45).

    Somente leitura do ledger; nao simula resposta/acesso e nao afirma dado
    adquirido. Cada pacote traz checklist CEOS pre-preenchido, campos
    exigidos/faltantes, dono, prazo, template e comando de ingestao.
    """
    date = date or datetime.now(timezone.utc).date().isoformat()
    ledger_path = Path(ledger_v2_path)
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    blocks = ledger.get("blocks") or []
    packets: list[dict[str, Any]] = []
    for block in blocks:
        source_id = str(block.get("source_id"))
        prefilled = dict(block.get("prefilled_ceos_checklist") or {})
        required_fields = []
        missing_fields = []
        for spec in CONTACT_REQUIRED_FIELDS:
            value = prefilled.get(spec["ledger_key"])
            required_fields.append({
                "field": spec["field"],
                "rule": spec["rule"],
                "prefilled_value": value,
            })
            missing_fields.append({
                "field": spec["field"],
                "rule": spec["rule"],
                "value": "a_confirmar_pelo_respondente" if value is None
                         else str(value),
            })
        ingestion_command = (
            f"python tools/r06_intake.py --source-id {source_id} "
            "--observations <observations.csv> --checklist <ceos_checklist.csv> "
            "--raw <arquivo_bruto> --map-year <ano_do_mapa> "
            "--ledger-v2 data/reference/validation/r06_block_ledger_v2.json "
            "--ledger-v3 data/reference/validation/r06_block_ledger_v3.json "
            f"--out <r06_intake_{source_id}_v1.json>"
        )
        packets.append({
            "source_id": source_id,
            "source": block.get("source"),
            "owner": block.get("owner"),
            "deadline": block.get("deadline"),
            "license": block.get("license"),
            "status": "blocked_aguardando_dados",
            "data_acquired": False,
            "follow_up": {
                "status": "not_sent",
                "sent_at": None,
                "response_at": None,
                "response_hash": None,
                "note": "iniciado como not_sent; nunca preencher com resposta "
                        "simulada; somente envio/resposta reais com hash",
            },
            "what_is_missing": block.get("what_is_missing"),
            "vacancies": block.get("vacancies"),
            "prefilled_ceos_checklist": prefilled,
            "required_fields": required_fields,
            "missing_fields": missing_fields,
            "request_template": block.get("request_template"),
            "next_command": block.get("next_command"),
            "ingestion_command": ingestion_command,
            "ingestion_pipeline": block.get("response_ingestion_pipeline") or [
                "ceos_source_checklist_v1",
                "sha256_brutos",
                "ingestao_canonica_area_coords_H_WD_periodo",
                "tree_source_v1_tree_reproducible_true_se_tree_level",
                "validation_source_eval_loso_preprocess_treino_baseline_identica",
                "tools/run_g2_acceptance.py",
            ],
            "real_data_confirmed_required_for_close": True,
        })
    return {
        "schema_version": "r06_contact_packets_v2",
        "date": date,
        "ticket": "R-06/D-T45/D-T53 (Passos 22/30)",
        "previous_version": {
            "path": "data/reference/validation/r06_contact_packets_v1.json",
            "note": "v1 preservado em 496488dc…; v2 adiciona follow_up not_sent",
        },
        "source_ledger": {
            "path": ledger_path.as_posix(),
            "sha256": _sha256_file(ledger_path),
            "schema_version": ledger.get("schema_version"),
            "n_blocks": len(blocks),
        },
        "required_checklist_dimensions": [
            {"field": spec["field"], "ledger_key": spec["ledger_key"],
             "rule": spec["rule"]}
            for spec in CONTACT_REQUIRED_FIELDS
        ],
        "n_sources": len(blocks),
        "n_packets": len(packets),
        "source_ids": [p["source_id"] for p in packets],
        "data_acquired_claimed": False,
        "blocked_status": True,
        "tracking_policy": "follow_up iniciado como not_sent (sent_at/response_at/"
                           "response_hash nulos); nunca preencher com resposta "
                           "simulada; somente envio/resposta reais com hash",
        "packets": packets,
        "note": "Pacotes derivados do ledger v2: checklist CEOS pre-preenchido, "
                "campos exigidos/faltantes, dono, prazo, template e comando de "
                "ingestao; seguimento not_sent; nenhum acesso/login simulado; "
                "nenhum dado adquirido; intake segue bloqueio formal e G2 "
                "permanece draft/blocked",
    }


def r06_monitoring_decision(
    current_date: str,
    last_retry_date: str | None,
    *,
    new_coordinates_or_eligible_data: bool = False,
) -> dict[str, Any]:
    """Regra D-T47 de retry read-only e atualizacao de ledger (Passo 24).

    - Retry automatico somente em data nova (``current_date > last_retry_date``);
      na mesma data (ou anterior) nao reexecuta e nao gera artefato.
    - Nova versao de ledger (v3/v4...) somente quando
      ``new_coordinates_or_eligible_data=true``; caso contrario registrar
      "retry sem mudanca" e manter o ledger corrente.
    - Dados novos seguem para o Passo 27 (intake real), nunca para o 25.
    """
    current = str(current_date or "")[:10]
    last = str(last_retry_date or "")[:10] if last_retry_date else None
    new_data = bool(new_coordinates_or_eligible_data)
    if last is not None and (not current or current <= last):
        return {
            "schema_version": "r06_monitoring_decision_v1",
            "current_date": current,
            "last_retry_date": last,
            "is_new_date": False,
            "new_coordinates_or_eligible_data": new_data,
            "action": "skip_not_new_date",
            "should_run_retry": False,
            "should_write_ledger": False,
            "should_update_contact_packets": False,
            "record_as": "nao_reexecutado_data_nao_nova",
            "next_step": "aguardar nova data para retry read-only; dados externos "
                         "novos seguem para o Passo 27 via tools/r06_intake.py",
        }
    if new_data:
        return {
            "schema_version": "r06_monitoring_decision_v1",
            "current_date": current,
            "last_retry_date": last,
            "is_new_date": True,
            "new_coordinates_or_eligible_data": True,
            "action": "run_retry_and_intake_new_source",
            "should_run_retry": True,
            "should_write_ledger": True,
            "ledger_target": "r06_block_ledger_v3.json (ou proxima versao, "
                             "nunca sobrescrever v2)",
            "should_update_contact_packets": True,
            "record_as": "dados_novos_ingerir_passos_27",
            "next_step": "baixar/hash/ingerir com ceos_source_checklist_v1 + "
                         "tree_source_v1 (se tree-level) + LOSO real + "
                         "g2_acceptance_runner_v1 (Passo 27), real_data_confirmed "
                         "somente com dados reais",
        }
    return {
        "schema_version": "r06_monitoring_decision_v1",
        "current_date": current,
        "last_retry_date": last,
        "is_new_date": True,
        "new_coordinates_or_eligible_data": False,
        "action": "run_retry_no_change",
        "should_run_retry": True,
        "should_write_ledger": False,
        "should_update_contact_packets": False,
        "record_as": "retry_sem_mudanca",
        "next_step": "registrar retry sem mudanca em docs/NNN com hash; manter "
                     "ledger e pacotes de contato correntes; nenhum ledger novo",
    }


__all__ = [
    "INTAKE_SCHEMA_VERSION",
    "LEDGER_V3_SCHEMA_VERSION",
    "CONTACT_REQUIRED_FIELDS",
    "build_ceos_check",
    "build_contact_packets",
    "build_dryrun_pre_intake_report",
    "build_ledger_v3",
    "compute_loso",
    "r06_monitoring_decision",
    "run_intake",
]
