"""Passo 21 — sweep de QA em tabelas historicas (G6/D-T39, read-only).

Aplica ``qa_predictions`` a ready.csv, features_ready.csv, total/*.csv,
ready_r04_v2/v3 e g2_loso_predictions_v1.csv, sem alterar nenhuma tabela, e
grava ``data/reference/validation/qa_table_sweep_v1.json`` com finitos/faixa/
NoData/duplicatas/temporal/zero x NoData x fora do dominio, anomalias com
flag+reason, SHA-256 por tabela e triagem com dono/ticket por achado.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from biomass_model.qa import qa_table_sweep

REF = Path("data/reference/validation")
DEFAULT_OUT = REF / "qa_table_sweep_v1.json"

_COMMON = dict(
    value_col="agb_mg_ha",
    class_col="mapbiomas_class",
    lo_col=None,
    hi_col=None,
    spatial_cols=("lon", "lat"),
    check_borders=False,
)

TABLE_SPECS = [
    {"label": "ready.csv",
     "path": "data/processed/feature_store/biome/ready.csv", "qa": _COMMON},
    {"label": "features_ready.csv",
     "path": "data/processed/features/features_ready.csv", "qa": _COMMON},
    {"label": "total/ifn_features_total.csv",
     "path": "data/processed/features/train_611_temporal/total/ifn_features_total.csv",
     "qa": _COMMON},
    {"label": "total/maraca_features_total.csv",
     "path": "data/processed/features/train_611_temporal/total/maraca_features_total.csv",
     "qa": _COMMON},
    {"label": "ready_r04_v2.csv",
     "path": "data/processed/feature_store/biome/ready_r04_v2.csv", "qa": _COMMON},
    {"label": "ready_r04_v3.csv",
     "path": "data/processed/feature_store/biome/ready_r04_v3.csv", "qa": _COMMON},
    {"label": "g2_loso_predictions_v1.csv",
     "path": "data/reference/validation/g2_loso_predictions_v1.csv",
     "qa": dict(
         value_col="pred_rf_primary_kept",
         obs_col="observed",
         class_col="mapbiomas_class",
         lo_col=None,
         hi_col=None,
         check_borders=False,
         duplicate_cols=("observation_id",),
     )},
]

KNOWN_FINDINGS = {
    ("ready.csv", "acima_faixa"): {
        "owner": "ciencia/dados",
        "ticket": "G6-TABLE-READY-FAIXA",
        "next_command": "revisar as 10 linhas >600 Mg/ha (R-04/docs/124) e o filtro "
                        "de plausibilidade; nao mascarar; reexecutar "
                        "python tools/qa_table_sweep.py",
    },
    ("ready.csv", "fora_dominio"): {
        "owner": "ciencia/dados",
        "ticket": "G6-TABLE-READY-DOMINIO",
        "next_command": "revisar as 11 linhas com mapbiomas_class 25/29/33 fora do "
                        "dominio canonico em ready.csv (store legado); decidir "
                        "filtro/reingestao D-T13; reexecutar "
                        "python tools/qa_table_sweep.py",
    },
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _build_triage(report: dict) -> dict:
    findings: list[dict] = []
    for item in report.get("items", []):
        base = Path(str(item["path"])).name
        flags = item.get("by_flag", {})
        for flag, count in sorted(flags.items()):
            known = KNOWN_FINDINGS.get((base, flag))
            if known is not None:
                finding = {
                    "table": item["path"],
                    "table_label": item.get("label"),
                    "flag": flag,
                    "n": int(count),
                    "owner": known["owner"],
                    "ticket": known["ticket"],
                    "next_command": known["next_command"],
                    "known_registered": True,
                }
            else:
                ticket = f"G6-TABLE-{base.replace('.', '_').upper()}-{flag.upper()}"
                finding = {
                    "table": item["path"],
                    "table_label": item.get("label"),
                    "flag": flag,
                    "n": int(count),
                    "owner": "QA + ciencia/dados",
                    "ticket": ticket,
                    "next_command": "revisar as linhas flagadas e reexecutar "
                                    "python tools/qa_table_sweep.py; registrar "
                                    "achado antes de qualquer mudanca",
                    "known_registered": False,
                }
            findings.append(finding)
    by_owner: dict[str, int] = {}
    by_ticket: dict[str, int] = {}
    for f in findings:
        by_owner[f["owner"]] = by_owner.get(f["owner"], 0) + 1
        by_ticket[f["ticket"]] = by_ticket.get(f["ticket"], 0) + 1
    return {
        "policy": "D-T39: todo flag de anomalia em tabela recebe dono/ticket e "
                  "proximo comando; achados inesperados nao sao mascarados",
        "n_findings": len(findings),
        "findings": findings,
        "by_owner": by_owner,
        "by_ticket": by_ticket,
        "unexpected_findings": [
            {"table": f["table"], "flag": f["flag"], "ticket": f["ticket"]}
            for f in findings if not f["known_registered"]
        ],
        "all_anomalies_owned": all(f["owner"] and f["ticket"] for f in findings),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--table", action="append", default=None,
                        help="opcional: caminho extra/override de tabela")
    args = parser.parse_args(argv)
    specs = list(TABLE_SPECS)
    if args.table:
        specs = [s for s in specs if s["path"] not in set(args.table)]
        for path in args.table:
            specs.append({"label": Path(path).name, "path": path, "qa": dict(_COMMON)})
    report = qa_table_sweep(specs)
    report["triage"] = _build_triage(report)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "out": out.as_posix(),
        "sha256": _sha256(out),
        "n_tables": report["n_tables"],
        "status": report["status"],
        "by_status": report["by_status"],
        "by_flag": report["by_flag"],
        "by_check_status": report["by_check_status"],
        "by_table": report["by_table"],
        "triage": report["triage"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
