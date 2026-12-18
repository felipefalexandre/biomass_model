"""Passo 51 — gera/valida gate_closure_gaps_v1.json (D-T71, plano read-only)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.gate_gaps import (
    build_gate_closure_gaps,
    validate_gate_closure_gaps,
)

REF = Path("data/reference/validation")
DEFAULT_OUT = REF / "gate_closure_gaps_v1.json"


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
        issues = validate_gate_closure_gaps(report, root)
        print(json.dumps({
            "out": out.as_posix(),
            "sha256": _sha256(out),
            "status": "ok" if not issues else "divergente",
            "n_issues": len(issues),
            "issues": issues,
        }, indent=2, ensure_ascii=False))
        return 0 if not issues else 1
    report = build_gate_closure_gaps(root, date=args.date)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "summary": report["summary"],
        "statuses_applied": report["statuses_applied"],
        "status_changes": report["status_changes"],
        "status": "ok",
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
