import copy
import hashlib
import json
from pathlib import Path

from biomass_model.m1_request_packet import validate_m1_request_packet

ROOT = Path(__file__).resolve().parents[1]


def _current():
    return json.loads(
        (ROOT / "data/reference/validation/m1_data_request_packet_v1.json")
        .read_text(encoding="utf-8")
    )


def test_m1_request_packet_current_cites_hashes_and_preserves_follow_up():
    packets_path = ROOT / "data/reference/validation/r06_contact_packets_v2.json"
    before = hashlib.sha256(packets_path.read_bytes()).hexdigest()
    assert before.startswith("eba6db5d")
    packet = _current()
    assert packet["schema_version"] == "m1_data_request_packet_v1"
    assert validate_m1_request_packet(packet, ROOT) == []
    assert packet["sent"] is False
    assert packet["sent_at"] is None
    assert packet["g2_closed"] is False
    assert packet["no_contact_triggered"] is True
    assert packet["contact_packets_preserved"]["sha256"].startswith("eba6db5d")
    assert packet["contact_packets_preserved"]["all_follow_up_not_sent"] is True
    for key in ("preflight_report", "environment_lock", "g2_d_t25"):
        assert packet["source_hashes"][key] == packet["sources"][key]["sha256"]
    assert packet["sources"]["preflight_report"]["sha256"].startswith("6ad43c56")
    assert packet["sources"]["environment_lock"]["sha256"].startswith("374e369f")
    assert packet["sources"]["g2_d_t25"]["sha256"].startswith("c07a49e1")
    assert packet["minimum_delivery"]["min_parcels_per_biome_stratum"] == 30
    assert any("real-data-confirmed" in c for c in packet[
        "checklist_real_data_confirmed"
    ])
    assert hashlib.sha256(packets_path.read_bytes()).hexdigest() == before
    payload = json.loads(packets_path.read_text(encoding="utf-8"))
    assert all((p.get("follow_up") or {}).get("status") == "not_sent"
               for p in payload["packets"])


def test_m1_request_packet_rejects_sent_at_missing_field_and_g2_closed():
    packet = _current()
    bad = copy.deepcopy(packet)
    bad["sent_at"] = "2026-12-18"
    issues = validate_m1_request_packet(bad, ROOT)
    assert any("sent_at deve permanecer nulo" in i for i in issues)
    bad2 = copy.deepcopy(packet)
    bad2["required_fields"] = [
        f for f in bad2["required_fields"] if f.get("name") != "area_ha"
    ]
    issues2 = validate_m1_request_packet(bad2, ROOT)
    assert any("campo obrigatorio ausente: area_ha" in i for i in issues2)
    bad3 = copy.deepcopy(packet)
    bad3["g2_closed"] = True
    issues3 = validate_m1_request_packet(bad3, ROOT)
    assert any("g2_closed=true proibido" in i for i in issues3)
    bad4 = copy.deepcopy(packet)
    bad4["sources"]["environment_lock"]["sha256"] = "0" * 64
    issues4 = validate_m1_request_packet(bad4, ROOT)
    assert any("hash de fonte divergente: environment_lock" in i for i in issues4)
