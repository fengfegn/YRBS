CREATE DATABASE IF NOT EXISTS yrbs_obesity_analysis
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE yrbs_obesity_analysis;

CREATE TABLE IF NOT EXISTS yrbs_survey (
  survey_year SMALLINT PRIMARY KEY,
  source_asset VARCHAR(255) NOT NULL,
  record_count INT NOT NULL,
  source_sha256 CHAR(64) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS data_import_batch (
  import_batch_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  asset_type VARCHAR(40) NOT NULL,
  asset_name VARCHAR(255) NOT NULL,
  asset_sha256 CHAR(64) NOT NULL,
  status ENUM('loading','succeeded','failed') NOT NULL,
  row_count INT NULL,
  error_message TEXT NULL,
  loaded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_import_asset (asset_type, asset_name, asset_sha256)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS yrbs_field_dictionary (
  field_name VARCHAR(64) PRIMARY KEY,
  display_name VARCHAR(160) NOT NULL,
  domain_name VARCHAR(40) NOT NULL,
  data_type VARCHAR(32) NOT NULL,
  official_definition TEXT NOT NULL,
  is_design_field BOOLEAN NOT NULL DEFAULT FALSE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS yrbs_codebook (
  field_name VARCHAR(64) NOT NULL,
  code_value VARCHAR(16) NOT NULL,
  label_text VARCHAR(160) NOT NULL,
  sort_order SMALLINT NOT NULL,
  PRIMARY KEY (field_name, code_value),
  CONSTRAINT fk_codebook_field FOREIGN KEY (field_name)
    REFERENCES yrbs_field_dictionary(field_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS yrbs_student_record (
  survey_year SMALLINT NOT NULL,
  source_row INT NOT NULL,
  bmi_percentile DECIMAL(6,3) NULL,
  psu INT NOT NULL,
  age_code TINYINT NULL,
  sex_code TINYINT NULL,
  grade_code TINYINT NULL,
  daily_pe_code TINYINT NULL,
  obesity_code TINYINT NULL,
  overweight_code TINYINT NULL,
  inactive_7d_code TINYINT NULL,
  active_7d_code TINYINT NULL,
  soda_twice_daily_code TINYINT NULL,
  no_vegetables_code TINYINT NULL,
  vegetables_daily_code TINYINT NULL,
  vegetables_twice_daily_code TINYINT NULL,
  stratum SMALLINT NOT NULL,
  survey_weight DECIMAL(12,6) NOT NULL,
  height_value DECIMAL(5,3) NULL,
  weight_value DECIMAL(7,3) NULL,
  import_batch_id BIGINT NOT NULL,
  PRIMARY KEY (survey_year, source_row),
  KEY idx_student_year_sex_grade (survey_year, sex_code, grade_code),
  KEY idx_student_year_obesity (survey_year, obesity_code),
  KEY idx_student_year_overweight (survey_year, overweight_code),
  KEY idx_student_year_design (survey_year, stratum, psu),
  CONSTRAINT fk_student_survey FOREIGN KEY (survey_year) REFERENCES yrbs_survey(survey_year),
  CONSTRAINT fk_student_import FOREIGN KEY (import_batch_id) REFERENCES data_import_batch(import_batch_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS statistical_run (
  statistical_run_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  run_key CHAR(64) NOT NULL UNIQUE,
  status ENUM('loading','accepted','failed','superseded') NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT FALSE,
  method_summary TEXT NOT NULL,
  notebook_path VARCHAR(255) NOT NULL,
  accepted_at TIMESTAMP NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_stat_run_active (is_active, status)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stat_yearly_prevalence (
  statistical_run_id BIGINT NOT NULL,
  survey_year SMALLINT NOT NULL,
  outcome_field VARCHAR(64) NOT NULL,
  series_code VARCHAR(48) NOT NULL,
  estimate DECIMAL(14,10) NOT NULL,
  standard_error DECIMAL(14,10) NOT NULL,
  ci_low DECIMAL(14,10) NOT NULL,
  ci_high DECIMAL(14,10) NOT NULL,
  weighted_denominator DECIMAL(16,6) NOT NULL,
  unweighted_n INT NOT NULL,
  design_df SMALLINT NOT NULL,
  PRIMARY KEY (statistical_run_id, survey_year, outcome_field, series_code),
  KEY idx_prevalence_lookup (outcome_field, series_code, survey_year),
  CONSTRAINT fk_prevalence_run FOREIGN KEY (statistical_run_id) REFERENCES statistical_run(statistical_run_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stat_trend_result (
  statistical_run_id BIGINT NOT NULL,
  outcome_field VARCHAR(64) NOT NULL,
  series_code VARCHAR(48) NOT NULL,
  annual_change_pct_points DECIMAL(14,10) NOT NULL,
  slope_se_pct_points DECIMAL(14,10) NOT NULL,
  linear_t_value DECIMAL(14,10) NOT NULL,
  linear_df SMALLINT NOT NULL,
  linear_p_value DECIMAL(16,12) NOT NULL,
  quadratic_coefficient_pct_points DECIMAL(14,10) NOT NULL,
  quadratic_t_value DECIMAL(14,10) NOT NULL,
  quadratic_df SMALLINT NOT NULL,
  quadratic_p_value DECIMAL(16,12) NOT NULL,
  PRIMARY KEY (statistical_run_id, outcome_field, series_code),
  CONSTRAINT fk_trend_run FOREIGN KEY (statistical_run_id) REFERENCES statistical_run(statistical_run_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stat_association_estimate (
  statistical_run_id BIGINT NOT NULL,
  survey_year SMALLINT NOT NULL,
  topic_code VARCHAR(32) NOT NULL,
  predictor_field VARCHAR(64) NOT NULL,
  group_code VARCHAR(32) NOT NULL,
  group_label VARCHAR(160) NOT NULL,
  estimate DECIMAL(14,10) NOT NULL,
  standard_error DECIMAL(14,10) NOT NULL,
  ci_low DECIMAL(14,10) NOT NULL,
  ci_high DECIMAL(14,10) NOT NULL,
  unweighted_n INT NOT NULL,
  weighted_denominator DECIMAL(16,6) NOT NULL,
  PRIMARY KEY (statistical_run_id, survey_year, topic_code, predictor_field, group_code),
  KEY idx_assoc_estimate_lookup (topic_code, predictor_field, survey_year),
  CONSTRAINT fk_assoc_estimate_run FOREIGN KEY (statistical_run_id) REFERENCES statistical_run(statistical_run_id),
  CONSTRAINT fk_assoc_estimate_field FOREIGN KEY (predictor_field) REFERENCES yrbs_field_dictionary(field_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stat_association_test (
  statistical_run_id BIGINT NOT NULL,
  survey_year SMALLINT NOT NULL,
  topic_code VARCHAR(32) NOT NULL,
  predictor_field VARCHAR(64) NOT NULL,
  wald_f DECIMAL(14,10) NULL,
  df_num SMALLINT NOT NULL,
  df_denom SMALLINT NOT NULL,
  p_value DECIMAL(16,12) NULL,
  excluded_sparse_groups VARCHAR(255) NULL,
  PRIMARY KEY (statistical_run_id, survey_year, topic_code, predictor_field),
  KEY idx_assoc_test_lookup (topic_code, predictor_field, survey_year),
  CONSTRAINT fk_assoc_test_run FOREIGN KEY (statistical_run_id) REFERENCES statistical_run(statistical_run_id),
  CONSTRAINT fk_assoc_test_field FOREIGN KEY (predictor_field) REFERENCES yrbs_field_dictionary(field_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stat_analysis_sample_audit (
  statistical_run_id BIGINT NOT NULL,
  survey_year SMALLINT NOT NULL,
  outcome_field VARCHAR(64) NOT NULL,
  total_rows INT NOT NULL,
  excluded_outcome_missing INT NOT NULL,
  analyzed_unweighted_n INT NOT NULL,
  outcome_missing_rate_pct DECIMAL(10,6) NOT NULL,
  PRIMARY KEY (statistical_run_id, survey_year, outcome_field),
  CONSTRAINT fk_sample_audit_run FOREIGN KEY (statistical_run_id) REFERENCES statistical_run(statistical_run_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stat_standardization_reference (
  statistical_run_id BIGINT NOT NULL,
  reference_name VARCHAR(64) NOT NULL,
  group_code VARCHAR(32) NOT NULL,
  standard_weight DECIMAL(14,10) NOT NULL,
  PRIMARY KEY (statistical_run_id, reference_name, group_code),
  CONSTRAINT fk_standard_ref_run FOREIGN KEY (statistical_run_id) REFERENCES statistical_run(statistical_run_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ml_model_result (
  model_run_key CHAR(64) PRIMARY KEY,
  model_name VARCHAR(80) NOT NULL,
  artifact_path VARCHAR(255) NOT NULL,
  train_years VARCHAR(80) NOT NULL,
  test_years VARCHAR(80) NOT NULL,
  roc_auc DECIMAL(12,10) NOT NULL,
  pr_auc DECIMAL(12,10) NOT NULL,
  precision_score DECIMAL(12,10) NOT NULL,
  recall_score DECIMAL(12,10) NOT NULL,
  f1_score DECIMAL(12,10) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS forecast_result (
  forecast_run_key CHAR(64) NOT NULL,
  outcome_field VARCHAR(64) NOT NULL,
  forecast_year SMALLINT NOT NULL,
  model_name VARCHAR(80) NOT NULL,
  estimate DECIMAL(14,10) NOT NULL,
  interval_low DECIMAL(14,10) NOT NULL,
  interval_high DECIMAL(14,10) NOT NULL,
  mae DECIMAL(14,10) NOT NULL,
  rmse DECIMAL(14,10) NOT NULL,
  limitation_note TEXT NOT NULL,
  PRIMARY KEY (forecast_run_key, outcome_field, forecast_year)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS forecast_experiment_result (
  forecast_run_key CHAR(64) NOT NULL,
  outcome_field VARCHAR(64) NOT NULL,
  forecast_year SMALLINT NOT NULL,
  model_name VARCHAR(80) NOT NULL,
  estimate DECIMAL(14,10) NOT NULL,
  backtest_mae DECIMAL(14,10) NOT NULL,
  backtest_rmse DECIMAL(14,10) NOT NULL,
  backtest_points SMALLINT NOT NULL,
  limitation_note TEXT NOT NULL,
  PRIMARY KEY (forecast_run_key, outcome_field, forecast_year)
) ENGINE=InnoDB;
