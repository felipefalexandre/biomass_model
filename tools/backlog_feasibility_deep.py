"""Passo 58 — viabilidade local profunda R-18/R-19 (D-T77, offline)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT_CODE = Path(__file__).resolve().parents[1]
if str(ROOT_CODE / "src") not in sys.path:
    sys.path.insert(0, str(ROOT_CODE / "src"))

from biomass_model.backlog_feasibility_deep import (  # noqa: E402
    build_backlog_feasibility_v2,
    validate_backlog_feasibility_v2,
)

DEFAULT_OUT = Path("data/reference/validation/backlog_feasibility_v2.json")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root)
    out = Path(args.out)
    if not out.is_absolute():
        out = root / out
    if args.verify:
        report = json.loads(out.read_text(encoding="utf-8"))
        issues = validate_backlog_feasibility_v2(report, root)
        print(json.dumps({
            "out": out.as_posix(),
            "sha256": _sha256(out),
            "status": "ok" if not issues else "divergente",
            "n_issues": len(issues),
            "issues": issues,
        }, indent=2, ensure_ascii=False))
        return 0 if not issues else 1
    report = build_backlog_feasibility_v2(root, date=args.date)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "status": report["status"],
        "summary": report["summary"],
        "checks": {
            k: v["status"] for k, v in report["environment_probe"]["checks"].items()
        },
        "source_v1_sha256": report["source_v1"]["sha256"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
