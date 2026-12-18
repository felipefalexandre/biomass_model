"""Passo 21 — CLI do orquestrador de intake R-06 (D-T40, dry-run).

Exemplos:
  python tools/r06_intake.py --dry-run \\
      --out data/reference/validation/r06_intake_dryrun_v1.json

  python tools/r06_intake.py --source-id I22 --observations obs.csv \\
      --checklist checklist.csv --raw raw.xlsx --map-year 2019 \\
      --tree-metadata tree_source.json --dry-run --out report.json

Sem ``--observations`` (modo pre-intake), apenas registra o estado atual
bloqueado referenciando ledger v2/LOSO/runner por hash. Com ``--dry-run``
nenhuma ingestao/ledger e escrito e ``real_data_confirmed`` e forçado false.
Nao simula login/acesso; nao promove modelo.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.validation.r06_intake import (
    build_dryrun_pre_intake_report,
    run_intake,
)

REF = Path("data/reference/validation")
DEFAULT_OUT = REF / "r06_intake_dryrun_v1.json"


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source-id", default=None)
    parser.add_argument("--observations", default=None)
    parser.add_argument("--checklist", default=None)
    parser.add_argument("--raw", action="append", default=[])
    parser.add_argument("--map-year", type=int, default=None)
    parser.add_argument("--tree-metadata", default=None)
    parser.add_argument("--tree-level", action="store_true")
    parser.add_argument("--feature-cols", default="f1,f2")
    parser.add_argument("--target-col", default="agb_mg_ha")
    parser.add_argument("--source-col", default="source")
    parser.add_argument("--real-data-confirmed", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--ledger-v2", default=str(REF / "r06_block_ledger_v2.json"))
    parser.add_argument("--ledger-v3", default=None)
    parser.add_argument("--loso", default=str(REF / "g2_loso_v1.json"))
    parser.add_argument("--acceptance", default=str(REF / "g2_acceptance_current_v1.json"))
    parser.add_argument("--out", default=None)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--n-estimators", type=int, default=20)
    parser.add_argument("--date", default=None)
    args = parser.parse_args(argv)

    if args.observations is None:
        if not args.dry_run:
            parser.error("sem --observations apenas --dry-run (pre-intake) e permitido")
        out = Path(args.out or DEFAULT_OUT)
        out_path = out
        report = build_dryrun_pre_intake_report(
            ledger_v2_path=args.ledger_v2, loso_path=args.loso,
            acceptance_path=args.acceptance, date=args.date,
            report_path=out,
        )
    else:
        if not args.source_id:
            parser.error("--source-id obrigatorio com --observations")
        out = Path(args.out) if args.out else None
        out_path = out
        report = run_intake(
            source_id=args.source_id,
            observations_path=args.observations,
            map_year=args.map_year,
            raw_files=list(args.raw or []),
            checklist_csv=args.checklist,
            tree_metadata=args.tree_metadata,
            tree_level=True if args.tree_level else None,
            feature_cols=tuple(c for c in str(args.feature_cols).split(",") if c),
            target_col=args.target_col,
            source_col=args.source_col,
            real_data_confirmed=bool(args.real_data_confirmed),
            dry_run=bool(args.dry_run),
            ledger_v2_path=args.ledger_v2 if args.ledger_v2 else None,
            ledger_v3_path=args.ledger_v3,
            report_path=out,
            date=args.date,
            seed=int(args.seed),
            n_estimators=int(args.n_estimators),
        )
    print(json.dumps({
        "out": out_path.as_posix() if out_path else None,
        "sha256": _sha256(out_path) if out_path else None,
        "mode": report.get("mode"),
        "source_id": report.get("source_id"),
        "status": report.get("status"),
        "g2_closed": report.get("g2_closed"),
        "dry_run": report.get("dry_run"),
        "real_data_confirmed_effective": report.get("real_data_confirmed_effective"),
        "stage_failures": report.get("stage_failures"),
        "stage_hashes": report.get("stage_hashes"),
        "ledger": report.get("ledger"),
        "runner": (report.get("stages", {}).get("g2_acceptance_runner_v1", {})
                   .get("result", {})),
    }, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
