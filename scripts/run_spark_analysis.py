"""Run reproducible local PySpark batch summaries over the seven cleaned waves."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


YEARS = [2013, 2015, 2017, 2019, 2021, 2023, 2025]


def configure_java() -> None:
    if os.environ.get("JAVA_HOME"):
        return
    project_root = Path(__file__).resolve().parents[1]
    candidates = [Path(r"C:\yrbs-jdk17"), project_root / "tools" / "jdk17-runtime"]
    root = Path(r"C:\Program Files\Eclipse Adoptium")
    candidates.extend(sorted(root.glob("jdk-*"), reverse=True))
    candidates = [path for path in candidates if (path / "bin" / "java.exe").exists()]
    if candidates:
        os.environ["JAVA_HOME"] = str(candidates[0])
        os.environ["PATH"] = f"{candidates[0] / 'bin'};{os.environ['PATH']}"


def configure_spark_home() -> None:
    """Prefer the ASCII local junction when the workspace path contains non-ASCII."""
    if not os.environ.get("SPARK_HOME") and Path(r"C:\yrbs-spark\jars").exists():
        os.environ["SPARK_HOME"] = r"C:\yrbs-spark"


def main() -> None:
    configure_java()
    configure_spark_home()
    from pyspark.sql import SparkSession, functions as F

    project_root = Path(__file__).resolve().parents[1]
    start = time.perf_counter()
    spark = (
        SparkSession.builder.master("local[2]")
        .appName("yrbs-obesity-spark-batch")
        .config("spark.sql.shuffle.partitions", "8")
        .getOrCreate()
    )
    try:
        paths = [str(project_root / "data" / "cleaned" / f"yrbs_{year}.parquet") for year in YEARS]
        frame = spark.read.parquet(*paths).cache()
        total_rows = frame.count()
        quality = (
            frame.groupBy("survey_year")
            .agg(
                F.count("*").alias("rows"),
                F.sum(F.when(F.col("obesity_code").isNull(), 1).otherwise(0)).alias("obesity_missing"),
                F.sum(F.when(F.col("survey_weight") <= 0, 1).otherwise(0)).alias("invalid_weight"),
                F.countDistinct("stratum").alias("strata"),
                F.countDistinct("psu").alias("psus"),
            )
            .orderBy("survey_year")
        )
        behavior_fields = [
            "daily_pe_code", "inactive_7d_code", "active_7d_code",
            "soda_twice_daily_code", "no_vegetables_code",
            "vegetables_daily_code", "vegetables_twice_daily_code",
        ]
        stacks = []
        for field in behavior_fields:
            stacks.append(
                frame.groupBy("survey_year", F.col(field).alias("code"))
                .count()
                .withColumn("indicator", F.lit(field))
            )
        distribution = stacks[0]
        for part in stacks[1:]:
            distribution = distribution.unionByName(part)
        # Hadoop's Windows local-filesystem writer requires winutils.exe. The
        # aggregation itself remains Spark-native; its small final result is
        # materialized through PyArrow to keep local execution portable.
        output = project_root / "data" / "gold" / "spark_behavior_distribution"
        output.mkdir(parents=True, exist_ok=True)
        distribution_pd = distribution.toPandas()
        distribution_pd.to_parquet(output / "behavior_distribution.parquet", index=False)
        report_dir = project_root / "reports" / "spark"
        report_dir.mkdir(parents=True, exist_ok=True)
        quality_pd = quality.toPandas()
        quality_pd.to_csv(report_dir / "spark_quality_summary.csv", index=False, encoding="utf-8-sig")
        summary = {
            "engine": "PySpark local[2]",
            "input_waves": YEARS,
            "input_rows": total_rows,
            "input_columns": len(frame.columns),
            "output": "data/gold/spark_behavior_distribution",
            "runtime_seconds": round(time.perf_counter() - start, 3),
            "consistency": {
                "expected_rows": 105694,
                "rows_match": total_rows == 105694,
                "invalid_weights": int(quality_pd["invalid_weight"].sum()),
            },
        }
        (report_dir / "spark_run_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
