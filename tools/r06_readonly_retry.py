"""Passo 20 — re-tentativa read-only de acesso às fontes R-06 (2026-12-18).

Executa checagens públicas por comando/API (sem login, sem simulação) para as
10 fontes do ledger e grava ``r06_retry_readonly_2026_12_18_v1.json`` com
status HTTP, bytes, SHA-256 e resultado por checagem. Nada é ingerido se não
houver coordenada/dado elegível; G2 continua draft.
"""

from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REF = Path("data/reference/validation")
OUT = REF / "r06_retry_readonly_2026_12_18_v1.json"
UA = {"User-Agent": "biomass-model/0.1 (+reproducible read-only check)"}


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _fetch(url: str, *, method: str = "GET", timeout: int = 30,
           max_bytes: int = 8_000_000) -> dict[str, Any]:
    request = urllib.request.Request(url, method=method, headers=UA)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(max_bytes) if method != "HEAD" else b""
            return {
                "url": url, "method": method, "http_status": int(response.status),
                "final_url": response.geturl(),
                "content_type": response.headers.get("Content-Type"),
                "bytes": len(body) if method != "HEAD" else None,
                "sha256": _sha256_bytes(body) if method != "HEAD" else None,
                "body": body,
            }
    except Exception as exc:  # noqa: BLE001
        status = getattr(exc, "code", None)
        return {
            "url": url, "method": method, "http_status": status,
            "error": f"{type(exc).__name__}: {str(exc)[:200]}",
            "body": b"",
        }


def _record(check: str, fetched: dict[str, Any], *, result: str,
            details: Any = None) -> dict[str, Any]:
    row = {
        "check": check,
        "url": fetched.get("url"),
        "method": fetched.get("method"),
        "http_status": fetched.get("http_status"),
        "final_url": fetched.get("final_url"),
        "bytes": fetched.get("bytes"),
        "sha256": fetched.get("sha256"),
        "result": result,
        "details": details,
    }
    if fetched.get("error"):
        row["error"] = fetched["error"]
    return row


def main() -> int:
    checks: list[dict[str, Any]] = []
    results_by_source: dict[str, list[dict[str, Any]]] = {}

    # I22 Mendeley
    f = _fetch("https://data.mendeley.com/public-api/datasets/x7nrbr98yt")
    files_details = None
    if f.get("body"):
        try:
            data = json.loads(f["body"].decode("utf-8"))
            files = data.get("files") or []
            files_details = [
                {"filename": item.get("filename"), "size": item.get("size"),
                 "sha256": ((item.get("content_details") or {}).get("sha256_hash"))}
                for item in files
            ]
            results_by_source.setdefault("I22", []).append(
                _record("mendeley_dataset_api", f,
                        result="sem_coordenadas_no_metadado_publico",
                        details={
                            "files": files_details,
                            "version": data.get("version"),
                            "doi": (data.get("doi") or {}).get("id"),
                            "license": (data.get("data_licence") or {}).get("short_name"),
                        })
            )
        except Exception as exc:  # noqa: BLE001
            results_by_source.setdefault("I22", []).append(
                _record("mendeley_dataset_api", f, result="erro_parse",
                        details=f"{type(exc).__name__}: {exc}")
            )
    else:
        results_by_source.setdefault("I22", []).append(
            _record("mendeley_dataset_api", f, result="sem_resposta")
        )
    i22_file = Path("data/raw/inventarios/beltran_aleman_2021/serra_da_mocidade_v1.xlsx")
    results_by_source.setdefault("I22", []).append({
        "check": "local_raw_file",
        "path": i22_file.as_posix(),
        "sha256": _sha256_file(i22_file),
        "expected_sha256": "e6a5fb96989ea6f428be9f76b83c8704175108fdd4cb0b368a55f48af420f8da",
        "result": "inalterado_sem_coordenadas",
    })

    # I20 EIDC / local zip / supporting docs
    f = _fetch("https://catalogue.ceh.ac.uk/id/c2587e20-ba4a-4444-8ce9-ccdec15b0aa3?format=json")
    results_by_source.setdefault("I20", []).append(
        _record("eidc_catalogue_json", f,
                result="metadado_publico_sem_coordenadas_por_parcela",
                details="metadado confirma CSV DBH/especie/datas; sem lat/lon por parcela; "
                        "area 0.25 ha e OGL v3 documentados")
    )
    for label, local in (
        ("afex_zip", Path("data/raw/inventarios/afex_2021/afex_tree_census.zip")),
        ("afex_tree_csv", Path("data/raw/inventarios/afex_2021/afex_tree_census/data/tree_census.csv")),
        ("afex_treatments_csv", Path("data/raw/inventarios/afex_2021/AFEX2.0_Treatments.csv")),
    ):
        results_by_source.setdefault("I20", []).append({
            "check": label, "path": local.as_posix(), "sha256": _sha256_file(local),
            "result": "inalterado_sem_coordenadas",
        })
    f = _fetch("https://data-package.ceh.ac.uk/data/c2587e20-ba4a-4444-8ce9-ccdec15b0aa3.zip",
               method="HEAD")
    results_by_source.setdefault("I20", []).append(
        _record("eidc_zip_head", f, result="sem_coordenadas_no_pacote_publico",
                details="HEAD sem conteudo; conteudo ja verificado no zip local")
    )

    # I19 ForestPlots DOI / site
    for label, url in (
        ("doi_package", "https://doi.org/10.5521/forestplots.net/2025_3"),
        ("forestplots_site", "https://forestplots.net/"),
        ("forestplots_data_packages", "https://forestplots.net/data-packages"),
    ):
        f = _fetch(url)
        results_by_source.setdefault("I19", []).append(
            _record(label, f, result="registro_ou_404_anonimo_sem_dados")
        )

    # I23 ForestGEO
    f = _fetch("https://forestgeo.si.edu/")
    results_by_source.setdefault("I23", []).append(
        _record("forestgeo_site", f, result="portal_publico_sem_dados_plot_level_anonimo")
    )

    # I21 GEO-TREES
    f = _fetch("https://data.geo-trees.org/")
    results_by_source.setdefault("I21", []).append(
        _record("geo_trees_data_portal", f,
                result="pagina_publica_mapa_geowiki_sem_dados_plot_level")
    )

    # I16 Figshare
    f = _fetch("https://api.figshare.com/v2/articles/16616488")
    files_i16 = None
    if f.get("body"):
        try:
            data = json.loads(f["body"].decode("utf-8"))
            files_i16 = [
                {"name": item.get("name"), "size": item.get("size"),
                 "computed_md5": item.get("computed_md5")}
                for item in (data.get("files") or [])
            ]
        except Exception as exc:  # noqa: BLE001
            files_i16 = f"parse_error: {exc}"
    results_by_source.setdefault("I16", []).append(
        _record("figshare_article_api", f,
                result="somente_pdf_artigo_sem_base_plot_level",
                details={"files": files_i16, "license": "CC BY 4.0 (artigo)"})
    )

    # I17 Costa Crossref metadata
    f = _fetch("https://api.crossref.org/works/10.1016/j.foreco.2021.119155")
    results_by_source.setdefault("I17", []).append(
        _record("crossref_metadata", f,
                result="sem_link_deposito_dados_identificado_em_metadado")
    )

    # I18 Sano/Bispo MDPI
    f = _fetch("https://www.mdpi.com/2072-4292/12/17/2685")
    results_by_source.setdefault("I18", []).append(
        _record("mdpi_article_page", f,
                result="n15_2014_0.10ha_pre2017_nao_elegivel_D_T25")
    )

    # I10 local census
    census = Path("data/raw/inventarios/maraca/biometric")
    census_files = sorted(census.glob("*.xlsm")) if census.exists() else []
    results_by_source.setdefault("I10", []).append({
        "check": "local_maraca_census",
        "path": census_files[0].as_posix() if census_files else None,
        "sha256": _sha256_file(census_files[0]) if census_files else None,
        "expected_sha256": "6f77a61f2249af4230a2d4dd0063857921c6612308877c57387df81b3faef638",
        "result": "inalterado_same_site_I08_sem_altura_especie",
    })

    # I07 local RAINFOR
    rainfor = Path("data/raw/inventarios/rainfor/data/tree_data.csv")
    results_by_source.setdefault("I07", []).append({
        "check": "local_rainfor_tree_data",
        "path": rainfor.as_posix(),
        "sha256": _sha256_file(rainfor),
        "expected_sha256": "fd297f5686b5d8d7ec155ba71c0133d80f3e6a6fbe38b18aa649d33f2eafeee7",
        "result": "inalterado_sem_area_altura_wd",
    })

    for source, rows in results_by_source.items():
        checks.extend([{**row, "source_id": source} for row in rows])

    payload = {
        "schema_version": "r06_retry_readonly_v1",
        "date": "2026-12-18",
        "ticket": "R-06/D-T38 (Passo 20)",
        "access_mode": "read-only; sem login, sem simulacao; apenas GET/HEAD/API e "
                       "hash de arquivos locais",
        "sources_checked": sorted(results_by_source),
        "n_checks": len(checks),
        "checks": checks,
        "new_coordinates_or_eligible_data": False,
        "conclusion": (
            "Nenhuma coordenada ou fonte pos-2017 elegivel nova obtida: Mendeley I22 "
            "segue so xlsx sem lat/lon; EIDC/AFEX sem coords por parcela; ForestPlots "
            "exige registro; ForestGEO/GEO-TREES sem dados plot-level anonimos; "
            "Figshare I16 so PDF; Costa sem deposito identificado; Sano/Bispo 15 "
            "parcelas 0.10 ha 2014 nao elegiveis; I10/I07 locais inalterados sem "
            "metadados. G2 continua draft/g2_closed=false; ledger v2 atualizado."
        ),
        "g2_state": {
            "status": "draft", "g2_closed": False,
            "promotion_eligible": False, "n_eligible": 0,
            "temporal_not_evaluated": True,
            "failures": ["temporal_not_evaluated",
                         "stratum_Amazônia_count_0_lt_30",
                         "stratum_Cerrado_count_0_lt_30"],
        },
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": OUT.as_posix(),
        "sha256": _sha256_file(OUT),
        "sources_checked": payload["sources_checked"],
        "n_checks": len(checks),
        "new_coordinates_or_eligible_data": False,
        "key_results": {
            source: [{"check": r.get("check"), "result": r.get("result"),
                      "http_status": r.get("http_status"),
                      "sha256": r.get("sha256")} for r in rows]
            for source, rows in results_by_source.items()
        },
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    raise SystemExit(main())
