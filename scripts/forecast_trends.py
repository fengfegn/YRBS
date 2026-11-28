"""Explore 2026 prevalence with transparent wave-by-wave backtesting.

Input is the observed survey-weighted prevalence, not individual imputed data.
The output is a point extrapolation, not an official CDC prediction.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

MODELS = ("last_observed", "linear")
OUTCOMES = ("obesity", "overweight")
SURVEY_YEARS = (2013, 2015, 2017, 2019, 2021, 2023, 2025)


def predict(years: np.ndarray, values: np.ndarray, target: float, model: str) -> float:
    years = np.asarray(years, dtype=float)
    values = np.asarray(values, dtype=float)
    if len(years) != len(values) or len(years) < 2 or not np.isfinite(values).all():
        raise ValueError("At least two finite, paired observations are required")
    if len(np.unique(years)) != len(years) or np.any(np.diff(years) <= 0):
        raise ValueError("Survey years must be distinct and in increasing order")
    if target <= years[-1]:
        raise ValueError("Target must follow all input waves")
    if model == "last_observed":
        estimate = values[-1]
    elif model == "linear":
        slope, intercept = np.polyfit(years - years[0], values, 1)
        estimate = slope * (target - years[0]) + intercept
    else:
        raise ValueError(f"Unknown model: {model}")
    return float(np.clip(estimate, 0.0, 1.0))


def rolling_backtest(years: np.ndarray, values: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit on past waves only; score the next observed wave from 2019 onward."""
    detail = []
    for cutoff in range(3, len(years)):
        for model in MODELS:
            predicted = predict(years[:cutoff], values[:cutoff], years[cutoff], model)
            detail.append({
                "model_name": model,
                "train_through": int(years[cutoff - 1]),
                "target_year": int(years[cutoff]),
                "actual": float(values[cutoff]),
                "predicted": predicted,
                "absolute_error": abs(predicted - values[cutoff]),
            })
    table = pd.DataFrame(detail)
    scores = []
    for name, group in table.groupby("model_name", sort=False):
        errors = group.predicted - group.actual
        scores.append({"model_name": name, "mae": float(errors.abs().mean()),
                       "rmse": float(np.sqrt((errors ** 2).mean())), "n": len(group)})
    return table, pd.DataFrame(scores)


def validate_source(source: pd.DataFrame) -> None:
    for outcome in OUTCOMES:
        sample = source.loc[(source.series == "crude") & (source.outcome == outcome)].sort_values("survey_year")
        if sample.survey_year.tolist() != list(SURVEY_YEARS):
            raise ValueError(f"Unexpected or missing survey waves for {outcome}")
        if not sample.estimate.between(0, 1).all():
            raise ValueError(f"Invalid prevalence for {outcome}")


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    source = pd.read_csv(root / "reports" / "statistics" / "yearly_prevalence.csv")
    validate_source(source)
    source = source.loc[source.series.eq("crude")].sort_values("survey_year")
    out = root / "reports" / "forecast"
    (out / "figures").mkdir(parents=True, exist_ok=True)
    forecast_rows, score_rows, detail_rows = [], [], []
    fig, axes = plt.subplots(1, 2, figsize=(12, 4), sharey=True)
    for ax, outcome in zip(axes, OUTCOMES):
        series = source.loc[source.outcome.eq(outcome)]
        years = series.survey_year.to_numpy(dtype=float)
        values = series.estimate.to_numpy(dtype=float)
        detail, scores = rolling_backtest(years, values)
        # Prefer the last-observed baseline if errors are exactly tied.
        best = min(scores.to_dict("records"), key=lambda row: (row["mae"], row["rmse"], MODELS.index(row["model_name"])))
        estimate = predict(years, values, 2026, best["model_name"])
        forecast_rows.append({"outcome": outcome, "forecast_year": 2026,
                              "model_name": best["model_name"], "estimate": estimate,
                              "mae": best["mae"], "rmse": best["rmse"], "backtest_points": best["n"]})
        scores.insert(0, "outcome", outcome)
        scores["selected"] = scores.model_name.eq(best["model_name"])
        score_rows.append(scores)
        detail.insert(0, "outcome", outcome)
        detail_rows.append(detail)
        ax.errorbar(years, values * 100, yerr=[(values - series.ci_low.to_numpy()) * 100,
                    (series.ci_high.to_numpy() - values) * 100], marker="o", capsize=3,
                    label="survey estimate and 95% CI")
        ax.plot([2025, 2026], [values[-1] * 100, estimate * 100], "--o", label=f"2026: {best['model_name']}")
        ax.set_title(outcome.capitalize()); ax.set_xlabel("Year"); ax.set_xticks([2013, 2015, 2017, 2019, 2021, 2023, 2025, 2026]); ax.tick_params(axis="x", rotation=45); ax.legend(fontsize=8)
    axes[0].set_ylabel("Survey-weighted prevalence (%)")
    fig.suptitle("Exploratory 2026 point extrapolation (no prediction interval)")
    fig.tight_layout(); fig.savefig(out / "figures" / "trend_forecast.png", dpi=160); plt.close(fig)
    forecasts = pd.DataFrame(forecast_rows)
    scores = pd.concat(score_rows, ignore_index=True)
    detail = pd.concat(detail_rows, ignore_index=True)
    forecasts.to_csv(out / "forecast_results.csv", index=False, encoding="utf-8-sig")
    scores.to_csv(out / "backtest_metrics.csv", index=False, encoding="utf-8-sig")
    detail.to_csv(out / "backtest_predictions.csv", index=False, encoding="utf-8-sig")

    history = source[["survey_year", "outcome", "estimate", "ci_low", "ci_high", "unweighted_n"]].copy()
    history["outcome_field"] = history.outcome + "_code"
    history = history.drop(columns="outcome")
    items = forecasts.rename(columns={"outcome": "outcome_field"}).copy()
    items["outcome_field"] = items.outcome_field + "_code"
    score_json = scores.rename(columns={"outcome": "outcome_field"}).copy()
    score_json["outcome_field"] = score_json.outcome_field + "_code"
    output = {"all": {
        "basis": "all",
        "history": history.to_dict("records"),
        "forecasts": items[["outcome_field", "forecast_year", "model_name", "estimate"]].to_dict("records"),
        "backtest": score_json.to_dict("records"),
        "method": "七次调查的最近值基线与线性趋势比较，按滚动回测 MAE 选择。",
        "limitation": "2026 年为非调查年份，结果仅是探索性点外推，不是 CDC 官方数据或可靠预测；不提供预测区间。仅四个回测点，误差也受调查抽样影响，不能代表未来误差。",
    }}
    (out / "frontend_forecast.json").write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "forecast_metadata.json").write_text(json.dumps({"source": "reports/statistics/yearly_prevalence.csv; crude series", "target_year": 2026, "backtest_targets": [2019, 2021, 2023, 2025], "interval": None, "caution": output["all"]["limitation"]}, ensure_ascii=False, indent=2), encoding="utf-8")
    labels = {"obesity": "肥胖", "overweight": "超重"}
    lines = []
    for row in forecasts.itertuples(index=False):
        latest = source.loc[(source.outcome == row.outcome) & (source.survey_year == 2025)].iloc[0]
        lines.append(f"| {labels[row.outcome]} | {latest.estimate:.2%} | {row.estimate:.2%} | {row.model_name} | {row.mae * 100:.2f} |")
    report = """# 2026 年调查指标探索性外推

以官方调查派生肥胖、超重结局的逐年加权患病率为输入。肥胖是 BMI 年龄别百分位数 ≥95，超重为 ≥85 且 <95；两者互不重叠。各年估计来自不同横断面样本，保留原有调查设计的历史估计及其置信区间。

主分析使用 2013—2025 年七次调查，比较“沿用最新观测值”和“普通线性趋势”两个简单方法。滚动回测从前三个波次开始，每次只用此前波次拟合，并预测下一次调查，目标为 2019、2021、2023、2025；按平均绝对误差（MAE）选择方法，再使用全部七次调查外推 2026。每次回测的时间跨度为两年，2026 外推跨度为一年。预测若超出 [0,1] 则截断到该范围。2026 是非调查年份，无法直接与该年官方 YRBS 实测值比较。

| 指标 | 2025 加权估计 | 七波次外推 2026 | 选中方法 | 回测 MAE（百分点） |
| --- | ---: | ---: | --- | ---: |
""" + "\n".join(lines) + """

`backtest_predictions.csv` 和 `backtest_metrics.csv` 记录全部逐次预测与两种方法误差。

只有四个回测点，且用同一组回测结果选择方法，报告的误差有选择乐观性；历史估计本身有抽样误差、非应答偏差和口径变化的不确定性。未计算预测区间，也不能把历史调查估计的置信区间当作 2026 预测区间。结果不是 CDC 官方预测，不能用于个人判断或政策决策。
"""
    (out / "forecast_report.md").write_text(report, encoding="utf-8")
    print(forecasts.to_string(index=False))


if __name__ == "__main__":
    main()
