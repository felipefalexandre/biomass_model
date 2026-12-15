"""Registro de modelos e promoção champion/challenger (ADR-0033)."""

from .registry import (
    compare_models,
    list_models,
    load_registry,
    promote_model,
    promotion_evidence_schema,
    register_model,
    validate_promotion_evidence,
)
from .reissue import (
    contract_digest,
    observed_classes,
    reissue_bundle,
    reissue_contract,
    reissue_registry_contracts,
    sha256_file,
)

__all__ = [
    "compare_models",
    "contract_digest",
    "list_models",
    "load_registry",
    "observed_classes",
    "promote_model",
    "promotion_evidence_schema",
    "register_model",
    "reissue_bundle",
    "reissue_contract",
    "reissue_registry_contracts",
    "sha256_file",
    "validate_promotion_evidence",
]
