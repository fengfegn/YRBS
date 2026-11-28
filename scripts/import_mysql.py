"""Initialize and idempotently import YRBS cleaned data and accepted result artifacts."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pandas as pd
import pymysql
from dotenv import load_dotenv

YEARS = [2013, 2015, 2017, 2019, 2021, 2023, 2025]
STUDENT_FIELDS = [
    "survey_year", "source_row", "bmi_percentile", "psu", "age_code", "sex_code", "grade_code", "daily_pe_code",
    "obesity_code", "overweight_code", "inactive_7d_code", "active_7d_code", "soda_twice_daily_code",
    "no_vegetables_code", "vegetables_daily_code", "vegetables_twice_daily_code", "stratum", "survey_weight",
    "height_value", "weight_value",
]
FIELD_INFO = {
    "bmi_percentile": ("BMI percentile", "body", "decimal", "BMI percentile for age and sex", 0),
    "psu": ("Primary sampling unit", "design", "integer", "YRBS primary sampling unit", 1),
    "age_code": ("Age", "demographic", "code", "Student age category", 0),
    "sex_code": ("Sex", "demographic", "code", "Student sex category", 0),
    "grade_code": ("Grade", "demographic", "code", "School grade category", 0),
    "daily_pe_code": ("Daily physical education", "activity", "code", "Attended PE on all five school days", 0),
    "obesity_code": ("Obesity", "outcome", "code", "BMI percentile at or above 95", 0),
    "overweight_code": ("Overweight", "outcome", "code", "BMI percentile at or above 85 and below 95", 0),
    "inactive_7d_code": ("Inactive in past week", "activity", "code", "No qualifying activity in past week", 0),
    "active_7d_code": ("Active all seven days", "activity", "code", "Qualifying activity all seven days", 0),
    "soda_twice_daily_code": ("Soda twice daily", "diet", "code", "Soda or pop two or more times daily", 0),
    "no_vegetables_code": ("No vegetables", "diet", "code", "Did not eat vegetables", 0),
    "vegetables_daily_code": ("Vegetables daily", "diet", "code", "Ate vegetables daily", 0),
    "vegetables_twice_daily_code": ("Vegetables twice daily", "diet", "code", "Ate vegetables two or more times daily", 0),
    "stratum": ("Sampling stratum", "design", "integer", "YRBS sampling stratum", 1),
    "survey_weight": ("Survey weight", "design", "decimal", "YRBS survey analysis weight", 1),
    "height_value": ("Height", "body", "decimal", "Self-reported height in meters", 0),
    "weight_value": ("Weight", "body", "decimal", "Self-reported weight in kilograms", 0),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def database_connection(with_database: bool = True):
    load_dotenv()
    args = dict(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"), port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"), password=os.environ["MYSQL_PASSWORD"],
        charset="utf8mb4", autocommit=False,
    )
    if with_database:
        args["database"] = os.getenv("MYSQL_DATABASE", "yrbs_obesity_analysis")
    return pymysql.connect(**args)


def execute_schema(project_root: Path) -> None:
    with database_connection(False) as connection, connection.cursor() as cursor:
        sql = (project_root / "database" / "schema.sql").read_text(encoding="utf-8")
        for statement in sql.split(";"):
            if statement.strip():
                cursor.execute(statement)
        connection.commit()


def as_records(frame: pd.DataFrame, fields: list[str]) -> list[tuple]:
    clean = frame.loc[:, fields].astype(object).where(pd.notna(frame.loc[:, fields]), None)
    return [tuple(row) for row in clean.itertuples(index=False, name=None)]


def ensure_dictionary(cursor) -> None:
    sql = """INSERT INTO yrbs_field_dictionary(field_name, display_name, domain_name, data_type, official_definition, is_design_field)
             VALUES (%s,%s,%s,%s,%s,%s)
             ON DUPLICATE KEY UPDATE display_name=VALUES(display_name), official_definition=VALUES(official_definition)"""
    cursor.executemany(sql, [(name, *values) for name, values in FIELD_INFO.items()])
    code_rows = []
    for field in [name for name in FIELD_INFO if name.endswith("_code")]:
        if field == "age_code":
            codes = [(str(i), label) for i, label in enumerate(["12 or younger", "13", "14", "15", "16", "17", "18 or older"], 1)]
        elif field == "grade_code":
            codes = [(str(i), label) for i, label in enumerate(["9th grade", "10th grade", "11th grade", "12th grade", "ungraded/other"], 1)]
        elif field == "sex_code":
            codes = [("1", "female"), ("2", "male")]
        else:
            codes = [("1", "yes"), ("2", "no")]
        code_rows.extend((field, code, label, index + 1) for index, (code, label) in enumerate(codes))
    cursor.executemany("""INSERT INTO yrbs_codebook(field_name,code_value,label_text,sort_order) VALUES (%s,%s,%s,%s)
                       ON DUPLICATE KEY UPDATE label_text=VALUES(label_text), sort_order=VALUES(sort_order)""", code_rows)


def import_students(project_root: Path, connection) -> None:
    cleaned = project_root / "data" / "cleaned"
    with connection.cursor() as cursor:
        ensure_dictionary(cursor)
        for year in YEARS:
            path = cleaned / f"yrbs_{year}.parquet"
            asset_hash = sha256(path)
            cursor.execute("SELECT import_batch_id,status FROM data_import_batch WHERE asset_type='cleaned_parquet' AND asset_name=%s AND asset_sha256=%s", (path.name, asset_hash))
            existing = cursor.fetchone()
            if existing and existing[1] == "succeeded":
                continue
            cursor.execute("INSERT INTO data_import_batch(asset_type,asset_name,asset_sha256,status) VALUES ('cleaned_parquet',%s,%s,'loading')", (path.name, asset_hash))
            batch_id = cursor.lastrowid
            frame = pd.read_parquet(path)
            cursor.execute("""INSERT INTO yrbs_survey(survey_year,source_asset,record_count,source_sha256) VALUES (%s,%s,%s,%s)
                           ON DUPLICATE KEY UPDATE source_asset=VALUES(source_asset),record_count=VALUES(record_count),source_sha256=VALUES(source_sha256)""", (year, str(path.relative_to(project_root)), len(frame), asset_hash))
            cursor.execute("DELETE FROM yrbs_student_record WHERE survey_year=%s", (year,))
            placeholders = ",".join(["%s"] * (len(STUDENT_FIELDS) + 1))
            sql = f"INSERT INTO yrbs_student_record({','.join(STUDENT_FIELDS)},import_batch_id) VALUES ({placeholders})"
            records = [row + (batch_id,) for row in as_records(frame, STUDENT_FIELDS)]
            cursor.executemany(sql, records)
            cursor.execute("UPDATE data_import_batch SET status='succeeded',row_count=%s WHERE import_batch_id=%s", (len(frame), batch_id))
        connection.commit()


def import_statistics(project_root: Path, connection) -> None:
    report_dir = project_root / "reports" / "statistics"
    artifacts = [report_dir / name for name in ["yearly_prevalence.csv", "yearly_trend.csv", "obesity_association_estimates.csv", "obesity_association_tests.csv", "analysis_sample_audit.csv", "sex_grade_standardization_reference.csv", "statistical_analysis_acceptance_report.md"]]
    run_key = hashlib.sha256("".join(sha256(path) for path in artifacts).encode()).hexdigest()
    with connection.cursor() as cursor:
        cursor.execute("SELECT statistical_run_id FROM statistical_run WHERE run_key=%s AND status='accepted'", (run_key,))
        if cursor.fetchone():
            return
        cursor.execute("DELETE FROM statistical_run WHERE run_key=%s AND status<>'accepted'", (run_key,))
        cursor.execute("INSERT INTO statistical_run(run_key,status,is_active,method_summary,notebook_path) VALUES (%s,'loading',0,%s,%s)", (run_key, "Validated design-weighted Taylor estimates, Wald F tests, and trend sensitivity results.", "notebooks/03_yrbs_formal_statistical_analysis.ipynb"))
        run_id = cursor.lastrowid
        outcome_map = {"obesity": "obesity_code", "overweight": "overweight_code"}
        prevalence = pd.read_csv(report_dir / "yearly_prevalence.csv")
        cursor.executemany("""INSERT INTO stat_yearly_prevalence VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", [
            (run_id, int(r.survey_year), outcome_map[r.outcome], r.series, float(r.estimate), float(r.se), float(r.ci_low), float(r.ci_high), float(r.weighted_denominator), int(r.unweighted_n), int(r.design_df)) for r in prevalence.itertuples(index=False)
        ])
        trend = pd.read_csv(report_dir / "yearly_trend.csv")
        cursor.executemany("INSERT INTO stat_trend_result VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", [
            (run_id, outcome_map[r.outcome], r.series, *[float(getattr(r, name)) if "df" not in name else int(getattr(r, name)) for name in ["annual_change_pct_points","slope_se_pct_points","linear_t_value","linear_df","linear_p_value","quadratic_coefficient_pct_points","quadratic_t_value","quadratic_df","quadratic_p_value"]]) for r in trend.itertuples(index=False)
        ])
        estimate = pd.read_csv(report_dir / "obesity_association_estimates.csv")
        cursor.executemany("INSERT INTO stat_association_estimate VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", [
            (run_id, int(r.survey_year), r.topic, r.predictor, str(r.group_code), r.group_label, float(r.estimate), float(r.se), float(r.ci_low), float(r.ci_high), int(r.unweighted_n), float(r.weighted_denominator)) for r in estimate.itertuples(index=False)
        ])
        tests = pd.read_csv(report_dir / "obesity_association_tests.csv")
        cursor.executemany("INSERT INTO stat_association_test VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", [
            (run_id, int(r.survey_year), r.topic, r.predictor, None if pd.isna(r.wald_f) else float(r.wald_f), int(r.df_num), int(r.df_denom), None if pd.isna(r.p_value) else float(r.p_value), None if pd.isna(r.excluded_sparse_groups) else r.excluded_sparse_groups) for r in tests.itertuples(index=False)
        ])
        audit = pd.read_csv(report_dir / "analysis_sample_audit.csv")
        cursor.executemany("INSERT INTO stat_analysis_sample_audit VALUES (%s,%s,%s,%s,%s,%s,%s)", [
            (run_id, int(r.survey_year), outcome_map[r.outcome], int(r.total_rows), int(r.excluded_outcome_missing), int(r.analyzed_unweighted_n), float(r.outcome_missing_rate_pct)) for r in audit.itertuples(index=False)
        ])
        reference = pd.read_csv(report_dir / "sex_grade_standardization_reference.csv")
        cursor.executemany("INSERT INTO stat_standardization_reference VALUES (%s,'sex_grade_2013_regular_grades',%s,%s)", [(run_id, str(row["_group"]), float(row["standard_weight"])) for _, row in reference.iterrows()])
        cursor.execute("UPDATE statistical_run SET is_active=0 WHERE is_active=1")
        cursor.execute("UPDATE statistical_run SET status='accepted',is_active=1,accepted_at=NOW() WHERE statistical_run_id=%s", (run_id,))
        connection.commit()


def import_model(project_root: Path, connection) -> None:
    model_dir = project_root / "reports" / "ml"
    with connection.cursor() as cursor:
        metadata_path = model_dir / "model_metadata.json"
        holdout_path = model_dir / "holdout_metrics.csv"
        if metadata_path.is_file() != holdout_path.is_file():
            raise FileNotFoundError("Both model metadata and holdout metrics are required for model import")
        if metadata_path.is_file() and holdout_path.is_file():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            holdout = pd.read_csv(holdout_path)
            if len(holdout) != 1 or holdout.iloc[0].model_name != metadata["selected_model"]:
                raise ValueError("Holdout metrics must contain exactly the selected model")
            selected = holdout.iloc[0]
            for metric in ("roc_auc", "pr_auc", "precision", "recall", "f1"):
                value = float(selected[metric])
                if not 0 <= value <= 1 or abs(value - float(metadata["metrics"][metric])) > 1e-10:
                    raise ValueError(f"Invalid or inconsistent holdout metric: {metric}")
            key = hashlib.sha256((sha256(metadata_path) + sha256(holdout_path)).encode()).hexdigest()
            cursor.execute("""INSERT INTO ml_model_result VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,NOW())
                           ON DUPLICATE KEY UPDATE model_name=VALUES(model_name),artifact_path=VALUES(artifact_path),roc_auc=VALUES(roc_auc),pr_auc=VALUES(pr_auc),precision_score=VALUES(precision_score),recall_score=VALUES(recall_score),f1_score=VALUES(f1_score)""", (
                key, metadata["selected_model"], "models/obesity_predictor.joblib", ",".join(map(str, metadata["train_years"])), str(metadata["test_year"]),
                float(selected.roc_auc), float(selected.pr_auc), float(selected.precision), float(selected.recall), float(selected.f1),
            ))
        connection.commit()


def import_forecast(project_root: Path, connection) -> None:
    report_dir = project_root / "reports" / "forecast"
    path = report_dir / "forecast_results.csv"
    metadata_path = report_dir / "forecast_metadata.json"
    if not path.is_file() or not metadata_path.is_file():
        raise FileNotFoundError("Forecast results and metadata are required")
    forecast = pd.read_csv(path)
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    expected = {"obesity", "overweight"}
    if set(forecast.outcome) != expected or len(forecast) != 2 or not forecast.forecast_year.eq(2026).all():
        raise ValueError("Expected one 2026 forecast for each outcome")
    if not forecast.estimate.between(0, 1).all() or (forecast.backtest_points <= 0).any():
        raise ValueError("Invalid forecast estimate or backtest count")
    key = hashlib.sha256((sha256(path) + sha256(metadata_path)).encode()).hexdigest()
    with connection.cursor() as cursor:
        cursor.executemany("""INSERT INTO forecast_experiment_result
            (forecast_run_key,outcome_field,forecast_year,model_name,estimate,backtest_mae,backtest_rmse,backtest_points,limitation_note)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON DUPLICATE KEY UPDATE estimate=VALUES(estimate),backtest_mae=VALUES(backtest_mae),
            backtest_rmse=VALUES(backtest_rmse),backtest_points=VALUES(backtest_points),limitation_note=VALUES(limitation_note)""",
            [(key, f"{r.outcome}_code", int(r.forecast_year), r.model_name, float(r.estimate),
              float(r.mae), float(r.rmse), int(r.backtest_points), metadata["caution"])
             for r in forecast.itertuples(index=False)])
        connection.commit()


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    execute_schema(project_root)
    with database_connection() as connection:
        import_students(project_root, connection)
        import_statistics(project_root, connection)
        import_model(project_root, connection)
        import_forecast(project_root, connection)
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM yrbs_student_record")
            students = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM stat_yearly_prevalence WHERE statistical_run_id=(SELECT statistical_run_id FROM statistical_run WHERE is_active=1)")
            estimates = cursor.fetchone()[0]
    print(json.dumps({"student_records": students, "yearly_prevalence_rows": estimates}, ensure_ascii=False))


if __name__ == "__main__":
    main()
