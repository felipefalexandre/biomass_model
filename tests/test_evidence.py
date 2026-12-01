from biomass_model.evidence import classify_evidence


def test_target_evidence_requires_agb_area_date_and_location():
    ev = classify_evidence(
        has_agb=True, has_area=True, has_date=True, coord_accuracy_m=500,
    )
    assert ev.tier == "T1"
    assert ev.roles == ("target", "validation")


def test_tree_level_never_becomes_t1_directly():
    ev = classify_evidence(
        has_agb=True, has_area=True, has_date=True, coord_accuracy_m=500,
        has_tree_level=True,
    )
    assert ev.tier == "T2"
    assert "equation" in ev.roles


def test_missing_area_or_date_downgrades():
    no_area = classify_evidence(
        has_agb=True, has_area=False, has_date=True, coord_accuracy_m=500,
    )
    assert no_area.tier == "T2"
    tree_no_area = classify_evidence(
        has_agb=True, has_area=False, has_date=False, coord_accuracy_m=None,
        has_tree_level=True,
    )
    assert tree_no_area.tier == "T3"


def test_species_only_and_model_product():
    species = classify_evidence(
        has_agb=False, has_area=False, has_date=False,
        coord_accuracy_m=None, species_only=True,
    )
    assert species.tier == "T4"
    product = classify_evidence(
        has_agb=True, has_area=True, has_date=True, coord_accuracy_m=100,
        is_model_product=True,
    )
    assert product.tier == "T5"
    assert product.roles == ("benchmark",)
