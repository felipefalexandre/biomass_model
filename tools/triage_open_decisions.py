"""Passo 48 — gera/valida open_decisions_v2.json (D-T68, triagem documental)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.decision_triage import (
    V1_PATH,
    build_open_decisions_v2,
    validate_open_decisions_v2,
)

REF = Path("data/reference/validation")
DEFAULT_OUT = REF / "open_decisions_v2.json"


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
        issues = validate_open_decisions_v2(report, root)
        print(json.dumps({
            "out": out.as_posix(),
            "sha256": _sha256(out),
            "status": "ok" if not issues else "divergente",
            "n_issues": len(issues),
            "issues": issues,
        }, indent=2, ensure_ascii=False))
        return 0 if not issues else 1
    report = build_open_decisions_v2(root, date=args.date)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    v1 = root / V1_PATH
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "source_v1_sha256": _sha256(v1),
        "counts": report["counts"],
        "closed_count": report["closed_count"],
        "pending_count": report["pending_count"],
        "closed_ids": [c["id"] for c in report["closed_documented"]],
        "d_t17_closed": report["d_t17_closed"],
        "status": "ok",
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
