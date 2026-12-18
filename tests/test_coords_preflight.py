import hashlib
import json
from pathlib import Path

from biomass_model.validation.coordinates_preflight import (
    AMAZON_LEGAL_BOUNDS,
    run_preflight,
)

ROOT = Path(__file__).resolve().parents[1]


def _write_fixture(tmp_path, records, *, raw_name="raw.txt", raw_files=None):
    if raw_name:
        raw = tmp_path / raw_name
        raw.write_text("fixture raw\n", encoding="utf-8")
    if raw_files is None:
        raw_files = [raw_name] if raw_name else []
    payload = {"records": records, "raw_files": raw_files}
    path = tmp_path / "input.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _valid_record(**overrides):
    rec = {
        "record_id": "p1",
        "lat": -3.4,
        "lon": -61.4,
        "area_ha": 0.25,
        "year": 2018,
        "height_m": 25.0,
        "wd_g_cm3": 0.6,
    }
    rec.update(overrides)
    return rec


def test_preflight_versioned_fixture_report_is_blocks_and_never_g2_closed():
    report = json.loads(
        (ROOT / "data/reference/validation/coords_preflight_v1.json")
        .read_text(encoding="utf-8")
    )
    assert report["schema_version"] == "coords_preflight_v1"
    assert report["fixture_mode"] is True
    assert report["real_data_confirmed"] is False
    assert report["ready_for_intake"] is False
    assert report["no_ledger_written"] is True
    assert report["ingests"] is False
    assert report["g2_closed"] is False
    assert report["bounds"]["lat_min"] == AMAZON_LEGAL_BOUNDS["lat_min"]
    codes = set(report["failure_codes"])
    for code in (
        "missing_coordinates", "coordinates_out_of_bounds", "area_below_min_ha",
        "year_not_post_2017", "height_missing_or_invalid", "wd_missing_or_invalid",
        "fixture_mode_not_real_data", "real_data_not_confirmed",
    ):
        assert code in codes
    raw = report["inputs"]["raw_files"][0]
    raw_path = ROOT / raw["path"]
    assert raw["sha256"] == hashlib.sha256(raw_path.read_bytes()).hexdigest()


def test_preflight_invalid_fixture_returns_false_with_reasons_even_with_flag(tmp_path):
    path = _write_fixture(tmp_path, [
        _valid_record(record_id="no_coords", lat=None, lon=None),
        _valid_record(record_id="out_bounds", lat=10.0, lon=-50.0),
        _valid_record(record_id="low_area", area_ha=0.10),
        _valid_record(record_id="pre_year", year=2017),
        _valid_record(record_id="no_hw", height_m=None, wd_g_cm3=None),
    ])
    report = run_preflight(
        path, root=tmp_path, real_data_confirmed=True, fixture_mode=False,
    )
    assert report["fixture_mode"] is False
    assert report["real_data_confirmed"] is True
    assert report["ready_for_intake"] is False
    codes = set(report["failure_codes"])
    for code in (
        "missing_coordinates", "coordinates_out_of_bounds", "area_below_min_ha",
        "year_not_post_2017", "height_missing_or_invalid", "wd_missing_or_invalid",
    ):
        assert code in codes
    assert report["g2_closed"] is False
    assert report["no_ledger_written"] is True


def test_preflight_valid_fixture_true_with_explicit_flag_and_fail_closed_without_it(tmp_path):
    path = _write_fixture(tmp_path, [_valid_record()])
    report = run_preflight(
        path, root=tmp_path, real_data_confirmed=True, fixture_mode=False,
    )
    assert report["ready_for_intake"] is True
    assert report["real_data_confirmed"] is True
    assert report["g2_closed"] is False
    assert report["ingests"] is False
    assert report["no_ledger_written"] is True
    assert report["failure_codes"] == []
    raw = report["inputs"]["raw_files"][0]
    assert raw["sha256"] == hashlib.sha256((tmp_path / "raw.txt").read_bytes()).hexdigest()
    # sem a flag explicita -> fail-closed
    no_flag = run_preflight(
        path, root=tmp_path, real_data_confirmed=False, fixture_mode=False,
    )
    assert no_flag["ready_for_intake"] is False
    assert "real_data_not_confirmed" in no_flag["failure_codes"]
    # arquivo bruto ausente -> fail-closed
    path2 = _write_fixture(
        tmp_path, [_valid_record()], raw_name=None, raw_files=["missing_raw.txt"],
    )
    missing = run_preflight(
        path2, root=tmp_path, real_data_confirmed=True, fixture_mode=False,
    )
    assert missing["ready_for_intake"] is False
    assert any("raw_file_missing" in code for code in missing["failure_codes"])
    # fixture_mode=true nunca vira ready
    fx = run_preflight(
        path, root=tmp_path, real_data_confirmed=True, fixture_mode=True,
    )
    assert fx["ready_for_intake"] is False
    assert "fixture_mode_not_real_data" in fx["failure_codes"]
