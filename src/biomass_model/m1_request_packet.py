"""Pacote de especificacao de dados M1 para o provedor (D-T81, Passo 62).

Derivado do preflight D-T63 e do drill D-T70: colunas obrigatorias/opcionais,
formatos aceitos, faixa Amazonia Legal, minimo >=30 por bioma/estrato (D-T25),
checklist real_data_confirmed, prazos 2027-01-31/2027-02-10 e pos-recebimento
(preflight -> drill -> intake real). Nenhum contato e disparado; pacotes de
contato R-06 permanecem follow_up.not_sent; g2_closed ausente/false.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .validation.coordinates_preflight import AMAZON_LEGAL_BOUNDS

M1_PACKET_SCHEMA_VERSION = "m1_data_request_packet_v1"
DEFAULT_PATH = "data/reference/validation/m1_data_request_packet_v1.json"
SOURCE_PATHS = {
    "preflight_report": "data/reference/validation/coords_preflight_v1.json",
    "preflight_module": "src/biomass_model/validation/coordinates_preflight.py",
    "environment_lock": "data/reference/environment_lock_v1.json",
    "g2_d_t25": "data/reference/validation/g2_acceptance_current_v1.json",
    "decisions_d_t25_d_t63_d_t70": "docs/135_decisions_p_passo10.md",
    "r06_contact_packets_v2": "data/reference/validation/r06_contact_packets_v2.json",
    "r06_ledger_v2": "data/reference/validation/r06_block_ledger_v2.json",
    "drill": "src/biomass_model/m1_playbook_drill.py",
}
REQUIRED_FIELDS = [
    {"name": "record_id/parcel_id", "type": "string", "rule": "identificador unico da parcela/registro"},
    {"name": "lat", "type": "float", "rule": "graus decimais; dentro da faixa Amazonia Legal"},
    {"name": "lon", "type": "float", "rule": "graus decimais; dentro da faixa Amazonia Legal"},
    {"name": "crs", "type": "string", "rule": "EPSG:4326 (ou declarar e converter antes do preflight)"},
    {"name": "area_ha", "type": "float", "rule": ">= 0,25 ha"},
    {"name": "year", "type": "integer", "rule": ">= 2018 (pos-2017)"},
    {"name": "height_m", "type": "float", "rule": "> 0 (altura total presente)"},
    {"name": "wd_g_cm3", "type": "float", "rule": "> 0 (densidade da madeira presente)"},
]
OPTIONAL_FIELDS = [
    {"name": "source/source_id", "rule": "id da fonte/provedor"},
    {"name": "biome/estrato", "rule": "Amazônia/Cerrado e estrato declarado"},
    {"name": "observation_date", "rule": "data da medicao/coleta"},
    {"name": "allometric_equation", "rule": "equacao/versao usada"},
    {"name": "license/citation", "rule": "licenca e atribuicao"},
    {"name": "notes", "rule": "observacoes e limitacoes"},
]


def _sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _src(root_p: Path, rel: str) -> dict[str, Any]:
    path = root_p / rel
    sha = _sha256(path)
    if sha is None:
        raise ValueError(f"fonte ausente para pacote M1: {rel}")
    return {"path": rel, "sha256": sha, "bytes": int(path.stat().st_size)}


def build_m1_request_packet(
    root: str | Path = ".", *, date: str = "2026-12-18",
) -> dict[str, Any]:
    root_p = Path(root)
    sources = {k: _src(root_p, rel) for k, rel in SOURCE_PATHS.items()}
    packets = json.loads(
        (root_p / SOURCE_PATHS["r06_contact_packets_v2"])
        .read_text(encoding="utf-8")
    )
    packet_list = list(packets.get("packets") or [])
    all_not_sent = bool(packet_list) and all(
        ((p.get("follow_up") or {}).get("status") == "not_sent")
        and (p.get("follow_up") or {}).get("sent_at") is None
        for p in packet_list
    )
    packet = {
        "schema_version": M1_PACKET_SCHEMA_VERSION,
        "date": date,
        "ticket": "D-T81 (Passo 62)",
        "purpose": "especificacao de dados M1 (pos-2017 com coordenadas) para "
                   "ciencia/dados enviar ao provedor; nenhum contato disparado "
                   "por este artefato",
        "request_status": "draft_not_sent",
        "sent": False,
        "sent_at": None,
        "follow_up_status": "not_sent",
        "no_contact_triggered": True,
        "g2_closed": False,
        "contact_packets_preserved": {
            "path": SOURCE_PATHS["r06_contact_packets_v2"],
            "sha256": sources["r06_contact_packets_v2"]["sha256"],
            "all_follow_up_not_sent": all_not_sent,
            "n_packets": len(packet_list),
        },
        "required_fields": REQUIRED_FIELDS,
        "optional_fields": OPTIONAL_FIELDS,
        "accepted_formats": ["csv", "json", "geojson", "gpkg"],
        "geographic_bounds": dict(AMAZON_LEGAL_BOUNDS),
        "minimum_delivery": {
            "min_parcels_per_biome_stratum": 30,
            "strata": ["Amazônia", "Cerrado"],
            "d_t25_criteria": ">=30 parcelas independentes pos-2017 por "
                              "bioma/estrato; coords <=30 m ou >=4 casas; "
                              "area >=0,25 ha; H/WD presentes; ano >=2018; "
                              "sem I08; used_for_fit=false",
            "note": "D-T25; criterio permanece bloqueado ate dado real",
        },
        "checklist_real_data_confirmed": [
            "enviar arquivos brutos com SHA-256 registrado",
            "preencher checklist CEOS por parcela/fonte",
            "somente usar --real-data-confirmed com dado real recebido",
            "nunca simular acesso/login/coordenadas/resposta",
            "nao sobrescrever ledger v2 ef507376; criar versao v3/v4",
        ],
        "deadlines": {
            "2027-01-31": ["I22", "I20", "I19", "I23"],
            "2027-02-10": ["I07", "I10", "I16", "I17", "I18", "I21"],
        },
        "after_receipt": [
            "python tools/coords_preflight.py --input <lote_real.json> "
            "--real-data-confirmed --date <data> (exigir ready_for_intake=true)",
            "python tools/m1_playbook_drill.py --root . (caminho em fixture "
            "para conferir o fluxo, sem dado real)",
            "python tools/r06_intake.py --source-id <Ixx> --observations <csv> "
            "--checklist <csv> --raw <bruto> --map-year <ano> --ledger-v2 "
            "data/reference/validation/r06_block_ledger_v2.json --ledger-v3 "
            "<nova_versao_ledger_v3> --real-data-confirmed",
            "LOSO real + ceos-check map_year!=None -> tools/run_g2_acceptance.py "
            "-> g2_final_v1.json se D-T25 satisfeito",
            "R-13/R-09 pelo protocolo dbbf022a/dossie f7c3562c (M3); "
            "M4 d_t7_acceptance_v1 assinado; M5 retreino sem promocao automatica",
        ],
        "sources": sources,
        "source_hashes": {k: v["sha256"] for k, v in sources.items()},
        "limitations": [
            "Pacote e especificacao draft; nenhum contato/enviou/follow_up "
            "alterado; pacotes R-06 seguem not_sent.",
            "Nao substitui licenca/contrato do provedor; CVE/compliance fora.",
            "G2 permanece blocked; D-T25 nao satisfeito; D-T17 ativo; 0 champion.",
        ],
        "note": "D-T81: derivado do preflight D-T63 e drill D-T70; sem "
                "g2_closed=true; sem contato; follow_up.not_sent preservado.",
    }
    issues = validate_m1_request_packet(packet, root_p)
    if issues:
        raise ValueError("m1_data_request_packet invalido: " + "; ".join(issues))
    return packet


def validate_m1_request_packet(
    packet: dict[str, Any], root: str | Path = ".",
) -> list[str]:
    root_p = Path(root)
    issues: list[str] = []
    if packet.get("schema_version") != M1_PACKET_SCHEMA_VERSION:
        issues.append(f"schema_version invalido: {packet.get('schema_version')!r}")
    if packet.get("sent") is not False:
        issues.append("pacote nao pode ser marcado sent")
    if packet.get("sent_at") is not None:
        issues.append("sent_at deve permanecer nulo (nenhum contato disparado)")
    if packet.get("follow_up_status") != "not_sent":
        issues.append("follow_up_status deve ser not_sent")
    if packet.get("no_contact_triggered") is not True:
        issues.append("no_contact_triggered deve ser true")
    if packet.get("g2_closed") is True:
        issues.append("g2_closed=true proibido no pacote M1")
    if packet.get("g2_closed") not in (False, None):
        issues.append("g2_closed deve ser ausente/false")
    required_names = {
        str(f.get("name")) for f in packet.get("required_fields") or []
    }
    for needed in ("lat", "lon", "crs", "area_ha", "year", "height_m",
                   "wd_g_cm3", "record_id/parcel_id"):
        if needed not in required_names:
            issues.append(f"campo obrigatorio ausente: {needed}")
    bounds = dict(packet.get("geographic_bounds") or {})
    for key in ("lat_min", "lat_max", "lon_min", "lon_max"):
        if bounds.get(key) != AMAZON_LEGAL_BOUNDS[key]:
            issues.append(f"faixa geografica divergente: {key}")
    min_del = dict(packet.get("minimum_delivery") or {})
    if int(min_del.get("min_parcels_per_biome_stratum") or 0) < 30:
        issues.append("minimo D-T25 <30 por bioma/estrato")
    deadlines = dict(packet.get("deadlines") or {})
    for date_key in ("2027-01-31", "2027-02-10"):
        if date_key not in deadlines:
            issues.append(f"prazo ausente: {date_key}")
    sources = dict(packet.get("sources") or {})
    for key in ("preflight_report", "preflight_module", "environment_lock",
                "g2_d_t25", "decisions_d_t25_d_t63_d_t70",
                "r06_contact_packets_v2"):
        info = sources.get(key)
        if not isinstance(info, dict) or not info.get("path"):
            issues.append(f"fonte obrigatoria ausente: {key}")
            continue
        actual = _sha256(root_p / str(info["path"]))
        if actual is not None and actual != info.get("sha256"):
            issues.append(f"hash de fonte divergente: {key}")
    reported_hashes = dict(packet.get("source_hashes") or {})
    for key in ("preflight_report", "environment_lock", "g2_d_t25"):
        if key in sources and reported_hashes.get(key) != sources[key].get("sha256"):
            issues.append(f"source_hashes divergente: {key}")
    packets_path = root_p / SOURCE_PATHS["r06_contact_packets_v2"]
    if packets_path.exists():
        actual_packets = _sha256(packets_path)
        cp = packet.get("contact_packets_preserved") or {}
        if cp.get("sha256") != actual_packets:
            issues.append("r06_contact_packets_v2 foi alterado")
        payload = json.loads(packets_path.read_text(encoding="utf-8"))
        for p in payload.get("packets") or []:
            fu = p.get("follow_up") or {}
            if fu.get("status") != "not_sent" or fu.get("sent_at") is not None:
                issues.append(
                    f"follow_up alterado em {p.get('source_id')}: {fu.get('status')}"
                )
    return issues


__all__ = [
    "DEFAULT_PATH",
    "M1_PACKET_SCHEMA_VERSION",
    "OPTIONAL_FIELDS",
    "REQUIRED_FIELDS",
    "SOURCE_PATHS",
    "build_m1_request_packet",
    "validate_m1_request_packet",
]
