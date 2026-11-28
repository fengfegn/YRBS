# YRBS 青少年肥胖与健康行为分析

本项目使用 CDC 全国青少年风险行为调查（Youth Risk Behavior Survey，YRBS）2013—2025 年七期数据，共 105,694 条学生记录，完成数据解析、清洗、存储、复杂抽样统计、模型实验、趋势外推和 Web 可视化。各波次为独立横断面调查；



## 项目结构

以下为主要项目文件。`{2013,2015,2017,2019,2021,2023,2025}` 表示七个年份分别对应一个文件，`*.png` 为图像文件。运行时生成的缓存和依赖目录放在树的最后说明。

```text
yrbs-obesity-analysis/
├── README.md                               # 项目说明、目录和运行教程
├── .gitignore                              # Git 忽略规则，排除凭据、依赖和构建结果
├── .python-version                         # Python 主次版本：3.11
├── pyproject.toml                          # Python 项目、运行依赖与开发依赖
├── uv.lock                                 # uv 锁定的 Python 依赖版本
├── backend/
│   └── app.py                              # Flask API：读取统计、质量、模型、预测成果
├── configs/
│   └── .env.example                        # 数据库与后端环境变量示例，不含真实密码
├── data/
│   ├── raw/                                # CDC 原始调查数据及 SAS 固定宽度定义
│   │   ├── yrbs2013.dat、yrbs2015.dat      # 2013、2015 年调查数据
│   │   ├── XXH{2017,2019,2021,2023,2025}_YRBS_Data.dat # 其余五期调查数据
│   │   ├── YRBS_{2013,2015}_SAS_Input_Program.sas # 2013、2015 年字段位置与类型
│   │   ├── 2017XXH_SAS_Input_Program.sas   # 2017 年字段定义
│   │   └── {2019,2021,2023,2025}XXH-SAS-Input-Program.sas # 其余四期字段定义
│   ├── processed/
│   │   └── yrbs_{年份}.parquet             # 按 SAS 定义解析并统一字段后的数据
│   ├── cleaned/
│   │   └── yrbs_{年份}.parquet             # 质量检查后保留原始代码、标签和设计变量的数据
│   └── gold/spark_behavior_distribution/
│       └── behavior_distribution.parquet   # Spark 生成的行为指标频数汇总
├── database/
│   └── schema.sql                          # MySQL 建库、表、主键、外键与索引定义
├── document/
│   ├── field_mapping.csv                   # 每个标准字段对应的各年源字段和标签
│   ├── mysql_database_design.md            # 数据库表结构、设计取舍和导入说明
│   ├── 课程设计要求对照与实施说明.md       # 四个课设环节、证据及交付检查
│   ├── 课程设计报告_青少年肥胖调查分析.docx # 可编辑课程设计报告
│   ├── references_verified.md              # 报告参考文献核查清单
│   └── ProjectSource/                      # 七期 CDC 官方数据用户指南 PDF
│       ├── YRBS_2013_National_User_Guide.pdf        # 2013 年用户指南
│       ├── 2015_yrbs-data-users_guide_smy_combined.pdf # 2015 年用户指南
│       ├── 2017_YRBS_Data_Users_Guide.pdf            # 2017 年用户指南
│       ├── 2019_National_YRBS_Data_Users_Guide.pdf   # 2019 年用户指南
│       ├── 2021_YRBS_Data_Users_Guide_508.pdf       # 2021 年用户指南
│       ├── 2023_National_YRBS_Data_Users_Guide508.pdf # 2023 年用户指南
│       └── 2025-YRBS-Data-Users-Guide-Final.pdf      # 2025 年用户指南
├── frontend/
│   ├── package.json                        # 前端命令和 Vue、ECharts 等依赖
│   ├── package-lock.json                   # npm 依赖锁文件
│   ├── index.html                          # 网页入口
│   ├── vite.config.js                      # Vite 与 Vue 插件配置
│   └── src/
│       ├── main.js                         # 创建 Vue 应用并加载全局样式
│       ├── App.vue                         # 看板页面、筛选、图表配置和图下结论
│       ├── ChartView.vue                   # ECharts 图表组件及尺寸调整
│       ├── api.js                          # 前端调用 Flask 接口的方法
│       ├── styles.css                      # 页面通用样式
│       └── forecast.css                    # 趋势外推页面样式
├── models/
│   └── obesity_predictor.joblib            # 已训练的研究性分类模型，不用于个人诊断
├── notebooks/
│   ├── 00_yrbs_source_audit.ipynb          # 原始数据和字段映射核查
│   ├── 01_yrbs_data_cleaning.ipynb         # 清洗规则、质量检查及清洗前后比较
│   ├── 02_yrbs_missing_value_strategy.ipynb # 缺失情况和处理策略
│   ├── 03_yrbs_formal_statistical_analysis.ipynb # 复杂抽样比例、趋势和分组检验
│   ├── 04_yrbs_pyspark_processing.ipynb    # Spark 批处理及已有结果检查
│   ├── 05_yrbs_obesity_prediction.ipynb    # 肥胖状态分类实验与留出验证
│   ├── 06_yrbs_trend_forecast.ipynb        # 2026 年探索性外推与滚动回测
│   ├── 07_yrbs_storage_management.ipynb   # Parquet、MySQL 存储设计和可选查询
│   └── 08_yrbs_visualization.ipynb         # 统计图表和结果解读
├── reports/
│   ├── overview.json、year_summary.csv     # 原始数据规模和逐年摘要
│   ├── common_field_names.csv              # 七期共同字段名，不能单凭同名认定含义一致
│   ├── field_presence_matrix.csv           # 各源字段在不同年份是否存在
│   ├── field_missingness.csv               # 原始字段逐年缺失数和缺失率
│   ├── sas_field_definitions.csv           # 从 SAS 输入程序提取的字段位置和类型
│   ├── file_manifest_sha256.csv            # 原始数据和 SAS 文件的大小、SHA-256
│   ├── indicator_guide_verification.csv    # 指南关键词检查结果，仍需人工核对语义
│   ├── quality_assessment_phase1.md        # 字段、缺失、异常和清洗质量说明
│   ├── figures/
│   │   ├── 01_yrbs_data_cleaning/          # 清洗阶段缺失、分布、代码和权重图
│   │   │   ├── step03_missingness_heatmap.png         # 年度字段缺失热力图
│   │   │   ├── step04_numeric_distributions_by_year.png # 连续变量逐年分布
│   │   │   ├── step05_outcome_code_frequency.png      # 结局代码频数
│   │   │   └── step06_survey_weight_distribution.png # 调查权重分布
│   │   └── 03_yrbs_formal_statistical_analysis/ # 统计分析图
│   │       ├── step04_survey_design_audit.png          # 抽样设计与权重检查
│   │       ├── step05_obesity_overweight_trends.png   # 肥胖、超重年度趋势
│   │       ├── step06_demographic_obesity_2025.png   # 2025 人口特征分组
│   │       ├── step07_diet_obesity_2025.png          # 2025 饮食行为分组
│   │       ├── step08_activity_obesity_2025.png      # 2025 身体活动分组
│   │       └── step09_standardized_trend_sensitivity.png # 标准化敏感性分析
│   ├── statistics/
│   │   ├── analysis_plan.json              # 研究结局、抽样设计和分析计划
│   │   ├── analysis_sample_audit.csv       # 各年结局缺失和分析样本量
│   │   ├── survey_design_audit.csv         # 各年记录、分层、PSU 和权重检查
│   │   ├── yearly_prevalence.csv           # 年度粗率、标准化率和置信区间
│   │   ├── yearly_trend.csv                # 年度线性趋势及二次项诊断
│   │   ├── obesity_association_estimates.csv # 各专题分组率和置信区间
│   │   ├── obesity_association_tests.csv   # 各专题设计 Wald F 检验
│   │   ├── sex_grade_standardization_reference.csv # 性别×年级标准化参考权重
│   │   ├── frontend_statistical_results.json # 趋势和分组接口读取的数据
│   │   └── statistical_analysis_acceptance_report.md # 统计方法、检查和局限
│   ├── ml/
│   │   ├── model_comparison.csv            # 2023 年验证集的候选模型比较
│   │   ├── holdout_metrics.csv             # 2025 年留出集模型指标
│   │   ├── model_sample_audit.csv          # 各年观测结局样本及排除数
│   │   ├── feature_importance.csv          # 留出集置换重要性，不能解释为因果
│   │   ├── model_metadata.json             # 模型、特征、年份与评估指标
│   │   ├── model_report.md                 # 分类实验方法、结果和局限
│   │   └── figures/model_evaluation.png    # 留出集 ROC 图
│   ├── forecast/
│   │   ├── backtest_predictions.csv        # 每次滚动回测的预测与真实估计
│   │   ├── backtest_metrics.csv            # 候选方法的 MAE、RMSE 和选型结果
│   │   ├── forecast_results.csv            # 肥胖与超重 2026 年点外推
│   │   ├── forecast_metadata.json          # 数据来源、回测范围与限制
│   │   ├── frontend_forecast.json          # 预测页面接口读取的数据
│   │   ├── forecast_report.md              # 外推方法、结果和局限
│   │   └── figures/trend_forecast.png      # 历史率与 2026 点外推图
│   └── spark/
│       ├── spark_quality_summary.csv       # Spark 按年质量汇总
│       └── spark_run_summary.json         # Spark 执行规模、耗时和一致性检查
├── scripts/
│   ├── audit_yrbs.py                       # 审计原始文件、字段、缺失及哈希
│   ├── prepare_yrbs.py                     # 按 SAS 格式解析并统一字段
│   ├── verify_yrbs_guides.py               # 对用户指南执行关键词检查
│   ├── run_spark_analysis.py               # PySpark 数据质量与行为频数批处理
│   ├── train_obesity_models.py             # 按年份训练、选型及留出集评估
│   ├── forecast_trends.py                  # 计算 2026 点外推和滚动回测
│   ├── import_mysql.py                     # 建表并导入学生数据和分析结果
│   ├── verify_mysql.py                     # 核对 MySQL 与本地记录、统计、预测
│   └── start_local.ps1                    # Windows 一键启动后端和前端
├── tests/
│   ├── test_backend.py                     # 接口、参数、数据及预测边界检查
│   ├── test_forecast.py                    # 外推与滚动回测时间顺序检查
│   ├── test_model_research.py              # 观测结局和训练集缺失处理检查
│   ├── test_mysql_model_import.py          # 模型及预测结果导入检查
│   └── test_prevalence_consistency.py      # 年度粗率与清洗数据加权重算对照
└── tools/
│   ├── build_course_report.py              # 生成课程设计 Word 报告的辅助脚本
│   └── render_word.ps1                     # 使用本机 Microsoft Word 导出 PDF
```

本地还可能出现 `.venv/`、`.pytest_cache/`、`__pycache__/`、`frontend/node_modules/`、`frontend/dist/`、`logs/`、`codexRead/` 和 `tools/` 下的 JDK 工具目录。这些是运行环境、缓存、构建结果或本地历史资料，已通过 `.gitignore` 排除，不作为克隆后的安装前提。`tools/build_course_report.py` 包含原机器的绝对路径，不能直接视作跨机器通用的报告生成入口。

## 克隆后安装并运行

下面以 **Windows 10/11、PowerShell 和桌面浏览器**为例。前端主要面向桌面；Linux/macOS 用户可使用对应的 Python/npm 命令，但一键启动脚本和 Spark 的 Windows 路径探测不适用。

### 1. 准备软件

| 软件 | 建议版本 | 用途 |
| --- | --- | --- |
| Git | 较新稳定版 | 克隆仓库 |
| Python | 3.11 | Flask、数据处理、Notebook、测试 |
| uv | 较新稳定版 | 按 `uv.lock` 安装 Python 依赖 |
| Node.js | 22 LTS | 安装并运行 Vue/Vite 前端 |
| JDK | 17 | 仅重新运行 Spark 时需要 |
| MySQL | 8.x | 仅导入和验证数据库时需要；看板本身不依赖 MySQL |

可从 [Git](https://git-scm.com/downloads)、[Python](https://www.python.org/downloads/)、[uv 安装文档](https://docs.astral.sh/uv/getting-started/installation/)、[Node.js](https://nodejs.org/) 和 [MySQL](https://dev.mysql.com/downloads/) 获取安装方法。安装后重新打开 PowerShell，检查命令：

```powershell
git --version
uv --version
node --version
npm --version
```

Python 3.11 可由 uv 管理；也可以安装本机 Python 3.11：

```powershell
uv python install 3.11
```

### 2. 克隆并检查数据

发布者提供可访问的仓库地址后，在准备存放项目的目录运行：

```powershell
git clone <仓库地址> yrbs-obesity-analysis
cd yrbs-obesity-analysis
```

`<仓库地址>` 是占位符，请换成实际 HTTPS 或 SSH 地址，不要保留尖括号。若使用 Git LFS 分发数据，还需按发布者的说明安装 Git LFS 并获取真实文件。

项目文件必须完整。`data/raw/` 需要上方结构树列出的七份 `.dat` 和七份 `.sas`；`data/processed/`、`data/cleaned/` 各需要七期 Parquet；`document/field_mapping.csv` 和 `reports/` 中的结果也要随项目交付。原始资料来自 [CDC YRBS 数据页面](https://www.cdc.gov/yrbs/data/)，七期指南放在 `document/ProjectSource/`。如果发布时没有包含某些原始数据或结果，需先向发布者获取与上述名称、年份一致的文件；当前项目没有完整的一键下载和重命名脚本。`reports/file_manifest_sha256.csv` 可用于对照原始文件名、大小与哈希。

只运行看板时，至少需要以下结果文件；它们不是首次启动时自动生成的：

```text
reports/statistics/frontend_statistical_results.json
reports/statistics/survey_design_audit.csv
reports/statistics/analysis_sample_audit.csv
reports/ml/model_metadata.json
reports/forecast/frontend_forecast.json
```

缺少文件时先补齐对应成果，不要只根据 `/api/health` 判断所有页面都可用。若要运行测试、Notebook、Spark、MySQL 导入或重训模型，还需对应的 `data/`、`reports/` 和其他项目文件。

### 3. 安装依赖

在项目根目录执行：

```powershell
uv sync --locked --all-groups
npm ci --prefix frontend
```

第一条按锁文件创建 `.venv/` 并安装运行及开发依赖；第二条使用 `frontend/package-lock.json` 安装前端依赖。若 uv 找不到 Python 3.11，先执行上面的 `uv python install 3.11`。完成后可检查：

```powershell
uv run --locked python --version
node --version
```

### 4. 启动后端和看板

推荐打开两个 PowerShell 终端，都先 `cd` 到项目根目录。终端一启动后端：

```powershell
uv run --locked python backend/app.py
```

终端二启动前端，并要求端口被占用时直接报错：

```powershell
npm run dev --prefix frontend -- --port 5173 --strictPort
```

浏览器访问 [http://127.0.0.1:5173](http://127.0.0.1:5173)。检查 [后端健康状态](http://127.0.0.1:5000/api/health) 应返回 `{"status":"ok"}`；再打开 [质量接口](http://127.0.0.1:5000/api/quality)、[模型接口](http://127.0.0.1:5000/api/model) 和 [预测接口](http://127.0.0.1:5000/api/forecast?basis=all)，确认返回 JSON。后端健康检查只覆盖部分统计文件，不能替代这些页面检查。关闭服务时在各自终端按 `Ctrl+C`。

Windows 也可使用 `powershell -ExecutionPolicy Bypass -File .\scripts\start_local.ps1` 一键启动。该脚本会后台启动进程并写入 `logs/`，但不会可靠判断端口是否被其他程序占用；首次安装和排错建议使用上面的两个终端。请确保 5000 和 5173 空闲；如果变更后端地址或端口，需要同时在启动前设置前端 `VITE_API_BASE`，例如 `$env:VITE_API_BASE = 'http://127.0.0.1:5001/api'`，并重新启动前端。

## 分析流程与 Jupyter

安装全部开发依赖后，在项目根目录注册并启动内核：

```powershell
uv run --locked python -m ipykernel install --user --name yrbs-obesity --display-name "Python (YRBS)"
uv run --locked jupyter lab
```

在 Jupyter 中打开 `notebooks/`，选择 **Python (YRBS)** 内核，从 `00` 到 `08` 阅读并按需逐单元运行。笔记将说明和代码交织，默认行为如下：

1. `00` 比较原始数据重新解码结果与已有的 `data/processed/`；如果没有 processed 数据，先运行下方解析命令。
2. `01` 读取 `data/processed/`，把清洗数据和图表写到随机临时目录 `yrbs_cleaning_*`；初始化单元显示图表目录，其上一级即本次 `RUN_DIR`，清洗结果在 `RUN_DIR/cleaned/`。
3. `02` 读取已有 `data/cleaned/`，检查结局缺失。`03` 也读取已有 `data/cleaned/`，将新统计 CSV、JSON 和图表写入初始化单元打印的临时目录 `yrbs_statistics_*`。
4. `04`、`05`、`06` 默认读取已有 Spark、分类模型和预测成果。设置各笔记中的 `RUN_SPARK`、`RUN_TRAINING` 或 `RUN_FORECAST` 为 `True` 才会重算并覆盖对应正式成果。`07` 的数据库查询默认关闭；`08` 读取现有统计结果绘图。

### 从原始文件重新解析和核查

确认七份 `.dat`、七份 `.sas` 和 `document/field_mapping.csv` 均已就位，然后运行：

```powershell
# 重新解码七期原始文件，写入 data/processed/，会覆盖同名文件
uv run --locked python scripts/prepare_yrbs.py

# 可选：原始数据审计写到独立目录，不覆盖现有 reports/
uv run --locked python scripts/audit_yrbs.py --input-dir data/raw --output-dir data/audit_recheck
```

然后运行 `00` 和 `01`。在 `01` 末尾检查断言、行数、缺失数、字段和清洗报告；确认无误后，才能将其临时目录下的七份 `cleaned/yrbs_*.parquet` 复制到 `data/cleaned/`，使 `02`、`03`、Spark 和模型读取新清洗数据。请先备份需要保留的已有结果。

继续运行 `02` 和 `03`，检查 `03` 临时目录的 `statistics/`、`figures/` 和末尾断言，并与原有结果及官方定义核对。确认采用后，将对应统计 CSV/JSON 和报告复制到 `reports/statistics/`，图表复制到 `reports/figures/03_yrbs_formal_statistical_analysis/`。**当前流程不会自动把临时清洗、统计结果同步到正式目录**；直接运行后续脚本或打开看板仍会读取原有正式文件。更新结果后应同时重算下面的模型和预测、重新运行测试，并在需要数据库副本时重新导入。

```powershell
# 从已确认的 data/cleaned/ 重训模型；覆盖 models/ 和 reports/ml/ 成果
uv run --locked python scripts/train_obesity_models.py

# 从已确认的 reports/statistics/yearly_prevalence.csv 重算；覆盖预测成果
uv run --locked python scripts/forecast_trends.py
```

如果只是查看项目已有结论，无须重算或覆盖这些文件。指南关键词检查可用 `uv run --locked python scripts/verify_yrbs_guides.py`；它会重写 `reports/indicator_guide_verification.csv`，关键词命中不能代替逐年语义核验。

### Spark 批处理

安装 JDK 17，设置 `JAVA_HOME` 为实际 JDK 安装目录，确保该目录下存在 `bin/java.exe`：

```powershell
$env:JAVA_HOME = 'C:\Program Files\Eclipse Adoptium\实际的JDK17目录'
$env:PATH = "$env:JAVA_HOME\bin;$env:PATH"
java -version
uv run --locked python scripts/run_spark_analysis.py
```

Spark 读取七份 `data/cleaned/yrbs_*.parquet`，重写 `data/gold/spark_behavior_distribution/` 和 `reports/spark/` 下的成果；预期总行数 105,694、无效权重 0。本项目曾在 Windows 本机运行成功；由于 Java、Spark 路径和 Windows 环境配置各不相同，新的电脑仍需单独验证。脚本还会尝试识别本机特定的 JDK 和 Spark 目录，这些目录不随 Git 分发；出现启动错误时应检查 `JAVA_HOME`、Java 版本、PySpark 安装和 Spark 日志。

## MySQL 导入与对账

此步骤可选，**只看网页不需要 MySQL**。安装并启动 MySQL 8，准备对目标数据库有建库、建表和写入权限的账号。脚本的 `database/schema.sql` 目前固定创建和使用 `yrbs_obesity_analysis`，因此请使用默认数据库名；`MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_USER` 可按环境设置，不要依赖修改 `MYSQL_DATABASE` 来切换建库目标。若本机已有同名数据库，先确认目标及备份：清洗文件哈希发生变化时，导入脚本会在事务中替换相应年份的学生记录。

在项目根目录的 PowerShell 中输入密码，命令不会将密码写进项目文件：

```powershell
$env:MYSQL_HOST = '127.0.0.1'
$env:MYSQL_PORT = '3306'
$env:MYSQL_USER = 'root'
$securePassword = Read-Host 'MySQL password' -AsSecureString
$env:MYSQL_PASSWORD = [System.Net.NetworkCredential]::new('', $securePassword).Password

uv run --locked python scripts/import_mysql.py
uv run --locked python scripts/verify_mysql.py
```

保持默认库名时，完整现有数据的核验输出应包含 `student_records: 105694`、`verified_prevalence_rows: 28`、`verified_forecast_rows: 2`。重复导入相同资产使用哈希跳过或更新相同记录。环境变量只在当前终端有效；结束后可关闭终端。`configs/.env.example` 仅供参考，若使用 `.env`，应自行设置密码并确保该文件不被提交。更多表结构和数据流见 `document/mysql_database_design.md`。

## 测试与故障排查

在完整数据和成果文件已就位的情况下运行：

```powershell
uv run --locked python -m pytest -q
npm run build --prefix frontend
```

| 现象 | 排查方法 |
| --- | --- |
| 克隆后目录为空或地址不可用 | 当前项目尚未提交/配置远程；请先由发布者完成提交和推送并提供真实地址。 |
| `uv`、`npm` 或 `git` 不识别 | 确认软件已安装并在 PATH 中，重开终端后检查版本。 |
| 页面显示数据加载失败 | 确认 Flask 正在 5000 端口运行，逐个检查上面的质量、模型、预测接口和必需成果文件。 |
| `5173` 已占用 | 停止占用者，或在前端命令中换端口并访问 Vite 实际输出的地址；后端默认仍为 5000。 |
| `/api/health` 正常但某页失败 | 健康检查未覆盖全部文件；检查 `reports/ml/`、`reports/forecast/` 和统计文件是否齐全。 |
| Notebook 找不到内核或文件 | 从项目根目录启动 Jupyter，选择 Python (YRBS)，先确认数据文件和依赖齐全。 |
| Spark 找不到 Java 或启动失败 | 检查 JDK 17、`JAVA_HOME`、Java/Spark 路径和控制台日志；本项目的机器特定工具目录不随仓库提供。 |
| MySQL 连接失败或缺表 | 确认服务、主机、端口、账号权限及密码；使用固定的 `yrbs_obesity_analysis` 数据库名。 |

## 研究结果与解释边界

- 年度比例和分组检验使用每个波次的调查权重、分层和 PSU；肥胖/超重结局缺失者按对应分析排除。
- 分类实验以 2013—2021 年训练、2023 年选型、2025 年留出测试。2025 年调查加权 ROC-AUC 为 0.607，0.5 阈值召回率为 0，不能用于个人诊断。
- 使用七期年度率做 2026 年探索性外推：肥胖率 14.39%、超重率 13.32%。四次滚动回测中最近观测值基线优于线性趋势，所以点估计沿用 2025 年值；这不表示实际情况一定不变，也没有可靠的预测区间。
- 数据来源、字段可比性、缺失、测量误差和方法细节见 `reports/quality_assessment_phase1.md`、`reports/statistics/`、`reports/ml/model_report.md` 和 `reports/forecast/forecast_report.md`。
