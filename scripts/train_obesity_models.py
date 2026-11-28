"""Evaluate research classifiers with a chronological validation and holdout.

Only observed CDC outcomes are used. Missing predictors are completed inside
each model pipeline, after the time split. No BMI or imputed outcomes enter it.
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, f1_score, precision_score, recall_score, roc_auc_score, RocCurveDisplay
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

YEARS = [2013, 2015, 2017, 2019, 2021, 2023, 2025]
TRAIN_YEARS = [2013, 2015, 2017, 2019, 2021]
VALIDATION_YEAR = 2023
TEST_YEAR = 2025
FEATURES = [
    "age_code", "sex_code", "grade_code", "daily_pe_code", "inactive_7d_code",
    "active_7d_code", "soda_twice_daily_code", "no_vegetables_code",
    "vegetables_daily_code", "vegetables_twice_daily_code",
]


def prepare_data(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Exclude missing outcomes, preserve an auditable count for each wave."""
    audit = data.groupby("survey_year").agg(
        total_rows=("obesity_code", "size"), observed_outcome=("obesity_code", "count")
    ).reset_index()
    audit["excluded_missing_outcome"] = audit.total_rows - audit.observed_outcome
    valid = data.loc[data.obesity_code.isin([1, 2])].copy()
    valid[FEATURES] = valid[FEATURES].apply(pd.to_numeric, errors="coerce")
    if not np.isfinite(valid.survey_weight).all() or (valid.survey_weight <= 0).any():
        raise ValueError("Survey weights must be finite and positive")
    return valid, audit


def load_data(project_root: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    data = pd.concat(
        [pd.read_parquet(project_root / "data" / "cleaned" / f"yrbs_{year}.parquet") for year in YEARS],
        ignore_index=True,
    )
    return prepare_data(data)


def build_pipeline(estimator) -> Pipeline:
    categorical = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent", add_indicator=True)),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])
    return Pipeline([
        ("preprocess", ColumnTransformer([("categorical", categorical, FEATURES)])),
        ("model", estimator),
    ])


def fit(model: Pipeline, data: pd.DataFrame) -> Pipeline:
    # Each wave represents its own cross-sectional population. Normalize wave
    # weights to equal total influence before pooling the training waves.
    weight = data.survey_weight / data.groupby("survey_year").survey_weight.transform("sum")
    weight = weight * len(weight) / weight.sum()
    return model.fit(data[FEATURES], data.obesity_code.eq(1).astype(int), model__sample_weight=weight)


def metrics(name: str, model: Pipeline, data: pd.DataFrame) -> tuple[dict, np.ndarray]:
    y = data.obesity_code.eq(1).astype(int)
    weight = data.survey_weight.to_numpy()
    probability = model.predict_proba(data[FEATURES])[:, 1]
    prediction = probability >= 0.5
    return {
        "model_name": name,
        "roc_auc": roc_auc_score(y, probability, sample_weight=weight),
        "pr_auc": average_precision_score(y, probability, sample_weight=weight),
        "brier_score": brier_score_loss(y, probability, sample_weight=weight),
        "precision": precision_score(y, prediction, sample_weight=weight, zero_division=0),
        "recall": recall_score(y, prediction, sample_weight=weight, zero_division=0),
        "f1": f1_score(y, prediction, sample_weight=weight, zero_division=0),
        "test_n": len(y),
        "test_positive_rate": float(np.average(y, weights=weight)),
    }, probability


def candidates() -> dict:
    return {
        "logistic_regression": LogisticRegression(max_iter=1500, random_state=20261126),
        "random_forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=20, n_jobs=-1, random_state=20261126),
        "hist_gradient_boosting": HistGradientBoostingClassifier(max_iter=160, learning_rate=.06, max_leaf_nodes=15, l2_regularization=1.0, random_state=20261126),
    }


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    out = root / "reports" / "ml"
    (out / "figures").mkdir(parents=True, exist_ok=True)
    (root / "models").mkdir(parents=True, exist_ok=True)
    data, audit = load_data(root)
    train = data.loc[data.survey_year.isin(TRAIN_YEARS)]
    validation = data.loc[data.survey_year.eq(VALIDATION_YEAR)]
    test = data.loc[data.survey_year.eq(TEST_YEAR)]

    validation_scores = []
    for name, estimator in candidates().items():
        model = fit(build_pipeline(estimator), train)
        score, _ = metrics(name, model, validation)
        validation_scores.append(score)
    comparison = pd.DataFrame(validation_scores).sort_values("roc_auc", ascending=False).reset_index(drop=True)
    selected_name = comparison.iloc[0].model_name
    final_train = data.loc[data.survey_year.isin(TRAIN_YEARS + [VALIDATION_YEAR])]
    selected_model = fit(build_pipeline(candidates()[selected_name]), final_train)
    test_score, probability = metrics(selected_name, selected_model, test)
    joblib.dump({"model": selected_model, "features": FEATURES, "train_years": TRAIN_YEARS + [VALIDATION_YEAR], "test_year": TEST_YEAR, "research_only": True}, root / "models" / "obesity_predictor.joblib")
    comparison.to_csv(out / "model_comparison.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame([test_score]).to_csv(out / "holdout_metrics.csv", index=False, encoding="utf-8-sig")
    audit.to_csv(out / "model_sample_audit.csv", index=False, encoding="utf-8-sig")
    importance = permutation_importance(
        selected_model, test[FEATURES], test.obesity_code.eq(1).astype(int),
        scoring="roc_auc", sample_weight=test.survey_weight, n_repeats=5, random_state=20261126,
    )
    pd.DataFrame({"feature": FEATURES, "importance": importance.importances_mean}).sort_values(
        "importance", ascending=False
    ).to_csv(out / "feature_importance.csv", index=False, encoding="utf-8-sig")
    metadata = {
        "selected_model": selected_name,
        "features": FEATURES,
        "source": "data/cleaned; observed obesity outcome only",
        "excluded_leakage_fields": ["bmi_percentile", "height_value", "weight_value", "obesity_code", "overweight_code", "source_row", "psu", "stratum", "survey_weight"],
        "selection_train_years": TRAIN_YEARS,
        "validation_year": VALIDATION_YEAR,
        "selection_metric": "2023 survey-weighted ROC AUC",
        "train_years": TRAIN_YEARS + [VALIDATION_YEAR],
        "test_year": TEST_YEAR,
        "metrics": test_score,
        "metric_weighting": "Within-wave survey weights; point estimates only, not design-based confidence intervals.",
        "interpretation": "Cross-sectional research experiment, not a clinical diagnostic or individual risk prediction tool.",
    }
    (out / "model_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    fig, ax = plt.subplots(figsize=(6, 5))
    RocCurveDisplay.from_predictions(test.obesity_code.eq(1), probability, sample_weight=test.survey_weight, ax=ax, name=selected_name)
    ax.plot([0, 1], [0, 1], "--", color="gray")
    ax.set_title("2025 holdout ROC (survey-weighted)")
    fig.tight_layout()
    fig.savefig(out / "figures" / "model_evaluation.png", dpi=160)
    plt.close(fig)
    report = f"""# 肥胖状态分类研究实验

本实验仅用于说明调查数据上的分类方法，不能用于个体健康风险评估或临床诊断。横断面关联不代表因果，也不是对未来肥胖的预测。

输入为清洗数据中官方肥胖结局非缺失的记录，缺失结局被排除，样本数量见 `model_sample_audit.csv`。BMI、身高、体重和结局均不作为特征；预测变量缺失值由流水线在训练数据中拟合众数填补，并增加缺失指示变量。数据按年份先划分再拟合，未使用插补数据集。

以 2013—2021 年训练，使用 2023 年的调查加权 ROC AUC 选择模型；随后用 2013—2023 年重新训练，仅对 2025 年做一次留出评估。训练时各调查波次的权重总和归一化为相同贡献。报告的评估指标按各年调查权重计算，是点估计，不含复杂抽样置信区间。

2023 年选出的模型为 `{selected_name}`；2025 年观察结局样本 {test_score['test_n']:,} 人，调查加权肥胖比例 {test_score['test_positive_rate']:.1%}，加权 ROC AUC {test_score['roc_auc']:.3f}，PR AUC {test_score['pr_auc']:.3f}，Brier 分数 {test_score['brier_score']:.3f}。0.5 阈值的加权精确率 {test_score['precision']:.3f}、召回率 {test_score['recall']:.3f}；该阈值没有经过临床验证，不能解释为个体诊断规则。

调查的身高体重及行为为自报，缺失结局可能导致选择偏倚；调查波次间人群和题目变化可能影响泛化。`feature_importance.csv` 是 2025 留出数据上的加权 ROC AUC 置换下降，仅为描述关联，特征相关时其解释有限，不代表因果。详见 `model_comparison.csv` 的验证集结果和 `holdout_metrics.csv` 的留出结果。
"""
    (out / "model_report.md").write_text(report, encoding="utf-8")
    print(comparison.to_string(index=False))
    print("2025 holdout:", test_score)


if __name__ == "__main__":
    main()
