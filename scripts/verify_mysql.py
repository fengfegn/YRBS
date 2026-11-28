"""Compare the MySQL copy against the local research datasets and results."""
from __future__ import annotations

import json
import hashlib
from pathlib import Path

import pandas as pd

from import_mysql import YEARS, database_connection, sha256


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    expected = pd.read_csv(root / "reports" / "statistics" / "yearly_prevalence.csv")
    with database_connection() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT survey_year, COUNT(*) FROM yrbs_student_record GROUP BY survey_year ORDER BY survey_year")
        counts = dict(cursor.fetchall())
        for year in YEARS:
            local_count = len(pd.read_parquet(root / "data" / "cleaned" / f"yrbs_{year}.parquet"))
            if counts.get(year) != local_count:
                raise ValueError(f"{year}: MySQL and local record counts differ")
        cursor.execute("""SELECT survey_year, outcome_field, series_code, estimate, unweighted_n
                          FROM stat_yearly_prevalence
                          WHERE statistical_run_id=(SELECT statistical_run_id FROM statistical_run
                                                    WHERE is_active=1 AND status='accepted')""")
        rows = cursor.fetchall()
        if len(rows) != len(expected):
            raise ValueError("MySQL and local prevalence row counts differ")
        for year, field, series, estimate, sample_n in rows:
            match = expected[(expected.survey_year == year) & (expected.outcome == field.removesuffix('_code'))
                             & (expected.series == series)]
            if len(match) != 1 or abs(float(match.iloc[0].estimate) - float(estimate)) > 1e-9 or int(match.iloc[0].unweighted_n) != sample_n:
                raise ValueError(f"MySQL prevalence mismatch: {year}, {field}, {series}")
        forecast_dir = root / "reports" / "forecast"
        forecast_path = forecast_dir / "forecast_results.csv"
        forecast_key = hashlib.sha256((sha256(forecast_path) + sha256(forecast_dir / "forecast_metadata.json")).encode()).hexdigest()
        cursor.execute("""SELECT outcome_field, forecast_year, model_name, estimate, backtest_points
                          FROM forecast_experiment_result WHERE forecast_run_key=%s""", (forecast_key,))
        forecasts = cursor.fetchall()
        expected_forecasts = pd.read_csv(forecast_path)
        if len(forecasts) != len(expected_forecasts):
            raise ValueError("MySQL and local forecast row counts differ")
        for field, year, model, estimate, points in forecasts:
            match = expected_forecasts[(expected_forecasts.outcome == field.removesuffix('_code'))
                                       & (expected_forecasts.forecast_year == year)]
            if (len(match) != 1 or match.iloc[0].model_name != model
                    or abs(float(match.iloc[0].estimate) - float(estimate)) > 1e-9
                    or int(match.iloc[0].backtest_points) != points):
                raise ValueError(f"MySQL forecast mismatch: {field}, {year}")
    print(json.dumps({"years": len(counts), "student_records": sum(counts.values()),
                      "verified_prevalence_rows": len(rows), "verified_forecast_rows": len(forecasts)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
