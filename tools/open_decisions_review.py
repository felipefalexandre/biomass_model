"""Passo 45 — gera/valida open_decisions_v1.json (D-T66, read-only)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.open_decisions import (
    build_open_decisions,
    validate_open_decisions,
)

REF = Path("data/reference/validation")
DEFAULT_OUT = REF / "open_decisions_v1.json"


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
        issues = validate_open_decisions(report, root)
        print(json.dumps({
            "out": out.as_posix(),
            "sha256": _sha256(out),
            "status": "ok" if not issues else "divergente",
            "n_issues": len(issues),
            "issues": issues,
        }, indent=2, ensure_ascii=False))
        return 0 if not issues else 1
    report = build_open_decisions(root, date=args.date)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    issues = validate_open_decisions(report, root)
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "bytes": int(out.stat().st_size),
        "n_pending_decisions": report["n_pending_decisions"],
        "n_r_items": report["n_r_items"],
        "n_tickets": report["n_tickets"],
        "n_backlog_items": report["n_backlog_items"],
        "tickets": [t["ticket_id"] for t in report["tickets"]],
        "r_items": [r["id"] for r in report["r_items_without_owner_deadline"]],
        "pending_ids_sample": [p["id"] for p in report["pending_decisions"]][:12],
        "status": "ok" if not issues else "divergente",
        "n_issues": len(issues),
    }, indent=2, ensure_ascii=False))
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
