import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from biomass_model.validation.source_eval import evaluate_leave_one_source_out


class _RecordingModel:
    def __init__(self, log):
        self.log = log

    def fit(self, X, y):
        self.log.append({"fit_n": int(len(y))})
        self.mean = float(np.mean(y))
        return self

    def predict(self, X):
        return np.full(len(X), self.mean)


def _fixture():
    rows = []
    for source, offset in (("A", 0.0), ("B", 10.0), ("C", 20.0)):
        for i in range(6):
            x = float(i)
            rows.append({
                "source": source,
                "lon": -50.0 + i * 0.1 + offset,
                "lat": -15.0,
                "x_feature": x,
                "agb_mg_ha": 2.0 * x + offset,
            })
    return pd.DataFrame(rows)


def test_loso_report_metrics_by_source_fold_n_and_oof_coverage():
    frame = _fixture()
    seen_train_sources = []
    fits = []

    def preprocess(train, test):
        # ajuste de scaler SOMENTE no treino do fold
        seen_train_sources.append(set(train["source"].astype(str)))
        mean = float(train["x_feature"].mean())
        train = train.assign(x_feature=train["x_feature"] - mean)
        test = test.assign(x_feature=test["x_feature"] - mean)
        return train, test

    report = evaluate_leave_one_source_out(
        frame, source_col="source", target_col="agb_mg_ha",
        feature_cols=["x_feature"], model_factory=lambda: Ridge(alpha=1e-6),
        preprocess_fn=preprocess,
    )
    assert report["n"] == len(frame)
    assert report["n_oof"] == len(frame)
    assert report["oof_coverage"] == 1.0
    assert set(report["by_source"]) == {"A", "B", "C"}
    assert len(report["folds"]) == 3
    for fold in report["folds"]:
        assert fold["held_out_source"] not in fold["train_sources"]
        assert fold["test_sources"] == [fold["held_out_source"]]
        assert fold["n_test"] == 6
        assert fold["n"] == 6
        assert fold["rmse"] is not None
    for sources in seen_train_sources:
        assert len(sources) == 2  # apenas as duas fontes de treino
    assert report["leakage_checks"]["sources_disjoint"] is True


def test_loso_preprocess_never_receives_heldout_source():
    frame = _fixture()
    calls = []

    def preprocess(train, test):
        calls.append((set(train["source"]), set(test["source"])))
        return train, test

    report = evaluate_leave_one_source_out(
        frame, source_col="source", target_col="agb_mg_ha",
        feature_cols=["x_feature", "lon", "lat"],
        model_factory=lambda: Ridge(alpha=1e-6), preprocess_fn=preprocess,
    )
    for train_sources, test_sources in calls:
        assert train_sources.isdisjoint(test_sources)
        assert len(test_sources) == 1
    assert len(report["folds"]) == 3

def test_loso_return_oof_rows_aligns_with_sources_without_leakage():
    frame = _fixture()
    report = evaluate_leave_one_source_out(
        frame, source_col="source", target_col="agb_mg_ha",
        feature_cols=["x_feature"], model_factory=lambda: Ridge(alpha=1e-6),
        return_oof=True,
    )
    assert len(report["oof_rows"]) == len(frame)
    assert report["n_oof"] == len(frame)
    for row in report["oof_rows"]:
        assert set(row) >= {"index", "source", "observed", "predicted"}
        assert row["source"] in {"A", "B", "C"}
        assert np.isfinite(row["predicted"])
        expected = float(frame.loc[row["index"], "agb_mg_ha"])
        assert row["observed"] == expected
    default = evaluate_leave_one_source_out(
        frame, source_col="source", target_col="agb_mg_ha",
        feature_cols=["x_feature"], model_factory=lambda: Ridge(alpha=1e-6),
    )
    assert "oof_rows" not in default
