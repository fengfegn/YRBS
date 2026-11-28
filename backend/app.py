"""Read-only API for the reproducible YRBS analysis outputs."""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

from flask import Flask, jsonify, request
from flask_cors import CORS

ROOT = Path(__file__).resolve().parents[1]
STAT = ROOT / "reports" / "statistics"
app = Flask(__name__)
CORS(app)


def read_json(path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def results():
    return read_json(STAT / "frontend_statistical_results.json")


def prevalence_row(row):
    return {**row, "outcome_field": row["outcome"] + "_code", "series_code": row["series"],
            "standard_error": row["se"]}


@app.get("/api/health")
def health():
    try:
        results()
        read_csv(STAT / "survey_design_audit.csv")
    except (OSError, ValueError, KeyError):
        return jsonify({"status": "unavailable", "message": "统计成果文件不可用"}), 503
    return jsonify({"status": "ok"})


@app.get("/api/overview")
def overview():
    surveys = [{"survey_year": int(row["survey_year"]), "record_count": int(row["rows"])}
               for row in read_csv(STAT / "survey_design_audit.csv")]
    prevalence = [prevalence_row(row) for row in results()["yearly_prevalence"]
                  if row["series"] == "crude"]
    return jsonify({"surveys": surveys, "prevalence": prevalence})


@app.get("/api/trends")
def trends():
    outcome = request.args.get("outcome", "obesity_code")
    series = request.args.get("series", "crude")
    if outcome not in {"obesity_code", "overweight_code"} or series not in {"crude", "sex_grade_standardized"}:
        return jsonify({"error": "无效的结局或统计口径"}), 400
    data = results()
    name = outcome.removesuffix("_code")
    estimates = [prevalence_row(row) for row in data["yearly_prevalence"]
                 if row["outcome"] == name and row["series"] == series]
    trend = next((row for row in data["yearly_trend"] if row["outcome"] == name and row["series"] == series), None)
    return jsonify({"outcome": outcome, "series": series, "prevalence": estimates, "trend": trend})


@app.get("/api/associations")
def associations():
    topic = request.args.get("topic", "demographic")
    try:
        year = int(request.args.get("year", "2025"))
    except ValueError:
        return jsonify({"error": "无效的调查年份"}), 400
    if topic not in {"demographic", "diet", "activity"} or year not in {2013, 2015, 2017, 2019, 2021, 2023, 2025}:
        return jsonify({"error": "无效的主题或调查年份"}), 400
    data = results()
    estimates = [{**row, "predictor_field": row["predictor"], "standard_error": row["se"]}
                 for row in data["association_estimates"] if row["topic"] == topic and row["survey_year"] == year]
    tests = [{**row, "predictor_field": row["predictor"]} for row in data["association_tests"]
             if row["topic"] == topic and row["survey_year"] == year]
    return jsonify({"topic": topic, "survey_year": year, "estimates": estimates, "tests": tests})


@app.get("/api/quality")
def quality():
    audit = read_csv(STAT / "analysis_sample_audit.csv")
    design = read_csv(STAT / "survey_design_audit.csv")
    survey_quality = []
    for row in design:
        obesity = next(item for item in audit if item["survey_year"] == row["survey_year"] and item["outcome"] == "obesity")
        survey_quality.append({"survey_year": int(row["survey_year"]), "record_count": int(row["rows"]),
                               "strata": int(row["strata"]), "psus": int(row["psus"]),
                               "obesity_missing": int(obesity["excluded_outcome_missing"])})
    return jsonify({"survey_quality": survey_quality, "analysis_sample_audit": audit})


@app.get("/api/model")
def model_metadata():
    return jsonify(read_json(ROOT / "reports" / "ml" / "model_metadata.json"))


@app.get("/api/forecast")
def forecast():
    if request.args.get("basis", "all") != "all":
        return jsonify({"error": "无效的预测数据范围"}), 400
    return jsonify(read_json(ROOT / "reports" / "forecast" / "frontend_forecast.json")["all"])


@app.route("/api/predict", methods=["POST"])
def retired_predictions():
    return jsonify({"error": "该预测功能已停用；请查阅模型评估和研究局限。"}), 410


@app.errorhandler(OSError)
@app.errorhandler(ValueError)
@app.errorhandler(KeyError)
def unavailable(error):
    app.logger.exception("Analysis output unavailable")
    return jsonify({"error": "统计成果不可用，请检查本地分析文件。"}), 503


if __name__ == "__main__":
    app.run(host=os.getenv("FLASK_HOST", "127.0.0.1"), port=int(os.getenv("FLASK_PORT", "5000")), debug=False)
