import json

import pandas as pd
import pytest

from scripts.import_mysql import import_forecast, import_model


class RecordingCursor:
    def __init__(self):
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def execute(self, sql, params=None):
        self.calls.append((sql, params))

    def executemany(self, sql, params):
        self.calls.append((sql, params))


class RecordingConnection:
    def __init__(self):
        self.recording_cursor = RecordingCursor()
        self.committed = False

    def cursor(self):
        return self.recording_cursor

    def commit(self):
        self.committed = True


def write_model_artifacts(root):
    model_dir = root / "reports" / "ml"
    model_dir.mkdir(parents=True)
    metrics = dict(model_name="model", roc_auc=0.6, pr_auc=0.2, precision=0.0, recall=0.0, f1=0.0)
    metadata = dict(selected_model="model", train_years=[2021, 2023], test_year=2025, metrics=metrics)
    (model_dir / "model_metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    pd.DataFrame([metrics]).to_csv(model_dir / "holdout_metrics.csv", index=False)
    pd.DataFrame([{**metrics, "roc_auc": 0.9}]).to_csv(model_dir / "model_comparison.csv", index=False)
    return model_dir


def test_model_import_uses_holdout_not_validation(tmp_path):
    write_model_artifacts(tmp_path)
    connection = RecordingConnection()

    import_model(tmp_path, connection)

    sql, params = connection.recording_cursor.calls[0]
    assert "INSERT INTO ml_model_result" in sql
    assert params[4] == "2025"
    assert params[5] == 0.6
    assert connection.committed


def test_model_import_rejects_inconsistent_holdout(tmp_path):
    model_dir = write_model_artifacts(tmp_path)
    holdout = pd.read_csv(model_dir / "holdout_metrics.csv")
    holdout.loc[0, "roc_auc"] = 0.7
    holdout.to_csv(model_dir / "holdout_metrics.csv", index=False)
    connection = RecordingConnection()

    with pytest.raises(ValueError, match="inconsistent holdout metric"):
        import_model(tmp_path, connection)
    assert not connection.recording_cursor.calls
    assert not connection.committed


def test_forecast_import_uses_point_estimates_and_backtests(tmp_path):
    folder = tmp_path / "reports" / "forecast"
    folder.mkdir(parents=True)
    pd.DataFrame([
        dict(outcome=outcome, forecast_year=2026, model_name="last_observed", estimate=estimate,
             mae=0.01, rmse=0.02, backtest_points=4)
        for outcome, estimate in [("obesity", 0.14), ("overweight", 0.13)]
    ]).to_csv(folder / "forecast_results.csv", index=False)
    (folder / "forecast_metadata.json").write_text(json.dumps({"caution": "No prediction interval"}), encoding="utf-8")
    connection = RecordingConnection()

    import_forecast(tmp_path, connection)

    sql, params = connection.recording_cursor.calls[0]
    assert "forecast_experiment_result" in sql
    assert len(params) == 2
    assert {row[1] for row in params} == {"obesity_code", "overweight_code"}
    assert all(row[7] == 4 and row[8] == "No prediction interval" for row in params)
    assert connection.committed
