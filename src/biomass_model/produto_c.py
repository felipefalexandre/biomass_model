"""Produto C em mapa real: agregação por poligono com rastreabilidade total.

Experimentos/entregas deste modulo sao experimentais, sem champion e sem
retreino: usa contrato canonico `reissue_v2` (R-11), decomposicao de incerteza
D-T10, unsupported_classes 'sem_calculo', substituto nomeado de fitofisionomia
(nao IBGE) e QA de raster R-15.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from .aggregation.polygon import polygon_raster_stats
from .contract import contract_digest
from .qa import qa_raster_map


def _sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_produto_c_product(
    map_path: str | Path,
    polygon_path: str | Path,
    contract_path: str | Path,
    out_json: str | Path,
    *,
    version: str = "produto_c_paragominas_2018_v1",
    year: int | None = 2018,
    value_band: int = 1,
    class_band: int | None = 6,
    degraded_band: int | None = 5,
    aoa_band: int | None = 11,
    block_size_m: float = 5000.0,
    n_boot: int = 200,
    seed: int = 42,
    fitofisionomia_substitute: str | None = "mapbiomas_groups_temporary",
) -> dict[str, Any]:
    """Executa o Produto C (experimental) e grava JSON versionado."""
    contract = json.loads(Path(contract_path).read_text(encoding="utf-8"))
    result = polygon_raster_stats(
        map_path, polygon_path,
        value_band=value_band,
        class_band=class_band,
        degraded_band=degraded_band,
        aoa_band=aoa_band,
        contract=contract,
        require_domain=True,
        block_size_m=block_size_m,
        n_boot=n_boot,
        seed=seed,
        year=year,
        fitofisionomia_substitute=fitofisionomia_substitute,
    )
    qa = qa_raster_map(
        map_path, year=year, value_band=value_band, class_band=class_band,
    )
    total_mg = float(result.get("total_mg") or 0.0)
    area_ha = float(result.get("area_analyzed_ha") or 0.0)
    mean = float(result.get("mean_agbd_mg_ha") or 0.0)
    mean_times_area = float(mean * area_ha)
    stock_check = {
        "method": "soma celula a celula de agb (Mg/ha) * area elegivel (ha)",
        "total_mg": total_mg,
        "mean_times_area_mg": mean_times_area,
        "absolute_difference_mg": float(abs(total_mg - mean_times_area)),
        "matches": bool(np.isclose(total_mg, mean_times_area, rtol=1e-9, atol=1e-6)),
    }
    result["qa"] = qa
    result["stock_sum_check"] = stock_check
    result["product_meta"] = {
        "version": version,
        "product": "produto_c",
        "experimental": True,
        "champion": False,
        "model_status": "experimental_sem_champion",
        "map": {"path": str(map_path), "sha256": _sha256(map_path)},
        "polygon": {"path": str(polygon_path), "sha256": _sha256(polygon_path)},
        "contract": {
            "path": str(contract_path),
            "sha256": _sha256(contract_path),
            "contract_digest": contract_digest(contract),
            "domain_kind": contract.get("domain_kind"),
            "supported_classes": contract.get("supported_classes"),
        },
        "notes": [
            "Produto experimental; nenhum champion/promocao; nao e base MRV.",
            "Fitofisionomia IBGE indisponivel: substituto nomeado "
            "mapbiomas_groups_temporary, nao e fitofisionomia IBGE.",
            "Validacao de campo independente insuficiente no poligono (R-13/R-06).",
        ],
    }
    out_path = Path(out_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    result["product_meta"]["json_path"] = str(out_path)
    result["product_meta"]["json_sha256"] = _sha256(out_path)
    return result


__all__ = ["run_produto_c_product"]
