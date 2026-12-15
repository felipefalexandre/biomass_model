"""Contrato de features entre treino e inferência (tabular e mapa).

Registra, por feature, fonte, unidade, grupo, politica de ausentes; e, no bundle, suporte,
janela temporal, classes de dominio, AOA e clipping. Valida ausencias antes da previsao e
separa NoData de fora do dominio e de extrapolacao.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .vegetation_mask import (
    canonical_domain_classes,
    domain_kind,
    validate_domain_classes,
)

CONTRACT_VERSION = 1
_UNSET = object()

PREFIX_SOURCE = {
    "s2_": "Sentinel-2 L2A",
    "s1_": "Sentinel-1 RTC",
    "ls_": "Landsat C2 L2",
    "era5_": "ERA5-Land",
    "mb_": "MapBiomas Colecao 11",
    "clim_": "MERGE/CPTEC",
}
TERRAIN = {"elev", "slope", "aspect"}
CAT_PREFIX = "cat_"


def _group(name: str) -> str:
    if name in TERRAIN:
        return "terrain"
    if name.startswith(CAT_PREFIX):
        return "categorical"
    for prefix in PREFIX_SOURCE:
        if name.startswith(prefix):
            return prefix.rstrip("_")
    return "other"


def _source(name: str) -> str:
    if name in TERRAIN:
        return "Copernicus DEM GLO-30"
    if name.startswith(CAT_PREFIX):
        return "derivada da categoria"
    for prefix, source in PREFIX_SOURCE.items():
        if name.startswith(prefix):
            return source
    return "desconhecida"


def _unit(name: str) -> str:
    if name.startswith("clim_precip") or name.startswith("clim_dry"):
        return "mm" if "months" not in name else "contagem"
    if name == "elev":
        return "m"
    if name in {"slope", "aspect"}:
        return "graus"
    if name.startswith("mb_"):
        return "contagem/anos"
    if name.startswith(("s2_", "s1_", "ls_")):
        return "reflectancia/indice"
    if name.startswith("era5_"):
        return "variavel climatica"
    return "desconhecida"


def build_contract(
    features,
    *,
    categorical_levels: dict | None = None,
    aoa: dict | None = None,
    domain_classes=_UNSET,
    prediction_clip=(0.0, 600.0),
    support: str = "not_recorded",
    temporal_window: str = "observation_year",
    allow_empty_domain: bool = False,
    supported_classes=None,
) -> dict:
    """Monta o contrato de features para treino/inferência/mapa.

    Por padrão grava o domínio canônico (``VEGETATION_CLASSES``). Overrides
    explícitos não vazios são validados e preservados. Domínio vazio levanta
    ``ValueError`` (fail-closed), salvo override explícito de diagnóstico/
    compatibilidade via ``allow_empty_domain=True``, que grava ``None`` como nos
    contratos legados. ``domain_classes=None`` sem esse override também resolve
    para o domínio canônico, nunca para um contrato sem máscara.
    """
    if domain_classes is _UNSET:
        resolved = canonical_domain_classes()
    elif domain_classes is None:
        resolved = () if allow_empty_domain else canonical_domain_classes()
    else:
        resolved = validate_domain_classes(
            domain_classes, context="build_contract", allow_empty=allow_empty_domain,
        )
    if supported_classes is None:
        supported_resolved = None
    else:
        supported_resolved = validate_domain_classes(
            supported_classes, context="build_contract.supported_classes",
            allow_empty=True,
        )
        if supported_resolved and not set(supported_resolved) <= set(resolved):
            raise ValueError(
                "build_contract: supported_classes contém classes fora do domínio"
            )
    return {
        "version": CONTRACT_VERSION,
        "target_unit": "Mg/ha",
        "support": support,
        "temporal_window": temporal_window,
        "missing_policy": "error_for_missing_columns; nodata_flag_for_nonfinite_rows",
        "prediction_clip": [float(prediction_clip[0]), float(prediction_clip[1])],
        "domain_classes": list(resolved) if resolved else None,
        "domain_kind": domain_kind(resolved),
        "supported_classes": (None if supported_resolved is None
                              else list(supported_resolved)),
        "categorical_levels": categorical_levels or {},
        "features": [
            {
                "name": f, "group": _group(f), "source": _source(f), "unit": _unit(f),
                "missing_policy": "error",
            }
            for f in features
        ],
        "aoa": {
            "threshold": aoa.get("threshold"),
            "quantile": aoa.get("quantile"),
            "n_reference": aoa.get("n_reference"),
        } if aoa else None,
    }


def contract_domain_classes(
    contract: dict | None,
    *,
    for_product: bool = True,
) -> tuple[int, ...]:
    """Extrai e valida o domínio de um contrato.

    No fluxo de produto (``for_product=True``) domínio ausente, ``None``, vazio
    ou inválido levanta ``ValueError`` (fail-closed): o contrato nunca pode
    significar silenciosamente "tudo dentro do domínio". Para diagnóstico ou
    compatibilidade controlada (``for_product=False``), contrato legado sem
    domínio retorna ``()``; quando o domínio está presente ele é sempre validado.
    """
    raw = (contract or {}).get("domain_classes")
    missing = raw is None or (
        isinstance(raw, (list, tuple, set, frozenset)) and len(raw) == 0
    )
    if missing:
        if for_product:
            raise ValueError(
                "contrato sem domain_classes válido; fluxo de produto é fail-closed "
                "(use for_product=False apenas para diagnóstico/compatibilidade)"
            )
        return ()
    return validate_domain_classes(raw, context="contract['domain_classes']")


def contract_domain(
    contract: dict | None,
    *,
    allow_legacy: bool = False,
) -> dict:
    """Resolve o domínio do contrato com status explícito do fluxo.

    Produto (``allow_legacy=False``) rejeita contrato sem domínio válido.
    Apenas diagnóstico/compatibilidade controlada (``allow_legacy=True``) pode
    inspecionar contrato legado sem domínio; nesse caso não há conversão
    silenciosa para o domínio canônico: retorna ``domain_classes=()`` e
    ``domain_kind="legacy_missing"``. Contrato com domínio presente é sempre
    validado, e ``domain_kind`` distingue ``canonical`` de ``reduced``.
    """
    try:
        domain = contract_domain_classes(contract, for_product=True)
    except ValueError:
        if not allow_legacy:
            raise
        domain = contract_domain_classes(contract, for_product=False)
        recorded_kind = (contract or {}).get("domain_kind")
        kind = "empty_override" if recorded_kind == "empty_override" else "legacy_missing"
        return {
            "domain_classes": (),
            "domain_kind": kind,
            "legacy_contract": kind == "legacy_missing",
        }
    return {
        "domain_classes": domain,
        "domain_kind": domain_kind(domain),
        "legacy_contract": False,
    }


def contract_result_status(domain_info: dict) -> dict:
    """Identifica resultados diagnósticos derivados de contrato legado/vazio.

    Contrato legado (``legacy_missing``) e domínio vazio explícito
    (``empty_override``) só podem gerar resultados diagnósticos, nunca produtos
    oficiais validados. O fluxo nominal registra ``diagnostic_only=False``.
    """
    info = domain_info or {}
    kind = info.get("domain_kind")
    legacy = bool(info.get("legacy_contract"))
    empty = kind == "empty_override"
    diagnostic = bool(legacy or empty)
    if legacy:
        status = "diagnostic_legacy_contract"
    elif empty:
        status = "diagnostic_empty_domain"
    else:
        status = "nominal_contract"
    return {
        "diagnostic_only": diagnostic,
        "product_status": status,
    }


def contract_digest(contract: dict) -> str:
    """SHA-256 canonico do contrato (JSON ordenado, sem espacos)."""
    payload = json.dumps(
        contract, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def sidecar_contract_path(model_path: str | Path) -> Path:
    return Path(model_path).with_suffix(".contract.json")


def resolve_contract(
    bundle: dict | None,
    *,
    model_path: str | Path | None = None,
    contract_path: str | Path | None = None,
) -> tuple[dict, dict]:
    """Resolve o contrato de um bundle com regra de precedencia fail-closed.

    Regra:
    - o contrato **embutido** no bundle e o padrao;
    - um sidecar explicito (``contract_path``) ou adjacente
      (``<modelo>.contract.json``) tem precedencia somente se for **identico**
      ao embutido (mesmo ``contract_digest``); divergencia levanta ValueError;
    - sem embutido e com sidecar presente, o sidecar e usado desde que o
      bundle declare o hash do contrato (``metadata.reissue.contract_sha256``)
      ou ``contract_sha256`` no metadata; caso contrario falha.
    """
    embedded = (bundle or {}).get("contract") if isinstance(bundle, dict) else None
    embedded = embedded or {}
    meta = (bundle or {}).get("metadata") if isinstance(bundle, dict) else None
    declared = None
    if isinstance(meta, dict):
        reissue = meta.get("reissue") if isinstance(meta.get("reissue"), dict) else {}
        declared = reissue.get("contract_sha256") or meta.get("contract_sha256")

    sidecar_path = Path(contract_path) if contract_path is not None else None
    if sidecar_path is None and model_path is not None:
        candidate = sidecar_contract_path(model_path)
        if candidate.exists():
            sidecar_path = candidate

    if sidecar_path is not None:
        if not sidecar_path.exists():
            raise FileNotFoundError(f"contrato sidecar ausente: {sidecar_path}")
        sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
        digest = contract_digest(sidecar)
        if embedded:
            if digest != contract_digest(embedded):
                raise ValueError(
                    "contrato sidecar diverge do contrato embutido no bundle: "
                    f"sidecar={digest} embutido={contract_digest(embedded)} "
                    f"({sidecar_path})"
                )
            return sidecar, {
                "source": "sidecar", "path": str(sidecar_path), "sha256": digest,
            }
        if declared is None:
            raise ValueError(
                "contrato sidecar sem contrato embutido exige hash declarado "
                "no bundle (metadata.reissue.contract_sha256)"
            )
        if digest != declared:
            raise ValueError(
                "contrato sidecar diverge do hash declarado no bundle: "
                f"sidecar={digest} declarado={declared}"
            )
        return sidecar, {
            "source": "sidecar", "path": str(sidecar_path), "sha256": digest,
        }

    if embedded:
        return embedded, {
            "source": "embedded", "sha256": contract_digest(embedded),
        }
    return {}, {"source": "missing", "sha256": None}


def contract_supported_classes(
    contract: dict | None,
    domain_classes,
) -> tuple[int, ...] | None:
    """Classes com suporte amostral registradas no contrato (None se ausente)."""
    raw = (contract or {}).get("supported_classes")
    if raw is None:
        return None
    supported = validate_domain_classes(
        raw, context="contract['supported_classes']", allow_empty=True,
    )
    domain = validate_domain_classes(
        domain_classes, context="contract_supported_classes.domain", allow_empty=True,
    )
    if supported and not set(supported) <= set(domain):
        raise ValueError(
            "contract['supported_classes'] contém classes fora do domínio"
        )
    return supported


def check_features(
    frame: pd.DataFrame,
    features,
    *,
    context: str = "inferencia",
) -> tuple[np.ndarray, np.ndarray, dict]:
    """Valida colunas e finitude. Retorna X, mascara de linhas finitas e relatorio."""
    features = list(features)
    missing = [f for f in features if f not in frame.columns]
    if missing:
        raise KeyError(f"{context}: features ausentes no contrato: {missing}")
    X = frame[features].to_numpy(dtype="float64")
    finite = np.isfinite(X).all(axis=1)
    nonfinite_features = [f for i, f in enumerate(features) if (~np.isfinite(X[:, i])).any()]
    report = {
        "context": context,
        "n_rows": int(len(frame)),
        "n_features": len(features),
        "missing": missing,
        "n_rows_nonfinite": int((~finite).sum()),
        "nonfinite_features": nonfinite_features,
    }
    return X, finite, report
