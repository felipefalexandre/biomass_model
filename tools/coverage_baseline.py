"""Passo 57 — baseline de cobertura e guarda de regressao (D-T76)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT_CODE = Path(__file__).resolve().parents[1]
if str(ROOT_CODE / "src") not in sys.path:
    sys.path.insert(0, str(ROOT_CODE / "src"))

from biomass_model.coverage_baseline import (  # noqa: E402
    COVERAGE_PATH,
    build_coverage_baseline,
    check_coverage_regression,
    measure_coverage,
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
    parser.add_argument("--out", default=COVERAGE_PATH)
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root)
    out = Path(args.out)
    if not out.is_absolute():
        out = root / out
    if args.verify:
        baseline = json.loads(out.read_text(encoding="utf-8"))
        current = measure_coverage(root)
        issues = check_coverage_regression(current, baseline)
        print(json.dumps({
            "out": out.as_posix(),
            "sha256": _sha256(out),
            "status": "ok" if not issues else "divergente",
            "coverage_status": baseline.get("coverage_status"),
            "n_issues": len(issues),
            "issues": issues,
        }, indent=2, ensure_ascii=False))
        return 0 if not issues else 1
    report = build_coverage_baseline(root, date=args.date)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "coverage_status": report["coverage_status"],
        "backend": report["backend"],
        "overall": report["overall"],
        "critical": {
            k: {
                "coverage_pct": v["coverage_pct"],
                "n_tests_referencing": v["fallback"]["n_tests_referencing"],
                "n_modules": v["fallback"]["n_modules"],
            }
            for k, v in report["critical_modules"].items()
        },
        "status": "ok",
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
