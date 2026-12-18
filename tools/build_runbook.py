"""Passo 38 — gera/verifica operational_runbook_v1.json (D-T60)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.runbook import build_operational_runbook, verify_runbook

REF = Path("data/reference/validation")
DEFAULT_OUT = REF / "operational_runbook_v1.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=None)
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--version", type=int, choices=(1, 2), default=2)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--runbook", default=None)
    args = parser.parse_args(argv)
    version = int(args.version)
    default_out = REF / f"operational_runbook_v{version}.json"
    if args.verify:
        if args.runbook:
            path = Path(args.runbook)
        else:
            candidates = sorted(
                REF.glob("operational_runbook_v*.json"),
                key=lambda p: int(p.stem.rsplit("_v", 1)[1])
                if p.stem.rsplit("_v", 1)[1].isdigit() else 0,
            )
            path = candidates[-1] if candidates else default_out
        payload = json.loads(path.read_text(encoding="utf-8"))
        issues = verify_runbook(payload, Path("."))
        print(json.dumps({
            "runbook": path.as_posix(), "sha256": _sha256(path),
            "schema_version": payload.get("schema_version"),
            "status": "ok" if not issues else "divergente",
            "n_issues": len(issues), "issues": issues,
            "n_key_artifacts": len(payload.get("key_artifacts", [])),
        }, indent=2, ensure_ascii=False))
        return 0 if not issues else 1
    runbook = build_operational_runbook(Path("."), date=args.date, version=version)
    out = Path(args.out) if args.out else default_out
    out.write_text(json.dumps(runbook, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "schema_version": runbook.get("schema_version"),
        "n_key_artifacts": len(runbook["key_artifacts"]),
        "state_gates": runbook["state"]["gates"],
        "status": "ok",
        "rules": runbook["prohibitions"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
