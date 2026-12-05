# FinScope · 财报分析系统

三源（A 股 / 港股 / 自有财务）统一的本地财报分析终端。支持财务指标分析、杜邦分解、同行对标、异常预警、财务健康评分与 AI 解读。全部本地运行。

![界面](docs/preview.png)

## 功能

| 模块 | 说明 |
|---|---|
| 总览 | 核心指标卡、财务健康分、盈利趋势、风险预警摘要 |
| 数据管理 | A 股/港股抓取（支持批量）、自有财务 Excel 导入、数据质量校验、科目映射 |
| 趋势分析 | 多主体叠加、自定义报告期区间、同比视图 |
| 同行对比 | 柱状排名、分位数、多维雷达图 |
| 杜邦分解 | ROE = 净利率 × 总资产周转率 × 权益乘数，含变动归因 |
| 预警中心 | 规则化异常检测、按主体/严重度筛选、CSV 导出 |
| 健康评分 | 盈利/成长/偿债/营运/现金流五维度 0-100 打分与排名 |
| AI 解读 | 基于结构化指标生成点评，支持本地 Ollama 与 API 代理，含防幻觉数字校验 |

## 快速开始

```bash
# 1. 克隆并进入
git clone <your-repo-url>
cd fin-analysis

# 2. 创建虚拟环境
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 启动
streamlit run app/dashboard.py
```

浏览器打开 <http://localhost:8501>。首次使用到「数据管理」输入股票代码（如 `600519`）抓取数据，再到「总览」查看。

## 目录结构

```
fin-analysis/
├── .streamlit/config.toml   # 主题配置
├── config/
│   ├── accounts.yaml        # 标准科目 + 三源科目映射
│   ├── metrics.yaml         # 指标公式、杜邦、异常规则
│   └── peers.yaml           # 同行分组 + 汇率
├── collectors/              # a_share / hk_share / internal 采集器
├── pipeline/                # 科目归一、币种换算
├── storage/                 # SQLite schema 与读写
├── metrics/                 # 指标引擎、异常检测、健康评分
├── ai/                      # AI 解读（含 prompt 与数字校验）
├── app/                     # Streamlit 多页面应用
└── data/                    # 本地数据（已 gitignore）
```

## 配置自有财务

1. 在「数据管理 → 导入自有财务」下载 CSV 模板。
2. 模板格式：第一列为科目名，其余列为 `YYYY-MM-DD` 报告期。
3. 在 `config/accounts.yaml` 的 `internal` 段补充映射：`你的科目名: 标准科目key`（标准 key 见同文件 `standard_accounts`）。
4. 导入后即可参与全部分析。

## AI 解读

两种后端，在页面内切换：

- **本地 Ollama**（默认，推荐）：数据不出机器。需先安装 Ollama 并 `ollama pull qwen2.5:7b`。
- **API 代理**：兼容 OpenAI 接口，默认指向 `http://127.0.0.1:15721/v1`（CC Switch）。

> **隐私提示**：自有财务数据敏感。建议优先使用本地 Ollama；若走 API，请先脱敏。

## 数据说明

- A 股：AkShare 新浪财报接口，季度/半年/年度累计口径。
- 港股：AkShare 港股接口，年报/中报为主，按 `config/peers.yaml` 汇率折算为人民币。
- 所有原始数据存储于本地 `data/db/finance.db`，**不会自动上传**。

## 免责声明

本系统仅用于个人财务研究与学习，所有评分与解读均为基于公开/自有数据的规则化分析，**不构成任何投资建议**。
