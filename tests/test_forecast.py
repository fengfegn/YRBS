import numpy as np
import pytest

from scripts.forecast_trends import predict, rolling_backtest


def test_rolling_predictions_use_only_previous_waves():
    years = np.array([2013, 2015, 2017, 2019, 2021])
    values = np.array([0.1, 0.2, 0.3, 0.9, 0.4])
    details, scores = rolling_backtest(years, values)
    first = details.loc[(details.target_year == 2019) & (details.model_name == "linear")].iloc[0]
    assert first.train_through == 2017
    assert first.predicted == pytest.approx(0.4)
    assert first.actual == 0.9
    assert set(scores.n) == {2}


def test_baseline_and_invalid_future_target():
    years = np.array([2013, 2015, 2017])
    values = np.array([0.1, 0.2, 0.25])
    assert predict(years, values, 2026, "last_observed") == 0.25
    with pytest.raises(ValueError):
        predict(years, values, 2017, "linear")
