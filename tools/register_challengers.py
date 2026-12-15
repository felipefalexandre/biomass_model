"""Registra no champion/challenger os modelos S2 strict e Landsat (2026-12-15).

Status inicial sempre ``challenger`` (nenhum champion). Os arquivos de métricas
são copiados para `data/reference/model_registry/metrics/` (pequenos, versionados)
e o `registry.json` versionado fica em `data/reference/model_registry/`; os
`.joblib`/predições continuam em `data/processed/` (fora do Git), com caminhos
relativos quando possível (ADR-0033, docs/127).
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from biomass_model.model_registry import register_model

BASE = Path("data/processed/features/train_611_temporal")

#: model_id -> (diretório, arquivo-base, notas).
MODELS: dict[str, tuple[str, str, str]] = {
    "s2_strict_amazon_baseline": (
        "models_strict", "amazon_baseline",
        "S2+clima/ERA5+terreno+MapBiomas strict; alvo AGB total; CV espacial com buffer; challenger."),
    "s2_strict_amazon_maraca": (
        "models_strict", "amazon_maraca",
        "S2 strict + 6 células Maracá treino; holdout Maracá interno (3 células); challenger."),
    "s2_strict_cerrado": (
        "models_strict", "cerrado",
        "S2 strict Cerrado; classes de vegetação; challenger."),
    "s2_strict_matched_amazon_baseline": (
        "models_strict_ls_matched", "amazon_baseline",
        "Baseline S2 strict nas MESMAS linhas válidas de Landsat (referência pareada)."),
    "s2_strict_matched_amazon_maraca": (
        "models_strict_ls_matched", "amazon_maraca",
        "Baseline S2 strict pareado (mesmas linhas de Landsat) com 6 células Maracá."),
    "s2_landsat_amazon_baseline": (
        "models_strict_ls", "amazon_baseline",
        "S2 strict + 32 features Landsat C2 L2; ganho CV modesto; challenger."),
    "s2_landsat_amazon_maraca": (
        "models_strict_ls", "amazon_maraca",
        "S2 strict + Landsat + Maracá treino; melhor CV/Maracá interno; challenger."),
    "s2_landsat_cerrado": (
        "models_strict_ls", "cerrado",
        "S2 strict + Landsat Cerrado; ganho CV pequeno; challenger."),
    "landsat_ref_amazon_baseline": (
        "models_landsat_ref", "amazon_baseline",
        "Referência histórica só Landsat+terreno+MapBiomas (sem S2/clima/ERA5); avaliada em PLOS/CEDA/FN; fraca."),
    "landsat_ref_amazon_maraca": (
        "models_landsat_ref", "amazon_maraca",
        "Referência histórica Landsat + Maracá; avaliação pré-2017; challenger."),
    "landsat_ref_cerrado": (
        "models_landsat_ref", "cerrado",
        "Referência histórica Landsat Cerrado; CV negativa; não promover."),
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--registry", default="data/reference/model_registry")
    ap.add_argument("--metrics-copy-dir",
                    default="data/reference/model_registry/metrics")
    args = ap.parse_args()
    registry = Path(args.registry)
    metrics_copy = Path(args.metrics_copy_dir)
    metrics_copy.mkdir(parents=True, exist_ok=True)
    count = 0
    for model_id, (subdir, base, notes) in MODELS.items():
        metrics_path = BASE / subdir / f"{base}.metrics.json"
        if not metrics_path.exists():
            print(f"[skip] {model_id}: ausente {metrics_path}")
            continue
        # cópia versionada do metrics JSON (para consulta/auditoria em qualquer clone)
        shutil.copy2(metrics_path, metrics_copy / f"{model_id}.metrics.json")
        common_note = ("Bloqueio de promoção: G2/validação independente CEOS ainda ausente; "
                       "promotion_ready técnico (OOF/buffer) não equivale a promoção.")
        result = register_model(
            metrics_path, registry, model_id=model_id, family="field_first",
            status="challenger", notes=f"{notes} {common_note}",
        )
        count += 1
        rec = result["model"]
        print(f"[challenger] {model_id}: n={rec['n']} r2={rec['metrics'].get('r2')} "
              f"rmse={rec['metrics'].get('rmse')} metrics={rec['metrics_path']}")
    print(f"registrados {count} challengers em {registry / 'registry.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
