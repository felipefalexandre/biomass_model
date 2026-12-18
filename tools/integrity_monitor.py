"""Passo 52 — monitor read-only de integridade/deriva (D-T72)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT_CODE = Path(__file__).resolve().parents[1]
if str(ROOT_CODE / "src") not in sys.path:
    sys.path.insert(0, str(ROOT_CODE / "src"))

from biomass_model.integrity_monitor import run_integrity_monitor  # noqa: E402

DEFAULT_OUT = Path("data/reference/validation/data_integrity_monitor_v1.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args(argv)
    result = run_integrity_monitor(
        args.root, out_path=args.out, write=not args.check_only,
        date=args.date,
    )
    print(json.dumps({
        "out": result.get("out_path"),
        "out_sha256": result.get("out_sha256"),
        "status": result["status"],
        "status_action": result["status_action"],
        "wrote": result["wrote"],
        "checks": result["checks"],
        "n_divergences": len(result["divergences"]),
        "divergences": result["divergences"][:20],
        "state_fingerprint": result["state_fingerprint"],
    }, indent=2, ensure_ascii=False))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
