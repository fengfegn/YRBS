# MySQL 存储与核验

## 用途与数据流

按年 Parquet 是可复现的学生级数据资产；MySQL 是用于结构化管理、约束和查询的副本。统计 Notebook 在各年份保留权重、分层和 PSU，生成结果文件后由导入脚本写入数据库，数据库不以普通平均数替代复杂抽样估计。Web 后端读取 `reports/` 文件，不需要 MySQL 在线；更新分析后须分别重算文件和导入数据库。

建表定义为 `database/schema.sql`，导入脚本为 `scripts/import_mysql.py`，对账脚本为 `scripts/verify_mysql.py`。本机已导入七期共 105,694 条学生记录、28 条年度比例估计及两条新版 2026 外推。对账脚本核对每年的记录数，以及年度统计值和未加权样本量；这不是对全部数据库字段或所有统计公式的独立验算。

## 主要表

| 表 | 主键或作用 | 数据来源 |
| --- | --- | --- |
| `yrbs_survey` | 调查年份、文件哈希和记录数 | `data/cleaned/` |
| `data_import_batch` | 文件哈希、状态和行数 | 导入脚本 |
| `yrbs_student_record` | `(survey_year, source_row)`；原始代码、身高体重及抽样设计 | 清洗 Parquet |
| `yrbs_field_dictionary`、`yrbs_codebook` | 字段与代码说明 | 导入脚本 |
| `statistical_run` | 结果内容哈希、状态、活动批次 | 统计成果 |
| `stat_yearly_prevalence`、`stat_trend_result` | 年度率、置信区间、趋势 | `reports/statistics/` |
| `stat_association_estimate`、`stat_association_test` | 分组估计、设计检验 | `reports/statistics/` |
| `stat_analysis_sample_audit`、`stat_standardization_reference` | 缺失排除和标准化参考 | `reports/statistics/` |
| `ml_model_result` | 2025 留出集模型评价 | `reports/ml/` |
| `forecast_experiment_result` | 2026 点外推、方法、回测误差与限制 | `reports/forecast/` |

历史 `forecast_result` 表属于旧版预测模型，不能作为当前结果；新版不向该表写入，也不删除历史记录。当前外推没有经过验证的预测区间，新表不存区间。模型结果只用于研究，不能做个人诊断。

## 数据关系

```mermaid
erDiagram
  YRBS_SURVEY ||--o{ YRBS_STUDENT_RECORD : contains
  DATA_IMPORT_BATCH ||--o{ YRBS_STUDENT_RECORD : imports
  YRBS_FIELD_DICTIONARY ||--o{ YRBS_CODEBOOK : defines
  STATISTICAL_RUN ||--o{ STAT_YEARLY_PREVALENCE : contains
  STATISTICAL_RUN ||--o{ STAT_ASSOCIATION_ESTIMATE : contains
  STATISTICAL_RUN ||--o{ STAT_ASSOCIATION_TEST : contains
  STATISTICAL_RUN ||--o{ STAT_ANALYSIS_SAMPLE_AUDIT : contains
```

## 导入与核对

需要本机 MySQL 8 和项目虚拟环境。密码只在当前 PowerShell 会话输入，不写入代码：

```powershell
$securePassword = Read-Host 'MySQL password' -AsSecureString
$env:MYSQL_PASSWORD = [System.Net.NetworkCredential]::new('', $securePassword).Password
uv run python scripts/import_mysql.py
uv run python scripts/verify_mysql.py
```

默认连接 `127.0.0.1:3306` 的 `yrbs_obesity_analysis` 数据库，用户为 `root`。相同清洗文件的成功导入批次会跳过；文件哈希变化时，脚本在事务中替换对应年份的学生记录。统计批次和模型、预测记录按内容哈希区分；重复运行相同结果不会新增同一条记录。修改数据或切换数据库后应先核对目标，确认输入文件和数据库备份策略。

模型和预测结果均为研究性分析；趋势外推只有七期、四个滚动回测点，回测目标的跨度为两年而 2026 外推跨度为一年。历史调查置信区间不是 2026 预测区间。
