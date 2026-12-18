"""Passo 23 — consolida o gate G6 em g6_assessment_v1.json (D-T46).

Le somente os quatro relatorios versionados (sweep de rasters, triagem de
warns, sweep de tabelas e diagnostico dos achados de ready.csv), calcula
seus SHA-256 e grava ``data/reference/validation/g6_assessment_v1.json`` com
``g6_status=fechado_com_excecoes_conhecidas`` (ou ``parcial`` se fail-closed).
Nenhum dado historico e alterado.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.assess_g6 import build_g6_assessment

REF = Path("data/reference/validation")
DEFAULT_OUT = REF / "g6_assessment_v1.json"
INPUTS = {
    "qa_raster_sweep_v1.json": REF / "qa_raster_sweep_v1.json",
    "g6_raster_warn_triage_v1.json": REF / "g6_raster_warn_triage_v1.json",
    "qa_table_sweep_v1.json": REF / "qa_table_sweep_v1.json",
    "g6_ready_table_findings_v1.json": REF / "g6_ready_table_findings_v1.json",
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)
    payloads: dict[str, dict] = {}
    source_hashes: dict[str, dict] = {}
    for name, path in INPUTS.items():
        data = json.loads(path.read_text(encoding="utf-8"))
        payloads[name] = data
        source_hashes[path.as_posix()] = {
            "sha256": _sha256(path),
            "bytes": int(path.stat().st_size),
            "schema_version": data.get("schema_version"),
        }
    assessment = build_g6_assessment(
        payloads["qa_raster_sweep_v1.json"],
        payloads["g6_raster_warn_triage_v1.json"],
        payloads["qa_table_sweep_v1.json"],
        payloads["g6_ready_table_findings_v1.json"],
        source_hashes=source_hashes,
        date=args.date,
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(assessment, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "status": assessment["status"],
        "g6_status": assessment["g6_status"],
        "blockers": assessment["blockers"],
        "n_exceptions": assessment["n_exceptions"],
        "closed_exception_tickets": assessment["closed_exception_tickets"],
        "summary": assessment["summary"],
        "inputs": source_hashes,
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
