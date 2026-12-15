"""Reemissao versionada de contratos de challengers (R-01c-reissue).

A reemissao e *sidecar*: le os bundles registrados, reconstroi o contrato com o
dominio canonico (``VEGETATION_CLASSES``) e as classes efetivamente observadas no
CSV de treino congelado, e grava novos artefatos em um diretorio versionado
(``reissue_v1``). Nenhum bundle original, metrica ou registro e sobrescrito; o
``registry.json`` nao e alterado e o status ``challenger`` e apenas transcrito.

Nao ha retreino, recalibracao nem promocao. O contrato reemitido declara:

- ``domain_classes`` / ``domain_kind`` canonicos (ADR-0038, R-01);
- ``supported_classes`` derivadas do CSV de treino (hash registrado);
- ``domain_source`` e bloco ``reissue`` com hash do bundle/contrato originais;
- semantica legada de ``mb_domain_years`` / ``mb_domain_frac`` (decisao D1).
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import joblib
import pandas as pd

from ..contract import build_contract, contract_digest, contract_supported_classes
from ..support_policy import class_support_detail, support_policy
from ..vegetation_mask import canonical_domain_classes, validate_domain_classes

REISSUE_VERSION = "reissue_v1"
DOMAIN_SOURCE = (
    "biomass_model.vegetation_mask.VEGETATION_CLASSES "
    "(dominio canonico R-01/ADR-0038)"
)
CLASS_COLUMN = "mapbiomas_class"
LEGACY_FEATURE_SEMANTICS = {
    "mb_domain_years": (
        "legado: contagem de anos com MapBiomas em {3,4} (nao usa o dominio "
        "canonico); mantida sem redefinicao por D1"
    ),
    "mb_domain_frac": (
        "legado: fracao de anos com MapBiomas em {3,4}; diverge de "
        "mb_vegetation_frac e nao e mascara de produto (D1)"
    ),
}


def sha256_file(path: str | Path, chunk_size: int = 1 << 20) -> str:
    """SHA-256 de um arquivo, lido em blocos."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def observed_classes(
    csv_path: str | Path,
    *,
    column: str = CLASS_COLUMN,
) -> dict:
    """Classes observadas no CSV congelado, com contagem e linhas sem classe."""
    frame = pd.read_csv(csv_path, usecols=[column])
    values = pd.to_numeric(frame[column], errors="coerce")
    missing = int(values.isna().sum())
    counts = values.dropna().astype(int).value_counts().sort_index()
    return {
        "column": column,
        "rows": int(len(frame)),
        "counts": {int(k): int(v) for k, v in counts.items()},
        "observed": tuple(int(k) for k in counts.index),
        "rows_without_class": missing,
    }


def _feature_names(contract: dict) -> list[str]:
    features = contract.get("features") or []
    names: list[str] = []
    for item in features:
        if isinstance(item, dict):
            name = item.get("name")
        else:
            name = item
        if not name:
            raise ValueError("contrato original com feature sem nome")
        names.append(str(name))
    return names


def reissue_contract(
    contract: dict | None,
    *,
    supported_classes: Iterable[int],
    original_bundle_sha256: str,
    source_csv: str | Path,
    source_csv_sha256: str,
    domain_classes: Iterable[int] | None = None,
    domain_source: str = DOMAIN_SOURCE,
    reissued_at: str | None = None,
    version: str = REISSUE_VERSION,
    support_policy_block: dict | None = None,
) -> dict:
    """Reconstroi o contrato com dominio canonico e suporte observado.

    Preserva ``features``, ``categorical_levels``, ``aoa``, ``support``,
    ``temporal_window`` e ``prediction_clip`` do contrato original; adiciona
    ``domain_source``, ``feature_semantics`` e o bloco ``reissue``.
    """
    contract = contract or {}
    domain = (validate_domain_classes(domain_classes, context="reissue.domain_classes")
              if domain_classes is not None else canonical_domain_classes())
    supported = validate_domain_classes(
        supported_classes, context="reissue.supported_classes", allow_empty=True,
    )
    if supported and not set(supported) <= set(domain):
        raise ValueError("reissue: supported_classes contém classes fora do domínio")

    reissued = build_contract(
        _feature_names(contract),
        categorical_levels=contract.get("categorical_levels") or {},
        aoa=contract.get("aoa"),
        domain_classes=domain,
        prediction_clip=tuple(contract.get("prediction_clip") or (0.0, 600.0)),
        support=contract.get("support") or "not_recorded",
        temporal_window=contract.get("temporal_window") or "observation_year",
        supported_classes=supported,
    )
    reissued["domain_source"] = domain_source
    reissued["feature_semantics"] = dict(LEGACY_FEATURE_SEMANTICS)
    if support_policy_block is not None:
        reissued["support_policy"] = support_policy_block
    reissued["reissue"] = {
        "version": version,
        "reissued_at": reissued_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "original_contract_sha256": contract_digest(contract),
        "original_bundle_sha256": original_bundle_sha256,
        "source_csv": str(Path(source_csv)),
        "source_csv_sha256": source_csv_sha256,
        "retrained": False,
        "promoted": False,
        "notes": (
            "contrato/metadados reemitidos; modelo nao foi retreinado nem "
            "recalibrado; status permanece challenger"
        ),
    }
    return reissued


def reissue_bundle(
    bundle_path: str | Path,
    *,
    out_dir: str | Path,
    contract_path: str | Path | None = None,
    source_csv: str | Path | None = None,
    domain_classes: Iterable[int] | None = None,
    reissued_at: str | None = None,
    model_id: str | None = None,
    dry_run: bool = False,
    min_support_n: int | None = None,
    version: str = REISSUE_VERSION,
) -> dict:
    """Reemite um bundle em ``out_dir`` sem tocar no original.

    Retorna o descritor do modelo para o relatorio consolidado.
    """
    bundle_path = Path(bundle_path)
    out_dir = Path(out_dir)
    model_id = model_id or bundle_path.stem
    if out_dir.resolve() == bundle_path.parent.resolve():
        raise ValueError(
            "reissue: out_dir nao pode ser o diretorio do bundle original "
            "(evita sobrescrita)"
        )

    original_sha256 = sha256_file(bundle_path)
    bundle = joblib.load(bundle_path)
    if not isinstance(bundle, dict) or "contract" not in bundle:
        raise ValueError(f"bundle sem contrato: {bundle_path}")

    csv_path = Path(source_csv or (bundle.get("metadata") or {}).get("csv") or "")
    if not csv_path or not csv_path.exists():
        raise FileNotFoundError(
            f"CSV de treino ausente/invalido para {model_id}: {csv_path!r}"
        )
    csv_sha256 = sha256_file(csv_path)
    classes = observed_classes(csv_path)
    domain = tuple(validate_domain_classes(
        domain_classes if domain_classes is not None else canonical_domain_classes(),
        context="reissue.domain_classes",
    ))

    outside = sorted(set(classes["observed"]) - set(domain))
    dropped = int(sum(classes["counts"][cls] for cls in outside))
    supported = tuple(cls for cls in classes["observed"] if cls in domain)
    policy_block = None
    support_detail = None
    if min_support_n is not None:
        support_detail = class_support_detail(
            classes["counts"], min_n=int(min_support_n), domain_classes=domain,
        )
        supported = tuple(support_detail["supported"])
        policy_block = {
            **support_policy(int(min_support_n)),
            "class_support_detail": support_detail,
        }

    contract = reissue_contract(
        bundle["contract"],
        supported_classes=supported,
        original_bundle_sha256=original_sha256,
        source_csv=csv_path,
        source_csv_sha256=csv_sha256,
        domain_classes=domain,
        reissued_at=reissued_at,
        version=version,
        support_policy_block=policy_block,
    )
    if contract_supported_classes(contract, domain) != supported:
        raise ValueError(f"reissue: suporte inconsistente para {model_id}")

    bundle_out = out_dir / f"{model_id}.joblib"
    contract_out = out_dir / f"{model_id}.contract.json"
    if not dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        new_bundle = dict(bundle)
        new_bundle["contract"] = contract
        metadata = dict(bundle.get("metadata") or {})
        metadata["reissue"] = dict(contract["reissue"])
        metadata["reissue"]["original_bundle"] = str(bundle_path)
        metadata["reissue"]["contract_sha256"] = contract_digest(contract)
        metadata["reissue"]["dropped_outside_domain"] = dropped
        metadata["dropped_outside_domain"] = dropped
        new_bundle["metadata"] = metadata
        joblib.dump(new_bundle, bundle_out)
        contract_out.write_text(
            json.dumps(contract, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )

    return {
        "model_id": model_id,
        "status": "challenger",
        "retrained": False,
        "promoted": False,
        "dry_run": bool(dry_run),
        "domain_classes": list(domain),
        "domain_kind": contract["domain_kind"],
        "domain_source": contract["domain_source"],
        "supported_classes": list(supported),
        "support_policy": policy_block,
        "class_support_detail": support_detail,
        "class_counts": classes["counts"],
        "rows_without_class": classes["rows_without_class"],
        "csv_rows": classes["rows"],
        "dropped_outside_domain": dropped,
        "dropped_outside_domain_classes": outside,
        "original_bundle": {
            "path": str(bundle_path),
            "sha256": original_sha256,
        },
        "reissued_bundle": {
            "path": str(bundle_out),
            "sha256": None if dry_run else sha256_file(bundle_out),
        },
        "contract_file": {
            "path": str(contract_out),
            "sha256": None if dry_run else sha256_file(contract_out),
        },
        "contract_sha256": contract_digest(contract),
        "original_contract_sha256": contract["reissue"]["original_contract_sha256"],
        "source_csv": {"path": str(csv_path), "sha256": csv_sha256},
        "limitations": [
            "sem retreino: o modelo e os hiperparametros sao os originais",
            "dropped_outside_domain=0 reflete o filtro de vegetacao aplicado "
            "antes do treino, nao prova de compatibilidade treino<->mapa",
        ],
    }


def _upstream_filter_evidence(total_summary: str | Path | None) -> dict | None:
    if not total_summary:
        return None
    path = Path(total_summary)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    ifn = data.get("ifn") or {}
    maraca = data.get("maraca") or {}
    return {
        "path": str(path),
        "sha256": sha256_file(path),
        "vegetation_filter": data.get("vegetation_filter"),
        "ifn_rows": ifn.get("rows"),
        "ifn_excluded_non_vegetation": ifn.get("excluded_non_vegetation"),
        "ifn_excluded_by_class": ifn.get("excluded_by_class"),
        "maraca_rows": maraca.get("rows"),
        "maraca_excluded_non_vegetation": maraca.get("excluded_non_vegetation"),
    }


def reissue_registry_contracts(
    registry_path: str | Path,
    *,
    out_dir: str | Path,
    report_path: str | Path,
    domain_classes: Iterable[int] | None = None,
    reissued_at: str | None = None,
    total_summary: str | Path | None = None,
    dry_run: bool = False,
    min_support_n: int | None = None,
    version: str = REISSUE_VERSION,
) -> dict:
    """Reemite todos os challengers do registro e grava o relatorio.

    O registro e apenas lido (hash registrado no relatorio). Modelos em outro
    status sao recusados: esta funcao existe para challengers.
    """
    registry_path = Path(registry_path)
    registry_sha256 = sha256_file(registry_path)
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    models = registry.get("models") or []
    if not models:
        raise ValueError("registry vazio: nada a reemitir")
    not_challenger = [m.get("model_id") for m in models if m.get("status") != "challenger"]
    if not_challenger:
        raise ValueError(
            "reissue: apenas challengers podem ser reemitidos; status inesperado "
            f"para {not_challenger}"
        )

    domain = tuple(validate_domain_classes(
        domain_classes if domain_classes is not None else canonical_domain_classes(),
        context="reissue.domain_classes",
    ))
    reissued_at = reissued_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    entries: list[dict] = []
    if not dry_run:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
    for model in models:
        entries.append(reissue_bundle(
            model["model_path"],
            out_dir=out_dir,
            domain_classes=domain,
            reissued_at=reissued_at,
            model_id=model["model_id"],
            dry_run=dry_run,
            min_support_n=min_support_n,
            version=version,
        ))

    report = {
        "reissue_version": version,
        "support_policy": (support_policy(int(min_support_n))
                           if min_support_n is not None else None),
        "generated_at": reissued_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dry_run": bool(dry_run),
        "source_registry": {
            "path": str(registry_path),
            "sha256": registry_sha256,
            "n_models": len(models),
            "statuses": sorted({m.get("status") for m in models}),
        },
        "domain": {
            "source": DOMAIN_SOURCE,
            "domain_classes": list(domain),
            "domain_kind": "canonical",
            "n_classes": len(domain),
        },
        "conventions": {
            "supported_classes": (
                "classes observadas no CSV de treino congelado; origem unica "
                "para R-05/R-11 (D3)"
            ),
            "supported_classes_rule": {
                "origin": "coluna mapbiomas_class do CSV congelado do modelo "
                          "(metadata.csv / metrics.csv), hash source_csv_sha256",
                "filter": "apenas classes dentro do dominio canonico; classes fora "
                          "do dominio sao contadas em dropped_outside_domain e nao "
                          "entram em supported_classes",
                "threshold": (
                    "sem limiar minimo: toda classe com >=1 linha no CSV "
                    "entra em supported_classes; n por classe em class_counts "
                    "(metrica por classe com n<3 e assunto de R-22/R-11)"
                    if min_support_n is None else
                    f"min_n={int(min_support_n)} linhas por classe no CSV "
                    f"({support_policy(int(min_support_n))['version']}); "
                    "classes abaixo do limiar ou ausentes ficam sem suporte "
                    "(sem_calculo no Produto C)"
                ),
                "absence": "contrato legado sem supported_classes => None; Produto C "
                           "e mrv-check tratam suporte como desconhecido e nao assumem "
                           "suporte (sem calculo por classe so com lista declarada)",
            },
            "contract_precedence": (
                "contrato embutido no bundle e o padrao; sidecar explicito ou "
                "adjacente (<modelo>.contract.json) so prevalece se identico ao "
                "embutido; divergencia levanta ValueError (fail-closed)"
            ),
            "dropped_outside_domain": (
                "linhas do CSV com mapbiomas_class fora do dominio canonico; "
                "0 aqui reflete o filtro de vegetacao previo, nao compatibilidade "
                "treino<->mapa"
            ),
            "status": "challenger preservado; nenhum retreino/promocao; registry nao alterado",
            "legacy_feature_semantics": dict(LEGACY_FEATURE_SEMANTICS),
        },
        "upstream_vegetation_filter": _upstream_filter_evidence(total_summary),
        "models": entries,
        "totals": {
            "models": len(entries),
            "retrained": 0,
            "promoted": 0,
            "champions": 0,
            "dropped_outside_domain": int(
                sum(e["dropped_outside_domain"] for e in entries)
            ),
        },
    }
    if not dry_run:
        report_path = Path(report_path)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
    return report


__all__ = [
    "DOMAIN_SOURCE",
    "LEGACY_FEATURE_SEMANTICS",
    "REISSUE_VERSION",
    "contract_digest",
    "observed_classes",
    "reissue_bundle",
    "reissue_contract",
    "reissue_registry_contracts",
    "sha256_file",
]
