# 180 — Passo 53: auditoria de dependências/supply chain sem rede (D-T73)

**Data:** 2026-12-18 · **Base:** commit `d1c6d05` · **Natureza:** auditoria offline; nada instalado/atualizado; `environment_lock_v1.json` intocado; decisão D-T73 em `docs/135 §21`.

---

## 1. Implementação e resultado

- `src/biomass_model/dependency_audit.py` + `tools/dependency_audit.py` → `data/reference/validation/dependency_audit_v1.json` (`sha256=0201bffa5f0382013cb8b3b8bc55e15af9352da95eb08b380c00bb8f286ac2c1`, 7.572 B; `status=ok`, `network_used=false`, `installed_or_updated=false`).
- **Lock:** `data/reference/environment_lock_v1.json` (`374e369f…`, `environment_lock_v1`, intocado) com 6 pacotes (numpy 2.5.5, pandas 3.1.1, scikit-learn 1.9.1, rasterio 1.5.2, scipy 1.18.1, joblib 1.6.0); `lock_hash_ok=true`, `lock_schema_ok=true`, `lock_packages_present=true`, `lock_versions_match_runtime=true`.
- **Imports do projeto (`src/` + `tools/`):** 17 pacotes de terceiros inventariados (`cdsapi`, `earthaccess`, `geopandas`, `joblib`, `laspy`, `matplotlib`, `netCDF4`, `numpy`, `pandas`, `planetary_computer`, `pyogrio`, `pyproj`, `pystac_client`, `rasterio`, `scipy`, `shapely`, `sklearn`), todos instalados (`all_project_imports_installed=true`); 6 cobertos pelo lock e 11 fora do lock (`imports_not_in_lock` registrados como lacuna de inventário, não drift); 0 ausentes, 0 mismatches de versão.
- **CVE/supply chain:** varredura de vulnerabilidade exige rede/ferramenta externa e decisão do dono → `cve_scan_policy.executed=false`, `requires_network=true`, `owner_decision_required=true`, item externo `CVE-SCAN` em `open_decisions_v2.json` (classe c, pendente); não executada neste lote.
- **Guarda estática:** `source_guard_errors` verifica os próprios módulos/ferramenta (sem imports de rede/subprocesso, sem tokens de instalação/rede, sem chamadas de processo); `source_guard.ok=true`.
- **Testes:** `tests/test_dependency_audit.py` (3 passed): relatório atual ok/lock íntegro/offline/CVE não executado; fixture lock íntegro → ok; pacote importado ausente no runtime → drift com `missing_imports`; versão do lock divergente → drift com `runtime_mismatches`; guarda rejeita fonte fixture com `subprocess`/`pip install`/URL.
- Nenhuma instalação/atualização/rede; `environment_lock_v1.json` byte-idêntico; G2 blocked; D-T17 ativo; 0 champion.
