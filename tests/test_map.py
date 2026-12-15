import json

import joblib
import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin

import biomass_model.inference.map as map_module
from biomass_model.contract import build_contract
from biomass_model.inference.map import _block_mean, _domain_masks, predict_map, predict_map_30m
from biomass_model.vegetation_mask import canonical_domain_classes


def test_block_mean_ignores_nan_and_edges():
    arr = np.array([
        [1.0, 3.0, 5.0, 7.0],
        [1.0, 3.0, 5.0, 7.0],
        [2.0, 4.0, 6.0, 8.0],
        [2.0, 4.0, 6.0, 8.0],
    ], dtype="float32")
    out = _block_mean(arr, nb=2, block=2)
    assert np.allclose(out, [[2.0, 6.0], [3.0, 7.0]])

    arr[0, 0] = np.nan
    out = _block_mean(arr, nb=2, block=2)
    assert np.isclose(out[0, 0], (3.0 + 1.0 + 3.0) / 3)


def test_domain_masks_distinguish_outside_unsupported_and_missing():
    cls = np.array([3.0, 15.0, 33.0, np.nan])
    outside, unsupported, missing = _domain_masks(
        cls, canonical_domain_classes(), (3, 4),
    )
    assert outside.tolist() == [False, False, True, False]
    assert unsupported.tolist() == [False, True, False, False]
    assert missing.tolist() == [False, False, False, True]
    # domínio vazio (legado/diagnóstico) não converte nada em canônico
    outside, unsupported, missing = _domain_masks(cls, (), (3, 4))
    assert not outside.any()
    assert not unsupported.any()
    assert not missing.any()


class _FakeModel:
    def predict(self, X):
        return np.full(len(X), 20.0, dtype="float64")


class _FakeDst:
    def __init__(self):
        self.bands = {}
        self.names = {}
        self.tags = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def write(self, array, index):
        self.bands[index] = array.copy()

    def set_band_description(self, index, name):
        self.names[index] = name

    def update_tags(self, **tags):
        self.tags.update(tags)


def _fake_cells():
    cells = pd.DataFrame({
        "lon": [-50.0, -50.1, -50.2, -50.3],
        "lat": [-15.0, -15.1, -15.2, -15.3],
        "elev": [100.0, 110.0, 120.0, 130.0],
        "mapbiomas_class": [3.0, 15.0, 33.0, np.nan],
        "mb_class_prev": [3.0, 15.0, 33.0, np.nan],
        "mb_class_next": [3.0, 15.0, 33.0, np.nan],
        "s2_valid_fraction": [1.0, 1.0, 1.0, 1.0],
    })
    meta = {
        "nb": 2, "crs": "EPSG:3857",
        "transform": from_origin(0, 60, 30, 30), "cell_size_m": 30.0,
    }
    return cells, meta


def _bundle(contract):
    return {
        "model": _FakeModel(),
        "features": ["elev"],
        "categorical_levels": {},
        "contract": contract,
        "aoa": None,
    }


def _patch_predict_map(monkeypatch, contract):
    cells, meta = _fake_cells()
    bundle = _bundle(contract)
    monkeypatch.setattr(map_module, "build_cell_features", lambda *a, **k: (cells.copy(), meta))
    monkeypatch.setattr(joblib, "load", lambda path: bundle)
    return cells, meta


def test_predict_map_canonical_domain_separates_categories(tmp_path, monkeypatch):
    contract = build_contract(["elev"], supported_classes=(3,))
    _patch_predict_map(monkeypatch, contract)
    out = tmp_path / "map.tif"
    info = predict_map(
        "model.joblib", "s2.tif", "dem.tif", None, "mapbiomas",
        2020, out, ndfi_threshold=None,
    )
    assert info["domain_classes"] == list(canonical_domain_classes())
    assert info["domain_kind"] == "canonical"
    assert info["legacy_contract"] is False
    assert info["diagnostic_only"] is False
    assert info["product_status"] == "nominal_contract"
    assert info["supported_classes"] == [3]
    assert info["n_outside_domain"] == 1      # classe 33
    assert info["n_unsupported_class"] == 1   # classe 15 (domínio, sem suporte)
    assert info["n_nodata"] == 1              # classe ausente
    # pastagem (15) não é removida pelo estimador de degradação (3/4)
    assert info["n_valid"] == 2
    with rasterio.open(out) as ds:
        names = list(ds.descriptions)
        assert "outside_domain_mask" in names
        assert "unsupported_class_mask" in names
        assert "nodata_mask" in names
        outside = ds.read(names.index("outside_domain_mask") + 1)
        unsupported = ds.read(names.index("unsupported_class_mask") + 1)
        nodata = ds.read(names.index("nodata_mask") + 1)
        agb = ds.read(names.index("agbd_mg_ha") + 1)
        assert outside.reshape(-1).tolist() == [0, 0, 1, 0]
        assert unsupported.reshape(-1).tolist() == [0, 1, 0, 0]
        assert nodata.reshape(-1).tolist() == [0, 0, 0, 1]
        assert np.isfinite(agb[0, 1]) and np.isnan(agb[1, 0]) and np.isnan(agb[1, 1])
        tags = ds.tags()
        assert tags["BIOMASS_DIAGNOSTIC_ONLY"] == "false"
        assert tags["BIOMASS_PRODUCT_STATUS"] == "nominal_contract"
        assert tags["BIOMASS_DOMAIN_KIND"] == "canonical"


def test_predict_map_explicit_override_is_reduced(tmp_path, monkeypatch):
    contract = build_contract(["elev"], domain_classes=(3, 4))
    _patch_predict_map(monkeypatch, contract)
    out = tmp_path / "map.tif"
    info = predict_map(
        "model.joblib", "s2.tif", "dem.tif", None, "mapbiomas",
        2020, out, ndfi_threshold=None,
    )
    assert info["domain_kind"] == "reduced"
    assert info["domain_classes"] == [3, 4]
    assert info["n_outside_domain"] == 2       # classes 15 e 33
    assert info["n_nodata"] == 1               # classe ausente
    assert info["n_unsupported_class"] is None
    assert info["n_valid"] == 1


def test_predict_map_legacy_contract_strict_and_diagnostic(tmp_path, monkeypatch):
    _patch_predict_map(monkeypatch, {"version": 1, "domain_classes": None})
    out = tmp_path / "map.tif"
    with pytest.raises(ValueError, match="fail-closed"):
        predict_map(
            "model.joblib", "s2.tif", "dem.tif", None, "mapbiomas",
            2020, out, ndfi_threshold=None,
        )
    info = predict_map(
        "model.joblib", "s2.tif", "dem.tif", None, "mapbiomas",
        2020, out, ndfi_threshold=None, allow_legacy_contract=True,
    )
    assert info["legacy_contract"] is True
    assert info["domain_kind"] == "legacy_missing"
    assert info["domain_classes"] is None
    assert info["diagnostic_only"] is True
    assert info["product_status"] == "diagnostic_legacy_contract"
    assert "não é produto oficial validado" in info["warning"]
    assert info["n_outside_domain"] == 0
    assert info["n_unsupported_class"] is None
    assert info["n_valid"] == 4
    sidecar = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    assert sidecar["diagnostic_only"] is True
    assert sidecar["product_status"] == "diagnostic_legacy_contract"
    with rasterio.open(out) as ds:
        tags = ds.tags()
        assert tags["BIOMASS_DIAGNOSTIC_ONLY"] == "true"
        assert tags["BIOMASS_PRODUCT_STATUS"] == "diagnostic_legacy_contract"
        assert tags["BIOMASS_LEGACY_CONTRACT"] == "true"


def test_predict_map_30m_domain_and_legacy(tmp_path, monkeypatch):
    cells, meta = _fake_cells()
    meta30 = {
        "w": 2, "h": 2, "crs": "EPSG:3857",
        "transform": from_origin(0, 60, 30, 30),
    }
    canonical = build_contract(["elev"], supported_classes=(3,))
    bundle = _bundle(canonical)
    monkeypatch.setattr(
        map_module, "build_features_30m", lambda *a, **k: (cells.copy(), meta30),
    )
    monkeypatch.setattr(joblib, "load", lambda path: bundle)
    opened = {}

    def fake_open(path, mode="r", **kwargs):
        dst = _FakeDst()
        opened["dst"] = dst
        return dst

    monkeypatch.setattr(map_module.rasterio, "open", fake_open)
    out = tmp_path / "map30.tif"
    info = predict_map_30m(
        "model.joblib", "s2.tif", "dem.tif", None, "mapbiomas",
        2020, out, res_m=30.0, ndfi_threshold=None,
    )
    assert info["domain_kind"] == "canonical"
    assert info["n_outside_domain"] == 1
    assert info["n_unsupported_class"] == 1
    assert info["n_nodata"] == 1
    assert info["n_valid"] == 2
    assert opened["dst"].names[1] == "agbd_mg_ha"
    assert "outside_domain_mask" in opened["dst"].names.values()
    assert opened["dst"].tags["BIOMASS_DIAGNOSTIC_ONLY"] == "false"
    assert opened["dst"].tags["BIOMASS_PRODUCT_STATUS"] == "nominal_contract"

    # contrato legado: rejeitado no fluxo de produto, aceito só em diagnóstico
    legacy = {"version": 1, "domain_classes": None}
    bundle["contract"] = legacy
    with pytest.raises(ValueError, match="fail-closed"):
        predict_map_30m(
            "model.joblib", "s2.tif", "dem.tif", None, "mapbiomas",
            2020, out, res_m=30.0, ndfi_threshold=None,
        )
    info = predict_map_30m(
        "model.joblib", "s2.tif", "dem.tif", None, "mapbiomas",
        2020, out, res_m=30.0, ndfi_threshold=None, allow_legacy_contract=True,
    )
    assert info["legacy_contract"] is True
    assert info["domain_kind"] == "legacy_missing"
    assert info["diagnostic_only"] is True
    assert info["product_status"] == "diagnostic_legacy_contract"
    assert info["n_outside_domain"] == 0
    assert info["n_valid"] == 4
    assert opened["dst"].tags["BIOMASS_DIAGNOSTIC_ONLY"] == "true"
    assert opened["dst"].tags["BIOMASS_PRODUCT_STATUS"] == "diagnostic_legacy_contract"


def _degradation_cells():
    cells = pd.DataFrame({
        "lon": [-50.0 + 0.01 * i for i in range(9)],
        "lat": [-15.0 - 0.01 * i for i in range(9)],
        "elev": [100.0] * 9,
        "mapbiomas_class": [3.0, 3.0, 4.0, 15.0, 9.0, 33.0, np.nan, 3.0, 3.0],
        "mb_class_prev": [3.0, 3.0, 4.0, 15.0, 9.0, 33.0, np.nan, 3.0, 3.0],
        "mb_class_next": [3.0, 3.0, 4.0, 15.0, 9.0, 33.0, np.nan, 33.0, 3.0],
        "s2_valid_fraction": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.1],
        "ndfi": [0.8, 0.3, 0.2, 0.0, np.nan, 0.5, 0.8, 0.8, 0.8],
    })
    meta = {
        "nb": 3, "crs": "EPSG:3857",
        "transform": from_origin(0, 90, 30, 30), "cell_size_m": 30.0,
    }
    return cells, meta


def test_predict_map_degradation_preserves_canonical_classes_and_exclusions(
    tmp_path, monkeypatch,
):
    contract = build_contract(["elev"], supported_classes=(3, 4, 9, 15))
    cells, meta = _degradation_cells()
    bundle = _bundle(contract)
    monkeypatch.setattr(
        map_module, "build_cell_features", lambda *a, **k: (cells.copy(), meta),
    )
    monkeypatch.setattr(joblib, "load", lambda path: bundle)
    out = tmp_path / "map_deg.tif"

    info = predict_map(
        "model.joblib", "s2.tif", "dem.tif", None, "mapbiomas",
        2020, out, ndfi_threshold=0.8, mask_degraded=False,
    )
    assert info["domain_kind"] == "canonical"
    assert info["n_valid"] == 5
    assert info["n_outside_domain"] == 1
    assert info["n_nodata"] == 2
    assert info["n_unsupported_class"] == 0
    assert info["n_degraded_flag"] == 1
    assert info["n_degraded_estimated"] == 1
    with rasterio.open(out) as ds:
        names = list(ds.descriptions)

        def band(name):
            return ds.read(names.index(name) + 1).reshape(-1)

        agb = band("agbd_mg_ha")
        assert agb[0] == pytest.approx(20.0)             # floresta intacta
        assert agb[1] == pytest.approx(20.0 * 0.4375)    # floresta degradada estimada
        assert agb[2] == pytest.approx(20.0)             # savana com NDFI baixo
        assert agb[3] == pytest.approx(20.0)             # pastagem canônica preservada
        assert agb[4] == pytest.approx(20.0)             # agricultura canônica preservada
        assert np.isnan(agb[5])                          # fora do domínio
        assert np.isnan(agb[6])                          # classe ausente (NoData)
        assert np.isnan(agb[7])                          # desmatado no ano seguinte
        assert np.isnan(agb[8])                          # fração S2 inválida
        states = band("degradation_state")
        assert states[0] == 1 and states[1] == 2 and states[2] == 1
        assert states[3] == 0 and states[4] == 0         # classes canônicas fora de 3/4
        assert states[5] == 0 and states[6] == 0
        assert states[7] == 4 and states[8] == 1
        retention = band("retention")
        assert retention[1] < 1.0
        assert retention[3] == pytest.approx(1.0)
        assert retention[4] == pytest.approx(1.0)
        assert np.isnan(retention[5]) and np.isnan(retention[6])
        assert band("outside_domain_mask")[5] == 1
        assert not band("outside_domain_mask")[3:5].any()
        assert not band("unsupported_class_mask").any()

    info_masked = predict_map(
        "model.joblib", "s2.tif", "dem.tif", None, "mapbiomas",
        2020, out, ndfi_threshold=0.8, mask_degraded=True,
    )
    assert info_masked["n_degraded_flag"] == 1
    assert info_masked["n_degraded_estimated"] == 0
    assert info_masked["n_valid"] == 4
    with rasterio.open(out) as ds:
        names = list(ds.descriptions)
        agb = ds.read(names.index("agbd_mg_ha") + 1).reshape(-1)
        assert np.isnan(agb[1])                          # degradação excluída pelo critério
        assert agb[2] == pytest.approx(20.0)
        assert agb[3] == pytest.approx(20.0)             # pastagem canônica preservada
        assert agb[4] == pytest.approx(20.0)             # agricultura canônica preservada
        assert np.isnan(agb[5]) and np.isnan(agb[6])
        assert np.isnan(agb[7]) and np.isnan(agb[8])


def test_predict_map_30m_degradation_spatial_masks(tmp_path, monkeypatch):
    contract = build_contract(["elev"], supported_classes=(3, 4, 9, 15))
    cells, meta = _degradation_cells()
    meta30 = {
        "w": 3, "h": 3, "crs": "EPSG:3857", "transform": meta["transform"],
    }
    bundle = _bundle(contract)
    monkeypatch.setattr(
        map_module, "build_features_30m", lambda *a, **k: (cells.copy(), meta30),
    )
    monkeypatch.setattr(joblib, "load", lambda path: bundle)
    opened = {}

    def fake_open(path, mode="r", **kwargs):
        dst = _FakeDst()
        opened["dst"] = dst
        return dst

    monkeypatch.setattr(map_module.rasterio, "open", fake_open)
    out = tmp_path / "map30_deg.tif"
    info = predict_map_30m(
        "model.joblib", "s2.tif", "dem.tif", None, "mapbiomas",
        2020, out, res_m=30.0, ndfi_threshold=0.8, mask_degraded=True,
    )
    assert info["n_valid"] == 4
    dst = opened["dst"]
    by_name = {name: index for index, name in dst.names.items()}
    agb = dst.bands[by_name["agbd_mg_ha"]]
    assert agb[0, 0] == pytest.approx(20.0)             # floresta intacta
    assert np.isnan(agb[0, 1])                          # degradada excluída por mask_degraded
    assert agb[0, 2] == pytest.approx(20.0)             # savana
    assert agb[1, 0] == pytest.approx(20.0)             # pastagem canônica
    assert agb[1, 1] == pytest.approx(20.0)             # agricultura canônica
    assert np.isnan(agb[1, 2])                          # fora do domínio
    assert np.isnan(agb[2, 0])                          # classe ausente
    assert np.isnan(agb[2, 1])                          # desmatado no próximo ano
    assert np.isnan(agb[2, 2])                          # S2 inválido
    assert dst.tags["BIOMASS_DIAGNOSTIC_ONLY"] == "false"
    assert dst.tags["BIOMASS_PRODUCT_STATUS"] == "nominal_contract"
