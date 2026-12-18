"""Passo 32 — gera backlog_feasibility_v1.json (D-T54, read-only)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.backlog_feasibility import (
    assess_backlog_feasibility,
    probe_environment_readonly,
)

REF = Path("data/reference/validation")
DEFAULT_OUT = REF / "backlog_feasibility_v1.json"
G2_ACCEPTANCE = REF / "g2_acceptance_current_v1.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)
    g2 = json.loads(G2_ACCEPTANCE.read_text(encoding="utf-8"))
    g2_closed = bool(g2.get("g2_closed"))
    probe = probe_environment_readonly()
    report = assess_backlog_feasibility(
        probe=probe, g2_closed=g2_closed, owner_decision_registered=False,
        date=args.date,
    )
    report["inputs"] = {
        G2_ACCEPTANCE.as_posix(): {
            "sha256": _sha256(G2_ACCEPTANCE),
            "bytes": int(G2_ACCEPTANCE.stat().st_size),
            "g2_closed": g2_closed,
            "status": g2.get("status"),
        }
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "status": report["status"],
        "summary": report["summary"],
        "environment_probe": report["environment_probe"],
        "dependencies": report["dependencies"],
        "items": {
            k: {"status": v["status"], "viability": v["viability"],
                "pilot_allowed": v["pilot_allowed"]}
            for k, v in report["items"].items()
        },
        "pilot_gates": report["pilot_plan"]["gates"],
        "no_external_data_downloaded": report["no_external_data_downloaded"],
        "no_training_executed": report["no_training_executed"],
        "registry_changed": report["registry_changed"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
