"""Protocolo alometrico executavel (R-16 / D-T12).

- Equacoes ``status == 'catalogo'`` (painel SFB) sao vetadas para execucao:
  faltam coeficientes transcritos/validados e unidade conferida.
- Equacoes ``status == 'padrao'`` com ``uso == 'calculo_agb'`` tem unidade
  ``Mg/arvore`` e podem ser executadas apenas nas execucoes vetadas em
  ``allometry.execution.EQUATIONS``.
- Dominio de DAP (``d_min_cm``/``d_max_cm``) e declarado por equacao; fora do
  dominio a arvore recebe status ``abaixo_dominio``/``acima_dominio``.
- H e WD sao obrigatoriedades declaradas (``requer_h``/``requer_wd``); o
  protocolo de ingestao de novas fontes exige fonte/rank de WD e cobertura de H
  (``inventory.tree_sources``). Sensibilidade alometrica em amostra de campo
  permanece planejada (nao executada nesta rodada).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .execution import EQUATIONS

REQUIRED_COLUMNS = [
    "equation_id", "tipo", "status", "uso", "requer_dap", "requer_h",
    "requer_wd", "d_min_cm", "d_max_cm", "unidade_agb", "versao",
]
CATALOG_STATUS = "catalogo"
CATALOG_UNIT = "conferir_na_fonte"
VALID_UNIT = "Mg/arvore"

ALOMETRIC_SENSITIVITY_PLAN = {
    "status": "planned",
    "description": (
        "sensibilidade alometrica em amostra de campo (troca de equacao dentro do "
        "dominio de DAP, variacao de H/WD dentro da cobertura/rank declarados) "
        "antes de usar novas fontes como validacao/calibracao"
    ),
}


def default_equation_registry_path() -> Path:
    root = Path(__file__).resolve().parents[3]
    candidates = sorted((root / "data" / "reference").glob("*alometricas.csv"))
    if not candidates:
        raise FileNotFoundError("registry de equacoes alometricas ausente em data/reference")
    return candidates[0]


def load_equation_registry(path: str | Path | None = None) -> pd.DataFrame:
    target = Path(path) if path is not None else default_equation_registry_path()
    return pd.read_csv(target)


def _as_bool(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower().isin({"true", "1", "yes", "sim"})


def validate_equation_registry(frame: pd.DataFrame) -> dict[str, Any]:
    """Valida status/unidade/dominio de DAP/H/WD do registry de equacoes."""
    missing = [c for c in REQUIRED_COLUMNS if c not in frame.columns]
    if missing:
        raise ValueError(f"registry de equacoes sem colunas: {missing}")
    df = frame.copy()
    errors: list[str] = []
    catalog = df["tipo"].astype(str).str.strip().eq("SFB_painel")
    status = df["status"].astype(str).str.strip()
    unit = df["unidade_agb"].astype(str).str.strip()
    if catalog.any():
        bad_status = catalog & ~status.eq(CATALOG_STATUS)
        if bad_status.any():
            errors.append(
                f"{int(bad_status.sum())} linhas SFB_painel com status != {CATALOG_STATUS}"
            )
        bad_unit = catalog & ~unit.eq(CATALOG_UNIT)
        if bad_unit.any():
            errors.append(
                f"{int(bad_unit.sum())} linhas SFB_painel com unidade != {CATALOG_UNIT}"
            )
    executable_catalog = sorted(set(EQUATIONS) & set(df.loc[catalog, "equation_id"]))
    if executable_catalog:
        errors.append(
            f"equacoes executaveis ainda marcadas como catalogo: {executable_catalog}"
        )
    calc = status.ne(CATALOG_STATUS) & df["uso"].astype(str).str.strip().eq("calculo_agb")
    bad_calc_unit = calc & ~unit.eq(VALID_UNIT)
    if bad_calc_unit.any():
        errors.append(
            f"{int(bad_calc_unit.sum())} equacoes de calculo sem unidade {VALID_UNIT}"
        )
    d_min = pd.to_numeric(df["d_min_cm"], errors="coerce")
    d_max = pd.to_numeric(df["d_max_cm"], errors="coerce")
    if (d_min.dropna() < 0).any():
        errors.append("d_min_cm negativo")
    both = d_min.notna() & d_max.notna()
    if (both & (d_max < d_min)).any():
        errors.append("d_max_cm < d_min_cm em alguma equacao")
    if df["versao"].astype(str).str.strip().eq("").any():
        errors.append("versao vazia")
    if errors:
        raise ValueError("registry alometrico invalido: " + "; ".join(errors))

    return {
        "rows": int(len(df)),
        "catalog_rows": int(catalog.sum()),
        "standard_rows": int(status.eq("padrao").sum()),
        "by_tipo": {str(k): int(v) for k, v in df["tipo"].value_counts().items()},
        "by_status": {str(k): int(v) for k, v in status.value_counts().items()},
        "requer_h": int(_as_bool(df["requer_h"]).sum()),
        "requer_wd": int(_as_bool(df["requer_wd"]).sum()),
        "executable_equations": sorted(EQUATIONS),
        "sensitivity": ALOMETRIC_SENSITIVITY_PLAN,
    }


def classify_dap_domain(
    dap_cm,
    d_min_cm: float = 0.0,
    d_max_cm: float | None = None,
) -> list[str]:
    """Classifica cada DAP em dentro/abaixo_dominio/acima_dominio/dap_invalido."""
    values = np.asarray(dap_cm, dtype="float64")
    out: list[str] = []
    for value in values.ravel():
        if not np.isfinite(value) or value <= 0:
            out.append("dap_invalido")
        elif d_min_cm is not None and np.isfinite(d_min_cm) and value < float(d_min_cm):
            out.append("abaixo_dominio")
        elif d_max_cm is not None and np.isfinite(d_max_cm) and value > float(d_max_cm):
            out.append("acima_dominio")
        else:
            out.append("dentro")
    return out


def source_coverage_summary(frame: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """Cobertura declarada de H/WD e dominio de DAP por tipo/bioma."""
    df = frame.copy()
    summary: dict[str, dict[str, Any]] = {}
    for key, group in df.groupby("tipo", dropna=False):
        d_min = pd.to_numeric(group["d_min_cm"], errors="coerce")
        d_max = pd.to_numeric(group["d_max_cm"], errors="coerce")
        summary[str(key)] = {
            "n": int(len(group)),
            "frac_requer_h": float(_as_bool(group["requer_h"]).mean()),
            "frac_requer_wd": float(_as_bool(group["requer_wd"]).mean()),
            "n_com_d_min": int(d_min.notna().sum()),
            "n_com_d_max": int(d_max.notna().sum()),
        }
    return summary


__all__ = [
    "ALOMETRIC_SENSITIVITY_PLAN",
    "CATALOG_STATUS",
    "CATALOG_UNIT",
    "VALID_UNIT",
    "classify_dap_domain",
    "default_equation_registry_path",
    "load_equation_registry",
    "source_coverage_summary",
    "validate_equation_registry",
]
