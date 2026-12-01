"""Auditoria dos cartoes de fonte (inventarios_esquema.csv).

Nao le os dados brutos: audita o que cada fonte declara ter, para saber o que
pode conversar com o que antes de qualquer join. Complementa docs/68.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

REQUIRED_COLUMNS = (
    "source", "tipo_dado", "suporte_nativo", "geometria_nativa", "dap",
    "altura", "densidade_madeira", "area", "data", "coordenada", "agb",
    "evidence_tier", "fit_for_use", "status", "limitacao",
)


def load_source_schema(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    frame = pd.read_csv(path)
    missing = [c for c in REQUIRED_COLUMNS if c not in frame.columns]
    if missing:
        raise ValueError(f"cartoes de fonte sem colunas: {missing}")
    frame = frame.astype("object").fillna("")
    if frame["source"].duplicated().any():
        duplicated = frame.loc[frame["source"].duplicated(), "source"].tolist()
        raise ValueError(f"fontes duplicadas: {duplicated}")
    return frame


def _has(value: Any) -> bool:
    text = str(value).strip().lower()
    return bool(text) and not text.startswith("nao") and text not in {"no", "none"}


def audit_sources(frame: pd.DataFrame) -> dict[str, Any]:
    def counts(column: str) -> dict[str, int]:
        return {str(k): int(v) for k, v in frame[column].value_counts().items()}

    gaps = []
    for row in frame.itertuples(index=False):
        missing = []
        if not _has(row.dap):
            missing.append("dap")
        if not _has(row.altura):
            missing.append("altura")
        if not _has(row.densidade_madeira):
            missing.append("densidade_madeira")
        if not _has(row.area):
            missing.append("area")
        if not _has(row.data):
            missing.append("data")
        if not _has(row.coordenada):
            missing.append("coordenada")
        if not _has(row.agb):
            missing.append("agb")
        gaps.append({"source": str(row.source), "missing": missing,
                     "evidence_tier": str(row.evidence_tier),
                     "status": str(row.status)})
    return {
        "n_sources": int(len(frame)),
        "by_evidence_tier": counts("evidence_tier"),
        "by_status": counts("status"),
        "by_fit_for_use": counts("fit_for_use"),
        "sources_without_area": [
            g["source"] for g in gaps if "area" in g["missing"]
        ],
        "sources_without_coordinates": [
            g["source"] for g in gaps if "coordenada" in g["missing"]
        ],
        "sources_without_date": [
            g["source"] for g in gaps if "data" in g["missing"]
        ],
        "gaps": gaps,
    }
