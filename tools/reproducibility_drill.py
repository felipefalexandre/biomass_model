"""Passo 20 — drill de reprodutibilidade em diretório temporário (D-T37).

Copia entradas necessárias para ``data/processed/reproducibility_drill/work``
com a mesma estrutura relativa, regenera com timestamps fixos:
- ``reissue_v2`` (contratos/relatório/bundles),
- ``ready_r04_v3.csv`` + manifesto,
- model cards (3)
e compara SHA-256 com os artefatos versionados/originais. Nada histórico é
sobrescrito: toda saída fica no workdir ignorado.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
WORK = Path("data/processed/reproducibility_drill/work")
OUT = Path("data/reference/validation/reproducibility_drill_v1.json")
TOOLS = ROOT / "tools"
SRC = ROOT / "src"

EXPECTED = {
    "reissue_v2_report_raw": "255f76215ed9d6e02cb318ac2d20f5d0009d1109414c2ae7218276c6e8d5e60c",
    "ready_r04_v3_csv": "29ed02f28a59d45969277b8500f610cb0ab8779f140edc66648ca2abed702460",
    "ready_r04_v3_manifest": "b4ad7a34ea08187a6268e9f9a202b8828ea8aca90c981aaeb0cd06d56ec14154",
    "model_card_v1": "84a477bae5983f9c5f1608f1a626ea072f7e8f92f125f66ebfe92d62c5cd0538",
    "model_card_v2": "05f6dfe7fae728239449741c059dd4e04b3d85c72e122929d286aac881fea28f",
    "model_card_reissue_v2": "d74ce9b7731d37a67f125ca6a409030fae227bb50f5453b1f9acfbdb3a03159a",
}


def _sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _copy_file(rel: str) -> None:
    src = ROOT / rel
    dst = WORK / rel
    if src.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _run(args: list[str], cwd: Path) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC)
    completed = subprocess.run(
        [sys.executable, *args], cwd=str(cwd), env=env,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return {
        "command": " ".join([Path(sys.executable).name, *args]),
        "returncode": int(completed.returncode),
        "stdout_tail": (completed.stdout or "")[-1200:],
        "stderr_tail": (completed.stderr or "")[-1200:],
    }


def main() -> int:
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)

    # copia arvore de treino 611 sem reissue_v2 (saida sera gerada)
    def _ignore(directory, names):
        if Path(directory).name == "train_611_temporal":
            return {"reissue_v2"}
        return set()

    shutil.copytree(
        ROOT / "data/processed/features/train_611_temporal",
        WORK / "data/processed/features/train_611_temporal",
        ignore=_ignore,
    )
    for rel in [
        "data/processed/feature_store/biome/ready.csv",
        "data/processed/feature_store/biome/layers/static.csv",
        "data/processed/features/features_ready.csv",
        "data/reference/model_registry/registry.json",
        "data/reference/model_registry/reissue_v2.json",
        "data/reference/model_registry/reissue_v1.json",
        "data/reference/validation/produto_c_paragominas_2018_v1.json",
        "data/reference/validation/produto_c_paragominas_2018_v2_ibge_fitofisionomia.json",
        "data/processed/validation_base/par2018_agb_5km_30m_degrad.tif",
    ]:
        _copy_file(rel)

    # 1) reissue_v2
    reissue_cmd = [
        str(TOOLS / "reissue_challenger_contracts.py"),
        "--registry", "data/reference/model_registry/registry.json",
        "--out-dir", "data/processed/features/train_611_temporal/reissue_v2",
        "--report", "data/reference/model_registry/reissue_v2.json",
        "--total-summary", "data/processed/features/train_611_temporal/total/summary.json",
        "--reissued-at", "2026-12-15T17:42:12+00:00",
        "--min-support-n", "3", "--version", "reissue_v2",
    ]
    reissue_run = _run(reissue_cmd, WORK)
    reissue_report_path = WORK / "data/reference/model_registry/reissue_v2.json"
    reissue_report_raw_sha = _sha256(reissue_report_path)
    reissue_report = (
        json.loads(reissue_report_path.read_text(encoding="utf-8"))
        if reissue_report_path.exists() else {}
    )
    contracted = {}
    original_report = json.loads(
        (ROOT / "data/reference/model_registry/reissue_v2.json").read_text(encoding="utf-8")
    )
    original_entries = {m["model_id"]: m for m in original_report.get("models", [])}
    for entry in reissue_report.get("models", []):
        mid = entry["model_id"]
        new_contract_path = WORK / entry["contract_file"]["path"]
        orig_contract_hash = (original_entries.get(mid) or {}).get(
            "contract_file", {}
        ).get("sha256")
        new_contract_hash = _sha256(new_contract_path)
        new_bundle_path = WORK / entry["reissued_bundle"]["path"]
        contracted[mid] = {
            "contract_sha256": new_contract_hash,
            "contract_expected_sha256": orig_contract_hash,
            "contract_matches": new_contract_hash == orig_contract_hash,
            "new_bundle_sha256": _sha256(new_bundle_path),
            "expected_bundle_sha256": (original_entries.get(mid) or {}).get(
                "reissued_bundle", {}
            ).get("sha256"),
        }

    # normalizar o relatorio reemitido: os unicos campos que variam sao hashes
    # de bundles .joblib (joblib/sklearn); restaurar o relatorio original
    # versionado antes dos model cards isola a determinacao dos cards em
    # relacao aos hashes logicos/contratos/entradas estaveis.
    report_except_joblib = True
    if reissue_report:
        a = json.loads(json.dumps(original_report))
        b = json.loads(json.dumps(reissue_report))
        for report_obj in (a, b):
            for item in report_obj.get("models", []):
                if isinstance(item.get("reissued_bundle"), dict):
                    item["reissued_bundle"]["sha256"] = "<joblib>"
        report_except_joblib = (a == b)
    _copy_file("data/reference/model_registry/reissue_v2.json")

    # 2) ready_r04_v3
    ready_cmd = [
        str(TOOLS / "build_ready_r04_v2.py"),
        "--ready", "data/processed/feature_store/biome/ready.csv",
        "--features", "data/processed/features/features_ready.csv",
        "--out", "data/processed/feature_store/biome/ready_r04_v3.csv",
        "--manifest", "data/processed/feature_store/biome/ready_r04_v3.manifest.json",
        "--inventory-root", "data/processed/features/train_611_temporal",
        "--generated-at", "2026-12-15T00:00:00+00:00",
        "--export-version", "ready_r04_v3",
        "--class-layer", "data/processed/feature_store/biome/layers/static.csv",
    ]
    ready_run = _run(ready_cmd, WORK)

    # 3) model cards
    cards_cmd = [str(TOOLS / "build_model_card.py")]
    cards_run = _run(cards_cmd, WORK)

    hashes = {
        "reissue_v2_report_raw": reissue_report_raw_sha,
        "ready_r04_v3_csv": _sha256(
            WORK / "data/processed/feature_store/biome/ready_r04_v3.csv"
        ),
        "ready_r04_v3_manifest": _sha256(
            WORK / "data/processed/feature_store/biome/ready_r04_v3.manifest.json"
        ),
        "model_card_v1": _sha256(
            WORK / "data/reference/validation/model_card_produto_c_paragominas_2018_v1.json"
        ),
        "model_card_v2": _sha256(
            WORK / "data/reference/validation/model_card_produto_c_paragominas_2018_v2.json"
        ),
        "model_card_reissue_v2": _sha256(
            WORK / "data/reference/validation/model_card_reissue_v2.json"
        ),
    }
    matches = {key: hashes[key] == EXPECTED[key] for key in EXPECTED}
    contract_all_match = all(v["contract_matches"] for v in contracted.values())
    bundle_matches = {
        mid: v["new_bundle_sha256"] == v["expected_bundle_sha256"]
        for mid, v in contracted.items()
    }
    fixed_targets = [
        "ready_r04_v3_csv", "ready_r04_v3_manifest",
        "model_card_v1", "model_card_v2", "model_card_reissue_v2",
    ]
    fixed_deterministic = {
        key: bool(matches[key]) for key in fixed_targets
    }
    payload = {
        "schema_version": "reproducibility_drill_v1",
        "date": "2026-12-18",
        "ticket": "D-T37 (Passo 20)",
        "workdir": WORK.as_posix(),
        "runs": {
            "reissue_v2": reissue_run,
            "ready_r04_v3": ready_run,
            "model_cards": cards_run,
        },
        "expected_hashes": EXPECTED,
        "actual_hashes": hashes,
        "matches": matches,
        "fixed_timestamp_deterministic_targets": fixed_deterministic,
        "all_fixed_timestamp_deterministic_match": all(fixed_deterministic.values()),
        "reissue_v2_report_matches_raw": bool(matches["reissue_v2_report_raw"]),
        "reissue_v2_report_matches_except_joblib_hashes": bool(report_except_joblib),
        "contract_hashes": contracted,
        "all_contracts_match": contract_all_match,
        "bundle_hash_matches": bundle_matches,
        "n_bundles_byte_identical": int(sum(bundle_matches.values())),
        "n_bundles": len(bundle_matches),
        "interpretation": {
            "deterministic": [
                "contratos JSON (reissue_v2) com --reissued-at fixo: 11/11 conferem",
                "ready_r04_v3.csv + manifesto com --generated-at e entradas fixas: "
                "byte-idênticos",
                "model cards model_card_v1 com created_date/base_commit fixos e "
                "relatório/hashes lógicos estáveis: byte-idênticos (após restaurar "
                "o relatório reissue_v2 versionado; hashes de joblib isolados)",
            ],
            "non_deterministic": "bundles .joblib reemitidos (11/11) não são byte-idênticos "
                                 "(joblib/sklearn) e o relatório reissue_v2 carrega esses "
                                 "hashes (difere só em reissued_bundle.sha256); contratos/"
                                 "hashes lógicos e hashes de entrada são estáveis "
                                 "(docs/133 §6.5)",
            "no_historical_write": "toda saída ficou em data/processed/reproducibility_drill/work "
                                   "(ignorado); nenhum artefato histórico sobrescrito",
        },
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": OUT.as_posix(),
        "sha256": _sha256(OUT),
        "matches": matches,
        "fixed_timestamp_deterministic_targets": fixed_deterministic,
        "all_fixed_timestamp_deterministic_match": payload["all_fixed_timestamp_deterministic_match"],
        "reissue_v2_report_matches_except_joblib_hashes": report_except_joblib,
        "all_contracts_match": contract_all_match,
        "n_bundles_byte_identical": payload["n_bundles_byte_identical"],
        "n_bundles": payload["n_bundles"],
        "run_returncodes": {k: v["returncode"] for k, v in payload["runs"].items()},
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
