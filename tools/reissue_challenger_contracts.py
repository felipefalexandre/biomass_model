"""Reemite contratos dos challengers em diretorio versionado (R-01c-reissue).

Uso:
    python tools/reissue_challenger_contracts.py \
        --registry data/reference/model_registry/registry.json \
        --out-dir data/processed/features/train_611_temporal/reissue_v1 \
        --report data/reference/model_registry/reissue_v1.json \
        --total-summary data/processed/features/train_611_temporal/total/summary.json

Nao altera registry, bundles, metricas ou mapas historicos. Sem retreino.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from biomass_model.model_registry.reissue import (  # noqa: E402
    reissue_registry_contracts,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Reemissao sidecar de contratos de challengers (sem retreino)",
    )
    parser.add_argument("--registry", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--total-summary", default=None)
    parser.add_argument("--reissued-at", default=None,
                        help="timestamp ISO 8601 (default: agora, UTC)")
    parser.add_argument("--min-support-n", type=int, default=None,
                        help="R-11: limiar minimo de linhas por classe (ex.: 3); default sem limiar (legado v1)")
    parser.add_argument("--version", default="reissue_v1",
                        help="versao do contrato/reissue (ex.: reissue_v2)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    report = reissue_registry_contracts(
        args.registry,
        out_dir=args.out_dir,
        report_path=args.report,
        total_summary=args.total_summary,
        reissued_at=args.reissued_at,
        dry_run=args.dry_run,
        min_support_n=args.min_support_n,
        version=args.version,
    )
    summary = {
        "reissue_version": report["reissue_version"],
        "dry_run": report["dry_run"],
        "models": report["totals"]["models"],
        "dropped_outside_domain": report["totals"]["dropped_outside_domain"],
        "registry_sha256": report["source_registry"]["sha256"],
        "report": args.report,
        "entries": [
            {
                "model_id": m["model_id"],
                "supported_classes": m["supported_classes"],
                "dropped_outside_domain": m["dropped_outside_domain"],
                "contract_sha256": m["contract_sha256"],
            }
            for m in report["models"]
        ],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
