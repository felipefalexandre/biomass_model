"""Passo 21 — triagem D-T39 dos warns do sweep de rasters G6 (read-only).

Le ``data/reference/validation/qa_raster_sweep_v1.json``, classifica cada warn
como esperado (NoData estrutural de dominio/recorte) ou anomalia com dono e
ticket, e grava ``data/reference/validation/g6_raster_warn_triage_v1.json``.
Nenhum raster e alterado/regravado; G6 permanece parcial.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.qa import triage_raster_sweep

REF = Path("data/reference/validation")
DEFAULT_SWEEP = REF / "qa_raster_sweep_v1.json"
DEFAULT_OUT = REF / "g6_raster_warn_triage_v1.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sweep", default=str(DEFAULT_SWEEP))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--border-strip-cells", type=int, default=4)
    parser.add_argument("--structural-nodata-fraction", type=float, default=0.10)
    args = parser.parse_args(argv)
    sweep_path = Path(args.sweep)
    sweep = json.loads(sweep_path.read_text(encoding="utf-8"))
    report = triage_raster_sweep(
        sweep,
        derived_from={
            "path": sweep_path.as_posix(),
            "sha256": _sha256(sweep_path),
        },
        border_strip_cells=int(args.border_strip_cells),
        structural_nodata_fraction=float(args.structural_nodata_fraction),
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "derived_from": report["derived_from"],
        "g6_status": report["g6_status"],
        "n_pass_sweep": report["n_pass_sweep"],
        "n_warn_or_fail": report["n_warn_or_fail"],
        "n_expected": report["n_expected"],
        "n_anomalies": report["n_anomalies"],
        "by_classification": report["by_classification"],
        "by_pattern": report["by_pattern"],
        "by_check": report["by_check"],
        "anomalies": report["anomalies"],
        "items": [
            {
                "path": i["path"],
                "classification": i["classification"],
                "ticket": i["ticket"],
                "pattern": (i["nodata_pattern"] or {}).get("pattern"),
                "nodata_fraction": (i["nodata_pattern"] or {}).get("nodata_fraction"),
            }
            for i in report["items"]
        ],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
