from biomass_model.support_policy import (
    MIN_SUPPORT_N,
    SUPPORT_POLICY_VERSION,
    class_support_detail,
    support_policy,
    supported_classes_from_counts,
)
from biomass_model.vegetation_mask import canonical_domain_classes


def test_support_policy_boundary_exact_below_and_absent():
    domain = canonical_domain_classes()
    counts = {3: 3, 4: 2, 15: 1, 33: 10}  # 33 fora do dominio
    detail = class_support_detail(counts, min_n=3, domain_classes=domain)
    assert detail["policy_version"] == SUPPORT_POLICY_VERSION
    assert detail["supported"] == [3]            # exatamente no limiar
    assert detail["below_threshold"] == [4, 15]  # abaixo do limiar
    assert 33 not in detail["counts"]
    assert 33 not in detail["supported"]
    assert 6 in detail["absent"]                 # ausente no CSV
    assert 3 not in detail["unsupported"]
    assert set(detail["unsupported"]) == set(detail["below_threshold"]) | set(detail["absent"])
    assert supported_classes_from_counts(counts, min_n=3, domain_classes=domain) == (3,)
    policy = support_policy()
    assert policy["version"] == SUPPORT_POLICY_VERSION
    assert policy["min_support_n"] == MIN_SUPPORT_N == 3


def test_support_policy_min_n_one_keeps_presence_rule():
    detail = class_support_detail({3: 1, 4: 1}, min_n=1, domain_classes=(3, 4, 6))
    assert detail["supported"] == [3, 4]
    assert detail["below_threshold"] == []
    assert detail["absent"] == [6]
