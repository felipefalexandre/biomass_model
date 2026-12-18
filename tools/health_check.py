"""Passo 59 — health check operacional unico (D-T78)."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT_CODE = Path(__file__).resolve().parents[1]
if str(ROOT_CODE / "src") not in sys.path:
    sys.path.insert(0, str(ROOT_CODE / "src"))

from biomass_model.health_check import run_health_check  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--out", default=None)
    parser.add_argument("--date", default="2026-12-18")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args(argv)
    started = time.monotonic()
    result = run_health_check(
        args.root, full=bool(args.full), date=args.date,
        out_path=args.out, write=not args.check_only,
    )
    elapsed = round(time.monotonic() - started, 3)
    print(json.dumps({
        "out": result.get("out_path"),
        "out_sha256": result.get("out_sha256"),
        "status": result["status"],
        "status_action": result["status_action"],
        "wrote": result["wrote"],
        "full": result["full"],
        "elapsed_seconds": elapsed,
        "n_checks": result["n_checks"],
        "failed_checks": result["failed_checks"],
        "checks": [
            {"name": c["name"], "status": c.get("status")}
            for c in result["checks"]
        ],
        "state_fingerprint": result["state_fingerprint"],
    }, indent=2, ensure_ascii=False))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
