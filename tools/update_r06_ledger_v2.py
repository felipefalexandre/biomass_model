"""Passo 20 — ledger R-06 v2 após re-tentativa read-only (D-T38).

Lê ``r06_block_ledger_v1.json`` + ``r06_retry_readonly_2026_12_18_v1.json``,
preserva v1 (não sobrescreve) e grava ``r06_block_ledger_v2.json`` com o
resultado da rodada por fonte, hash da checagem e dono/prazos mantidos.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

REF = Path("data/reference/validation")
V1 = REF / "r06_block_ledger_v1.json"
RETRY = REF / "r06_retry_readonly_2026_12_18_v1.json"
OUT = REF / "r06_block_ledger_v2.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    v1 = json.loads(V1.read_text(encoding="utf-8"))
    retry = json.loads(RETRY.read_text(encoding="utf-8"))
    checks_by_source: dict[str, list[dict]] = {}
    for row in retry["checks"]:
        sid = str(row.get("source_id") or "")
        checks_by_source.setdefault(sid, []).append({
            "check": row.get("check"),
            "url": row.get("url") or row.get("path"),
            "http_status": row.get("http_status"),
            "sha256": row.get("sha256"),
            "result": row.get("result"),
        })
    blocks = []
    for block in v1.get("blocks", []):
        sid = str(block.get("source_id"))
        blocks.append({
            **block,
            "last_readonly_retry_2026_12_18": {
                "n_checks": len(checks_by_source.get(sid, [])),
                "checks": checks_by_source.get(sid, []),
                "new_coordinates_or_eligible_data": False,
                "status": "blocked_unchanged",
                "owner": block.get("owner"),
                "deadline": block.get("deadline"),
                "license": block.get("license"),
            },
        })
    payload = {
        "schema_version": "r06_block_ledger_v2",
        "date": "2026-12-18",
        "ticket": "R-06/D-T38 (Passo 20)",
        "previous_version": {"path": V1.as_posix(), "sha256": _sha256(V1)},
        "retry_audit": {"path": RETRY.as_posix(), "sha256": _sha256(RETRY)},
        "readonly_retry_2026_12_18": {
            "access_mode": retry.get("access_mode"),
            "sources_checked": retry.get("sources_checked"),
            "n_checks": retry.get("n_checks"),
            "new_coordinates_or_eligible_data": False,
            "conclusion": retry.get("conclusion"),
        },
        "g2_state": {
            "status": "draft", "g2_closed": False,
            "promotion_eligible": False, "n_eligible": 0,
            "temporal_not_evaluated": True,
            "source_report": {
                "path": (REF / "g2_acceptance_current_v1.json").as_posix(),
                "sha256": _sha256(REF / "g2_acceptance_current_v1.json"),
            },
        },
        "blocks": blocks,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": OUT.as_posix(),
        "sha256": _sha256(OUT),
        "previous_v1_sha256": _sha256(V1),
        "retry_sha256": _sha256(RETRY),
        "n_blocks": len(blocks),
        "new_coordinates_or_eligible_data": False,
        "g2_state": payload["g2_state"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
