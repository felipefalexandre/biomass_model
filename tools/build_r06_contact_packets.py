"""Passo 22 — pacotes de contato por fonte R-06 (D-T45, dry-run).

Le ``data/reference/validation/r06_block_ledger_v2.json`` e gera
``r06_contact_packets_v1.json`` com um pacote pronto por bloco (10 fontes):
checklist CEOS pre-preenchido, campos exigidos/faltantes, dono, prazo,
template de pedido e comando de ingestao quando os dados chegarem. Nao simula
resposta/acesso e nao afirma dado adquirido; o ledger nao e alterado.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.validation.r06_intake import build_contact_packets

REF = Path("data/reference/validation")
DEFAULT_LEDGER = REF / "r06_block_ledger_v2.json"
DEFAULT_OUT = REF / "r06_contact_packets_v2.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)
    payload = build_contact_packets(args.ledger, date=args.date)
    out = Path(args.out)
    if out.name == "r06_contact_packets_v1.json":
        raise SystemExit("nunca sobrescrever r06_contact_packets_v1.json (496488dc…)")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "n_sources": payload["n_sources"],
        "n_packets": payload["n_packets"],
        "source_ids": payload["source_ids"],
        "source_ledger": payload["source_ledger"],
        "data_acquired_claimed": payload["data_acquired_claimed"],
        "blocked_status": payload["blocked_status"],
        "packets": [
            {
                "source_id": p["source_id"],
                "owner": p["owner"],
                "deadline": p["deadline"],
                "n_required_fields": len(p["required_fields"]),
                "n_missing_fields": len(p["missing_fields"]),
                "status": p["status"],
                "data_acquired": p["data_acquired"],
                "ingestion_command": p["ingestion_command"],
            }
            for p in payload["packets"]
        ],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
