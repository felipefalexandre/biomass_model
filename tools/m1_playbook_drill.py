"""Passo 50 — drill end-to-end do playbook M1 em fixture/temp (D-T70)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT_CODE = Path(__file__).resolve().parents[1]
if str(ROOT_CODE / "src") not in sys.path:
    sys.path.insert(0, str(ROOT_CODE / "src"))

from biomass_model.m1_playbook_drill import run_m1_playbook_drill  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--workdir", default=None)
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)
    summary = run_m1_playbook_drill(
        args.root, workdir=args.workdir, date=args.date,
    )
    payload = json.dumps(summary, indent=2, ensure_ascii=False, default=str)
    print(payload)
    print(json.dumps({
        "summary_sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
        "persisted_outside_fixture": summary["persisted_outside_fixture"],
    }, ensure_ascii=False))
    return 0 if summary["status"] == "ok_fixture_only" else 1


if __name__ == "__main__":
    raise SystemExit(main())
