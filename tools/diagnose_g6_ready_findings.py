"""Passo 22 — diagnostico read-only dos achados G6 em ready.csv (D-T43).

Le ready.csv legado (7.475 linhas), ready_r04_v2/v3 e seus manifestos;
detalha por linha os 21 achados (10 >600 Mg/ha e 11 classes 25/29/33 fora do
dominio), confirma destino/exclusao em v2/v3 com motivo e grava
``data/reference/validation/g6_ready_table_findings_v1.json``. Nenhuma
tabela e alterada/regravada.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from biomass_model.qa import qa_table_finding_rows
from biomass_model.vegetation_mask import canonical_domain_classes

REF = Path("data/reference/validation")
DEFAULT_OUT = REF / "g6_ready_table_findings_v1.json"
READY = Path("data/processed/feature_store/biome/ready.csv")
READY_V2 = Path("data/processed/feature_store/biome/ready_r04_v2.csv")
READY_V3 = Path("data/processed/feature_store/biome/ready_r04_v3.csv")
MANIFEST_V2 = REF / "ready_r04_v2.manifest.json"
MANIFEST_V3 = REF / "ready_r04_v3.manifest.json"
OWNER = "ciencia/dados"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _excluded_by_id(manifest_path: Path) -> dict[str, str]:
    if not manifest_path.exists():
        return {}
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = (payload.get("target") or {}).get("excluded_woody_fallback") or []
    out: dict[str, str] = {}
    for rec in records:
        if rec.get("id") is not None:
            out[str(rec["id"])] = str(rec.get("reason"))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--date", default="2026-12-18")
    args = parser.parse_args(argv)

    ready = pd.read_csv(READY, low_memory=False)
    v2 = pd.read_csv(READY_V2, low_memory=False)
    v3 = pd.read_csv(READY_V3, low_memory=False)
    excl_v2 = _excluded_by_id(MANIFEST_V2)
    excl_v3 = _excluded_by_id(MANIFEST_V3)
    ids_v2 = set(v2["observation_id"].astype(str))
    ids_v3 = set(v3["observation_id"].astype(str))

    before_hashes = {
        p.as_posix(): _sha256(p)
        for p in (READY, READY_V2, READY_V3, MANIFEST_V2, MANIFEST_V3)
    }

    detail = qa_table_finding_rows(ready, value_col="agb_mg_ha")
    domain = set(int(c) for c in canonical_domain_classes())
    findings = []
    for row in detail["rows"]:
        obs_id = str(row["id"])
        flags = list(row["flags"])
        tickets = []
        if "acima_faixa" in flags:
            tickets.append("G6-TABLE-READY-FAIXA")
        if "fora_dominio" in flags:
            tickets.append("G6-TABLE-READY-DOMINIO")
        findings.append({
            **row,
            "ticket": "+".join(tickets),
            "owner": OWNER,
            "known_legacy_exception": True,
            "in_ready_r04_v2": obs_id in ids_v2,
            "in_ready_r04_v3": obs_id in ids_v3,
            "exclusion_reason_v2": excl_v2.get(obs_id),
            "exclusion_reason_v3": excl_v3.get(obs_id),
        })

    v3_values = pd.to_numeric(v3["agb_mg_ha"], errors="coerce")
    v3_classes = pd.to_numeric(v3["mapbiomas_class"], errors="coerce")
    v3_outside = int((v3_classes.notna() & ~v3_classes.isin(list(domain))).sum())
    v2_values = pd.to_numeric(v2["agb_mg_ha"], errors="coerce")
    finding_ids = {str(r["id"]) for r in findings}
    by_ticket: Counter = Counter()
    for f in findings:
        for ticket in str(f["ticket"]).split("+"):
            by_ticket[ticket] += 1
    by_class = Counter(
        "NaN" if f["class"] is None else str(int(f["class"]))
        for f in findings
    )
    exclusion_counts = Counter(
        str(f.get("exclusion_reason_v3")) for f in findings
    )
    v3_manifest = json.loads(MANIFEST_V3.read_text(encoding="utf-8"))
    plausibility = v3_manifest.get("plausibility", {})
    after_hashes = {
        p.as_posix(): _sha256(p)
        for p in (READY, READY_V2, READY_V3, MANIFEST_V2, MANIFEST_V3)
    }
    report = {
        "schema_version": "g6_ready_table_findings_v1",
        "date": args.date,
        "ticket": "G6/D-T43 (Passo 22)",
        "policy": {
            "legacy_table": "ready.csv permanece intocado",
            "treatment": "excecao conhecida legada com dono ciencia/dados e "
                         "ticket; futuros exports excluem/flagam com motivo",
            "g6_status": "parcial; a excecao conhecida nao fecha G6 por decreto",
        },
        "files": {
            "ready_csv": {
                "path": READY.as_posix(), "sha256": before_hashes[READY.as_posix()],
                "rows": int(len(ready)),
            },
            "ready_r04_v2_csv": {
                "path": READY_V2.as_posix(), "sha256": before_hashes[READY_V2.as_posix()],
                "rows": int(len(v2)),
            },
            "ready_r04_v3_csv": {
                "path": READY_V3.as_posix(), "sha256": before_hashes[READY_V3.as_posix()],
                "rows": int(len(v3)),
            },
            "manifest_v2": {
                "path": MANIFEST_V2.as_posix(), "sha256": before_hashes[MANIFEST_V2.as_posix()],
            },
            "manifest_v3": {
                "path": MANIFEST_V3.as_posix(), "sha256": before_hashes[MANIFEST_V3.as_posix()],
            },
        },
        "summary": {
            "n_findings": int(len(findings)),
            "by_flag": {str(k): int(v) for k, v in detail["by_flag"].items()},
            "by_ticket": {str(k): int(v) for k, v in by_ticket.items()},
            "by_class": {str(k): int(v) for k, v in by_class.items()},
            "legacy_rows": int(len(ready)),
            "v3_rows": int(len(v3)),
            "v3_max_agb_mg_ha": float(v3_values.max()),
            "v3_n_above_600": int((v3_values > 600).sum()),
            "v3_n_outside_domain": v3_outside,
            "v2_n_above_600": int((v2_values > 600).sum()),
            "v2_n_outside_domain": int((
                pd.to_numeric(v2["mapbiomas_class"], errors="coerce")
                .pipe(lambda s: s.notna() & ~s.isin(list(domain)))
            ).sum()),
            "finding_ids_in_v2": int(len(finding_ids & ids_v2)),
            "finding_ids_in_v3": int(len(finding_ids & ids_v3)),
            "all_findings_excluded_with_reason_v3": bool(
                all(f["exclusion_reason_v3"] is not None for f in findings)
                and not (finding_ids & ids_v3)
            ),
            "exclusion_reason_counts_v3": {
                str(k): int(v) for k, v in exclusion_counts.items()
            },
            "v3_plausibility": {
                "min_mg_ha": plausibility.get("min_mg_ha"),
                "max_mg_ha": plausibility.get("max_mg_ha"),
                "n_flagged": plausibility.get("n_flagged"),
                "n": plausibility.get("n"),
            },
            "tables_unchanged": bool(before_hashes == after_hashes),
        },
        "findings": findings,
        "note": "Diagnostico read-only D-T43: 21 achados legados em ready.csv "
                "(10 acima_faixa >600 Mg/ha com mapbiomas_class ausente; 11 "
                "fora_dominio classes 25/29/33) foram excluidos de ready_r04_v2/v3 "
                "por mapbiomas_class_missing/unknown_class; v3 tem 599 linhas, "
                "max 456,21 Mg/ha, 0 >600 e 0 fora do dominio; nenhuma tabela alterada.",
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "n_findings": len(findings),
        "summary": report["summary"],
        "rows": [
            {
                "id": f["id"], "source": f["source"], "year": f["year"],
                "ua": f["ua"], "class": f["class"],
                "value_mg_ha": f["value_mg_ha"], "ticket": f["ticket"],
                "in_v2": f["in_ready_r04_v2"], "in_v3": f["in_ready_r04_v3"],
                "exclusion_reason_v3": f["exclusion_reason_v3"],
            }
            for f in findings
        ],
    }, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
