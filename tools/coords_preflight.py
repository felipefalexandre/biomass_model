"""Passo 42 — pre-validador read-only de coordenadas/dados pos-M1 (D-T63).

Le um lote JSON e emite relatorio fail-closed; nunca grava ledger nem ingere
dados e nunca define g2_closed=true. Com dado real, executar somente no
Passo 47; a fixture versionada usa ``--fixture`` e nunca declara dado real.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.validation.coordinates_preflight import run_preflight

REF = Path("data/reference/validation")
DEFAULT_OUT = REF / "coords_preflight_v1.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True)
    parser.add_argument("--root", default=".")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--real-data-confirmed", action="store_true")
    parser.add_argument("--fixture", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root)
    report = run_preflight(
        args.input, root=root, date=args.date,
        real_data_confirmed=bool(args.real_data_confirmed),
        fixture_mode=bool(args.fixture),
    )
    out = Path(args.out)
    if not out.is_absolute():
        out = root / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "fixture_mode": report["fixture_mode"],
        "real_data_confirmed": report["real_data_confirmed"],
        "ready_for_intake": report["ready_for_intake"],
        "n_records": report["n_records"],
        "failure_codes": report["failure_codes"],
        "no_ledger_written": report["no_ledger_written"],
        "ingests": report["ingests"],
        "g2_closed": report["g2_closed"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
