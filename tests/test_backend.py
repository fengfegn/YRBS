from backend.app import app


def test_overview_and_quality_agree():
    client = app.test_client()
    assert client.get('/api/health').get_json()['status'] == 'ok'
    overview = client.get('/api/overview').get_json()
    quality = client.get('/api/quality').get_json()
    assert sum(row['record_count'] for row in overview['surveys']) == 105694
    assert overview['surveys'] == [
        {'survey_year': row['survey_year'], 'record_count': row['record_count']}
        for row in quality['survey_quality']
    ]
    assert len(overview['prevalence']) == 14


def test_trends_and_association_expose_uncertainty():
    client = app.test_client()
    rows = client.get('/api/trends?outcome=obesity_code&series=crude').get_json()['prevalence']
    assert len(rows) == 7
    assert all(row['ci_low'] <= row['estimate'] <= row['ci_high'] and row['unweighted_n'] > 0 for row in rows)
    groups = client.get('/api/associations?topic=demographic&year=2025').get_json()['estimates']
    assert groups and all('predictor_field' in row and row['unweighted_n'] > 0 for row in groups)
    assert client.get('/api/associations?year=invalid').status_code == 400
    assert client.get('/api/trends?series=invalid').status_code == 400


def test_forecast_uses_all_waves_without_fabricated_intervals():
    client = app.test_client()
    assert client.post('/api/predict', json={}).status_code == 410
    data = client.get('/api/forecast?basis=all').get_json()
    assert len(data['history']) == 14
    assert len(data['forecasts']) == 2
    assert all(row['forecast_year'] == 2026 and 'interval_low' not in row for row in data['forecasts'])
    overview = client.get('/api/overview').get_json()['prevalence']
    for row in data['history']:
        match = next(item for item in overview if item['survey_year'] == row['survey_year']
                     and item['outcome_field'] == row['outcome_field'])
        assert abs(row['estimate'] - match['estimate']) < 1e-9
    assert client.get('/api/forecast?basis=early').status_code == 400
