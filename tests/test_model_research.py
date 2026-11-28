import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from scripts.train_obesity_models import FEATURES, build_pipeline, fit, prepare_data


def test_missing_outcomes_are_excluded_and_counted():
    source = pd.DataFrame({
        **{field: [1, 2, 1] for field in FEATURES},
        "survey_year": [2023, 2023, 2025],
        "obesity_code": [1.0, np.nan, 2.0],
        "survey_weight": [1.0, 1.0, 1.0],
    })
    data, audit = prepare_data(source)
    assert data.obesity_code.tolist() == [1.0, 2.0]
    assert audit.loc[audit.survey_year.eq(2023), "excluded_missing_outcome"].item() == 1


def test_imputer_is_fitted_on_training_rows_only():
    source = pd.DataFrame({
        **{field: [1.0, 1.0, np.nan, 2.0, 2.0, 2.0] for field in FEATURES},
        "survey_year": [2021, 2021, 2021, 2025, 2025, 2025],
        "obesity_code": [1, 2, 1, 2, 2, 2],
        "survey_weight": [1.0] * 6,
    })
    data, _ = prepare_data(source)
    train = data.loc[data.survey_year.eq(2021)]
    holdout = data.loc[data.survey_year.eq(2025)]
    model = fit(build_pipeline(LogisticRegression()), train)
    imputer = model.named_steps["preprocess"].named_transformers_["categorical"].named_steps["imputer"]
    assert all(value == 1 for value in imputer.statistics_)
    assert len(model.predict_proba(holdout[FEATURES])) == 3
