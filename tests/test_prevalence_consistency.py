"""Check displayed crude prevalence against the cleaned observations."""
import numpy as np
import pandas as pd

from backend.app import app


def test_crude_prevalence_matches_weighted_observations():
    results = app.test_client().get('/api/overview').get_json()['prevalence']
    for year in [2013, 2015, 2017, 2019, 2021, 2023, 2025]:
        data = pd.read_parquet(f'data/cleaned/yrbs_{year}.parquet')
        for field in ['obesity_code', 'overweight_code']:
            observed = data[data[field].isin([1, 2])]
            estimate = np.average(observed[field].eq(1), weights=observed.survey_weight)
            row = next(r for r in results if r['survey_year'] == year and r['outcome_field'] == field)
            assert row['unweighted_n'] == len(observed)
            assert abs(row['estimate'] - estimate) < 1e-9
