"""Passo 60 — gera/valida mapa de snapshots historicos do indice mestre (D-T79)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT_CODE = Path(__file__).resolve().parents[1]
if str(ROOT_CODE / "src") not in sys.path:
    sys.path.insert(0, str(ROOT_CODE / "src"))

from biomass_model.master_snapshots import (  # noqa: E402
    SNAPSHOT_PATHS,
    build_master_snapshots,
    check_traceability_coverage,
    validate_master_snapshots,
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--version", type=int, choices=(1, 2), default=1)
    parser.add_argument("--out", default=None)
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--check-coverage", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root)
    default_out = SNAPSHOT_PATHS[int(args.version)]
    out = Path(args.out) if args.out else Path(default_out)
    if not out.is_absolute():
        out = root / out
    if args.verify:
        report = json.loads(out.read_text(encoding="utf-8"))
        issues = validate_master_snapshots(report, root)
        coverage_issues = check_traceability_coverage(root) if args.check_coverage else []
        print(json.dumps({
            "out": out.as_posix(),
            "sha256": _sha256(out),
            "status": "ok" if not issues and not coverage_issues else "divergente",
            "n_issues": len(issues) + len(coverage_issues),
            "issues": issues + coverage_issues,
            "current": report.get("current"),
        }, indent=2, ensure_ascii=False))
        return 0 if not issues and not coverage_issues else 1
    report = build_master_snapshots(
        root, snapshot_version=int(args.version), date=args.date,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "schema_version": report["schema_version"],
        "current": report["current"],
        "snapshots": [
            {"version": s["version"], "status": s["status"],
             "sha256": s["sha256"][:8]}
            for s in report["snapshots"]
        ],
        "status": "ok",
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
