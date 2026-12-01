import numpy as np

from biomass_model.support import (
    location_accuracy_from_decimals,
    spatial_summary,
    spatial_use,
)


def test_location_accuracy_from_decimals():
    assert location_accuracy_from_decimals(2) == 556.6
    assert location_accuracy_from_decimals(3) == 55.66
    assert np.isnan(location_accuracy_from_decimals(None))


def test_spatial_use_depends_on_resolution_and_support():
    # Parcela de 0,4 ha, coordenada de 2 casas (~556 m).
    assert spatial_use(
        "plot", location_accuracy_m=556.6, support_area_ha=0.4, target_res_m=30
    ) == "aggregate"
    assert spatial_use(
        "plot", location_accuracy_m=556.6, support_area_ha=0.4, target_res_m=1000
    ) == "buffer"
    # 3 casas (~56 m): buffer em 30 m, point em 1 km.
    assert spatial_use(
        "plot", location_accuracy_m=55.66, support_area_ha=0.4, target_res_m=30
    ) == "buffer"
    assert spatial_use(
        "plot", location_accuracy_m=55.66, support_area_ha=0.4, target_res_m=1000
    ) == "point"


def test_no_location_and_admin():
    assert spatial_use(
        "tree", location_accuracy_m=None, support_area_ha=None, target_res_m=30
    ) == "no_location"
    assert spatial_use(
        "admin", location_accuracy_m=100.0, support_area_ha=1e6, target_res_m=30
    ) == "distribution"


def test_spatial_summary_has_both_resolutions():
    summary = spatial_summary(
        "plot", location_accuracy_m=556.6, support_area_ha=0.4
    )
    assert summary == {
        "spatial_use_30m": "aggregate",
        "spatial_use_1km": "buffer",
    }
