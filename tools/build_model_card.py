"""Passo 19 — gerador de model cards experimentais (model_card_v1, D-T32).

Gera cards versionados em data/reference/validation/:
- model_card_produto_c_paragominas_2018_v1.json
- model_card_produto_c_paragominas_2018_v2.json
- model_card_reissue_v2.json (conjunto canônico de bundles/challengers)

Nao altera artefatos/registry/mapas; nao promove; status experimental/not_MRV.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from biomass_model.model_card import (
    MODEL_CARD_SCHEMA_VERSION,
    validate_model_card,
)

REF = Path("data/reference/validation")
REG = Path("data/reference/model_registry")
BASE_COMMIT = "9cb8d11"
CREATED_DATE = "2026-12-17"

SHARED_LIMITATIONS: list[dict[str, str]] = [
    {"ticket": "F1", "description": "cat_fitofisionomia_group_* treino IBGE x mapa "
     "MapBiomas divergente (ecotone/forest/savanna/unknown); by_fitofisionomia usa "
     "camada IBGE raster; nao e preditor (R-12/D-T26)"},
    {"ticket": "F2", "description": "6 bundles Landsat sem ls_* no caminho de mapa "
     "(historico); R-20 implementou extrator com paridade, mas bundles nao foram "
     "retreinados/promovidos"},
    {"ticket": "F3", "description": "history_start legado 2004 quebrava paridade; "
     "R-21 alinhou default a 2007 e registra janela no contrato (historico)"},
    {"ticket": "F4", "description": "by_class omitia n<3 no historico; R-22 passou a "
     "reportar todas as classes com n explicito/status"},
    {"ticket": "D-T8", "description": "alvo lenhoso historico em ready.csv/features_ready.csv "
     "nao e usado em treino novo; bundles canonicos/Produto C usam agb_target_v1 total"},
    {"ticket": "D-T17", "description": "cobertura IC90 0,333 em Maraca/biomassa alta "
     "(n=9) bloqueia G3; nenhum IC de produto deve ser apresentado como calibrado em "
     "biomassa alta ate correcao validada em sitios independentes"},
    {"ticket": "D-T25", "description": "G2 draft (g2_closed=false): 0/30 parcelas "
     "independentes pos-2017 elegiveis em Amazonia e Cerrado; condicionais pre-2017 "
     "54/27 nao contam; I22/I20 sem coordenadas; G2 final exige criterion_temporal "
     "avaliado (map_year!=None)"},
    {"ticket": "R-24/D-T24", "description": "IBGE 1:250.000 v2026 e mapa estatico "
     "generalizado por mapa-template; nao tem atribuicao anual; v1 usa substituto "
     "nomeado mapbiomas_groups_temporary_v1 (NAO e IBGE) e v2 usa raster IBGE real "
     "(fitofisionomia_source=ibge_raster, by_fitofisionomia_status=ok)"},
    {"ticket": "R-12/D-T26", "description": "fitofisionomia como preditor avaliada e "
     "mantida bloqueada (fitofisionomia_paired_v1.json: width_worse); "
     "cat_fitofisionomia_* bloqueado para retreino ate F1 ser resolvido"},
    {"ticket": "D-T26", "description": "fitofisionomia IBGE permanece camada de "
     "estratificacao/avaliacao/reporte, nao preditor; nenhum preditor novo liberado"},
    {"ticket": "R-13", "description": "validacao de campo/estoque do Produto C em "
     "sitios independentes pendente (0 sitios no poligono vs >=30 do projeto; D-T30)"},
    {"ticket": "R-09", "description": "aceite 85-95% de cobertura IC90 em sitios "
     "independentes pendente; OOF interno ~0,90 nao e aceite independente (D-T30/D-T27)"},
    {"ticket": "D-T7", "description": "retreino adiado; nenhum aceite "
     "d_t7_acceptance_v1 assinado; nenhum champion/promocao (registry 11 challengers)"},
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _image_resolution(map_path: str | None) -> float:
    if map_path:
        try:
            import rasterio

            p = Path(map_path)
            if p.exists():
                with rasterio.open(p) as ds:
                    return float(abs(ds.transform.a))
        except Exception:  # noqa: BLE001
            pass
    return 30.0


def _bundle_and_contract(reissue: dict[str, Any], model_id: str) -> tuple[dict, dict]:
    for entry in reissue.get("models", []):
        if entry.get("model_id") == model_id:
            return entry.get("reissued_bundle") or {}, entry.get("contract_file") or {}
    raise KeyError(f"model_id {model_id} ausente em reissue_v2.json")


def _product_card(version_key: str, product_path: Path) -> dict[str, Any]:
    product = json.loads(product_path.read_text(encoding="utf-8"))
    meta = product.get("product_meta", {})
    version = str(meta.get("version") or product_path.stem)
    reissue = json.loads((REG / "reissue_v2.json").read_text(encoding="utf-8"))
    contract_rel = (meta.get("contract") or {}).get("path", "")
    contract_name = Path(contract_rel).name
    model_id = contract_name.replace(".contract.json", "")
    bundle_info, contract_info = _bundle_and_contract(reissue, model_id)
    hashes: dict[str, str] = {
        "map": (meta.get("map") or {}).get("sha256"),
        "polygon": (meta.get("polygon") or {}).get("sha256"),
        "contract": (meta.get("contract") or {}).get("sha256"),
        "contract_digest": (meta.get("contract") or {}).get("contract_digest"),
        "bundle": bundle_info.get("sha256") or contract_info.get("sha256"),
        "product_report": _sha256(product_path),
        "registry": _sha256(REG / "registry.json"),
        "reissue_v2_report": _sha256(REG / "reissue_v2.json"),
    }
    if version_key == "v2":
        ibge = product.get("fitofisionomia_ibge") or {}
        if isinstance(ibge.get("raster"), dict) and ibge["raster"].get("sha256"):
            hashes["fitofisionomia_ibge_raster"] = ibge["raster"]["sha256"]
        if isinstance(ibge.get("codes"), dict) and ibge["codes"].get("sha256"):
            hashes["fitofisionomia_ibge_codes"] = ibge["codes"]["sha256"]
        if isinstance(ibge.get("vector"), dict) and ibge["vector"].get("sha256"):
            hashes["fitofisionomia_ibge_vector"] = ibge["vector"]["sha256"]
    hashes = {k: str(v) for k, v in hashes.items() if v}
    grid = {
        "resolution_m": _image_resolution((meta.get("map") or {}).get("path")),
        "crs": str(product.get("raster_crs") or "EPSG:32722"),
        "year": int(product.get("year") or 2018),
        "source": str((meta.get("map") or {}).get("path") or "unknown"),
    }
    changelog = [
        {
            "date": "2026-12-15" if version_key == "v1" else "2026-12-16",
            "commit": "42b3666" if version_key == "v1" else "2ba82fc",
            "change": (
                "Produto C experimental Paragominas 2018 v1 (substituto nomeado "
                "mapbiomas_groups_temporary_v1; experimental sem champion)"
                if version_key == "v1" else
                "Produto C experimental Paragominas 2018 v2 (IBGE 1:250k v2026 "
                "legenda_2 rasterizado; fitofisionomia_source=ibge_raster; "
                "experimental sem champion)"
            ),
        },
        {
            "date": CREATED_DATE,
            "commit": BASE_COMMIT,
            "change": "model_card_v1 gerado/validado (docs/145); artefato historico "
                      "nao alterado; sem retreino/promocao",
        },
    ]
    card = {
        "schema_version": MODEL_CARD_SCHEMA_VERSION,
        "card_id": f"model_card_{version}",
        "artifact_type": "product_c",
        "artifact_version": version,
        "created_date": CREATED_DATE,
        "base_commit": BASE_COMMIT,
        "status": {
            "experimental": True,
            "champion": bool(meta.get("champion", False)),
            "mrv_ready": False,
            "mrv_status": "not_MRV",
            "model_status": str(meta.get("model_status", "experimental_sem_champion")),
        },
        "domain": {
            "source": "biomass_model.vegetation_mask.VEGETATION_CLASSES (dominio canonico R-01/ADR-0038)",
            "domain_kind": str(product.get("domain_kind")),
            "domain_classes": list(product.get("domain_classes") or []),
            "supported_classes": list(product.get("supported_classes") or []),
            "support_policy": {
                "version": "support_min_n_v1",
                "min_support_n": 3,
                "source": "data/reference/model_registry/reissue_v2.json",
            },
        },
        "target": {
            "version": "agb_target_v1",
            "definition": "total_v1",
            "woody_fallback_excluded": True,
            "unit": "Mg/ha",
            "column": "agb_total_mg_ha",
        },
        "grid": grid,
        "hashes": hashes,
        "product_features": {
            "fitofisionomia_source": product.get("fitofisionomia_source"),
            "by_fitofisionomia_status": product.get("by_fitofisionomia_status"),
            "fitofisionomia_substitute": product.get("fitofisionomia_substitute"),
            "fitofisionomia_substitute_version": product.get("fitofisionomia_substitute_version"),
            "experimental": bool(meta.get("experimental", True)),
            "champion": bool(meta.get("champion", False)),
            "year": product.get("year"),
            "raster_crs": product.get("raster_crs"),
        },
        "gates_assessment": {
            "G0": "partial_experimental_model_card_only_not_complete_for_MRV",
            "G2": "open_g2_draft_no_final_validation_D-T25",
            "G3": "blocked_D-T17_high_biomass_IC_not_calibrated",
            "G4": "partial_IBGE_raster_stratification_named_substitute_fallback",
            "G6": "partial_QA_warn",
            "G7": "experimental_changelog_present",
        },
        "limitations": SHARED_LIMITATIONS,
        "changelog": changelog,
    }
    return card


def _bundle_set_card() -> dict[str, Any]:
    reissue = json.loads((REG / "reissue_v2.json").read_text(encoding="utf-8"))
    registry = json.loads((REG / "registry.json").read_text(encoding="utf-8"))
    models = reissue.get("models", [])
    if not models:
        raise SystemExit("reissue_v2.json sem models")
    supported_by_model = {
        str(m["model_id"]): list(m.get("supported_classes") or [])
        for m in models
    }
    hashes: dict[str, str] = {
        "registry": _sha256(REG / "registry.json"),
        "reissue_v2_report": _sha256(REG / "reissue_v2.json"),
        "reissue_v1_report": _sha256(REG / "reissue_v1.json"),
        "ready_r04_v3": "29ed02f28a59d45969277b8500f610cb0ab8779f140edc66648ca2abed702460",
        "ready_r04_v3_manifest": "b4ad7a34ea08187a6268e9f9a202b8828ea8aca90c981aaeb0cd06d56ec14154",
    }
    for entry in models:
        model_id = str(entry["model_id"])
        rb = entry.get("reissued_bundle") or {}
        cf = entry.get("contract_file") or {}
        if rb.get("sha256"):
            hashes[f"bundle_{model_id}"] = str(rb["sha256"])
        if cf.get("sha256"):
            hashes[f"contract_file_{model_id}"] = str(cf["sha256"])
        if entry.get("contract_sha256"):
            hashes[f"contract_{model_id}"] = str(entry["contract_sha256"])
    domain_block = reissue.get("domain") or {}
    support_policy = reissue.get("support_policy") or {}
    changelog = [
        {
            "date": "2026-12-15",
            "commit": "eb6cfc8",
            "change": "reissue_v2 contracts/support_min_n_v1: 11 challengers "
                      "reemitidos com dominio canonico e supported_classes (sem "
                      "retreino/promocao)",
        },
        {
            "date": "2026-12-17",
            "commit": BASE_COMMIT,
            "change": "model_card_v1 do conjunto canonico reissue_v2 gerado/validado "
                      "(docs/145); 11 challengers, 0 champion; sem retreino/promocao",
        },
    ]
    card = {
        "schema_version": MODEL_CARD_SCHEMA_VERSION,
        "card_id": "model_card_reissue_v2",
        "artifact_type": "bundle_set",
        "artifact_version": "reissue_v2",
        "created_date": CREATED_DATE,
        "base_commit": BASE_COMMIT,
        "status": {
            "experimental": True,
            "champion": False,
            "mrv_ready": False,
            "mrv_status": "not_MRV",
            "n_models": int(len(models)),
            "statuses": {"challenger": int(len(models))},
            "champions": int(sum(1 for m in registry.get("models", [])
                                 if m.get("status") == "champion")),
        },
        "domain": {
            "source": str(domain_block.get("source") or "VEGETATION_CLASSES"),
            "domain_kind": str(domain_block.get("domain_kind") or "canonical"),
            "domain_classes": list(domain_block.get("domain_classes") or []),
            "supported_classes": sorted({
                int(c) for vals in supported_by_model.values() for c in vals
            }),
            "supported_classes_by_model": supported_by_model,
            "support_policy": {
                "version": str(support_policy.get("version") or "support_min_n_v1"),
                "min_support_n": int(support_policy.get("min_support_n") or 3),
                "rule": str(support_policy.get("rule") or ""),
            },
        },
        "target": {
            "version": "agb_target_v1",
            "definition": "total_v1",
            "woody_fallback_excluded": True,
            "unit": "Mg/ha",
            "column": "agb_total_mg_ha",
            "targets_in_registry": sorted({
                str(m.get("target")) for m in registry.get("models", [])
            }),
        },
        "hashes": hashes,
        "gates_assessment": {
            "G0": "partial_experimental_model_card_only_not_complete_for_MRV",
            "G2": "open_g2_draft_no_final_validation_D-T25",
            "G3": "blocked_D-T17_high_biomass_IC_not_calibrated",
            "G4": "partial_IBGE_raster_stratification_named_substitute_fallback",
            "G6": "partial_QA_warn",
            "G7": "experimental_changelog_present",
        },
        "limitations": SHARED_LIMITATIONS,
        "changelog": changelog,
    }
    return card


def main() -> int:
    REF.mkdir(parents=True, exist_ok=True)
    outputs = {}
    cards = {
        "model_card_produto_c_paragominas_2018_v1.json": _product_card(
            "v1", REF / "produto_c_paragominas_2018_v1.json"
        ),
        "model_card_produto_c_paragominas_2018_v2.json": _product_card(
            "v2", REF / "produto_c_paragominas_2018_v2_ibge_fitofisionomia.json"
        ),
        "model_card_reissue_v2.json": _bundle_set_card(),
    }
    for filename, card in cards.items():
        validation = validate_model_card(card)
        target = REF / filename
        target.write_text(
            json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        outputs[filename] = {
            "path": target.as_posix(),
            "sha256": _sha256(target),
            "bytes": int(target.stat().st_size),
            "validation": validation,
        }
    print(json.dumps(outputs, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
