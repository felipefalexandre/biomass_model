"""Feature store: base unica e reutilizavel de features por observacao/area.

Camadas (layers) armazenadas em CSV por `observation_id`:
- observations: metadados + alvo (fonte da verdade);
- static: S2/MapBiomas/terreno do ano do inventario;
- veg: indices multi-ano (tendencia/media);
- climate/gedi/als: outras features estruturais/temporais.

Idempotente e incremental:
- `register_observations` faz upsert;
- `upsert_layer` faz upsert por observation_id;
- `missing(layer)` lista observacoes sem aquela camada;
- `build` recomputa so o que falta (ou tudo com force), e um novo layer cobre todos os pontos.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

#: metadados que ficam so na camada de observacoes (nao sao features)
META_COLUMNS = {
    "lon", "lat", "agb_mg_ha", "agbd", "agb_uncertainty_mg_ha", "site", "source",
    "source_version", "observation_type", "reference_date", "year", "biome",
    "fitofisionomia", "fitofisionomia_group", "model_status", "license", "citation",
    "geometry_wkt", "crs", "support_area_ha", "evidence_tier", "fit_for_use",
    "feature_na", "mapbiomas_class",
}


class FeatureStore:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.layers_dir = self.root / "layers"
        self.layers_dir.mkdir(parents=True, exist_ok=True)

    @property
    def observations_path(self) -> Path:
        return self.root / "observations.csv"

    @property
    def manifest_path(self) -> Path:
        return self.root / "manifest.json"

    def observations(self) -> pd.DataFrame:
        p = self.observations_path
        return pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["observation_id"])

    def register_observations(self, frame: pd.DataFrame) -> int:
        if "observation_id" not in frame.columns:
            raise ValueError("frame sem observation_id")
        target_version = frame.attrs.get("target_version")
        woody_policy = frame.attrs.get("woody_fallback_policy")
        excluded_fallback = frame.attrs.get("excluded_woody_fallback")
        # a camada de observacoes guarda metadados/alvo; features vao para os layers
        drop = [c for c in frame.columns
                if c.startswith(("s2_", "s1_", "ls_", "mb_", "era5_", "clim_", "als_", "veg_"))
                or c in ("elev", "slope", "aspect", "feature_na")]
        frame = frame.drop(columns=drop, errors="ignore")
        if self.observations_path.exists():
            merged = pd.concat([pd.read_csv(self.observations_path), frame], ignore_index=True)
            merged = merged.drop_duplicates("observation_id", keep="last")
        else:
            merged = frame.drop_duplicates("observation_id")
        merged.to_csv(self.observations_path, index=False, encoding="utf-8")
        if target_version or woody_policy:
            man = (json.loads(self.manifest_path.read_text(encoding="utf-8"))
                   if self.manifest_path.exists() else {"layers": {}})
            man["target"] = {
                "version": str(target_version) if target_version else None,
                "woody_fallback_policy": (
                    str(woody_policy) if woody_policy is not None else None
                ),
                "excluded_woody_fallback": int(len(excluded_fallback or [])),
                "updated": datetime.now(timezone.utc).isoformat(),
            }
            self.manifest_path.write_text(
                json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8",
            )
        return len(merged)

    def layer_path(self, name: str) -> Path:
        return self.layers_dir / f"{name}.csv"

    def read_layer(self, name: str) -> pd.DataFrame:
        p = self.layer_path(name)
        return pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["observation_id"])

    def upsert_layer(self, name: str, frame: pd.DataFrame, *, version: str,
                     params: dict | None = None) -> int:
        if "observation_id" not in frame.columns:
            raise ValueError(f"layer {name} sem observation_id")
        frame = frame.copy()
        if name != "observations":
            drop = [c for c in frame.columns if c in META_COLUMNS and c != "observation_id"]
            if drop:
                frame = frame.drop(columns=drop)
        p = self.layer_path(name)
        if p.exists():
            merged = pd.concat([pd.read_csv(p), frame], ignore_index=True)
            merged = merged.drop_duplicates("observation_id", keep="last")
        else:
            merged = frame.drop_duplicates("observation_id")
        merged.to_csv(p, index=False, encoding="utf-8")
        self._record(name, version, params, len(merged))
        return len(merged)

    def missing(self, name: str) -> list[str]:
        obs = set(self.observations()["observation_id"])
        have = set(self.read_layer(name)["observation_id"])
        return sorted(obs - have)

    def layer_names(self) -> list[str]:
        return sorted(p.stem for p in self.layers_dir.glob("*.csv"))

    def export(self, layers: list[str] | None = None) -> pd.DataFrame:
        out = self.observations()
        out = out.drop(columns=[c for c in out.columns if c.startswith("feature_na")],
                       errors="ignore")
        for name in layers or self.layer_names():
            layer = self.read_layer(name)
            if layer.empty:
                continue
            cols = [c for c in layer.columns if c != "observation_id"
                    and not c.startswith("feature_na")]
            out = out.merge(layer[["observation_id", *cols]], on="observation_id", how="left")
        # Deriva indices espectrais (SAVI/MSAVI2/OSAVI/GNDVI/VARI/VIG/PSRI/PSSR/NDPI/
        # kNDVI/AFRI) a partir das bandas S2 ja presentes, sem reextrair (docs/113).
        from .spectral_indices import add_spectral_indices

        out = add_spectral_indices(out, prefix="s2")
        # QC temporal: offset do ano do S2 em relacao ao ano da parcela. Camadas antigas
        # nao gravaram a coluna; ela e derivavel quando feature_year existe (docs/122).
        if "feature_year" in out.columns:
            year = None
            if "year" in out.columns:
                year = pd.to_numeric(out["year"], errors="coerce")
            if "reference_date" in out.columns:
                ref = pd.to_datetime(out["reference_date"], errors="coerce").dt.year
                year = ref if year is None else year.fillna(ref)
            if year is not None:
                derived = pd.to_numeric(out["feature_year"], errors="coerce") - year
                if "feature_year_offset" in out.columns:
                    current = pd.to_numeric(out["feature_year_offset"], errors="coerce")
                    out["feature_year_offset"] = current.fillna(derived)
                else:
                    out["feature_year_offset"] = derived
        from .agb_total import plausibility_qa

        qa_col = ("agb_total_mg_ha" if "agb_total_mg_ha" in out.columns
                  else "agb_mg_ha")
        if qa_col in out.columns:
            out, _ = plausibility_qa(out, value_col=qa_col)
        manifest = (json.loads(self.manifest_path.read_text(encoding="utf-8"))
                    if self.manifest_path.exists() else {})
        target_info = manifest.get("target") or {}
        if target_info.get("version"):
            out.attrs["target_version"] = target_info["version"]
        if target_info.get("woody_fallback_policy"):
            out.attrs["woody_fallback_policy"] = target_info["woody_fallback_policy"]
        return out

    def status(self) -> dict:
        return {
            "root": str(self.root),
            "n_observations": int(len(self.observations())),
            "layers": {name: {"rows": int(len(self.read_layer(name))),
                              "missing": len(self.missing(name))}
                       for name in self.layer_names()},
            "manifest": (json.loads(self.manifest_path.read_text(encoding="utf-8"))
                         if self.manifest_path.exists() else {}),
        }

    def stale_versions(self, expected: dict[str, str]) -> dict[str, str]:
        """Compara a versao registrada de cada camada com a esperada.

        Retorna ``{layer: motivo}`` para camadas ausentes/desatualizadas.
        """
        man = (json.loads(self.manifest_path.read_text(encoding="utf-8"))
               if self.manifest_path.exists() else {})
        layers = man.get("layers", {})
        out: dict[str, str] = {}
        for name, version in expected.items():
            rec = layers.get(name)
            if rec is None:
                out[name] = "ausente"
            elif str(rec.get("version")) != str(version):
                out[name] = f"versao {rec.get('version')} != {version}"
        return out

    def _record(self, name: str, version: str, params: dict | None, rows: int) -> None:
        man = (json.loads(self.manifest_path.read_text(encoding="utf-8"))
               if self.manifest_path.exists() else {"layers": {}})
        man["layers"][name] = {
            "version": str(version), "params": params or {}, "rows": int(rows),
            "updated": datetime.now(timezone.utc).isoformat(),
        }
        self.manifest_path.write_text(json.dumps(man, indent=2, ensure_ascii=False),
                                      encoding="utf-8")
