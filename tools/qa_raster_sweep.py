"""Passo 20 — sweep de QA read-only dos rasters de mapa/validacao (G6).

Seleciona rasters de mapa/validacao em data/processed/ (validation_base,
benchmark, product_c; nomes com agb/local_map/regenerated/mapgrid), aplica
``qa_raster_map`` e grava ``data/reference/validation/qa_raster_sweep_v1.json``.
Nenhum raster e alterado/regravado.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from biomass_model.qa import qa_raster_sweep

OUT = Path("data/reference/validation/qa_raster_sweep_v1.json")
DEFAULT_ROOTS = (
    "data/processed/validation_base",
    "data/processed/benchmark",
    "data/processed/product_c",
)
NAME_PATTERN = re.compile(r"(agb|local_map|regenerated|mapgrid)", re.IGNORECASE)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--roots", nargs="*", default=list(DEFAULT_ROOTS))
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    selected: list[Path] = []
    for root in args.roots:
        r = Path(root)
        if not r.exists():
            continue
        for path in sorted(r.rglob("*.tif")):
            if NAME_PATTERN.search(path.name):
                selected.append(path)
    report = qa_raster_sweep(selected)
    report["selection"] = {
        "roots": list(args.roots),
        "name_pattern": NAME_PATTERN.pattern,
        "n_sources": len({p.parent.as_posix() for p in selected}),
        "rule": "rasters de mapa/validacao (agb/local_map/regenerated/mapgrid) em "
                "validation_base/benchmark/product_c; insumos S2/DEM/S1/NDFI/ALS "
                "excluidos; leitura read-only, sem regravar",
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "n_rasters": report["n_rasters"],
        "status": report["status"],
        "by_status": report["by_status"],
        "by_flag": report["by_flag"],
        "rasters": [
            {
                "path": item["path"],
                "status": item["status"],
                "n_anomalies": item["n_anomalies"],
                "sha256": item["sha256"],
            }
            for item in report["items"]
        ],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
