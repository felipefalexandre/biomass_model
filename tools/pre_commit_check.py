"""Passo 49 — hook local opcional de pre-commit (D-T69, fail-closed)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_CODE = Path(__file__).resolve().parents[1]
if str(ROOT_CODE / "src") not in sys.path:
    sys.path.insert(0, str(ROOT_CODE / "src"))

from biomass_model.pre_commit_hook import (  # noqa: E402
    install_git_hook,
    run_pre_commit_checks,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--direct-only", action="store_true")
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args(argv)
    if args.install:
        result = install_git_hook(args.root)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if result["status"] == "installed":
            return 0
        if result["status"] == "exists_not_overwritten":
            return 2
        return 1
    result = run_pre_commit_checks(args.root, direct_only=args.direct_only)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
