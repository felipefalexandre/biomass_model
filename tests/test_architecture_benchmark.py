import json

import numpy as np
import pandas as pd

from biomass_model.architecture_benchmark import (
    CANDIDATES,
    run_architecture_benchmark,
)


def _fixture(n=48):
    rows = []
    for i in range(n):
        source = "A" if i < n // 2 else "B"
        biome = "Cerrado" if i % 3 == 0 else "Amazonia"
        cls = 3 if biome == "Amazonia" else (4 if i % 6 else 15)
        block = i // 12
        s2_ndvi = 0.25 + 0.5 * (i % 12) / 12.0
        rows.append({
            "lon": -50.0 + block * 2.0 + (i % 12) * 0.01,
            "lat": -15.0 + (i % 12) * 0.01,
            "source": source, "biome": biome,
            "fitofisionomia_group": "forest" if biome == "Amazonia" else "savanna",
            "mapbiomas_class": cls, "s2_ndvi": s2_ndvi,
            "s2_red": 0.1 + 0.01 * (i % 5),
            "clim_precip_annual_mm": 1200 + i,
            "agb_total_mg_ha": 20 + 150 * s2_ndvi + (40 if biome == "Amazonia" else 0),
        })
    return pd.DataFrame(rows)


def test_architecture_benchmark_protocol_report_no_winner(tmp_path):
    csv = tmp_path / "ready.csv"
    _fixture().to_csv(csv, index=False)
    report = run_architecture_benchmark(
        csv, out_json=tmp_path / "bench.json", n_estimators=5,
        candidates=CANDIDATES, fold_schemes=("spatial", "loso"),
    )
    assert report["schema_version"] == "architecture_benchmark_v1"
    assert report["winner"] is None
    assert report["registry_changed"] is False
    assert "G2/R-06" in report["decision"]
    for scheme in ("spatial", "loso"):
        assert scheme in report["fold_schemes"]
        for cand in CANDIDATES:
            item = report["fold_schemes"][scheme]["candidates"][cand]
            assert item["oof_coverage"] == 1.0
            assert item["overall"]["n"] == 48
            assert item["by_range"]
            assert item["by_class"]
            assert item["by_fold"]
            by_stratum = [g for g in item["by_group"]
                          if g["group_col"] == "biome"]
            assert any(g["group"] == "Amazonia" and g["n"] > 0 for g in by_stratum)
    assert json.loads((tmp_path / "bench.json").read_text(encoding="utf-8"))["winner"] is None


def test_architecture_benchmark_no_test_target_leak(tmp_path):
    frame = _fixture(30)
    folds = [{"train_idx": np.arange(0, 24), "test_idx": np.arange(24, 30)}]
    from biomass_model.architecture_benchmark import _evaluate_candidate

    base = _evaluate_candidate(
        frame, folds, target_col="agb_total_mg_ha", candidate="baseline_rf",
        seed=5, n_estimators=5,
    )
    changed = frame.copy()
    changed.loc[24:, "agb_total_mg_ha"] = 9999.0
    other = _evaluate_candidate(
        changed, folds, target_col="agb_total_mg_ha", candidate="baseline_rf",
        seed=5, n_estimators=5,
    )
    assert base["by_fold"][0]["n_train"] == 24
    assert base["by_fold"][0]["n_test"] == 6
    assert other["by_fold"][0]["n_train"] == 24
