"""Passo 56 — drill de rebuild em tmp comparado por SHA-256 (D-T75)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT_CODE = Path(__file__).resolve().parents[1]
if str(ROOT_CODE / "src") not in sys.path:
    sys.path.insert(0, str(ROOT_CODE / "src"))

from biomass_model.rebuild_drill import run_rebuild_drill  # noqa: E402

DEFAULT_OUT = Path("data/reference/validation/rebuild_drill_v1.json")


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--workdir", default=None)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)
    root = Path(args.root)
    out = Path(args.out)
    if not out.is_absolute():
        out = root / out
    try:
        report = run_rebuild_drill(
            root, workdir=args.workdir, report_out=out, date=args.date,
        )
    except ValueError as exc:
        print(json.dumps({"status": "divergent_or_failed", "error": str(exc)},
                         indent=2, ensure_ascii=False))
        return 1
    # report status divergent e escrito e diagnosticado; exit 1 sinaliza drift
    print(json.dumps({
        "out": report["out"],
        "sha256": report["out_sha256"],
        "status": report["status"],
        "summary": report["summary"],
        "preserved": {k: v["unchanged"] for k, v in report["preserved"].items()},
        "versioned_artifacts_unchanged": report["versioned_artifacts_unchanged"],
        "cleanup_done": report["cleanup_done"],
        "artifacts": [
            {"id": a["id"], "status": a["status"],
             "expected_sha256": (a.get("expected_sha256") or "")[:8],
             "rebuilt_sha256": (a.get("rebuilt_sha256") or "")[:8]}
            for a in report["artifacts"]
        ],
    }, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
