# gaofengxian — 回测/校验结果输出、gene_analysis 分析产物与已有文档归位逐接口核对

> 项目根：`D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\gaofengxian`
> 核对日期：2026-12-27；探测解释器：`D:\Softwares\miniconda3\envs\stock\python.exe`（Python 3.12.16 / pandas 3.1.2 / numpy 2.5.5 / pyarrow 19.0.1）
> 本文件仅为文档产出：未修改任何现有数据、代码、前端功能；探测脚本仅写入 `%TEMP%`，项目内新增文件仅本草稿。
> 口径来源标注：`[实测探测]`＝用上述 Python 实际打开文件读取 schema/值；`[代码确认]`＝生成脚本源码行号确认；`[文档记载]`＝项目已有文档/报告记载；`[推断]`＝依据命名/时间戳/参数文本推断（无生成脚本或无法完全证实）。

## 0. 核对结论速览

- `gene_analysis/` 共 **34 个文件**：15 `.json`、8 `.html`、2 `.parquet`、1 `.npz`、4 `.md`、2 `.pkl`、1 `.log`、1 空 `.txt`。
- 其中**机器可读输出接口 18 个**：15 JSON + 2 Parquet + 1 NPZ；**内嵌数据契约 HTML 4 个**（`<script type="application/json">`）；**静态 HTML 报告 4 个**；**Markdown 分析报告 4 个**；另有 4 个辅助/非接口产物。
- 另有 `artifacts/perf_before.json`、`artifacts/perf_after.json` 两个性能基准 JSON（第 54 轮 `bench_round54.py:64` 生成，属验收性能数据，详见 §6.3）。
- 关键不一致共 **12 项**（详见 §8），核心为：`strategy_txt_result*.json` 四版本输出路径冲突与对比报告引用旧版本、`strategy_txt_engine_check.json` 与 v1 HTML 内嵌 check 快照不同、`docs/CALIBER.md` 被多处引用但文件不存在、`PROJECT_INDEX.md` 数据 schema/轮次过时、`results_emotion_path.json::meta.t4_note` 分箱数与实测数据冲突、`gene_analysis_search.py` 声明的两个产物缺失。

---

## 1. 输出接口与产物总览

### 1.1 gene_analysis/ 全量文件清单（实测文件大小与修改时间）

| 文件 | 字节 | 修改时间 | 类别 | 生成脚本（首行写入点） | 更新方式 |
|---|---:|---|---|---|---|
| `gene_analysis/genes.parquet` | 149,495 | 12-23 19:59 | 输出接口 | `gene_analysis_1.py:135`（DuckDB COPY ZSTD） | 全量重算 |
| `gene_analysis/bases.parquet` | 10,551,773 | 12-23 20:23 | 输出接口 | `gene_analysis_1.py:292` | 全量重算 |
| `gene_analysis/market_bits.npz` | 189,399,569 | 12-25 09:42 | 输出接口/缓存 | `gene_analysis_optimize.py:138` | 一次性归档缓存（存在即复用） |
| `gene_analysis/results.json` | 41,187 | 12-24 16:24 | 输出接口 | `gene_analysis_2.py:250` | 全量重算 |
| `gene_analysis/report.html` | 158,183 | 12-24 16:46 | 静态 HTML 报告 | `gene_analysis_3.py:754` | 全量重算 |
| `gene_analysis/results_condition_A.json` | 160,173 | 12-24 19:48 | 输出接口 | `gene_analysis_condA.py:256` | 全量重算 |
| `gene_analysis/report_condition_A.html` | 193,363 | 12-24 19:48 | 静态 HTML 报告 | `gene_analysis_condA.py:677` | 全量重算 |
| `gene_analysis/results_optimize.json` | 194,836 | 12-25 10:07 | 输出接口 | `gene_analysis_optimize.py:356` | 全量重算（依赖 npz 缓存） |
| `gene_analysis/report_optimize.html` | 73,065 | 12-25 10:09 | 静态 HTML 报告 | `gene_analysis_report_optimize.py:329` | 全量重算 |
| `gene_analysis/results_daily_trends.json` | 870,326 | 12-25 11:34 | 输出接口 | `gene_analysis_daily_trends.py:129` | 全量重算 |
| `gene_analysis/results_limitup_refine.json` | 216,507 | 12-25 11:00 | 输出接口 | `gene_analysis_limitup_refine.py:290` | 全量重算 |
| `gene_analysis/report_limitup_refine.html` | 8,013,524 | 12-26 20:57 | 内嵌数据契约 HTML | `gene_analysis_report_limitup_refine.py:668` 初写；`gene_analysis_report_emotion.py:744`、`gene_analysis_report_ohlc.py:465`、`gene_analysis_report_pattern_new.py:159` 原位追加/替换 | 多次原位增量扩展 |
| `gene_analysis/results_optimal_selection.json` | 526,720 | 12-25 13:41 | 输出接口 | `gene_analysis_select_optimal.py:142` | 全量重算 |
| `gene_analysis/results_emotion_path.json` | 5,841,441 | 12-26 13:58 | 输出接口 | 初写 `gene_analysis_emotion_path.py:368`；原位增量 `gene_analysis_r12_universe_path.py:193`(+t3)、`gene_analysis_ohlc_path.py:231`(+t4)、`gene_analysis_ohlc_path_20.py:210`(t4.impact 扩展)、`gene_analysis_reclassify_pattern.py:343`(形态重分类) | 一次初写 + 多次原位扩展 |
| `gene_analysis/strategy_r12_executable.html` | 20,166 | 12-26 22:10 | 静态 HTML 报告 | 项目内无对应生成脚本 `[推断]` 手工/外部生成 | 一次性归档 |
| `gene_analysis/backtest_r12_2020_2026.json` | 4,457,535 | 12-27 00:04 | 输出接口 | `backtest_r12_overnight.py:295` | 全量重算（一次性归档） |
| `gene_analysis/backtest_r12_2020_2026.html` | 4,116,825 | 12-27 00:07 | 内嵌数据契约 HTML | `build_backtest_html.py:617` | 全量重算 |
| `gene_analysis/research_audit_and_future_directions.md` | 16,941 | 12-27 10:32 | Markdown 分析报告 | 人工撰写 `[文档记载]` | 一次性归档 |
| `gene_analysis/results_error_fix.json` | 14,800 | 12-27 10:45 | 输出接口 | `fix_research_errors.py:251` | 全量重算 |
| `gene_analysis/report_error_fix.md` | 10,962 | 12-27 10:46 | Markdown 分析报告 | 人工撰写 `[文档记载]` | 一次性归档 |
| `gene_analysis/results_gaps_1_3_5_8.json` | 20,171 | 12-27 11:21 | 输出接口 | `research_gaps_1_3_5_8.py:388` | 全量重算 |
| `gene_analysis/report_gaps_1_3_5_8.md` | 10,296 | 12-27 11:21 | Markdown 分析报告 | 人工撰写 `[文档记载]` | 一次性归档 |
| `gene_analysis/strategy_txt_result_v1.json` | 1,220,309 | 12-27 13:28 | 输出接口（无写盘脚本） | 无现存脚本；参数文本与 `backtest_strategy_txt_v1.py:323-337` 完全一致 `[推断]` 由该脚本运行后改名归档 | 一次性归档 |
| `gene_analysis/strategy_txt_backtest_v1.html` | 1,141,504 | 12-27 13:31 | 内嵌数据契约 HTML（无写盘脚本） | 无现存脚本；契约同 `build_strategy_txt_html_v1.py:225,511-512` `[推断]` 由该脚本生成 | 一次性归档 |
| `gene_analysis/strategy_txt_result_c0x095.json` | 980,035 | 12-27 14:42 | 输出接口（无写盘脚本） | 无现存脚本 `[推断]` 参数敏感性变体 | 一次性归档 |
| `gene_analysis/strategy_txt_result_c0x1095_oldrank.json` | 1,474,635 | 12-27 14:46 | 输出接口（无写盘脚本） | 无现存脚本 `[推断]` 参数敏感性变体 | 一次性归档 |
| `gene_analysis/report_strategy_comparison.md` | 17,066 | 12-27 14:02 | Markdown 分析报告 | 人工撰写 `[文档记载]` | 一次性归档（已过时，见 §8） |
| `gene_analysis/strategy_txt_result.json` | 1,473,914 | 12-27 15:43 | 输出接口 | `backtest_strategy_txt.py:372`（注意 `backtest_strategy_txt_v1.py:337` 也写同名文件） | 全量重算 |
| `gene_analysis/strategy_txt_engine_check.json` | 2,976 | 12-27 15:47 | 输出接口 | `rqalpha_vectorbt_verify.py:214` | 全量重算（pkl 缓存可复用，见 §2.12） |
| `gene_analysis/strategy_txt_backtest.html` | 1,373,364 | 12-27 15:52 | 内嵌数据契约 HTML | `build_strategy_txt_html.py:631` | 全量重算 |
| `gene_analysis/rqalpha_strategy_txt_dbg.pkl` | 714,817 | 12-27 13:02 | 辅助缓存（非接口） | `rqalpha_vectorbt_verify.py:125-129`（`RQ_SHORT` 环境变量触发） | 缓存复用 |
| `gene_analysis/rqalpha_strategy_txt.pkl` | 631,637 | 12-27 15:46 | 辅助缓存（非接口） | `rqalpha_vectorbt_verify.py:125-129` | 缓存复用 |
| `gene_analysis/_dbg.log` | 315,046 | 12-27 13:04 | 调试日志（非接口） | 调试运行重定向 `[推断]` | 追加 |
| `gene_analysis/新建 文本文档.txt` | 0 | 12-23 20:51 | 空文件（非接口） | 无 | — |

### 1.2 接口依赖拓扑（代码确认）

```
data/daily_bw.parquet + limitup_days.parquet + lhb.parquet + stocks.parquet
  └─ gene_analysis_1.py ──► genes.parquet, bases.parquet
       └─ gene_analysis_2.py ──► results.json ──► gene_analysis_3.py ──► report.html
       └─ gene_analysis_condA.py ──► results_condition_A.json ──► report_condition_A.html
       └─ gene_analysis_optimize.py ──► market_bits.npz (cache) + results_optimize.json ──► report_optimize.html
       └─ gene_analysis_limitup_refine.py ──► results_limitup_refine.json
       └─ gene_analysis_select_optimal.py ──► results_optimal_selection.json
       └─ gene_analysis_daily_trends.py ──► results_daily_trends.json
       └─ gene_analysis_emotion_path.py ──► results_emotion_path.json
            ├─ gene_analysis_r12_universe_path.py (原位 +t3)
            ├─ gene_analysis_ohlc_path.py (原位 +t4)
            ├─ gene_analysis_ohlc_path_20.py (原位 t4.impact 扩展)
            ├─ gene_analysis_reclassify_pattern.py (原位形态重分类)
            └─ gene_analysis_report_{emotion,ohlc,pattern_new}.py + gene_analysis_verify_{pattern,ohlc}.py ──► report_limitup_refine.html (含 trends-data / ep-data)
gene_analysis_daily_trends.json + market_bits.npz + mainline.parquet
  ├─ backtest_r12_overnight.py ──► backtest_r12_2020_2026.json ──► build_backtest_html.py ──► backtest_r12_2020_2026.html
  ├─ backtest_strategy_txt.py ──► strategy_txt_result.json ─┬─► build_strategy_txt_html.py ──► strategy_txt_backtest.html
  │                                                         └─► rqalpha_vectorbt_verify.py ──► strategy_txt_engine_check.json (+rqalpha_strategy_txt*.pkl)
  ├─ fix_research_errors.py ──► results_error_fix.json
  └─ research_gaps_1_3_5_8.py ──► results_gaps_1_3_5_8.json
```

---

## 2. JSON 输出接口逐项核对（15 个）

### 2.1 `gene_analysis/backtest_r12_2020_2026.json`

- **生成脚本与行号**：`backtest_r12_overnight.py`；输入 `data/daily_bw.parquet`(:39)、`data/stocks.parquet`(:28)、`gene_analysis/results_daily_trends.json`(:31，取 `series` 中 `id == "r12"` 的 7 条件)、`gene_analysis/market_bits.npz`(:33)、`data/mainline.parquet`(:58，情绪 t−2)；写出 `:295`。
- **顶层键（实测逐字）**：`params`, `summary`, `daily`, `trades`, `names`。
  - `params`：`engine`, `data`, `period`, `init`, `cost_side_pct`, `cost_roundtrip_pct`, `max_pos_day`, `cap_pos_pct`, `amp_range`, `score`, `emotion_coef`, `fill_assumption`, `t1_rule`；`emotion_coef` 键 = `情绪高潮期`, `情绪降温期`, `其余`, `情绪冰点期`, `缺失`。
  - `summary`：`init`, `final`, `ret_amt`, `ret_pct`, `max_dd_pct`, `max_dd_amt`, `n_trades`, `win_rate`, `avg_trade`, `avg_ret_pct`, `avg_win`, `avg_loss`, `by_year`, `emotion_missing_days`, `strict_lowheat_pick_pct`；`by_year` 键 = `2020`…`2026`。
  - `daily`（list，1688 条）：`day`, `equity`, `ret_pct`, `ret_amt`, `cash`, `emotion`, `coef`, `rows`, `n_buy`, `n_sell`, `n_hold_close`。
  - `trades`（list，4470 条）：`buy_date`, `sell_date`, `symbol`, `shares`, `buy_price`, `sell_price`, `buy_amount`, `sell_amount`, `fees`, `realized`, `ret_pct`, `score`, `amp`, `lb`, `ret20`, `strict_lowheat`, `sell_note`。
  - `names`：dict，1737 个 `symbol -> name`。
- **时间范围/更新方式/单位口径**：`2020-01-02` ~ `2026-12-18`（1688 交易日，`:53`）；全量重算、一次性归档 `[代码确认]`；初始资金 50,000 元，买/卖各 0.15%（往返 0.3%），单日最多 3 只、单票 ≤20% 净值；`daily.ret_pct = (equity/INIT - 1)*100` 是**累计收益率而非日收益率**（`:245-251`）`[代码确认]`；情绪 t−2 系数高潮/降温 1.0、其余 0.7、冰点 0.5、缺失填 0.7（661 日）；k=0 涨停价 `c0` 假设必成交、t+1 开盘卖出，一字跌停顺延。实测 `final=3227404117.22`、`ret_pct=6454708.23`、`max_dd_pct=-11.83`、`n_trades=4470`、`win_rate=60.02`、`avg_ret_pct=1.28`。
- **调用示例**：`build_backtest_html.py:9` 全量读取嵌入 `PAYLOAD`；`verify_round76.py:3,54` 读取 `trades` 的 `symbol`/`score` 与前端 `/api/pool/metrics` 44 个交易日逐一对照；`_probe76.py:69` 亦读取 `[代码确认]`。
- **已知限制**：k=0 `c0` 必成交与全额复利导致不可实盘的 32.27 亿元；未扣封单排队逆向选择/冲击成本，Rqalpha/VectorBT 当时未安装（`params.engine` 明记）；情绪缺失 661 日伪填 0.7；严格低热占比仅 43.88%。

### 2.2 `gene_analysis/results.json`

- **生成脚本与行号**：`gene_analysis_2.py:250`；输入 `bases.parquet`(:20)、`genes.parquet`(:21)。
- **顶层键（14 个，实测）**：`meta`, `gene_len`, `n_genes_total`, `field_coverage`, `distributions`, `coverage_table`, `pool`, `pool_70`, `pool_compare`, `joint_coverage`, `joint_coverage_70`, `future3_lhb`, `example_C_MA5`, `example_MA10_MA20`。
  - `meta`（9）：`universe`, `gene_def`, `base_rule`, `pool_threshold`, `prev_pool_threshold`, `window_cal`, `numeric_grid`, `fine_grid`, `c90_def`。
  - `gene_len`（9）：`n_genes`, `n_symbols`, `len_min`, `len_max`, `len_mean`, `len_median`, `len_lt5`, `len_ge5`, `len_1`。实测 `13590 / 3097 / 1 / 85 / 10.94 / 10 / 4114 / 9476 / 1850`。
  - `field_coverage`（20，逐字顺序）：`获利盘`, `筹码集中度`, `自由换手率`, `换手率分位`, `自由流通市值`, `涨停`, `龙虎`, `涨停次数·近1月`, `上榜次数·近1月`, `涨停次数·近3月`, `上榜次数·近3月`, `涨停次数·近6月`, `上榜次数·近6月`, `涨停次数·近1年`, `上榜次数·近1年`, `涨停次数·近2年`, `上榜次数·近2年`, `涨停次数·近3年`, `上榜次数·近3年`, `未来3日入龙虎榜`；每项 `{non_null, total, rate_pct}`。
  - `distributions`（18，逐字顺序）：`profit_获利盘`, `c70_筹码集中度`, `fhsl_自由换手率`, `fhsl_pct_换手率分位`, `free_float_mv_自由流通市值亿`, `ma250_250日均线`, `limup_m1_近1月涨停次数`, `limup_m3_近3月涨停次数`, `limup_m6_近6月涨停次数`, `limup_y1_近1年涨停次数`, `limup_y2_近2年涨停次数`, `limup_y3_近3年涨停次数`, `lhb_m1_近1月上榜次数`, `lhb_m3_近3月上榜次数`, `lhb_m6_近6月上榜次数`, `lhb_y1_近1年上榜次数`, `lhb_y2_近2年上榜次数`, `lhb_y3_近3年上榜次数`；每项 `{n, min, p25, median, p75, max, mean}`。
  - `coverage_table`（list 141）：`{condition, covered_genes, coverage_pct, in_pool}`；`pool`（list 58）与 `pool_70`（list 33）、`example_C_MA5`/`example_MA10_MA20`（各 list 1）同结构；`pool_compare`：`{threshold, prev_threshold, new_added, removed, n_pool_60, n_pool_70}`；`joint_coverage`/`joint_coverage_70`：`{count, rate_pct}`；`future3_lhb`：`{base_count, base_rate_pct, gene_count, gene_rate_pct, note}`。
- **时间范围/口径/更新方式**：覆盖 `data/daily_bw.parquet` 全量基因（2016-01-04 ~ 2026-12-18，由 bases 决定）；全量重算 `[代码确认]`；基因＝连续 `cover=true` 亮色段，代表规则＝最右侧 ≤5 碱基任一满足即满足（OR 聚合），共性池阈值 60%（旧 70% 保留为 `pool_70`/`prev_pool_threshold`）`[代码确认]`；`c90=(q90hi-q90lo)/(q90hi+q90lo)*100`，滚动窗口自然日含当日 30/90/180/365/730/1095 `[代码确认/meta 记载]`。
- **调用示例**：`docs/FILTER.md:179` 引用其「最大共性池（阈值 ≥60%，共 25 条，见 report.html 第四节）」并与 `filter_engine.py::SOURCE_FIELDS` 映射；`gene_analysis_3.py:9` 生成 `report.html`。
- **已知限制/不一致**：`docs/FILTER.md:179` 的「共 25 条」对应 `pool` 中 60% 池的具体子集而非 58 条全表；`docs/高收益分析.txt:7` 仍要求 70% 阈值（历史需求文本，与实现 60% 不同）。

### 2.3 `gene_analysis/results_condition_A.json`

- **生成脚本**：`gene_analysis_condA.py:256`；输入 `bases.parquet`(:22)、`genes.parquet`(:23)。
- **顶层键（17 个）**：`meta`, `n_genes_all`, `n_genes_A`, `A_rate_pct`, `n_bases_A`, `n_conds`, `coverage_table`, `pool_60_all`, `pool_60_new`, `pool_70_all`, `pool_70_new`, `joint_60_new`, `joint_70_new`, `joint_60_all`, `observation_check`, `future3_lhb`, `distributions`。实测 `n_genes_all=13590`、`n_genes_A=3138`、`A_rate_pct=23.09`、`n_bases_A=15469`、`n_conds=194`。
  - `meta`（10）：`title`, `universe`, `gene_def`, `base_rule`, `condA_rule`, `condA_spec`, `pool_thresholds`, `incremental_pool_rule`, `window_cal`, `grid`；`grid` 键 = `c70`, `c90`, `free_float_mv`, `profit`, `fhsl`, `fhsl_pct`, `C_over_MA`, `MA_over_MA`, `window_counts`。
  - `coverage_table`（list 194）：`{condition, covered_genes, coverage_pct, all_covered_genes, all_coverage_pct, delta_pp, class, kind, ma, ma_s, ma_l, th, win, in_pool_60, in_pool_70}`（`kind`/`ma*`/`th`/`win` 按条件类型存在）；
  - `pool_60_all`（list 120 str）、`pool_70_all`（list 107 str）；`pool_60_new`（list 89 dict）、`pool_70_new`（list 76 dict）同 coverage_table 结构；`joint_*`：`{count, rate_pct}`；
  - `observation_check`：`profit>50%`, `profit>60%`, `fhsl_pct>85%`, `fhsl_pct>80%`, `note`；`future3_lhb`：`{A_gene_count, A_gene_rate_pct, all_gene_count, all_gene_rate_pct, note}`；`distributions`（8 键）每项 `{A, ALL}`。
- **口径/更新方式**：条件 A = 12 条基因级身份卡条件同时满足（每条代表碱基 OR 聚合，跨 12 条 AND）；增量新池排除 A 自身、A 逻辑蕴含恒真条件及 A 子集实测 100% 条件；阈值 60%/70%；全量重算 `[代码确认/meta]`。
- **调用示例**：`gene_analysis_optimize.py:33`、`gene_analysis_limitup_refine.py:25`（读 `meta.grid` / `coverage_table`）、`gene_analysis_emotion_path.py:201`（读 `meta.grid`）、`gene_analysis_reclassify_pattern.py:72`（读 `meta.grid`）、`gene_analysis_report_optimize.py`、`gene_analysis_search.py:27`。
- **已知限制**：`condA_spec` 的 12 条与 `results_optimize.json::meta.condition_A` 一致，但条件标签字符串形式不同（前者结构化、后者中文短名）。

### 2.4 `gene_analysis/results_daily_trends.json`

- **生成脚本**：`gene_analysis_daily_trends.py:129`；输入 `results_limitup_refine.json`(:24，取第四节条件集合：基准「当日涨停」+ 9 个附加收窄组合)、`market_bits.npz`(:28)、`data/daily_bw.parquet`(:37)。
- **顶层键（3 个）**：`meta`, `dates`, `series`。
  - `meta`（10）：`source`, `base_condition`, `n_dates`, `date_min`, `date_max`, `max20_formula`, `precision_definition`, `thresholds`, `eq50_rows_in_base`, `note`；`thresholds=[30,40,50]`、`n_dates=2663`、`date_min=2016-01-04`、`date_max=2026-12-18`、`eq50_rows_in_base=11`。
  - `dates`：list 2663 个 `YYYY-MM-DD` 字符串。
  - `series`（list 10）：`{id, label, tier, adds, conditions, n_sel, n_valid, n30, n40, n50, p30, p40, p50, total_sel, active_days, valid_days, avg_sel, peak_sel, peak_sel_dt, mean_p30, mean_p40, mean_p50}`（22 键）。
- **口径/更新方式**：`max20_formula = max(high[t+1..t+20])/close[t]-1`（后复权，窗口不含当日，需满 20 个未来交易日）；逐日精确率 `pT`＝当日满足条件且 max20 有效者中 `max20>=T` 的占比，有效样本为 0 记 `null`；`>=50%` 与亮色 `>50%` 口径相差恰好 50.0% 边界行（11 行）；全量重算 `[代码确认/meta]`。
- **调用示例**：`backtest_r12_overnight.py:31`（`series` 中 `id="r12"` 条件）、`fix_research_errors.py:29`、`research_gaps_1_3_5_8.py:55`、`gene_analysis_emotion_path.py:21`、`gene_analysis_select_optimal.py:19`、`gene_analysis_report_limitup_refine.py:13`；内嵌至 `report_limitup_refine.html#trends-data`（逐字相等，实测 `True`）。

### 2.5 `gene_analysis/results_emotion_path.json`

- **生成脚本**：初写 `gene_analysis_emotion_path.py:368`，后多次原位扩展：`gene_analysis_r12_universe_path.py:193`(+`t3`)、`gene_analysis_ohlc_path.py:231`(+`t4`)、`gene_analysis_ohlc_path_20.py:210`(扩展 `t4.impact`)、`gene_analysis_reclassify_pattern.py:343`(形态重分类)。
- **顶层键（5 个）**：`meta`, `t1`, `t2`, `t3`, `t4`。
  - `meta`（33 键）：`r12_conditions`, `t1_source`, `t1_precision_source`, `t1_lag_definition`, `t1_main_sample`, `temp_bins`, `temp_bins_note`, `t2_universe`, `t2_anchor`, `t2_curve`, `t2_mdd`, `t2_max20`, `t2_pattern_rule`, `t2_valid_n`, `t2_skipped_short`, `t3_universe`, `t3_anchor_n`, `t3_skipped_short`, `t3_skipped_bad_price`, `t3_curve`, `t3_mdd`, `t3_max20`, `t3_pattern_rule`, `t3_heat_bins`, `t3_note`, `t4_anchor_n`, `t4_prices`, `t4_groups`, `t4_heat_bins`, `t4_impact_definition`, `t4_note`, `t4_pattern_rule`, `pattern_reclassified_by`。
    - `r12_conditions` = `['当日涨停','C>MA10','C>MA20','C>MA120','C>MA250','自由流通市值<300亿','近1月涨停≥3次']`；`t2_valid_n=1644`、`t3_anchor_n=t4_anchor_n=33234`（全市场 R12 命中 33,494 行中满 20 根后续 K 线者；`t3_skipped_short=260`）、`pattern_reclassified_by='gene_analysis_reclassify_pattern.py (m02882)'`。
  - `t1`：`{emotions, temp_bins, main_n, dist_nsel, lags, daily, rank_definition}`；`dist_nsel` = `{n_days, date_min, date_max, overall, by_emotion, by_temp_bin}`；`lags` 为 list 3。
  - `t2`/`t3`：`{patterns, max20_groups, mdd_bins, heat_bins(仅t3), overall, by_pattern, by_group, cross, comparison_vs_t2(仅t3)}`；`patterns=['大阳板','T字板','一字板']`；`overall`（t2 11 键：`label,n,mean_curve,median_curve,mdd,mdd_hist,shallow_5pct,shallow_10pct,end20_positive_pct,mean_end20,mean_max20`；t3 18 键在此基础上加 `band,heat,no_mdd_pct,median_end20,median_max20,t20_within5_pct,t20_iqr`）；`comparison_vs_t2` = `{gene_n, universe_n, gene_mean_end20, universe_mean_end20, gene_mdd_mean, universe_mdd_mean, gene_shallow5, universe_shallow5, gene_pos20, universe_pos20, gene_ge50_share, universe_ge50_share}`。
  - `t4`：`{anchor_n, heat_bins, prices, impact, impact_summary, impact_bins, impact_agg_bins, impact_agg, impact_agg_summary}`；`prices`/`impact`/`impact_summary`/`impact_agg`/`impact_agg_summary` 各含 `{open, high, low}`；实测 `impact_bins` 32 箱、`impact_agg_bins` 15 箱，`prices[cat]` 长度 28 组（=全部 + 3 形态 + 6 档 MAX20 + 18 交叉）。
- **时间范围/口径/更新方式**：t1 情绪 1,030 日 `2022-08-26`~`2026-12-18`（主样本 1,012 日、股票数分布 1,029 日）；t2/t3/t4 锚点取自 `results_daily_trends.json` 的 `dates` 全域（2016-01-04~2026-12-18）。新形态口径：一字板＝开盘涨幅>9% 且最低涨幅≥9%；T字板＝开盘涨幅≥7% 的非一字板；大阳板＝开盘涨幅<7%（涨幅均相对后复权 `close[t-1]`）；`t2_mdd` 固定基准 `min_{k=0..20}`，`t3_mdd=min(0,min_{k=1..20})`；t4 扩展 `d=1..20, m=d+1..20`。一次初写 + 多次原位扩展 `[代码确认]`。
- **调用示例**：`gene_analysis_report_emotion.py:12`、`gene_analysis_report_ohlc.py:16`、`gene_analysis_report_pattern_new.py:12`、`gene_analysis_verify_pattern.py:8,13`、`gene_analysis_verify_ohlc.py:9`；内嵌至 `report_limitup_refine.html#ep-data`（实测逐字相等 `True`）。
- **已知限制/不一致**：`meta.t4_note` 写「精细29箱与聚合16箱」而实测 `impact_bins=32`、`impact_agg_bins=15`（`gene_analysis_verify_ohlc.py:15` 断言 32/15）；`gene_analysis_ohlc_path_20.py:4` 注释写「3 价格 × 190 (d,m) 组合 × 16 分箱 = 9,120 单元」，而 `gene_analysis_report_ohlc.py:161` 写「3 价格 × 171 个 (d,m) 组合 = 570 组」；与 `research_audit_and_future_directions.md:4` 的「精细 32 箱与聚合 15 箱」一致。

### 2.6 `gene_analysis/results_error_fix.json`

- **生成脚本**：`fix_research_errors.py:251`；输入 `results_daily_trends.json`(:29)、`market_bits.npz`(:31)、`data/daily_bw.parquet`(:37)、`data/mainline.parquet`(:199)。
- **顶层键（8 个）**：`meta`, `label_bases`, `label_compare_by_subset`, `entry_counts`, `matrix`, `segment_stability`, `emotion_audit`, `field_timing_audit`。
  - `meta`（11）：`anchors=33234`, `period=['2016-01-07','2026-11-20']`, `r12_conditions`, `cost_buy_pct=0.15`, `cost_sell_pct=0.15`, `min_n_guard=100`, `compounding=False`, `leverage=False`, `timeline`, `exit_rules`, `disclosure`；`exit_rules` = `{E1_k2_open, E0_k20_close, E2_stop10_tp30}`。
  - `label_bases`：`{c0_basis, k1_open_basis, note}`；前两者各 `{mean_max20, median_max20, ge30_n, ge30_pct, lt20_n, lt20_pct}`。
  - `label_compare_by_subset`/`entry_counts`/`matrix` 共用 7 个子集键：`全部锚点（仅作对照）`, `k1可成交A（开盘涨幅−9.5%~+9%）`, `A + k0大阳板`, `A + k0大阳板 + 振幅5~12%`, `A + k0大阳板 + 振幅5~12% + 低热`, `A + k0大阳板 + k1开盘≥0%`, `A + k0大阳板 + 振幅5~12% + k1开盘≥0%`；`label_compare_by_subset.*` 各 `{n, c0_ge30_pct, k1_ge30_pct, c0_lt20_pct, k1_lt20_pct, strong_downgrade_pct}`；`matrix.*` 各含 `E1_k2_open`/`E0_k20_close`/`E2_stop10_tp30`。
  - `segment_stability`：`2016–2019`, `2020–2022`, `2023–2026` 各含 3 退出规则；`emotion_audit`：`{coverage_start, earlier_days_no_label, default_70pct_fill_removed, t2_coefficient_calibrated, groups_E2_on_main_subset}`（后者 7 情绪键）；`field_timing_audit`：list 8，每项为 4 元素 `[字段, 确定时点, 可否用于k=1开盘决策, 说明]`，首项 `['k=0 当日涨停 / c0 / 开盘·最高·最低·收盘 / 振幅', 'k=0 收盘后', '是', '收盘确认形态']`。
- **口径/更新方式**：k=0 只择股 → k=1 开盘买入（仅可成交者）→ k=2+ 卖出；不复利、无杠杆、往返 0.3%；全量重算 `[代码确认]`。
- **调用示例**：`gene_analysis/report_strategy_comparison.md:5,83-84` 引用；报告 `report_error_fix.md:5`。
- **已知限制**：`-10%/+30%` 属 ex-ante 候选规则非最优参数；未扣封单排队逆向选择/冲击成本/停牌卖不出/退市幸存者偏差（`meta.disclosure`）。

### 2.7 `gene_analysis/results_gaps_1_3_5_8.json`

- **生成脚本**：`research_gaps_1_3_5_8.py:388`；输入 `data/daily_bw.parquet`(:48)、`results_daily_trends.json`(:55)、`market_bits.npz`(:57)、`data/mainline.parquet`(:124)。
- **顶层键（5 个）**：`meta`, `gap1_fill`, `gap3_weak_classifier`, `gap5_interaction_oos`, `gap8_capacity`。
  - `meta`（9）：`anchors=33234`, `period=['2016-01-07','2026-11-20']`, `r12_conditions`, `cost_roundtrip_pct=0.3`, `buy_rule='k=1 open, gap1∈(−9.5%,+9%)'`, `sell_earliest='k=2 open'`, `strong_label='max(high[k=1..20])/open[d=1]−1 ≥ 30%'`, `weak_label='< 20%'`, `seed=42`。
  - `gap1_fill`（12）：`tradable_A_rule`, `n_all`, `n_A`, `n_excluded`, `excluded_pct`, `excluded_profile`, `open_gap_layers`, `liquidity_layers`, `k1_lock_proxy_in_A_pct`, `fill_rate_sensitivity_assumption_only`, `adverse_selection_proxy`, `unavailable_data`；`excluded_profile` = `{n,e1_mean_pct,e1_median_pct,e1_ci95,e1_win_pct,e2_mean_pct,e2_ci95,strong_pct,weak_pct,mean_max20_buy_pct}`；`open_gap_layers` 键 = `<−5%`, `−5~0%`, `0~5%`, `5~9%`；`liquidity_layers` 键 = `成交额后30%`, `成交额30~70%`, `成交额前30%`；`fill_rate_sensitivity_assumption_only` 键 = `q=0.2`, `q=0.3`, `q=0.5`, `q=0.7`, `q=1.0`；`adverse_selection_proxy` = `{low_liq_e1_mean_pct, high_liq_e1_mean_pct, spread_pp, note}`。
  - `gap3_weak_classifier`（14）：`target`, `model`, `train`, `val`, `test`, `n_train`, `n_val`, `n_test`, `auc_weak`, `thresholds`, `quantile_operating_points`, `permutation_importance_test_top10`, `baseline_test`, `excluded_fields_future`；`auc_weak` = `{train,val,test_hgb,test_logreg}`；`thresholds` 8 键（`tau=0.55/0.60/0.65/0.70 | test_2023_2026/all_A`）；`quantile_operating_points` = `{keep_lowest_10%_pweak_test, keep_lowest_20%_pweak_test, keep_lowest_30%_pweak_test}`；`baseline_test` = `{strong_pct, weak_pct, e1_mean_pct, e2_mean_pct}`。
  - `gap5_interaction_oos`（6）：`n_cells_guarded`, `n_cells_positive_e1`, `n_cells_nonpositive_e1`, `top15_by_n`, `positive_e1_cells_all`, `walk_forward_tau0_60`。
  - `gap8_capacity`（10）：`amount_unit_check`, `adv20_definition`, `median_adv20_wan`, `p10_adv20_wan`, `median_k1_amount_wan`, `participation_by_order_notional`, `daily_capacity_by_adv_participation`, `sigma20_daily_median`, `impact_sensitivity_ASSUMPTION_ONLY`, `flow_limitations`；`amount_unit_check` = `{inferred_unit, median_amount_x1e4_div_volume_vs_close_ratio, note}`；`participation_by_order_notional` 键 = `5万元`, `50万元`, `500万元`, `5000万元`, `52300万元`；`daily_capacity_by_adv_participation` 键 = `1%ADV`, `3%ADV`, `5%ADV`, `10%ADV`；`impact_sensitivity_ASSUMPTION_ONLY` 9 键（`eta=0.5/1.0/2.0 × notional=50万/500万/5000万`）。
- **口径/更新方式**：全量重算、固定 `seed=42` `[代码确认]`；排除 `cover`/`zone`/`pos`/`max20_gt50`/`总龙头` 等未来字段；ADV20 中位 30,696.63 万元。
- **调用示例**：`gene_analysis/report_gaps_1_3_5_8.md:6` 与 `report_strategy_comparison.md:5,85` 引用；`build_strategy_txt_html_v1.py:295` 引用其 2.1086% 冲击损耗结论。
- **已知限制**：无法实测 k=1 真实成交率（缺集合竞价量/封单/逐笔/分钟数据）；冲击 η 为显式假设。

### 2.8 `gene_analysis/results_limitup_refine.json`

- **生成脚本**：`gene_analysis_limitup_refine.py:290`；输入 `bases.parquet`(:24)、`results_condition_A.json`(:25)、`results_optimize.json`(:26)、`market_bits.npz`(:73)。
- **顶层键（11 个）**：`meta`, `base`, `single_add_stats`, `dim_stats`, `best_by_recall`, `top_f2`, `top_precision`, `top_lift`, `beam_best_by_k`, `pareto_front`, `breakeven`。
  - `meta`（9）：`base_condition`, `n_market_rows=7769843`, `n_gene_targets=13590`, `n_add_candidates=193`, `base_rate_pct=1.9129`, `n_evaluated=87151`, `dims`（11 项：`K线价与均线`,`均线与均线`,`当日龙虎榜`,`换手率分位数`,`涨停基因(窗口)`,`筹码集中度 c70`,`筹码集中度 c90`,`自由换手率`,`自由流通市值`,`获利盘`,`龙虎基因(窗口)`）, `metrics`, `search`（`193 单条件 + 18,528 两两穷举 + 3–6 条件多目标束搜索（位集精确计数）`）。
  - `base`（8）：`market_sel=120037`, `market_sel_pct=1.5449`, `gene_hit=3784`, `gene_recall_pct=27.84`, `bright_hit=15423`, `bright_precision_pct=12.85`, `lift=6.72`, `f2=0.2257`。
  - `single_add_stats`（list 193）：`{adds, conditions, n_add, market_sel, market_sel_pct, narrow_pct, bright_hit, bright_precision_pct, gene_hit, gene_recall_pct, coverage_loss_pct, lift, f2, f1, d_f2, d_precision_pp, d_lift, d_recall_pp, rows_per_gene, dim, category, efficiency_pp_per_pp, required_dp_pp_for_f2}`（23 键）。
  - `dim_stats`（list 11）：`{dim, n_cond, best_f2, best_precision, best_lift, max_d_f2, max_d_precision_pp, max_d_lift, median_d_precision_pp}`（其中 3 个 `best_*` 为 21 键字典）。
  - `best_by_recall` 键 = `25,22,20,18,15,12,10,8,5`（20 键字典）；`beam_best_by_k` 键 = `3,4,5,6`；`top_f2`（list 25，含可选 `category` 的 20/21 键异构字典）；`top_precision`/`top_lift`（各 20 键）；`pareto_front`（list 1，20 键）；`breakeven` = `{p0, r0, f2_0, k_4p0_over_r0, marginal_pp_per_1pp_recall, formula, n_positive_df2=0, n_zero_df2=6, n_negative_df2=187}`。
- **口径/更新方式**：在「当日涨停」上 AND 附加条件；`ΔF2=F2-F2(基准)`、`Δ精确率=pp`、`Δ富集=lift-lift(基准)`、`Δ保留=pp`；全量重算 `[代码确认/meta]`。
- **调用示例**：`gene_analysis_daily_trends.py:24`、`gene_analysis_emotion_path.py:22`、`gene_analysis_select_optimal.py:20`、`gene_analysis_report_limitup_refine.py:12`、`_augment_refine.py:3`。
- **已知限制**：优化目标为 MAX20>50 基因命中而非 k=1 买入强股；`ΔF2>0` 组合为 0（`research_audit_and_future_directions.md:29` 错误 2）。

### 2.9 `gene_analysis/results_optimal_selection.json`

- **生成脚本**：`gene_analysis_select_optimal.py:142`；输入 `results_daily_trends.json`(:19)、`results_limitup_refine.json`(:20)。
- **顶层键（9 个）**：`meta`, `best`, `rows`, `mean_rank_by_T`, `mean_prec_by_T`, `daily_rank`, `daily_prec`, `yearly`, `pair_win_pct`。
  - `meta`（10）：`universe`, `ids=['r12','r15','r18','r20','r22','r25']`, `thresholds=[30,40,50]`, `n_dates=2663`, `date_min='2016-01-04'`, `date_max='2026-12-18'`, `paired_valid_days_per_threshold=7881`, `rank_rule`, `precision_rule`, `composite_rule`。
  - `best`（7）：`{id, label, by_mean_rank, by_mean_precision, mean_rank_all, mean_prec_overall, conditions}`，实测最优 `r12`：综合平均排名 2.4869、综合平均准确率 29.3286%。
  - `rows`（list 6，29 键）：`{id, label, tier, adds, conditions, mean_rank_all, mean_rank_by_T, mean_rank_overall, mean_prec_by_T, mean_prec_overall, win_rate_pct_by_T, win_rate_pct, strict_win_rate_pct, top2_rate_pct, last_rate_pct, avg_sel, peak_sel, peak_sel_dt, valid_days, total_sel, gene_recall_pct, bright_precision_pct, lift, f2, market_sel_pct, prec_rank_30, prec_rank_40, prec_rank_50, prec_rank_overall}`；`win_rate_pct_by_T` 键 = `30,40,50`。
  - `mean_rank_by_T`/`mean_prec_by_T`/`daily_rank`/`daily_prec`：均以 `30`/`40`/`50` 为一级键，二级键为 `r12,r15,r18,r20,r22,r25`；`yearly` 键 = `2016`…`2026`，各 `{n_days, mean_rank, mean_prec_overall}`；`pair_win_pct` 为 6×6 配对胜率矩阵。
- **口径/更新方式**：每交易日每阈值在 6 档均有效时按精确率降序排名（并列平均名次，1 最优），三阈值合并取均值；全量重算 `[代码确认/meta]`。
- **调用示例**：`gene_analysis_report_limitup_refine.py:14,647`。
- **已知限制**：排除 r≥5/8/10 三档极端条件，结论仅限 r12~r25 六档比较。

### 2.10 `gene_analysis/results_optimize.json`

- **生成脚本**：`gene_analysis_optimize.py:356`；输入 `bases.parquet`(:32)、`results_condition_A.json`(:33)、`market_bits.npz` 缓存(:27,:98-103)。
- **顶层键（13 个）**：`meta`, `benchmarks`, `single_stats`, `top_singles`, `top_pairs`, `beam_best_by_k`, `top_f2`, `top_f1`, `top_lift`, `best_by_tier`, `best_by_sel`, `pareto_front`, `recommendations`。
  - `meta`（12）：`universe`, `n_market_rows=7769843`, `n_gene_targets=13590`, `n_conditions=194`, `n_cover_rows=148629`, `base_rate_pct=1.9129`, `condition_A`（12 条中文条件短名：`筹码集中c70<20%`,`筹码集中c90<30%`,`自由流通市值<150亿`,`获利盘>20%`,`换手率分位>60%`,`自由换手率>2%`,`C>MA5`,`C>MA10`,`MA5>MA10`,`MA5>MA20`,`近2年涨停≥3次`,`近3年有龙虎榜`）, `threshold`, `metrics_def`（8 键：`market_sel_pct`,`narrow_pct`,`gene_recall_pct`,`coverage_loss_pct`,`bright_precision_pct`,`lift`,`f2`,`rows_per_gene`）, `search`（`194 单条件 + 18,717 两两穷举 + 3–7 条件多目标束搜索（位集精确计数）`）, `max_single_gene_recall_pct=92.99`, `tier_feasibility`（≥95%/99% 档在当前网格不可达）。
  - `benchmarks` = `{condA, pool60, pool70}`（各 16 键）；`single_stats`（list 194，15 键）：`{conditions,n,market_sel,market_sel_pct,narrow_pct,bright_hit,bright_precision_pct,gene_hit,gene_recall_pct,coverage_loss_pct,lift,rows_per_gene,f1,f2,f3}`；其余全部方案列表/字典（`top_singles` 25、`top_pairs` 25、`beam_best_by_k` 3..7、`top_f2` 25、`top_f1` 15、`top_lift` 15、`best_by_tier` 92/90/85/80/75/70/60/50/40/30/20、`best_by_sel` 0.5/1/2/3/5/8/12/20、`pareto_front` 85）为 16 键 = 上述 15 键 + `idxs`。
  - `recommendations` = `{max_f2, recall_90, recall_70}`，各 `{metrics, diff_vs_A, rationale}`。
- **口径/更新方式**：全市场 194 条件位集精确计数；无新增硬阈值，按「缩窄范围 vs 覆盖损失」数据驱动搜索；全量重算（复用 npz 缓存）`[代码确认]`。
- **调用示例**：`gene_analysis_report_optimize.py:11,309`、`gene_analysis_limitup_refine.py:26`、`_probe_opt.py:2`。
- **已知限制**：单条件基因覆盖上限 92.99%（`筹码集中c70<40%`），AND 组合不可能超过该上限。

### 2.11 `gene_analysis/strategy_txt_result.json`（及 3 个同源变体）

- **生成脚本与行号**：主文件 `backtest_strategy_txt.py:372`；**注意** `backtest_strategy_txt_v1.py:337` 也写同名 `strategy_txt_result.json`（覆盖风险，见 §8）。三个变体 `_v1.json`、`_c0x095.json`、`_c0x1095_oldrank.json` 项目内**无现存写盘脚本** `[实测 grep 确认]`；`_v1.json` 的 `params` 文本与 `backtest_strategy_txt_v1.py:323-337` 逐字一致 `[推断]` 为旧脚本运行后改名归档，另两个为参数敏感性存档 `[推断]`。
- **输入依赖**：`data/daily_bw.parquet`(:39)、`gene_analysis/market_bits.npz`(:48，R12 7 条件，全市场命中 33,494 行，其中满 20 根未来 K 线 33,234)、`data/mainline.parquet`(:98，温度)、`data/stocks.parquet`(:107，简称)。
- **顶层键（5 个，四版本一致）**：`params`, `summary`, `daily`, `trades`, `orders`。
  - `params`（16）：`engine`, `period`, `init`, `cost_one_side_pct`, `cost_roundtrip_pct`, `max_pos`, `pos_weight_pct`, `r12_conditions`, `pattern_filter`, `timing`, `buy`, `stop`, `take_profit`, `ranking`, `no_buy_stats`, `assumptions`。`no_buy_stats` 基础键 `{sealed, no_candidate, cap, timing}`，主文件/`c0x095`/`c0x1095_oldrank` 另含 `open_at_lim`，`c0x095`/`c0x1095_oldrank` 另含 `limit_miss`。
  - `summary`（13）：`init`, `final`, `ret_amt`, `ret_pct`, `max_dd_pct`, `n_trades`, `win_rate`, `avg_trade`, `avg_ret_pct`, `avg_buy_vs_c0_pct`, `n_days`, `period`, `by_year`（`2022`…`2026`）。
  - `daily`（list 1045，2022-08-26~2026-12-18）：`{day, equity, ret_pct, ret_amt, cash, n_hold, temperature, allow, positions}`。
  - `trades`：主/`c0x095`/`c0x1095_oldrank` 为 19 键 `{buy_date, sell_date, symbol, shares, buy_price, sell_price, c0, buy_amount, sell_amount, fees, realized, ret_pct, reason, hold_bars, score, pattern, name, lb, note}`；`v1` 为 16 键（无 `name`, `lb`, `note`）。
  - `orders`：主/`c0x095`/`c0x1095_oldrank` 为 11 键 `{date, symbol, side, shares, price, fill_price, name, lb, reason, pattern, score}`（实测列表内存在 3 组异构键集：最小 6 键 `date,price,reason,shares,side,symbol`、中间 9 键 +`lb,name,score`、完整 11 键 +`fill_price,pattern`）；`v1` 为 8 键 `{date, symbol, side, shares, price, reason, pattern, score}`（存在 2 组异构键集）。
- **四版本关键差异（实测 `params.buy` / `ranking` / `summary`）**：

| 文件 | `params.buy` 摘要 | `params.ranking` 摘要 | `no_buy_stats` | `summary.final` | `n_trades` |
|---|---|---|---|---:|---:|
| `strategy_txt_result.json` | k=1 涨停=`high[k=1]/c0−1>0.098`，涨停价=当日最高价；一字封死无法买；开板打板按 `c0×1.095`；其余开盘价 | 仅一字/T字；优先 20日涨幅<40%、close/MA5−1<8%、振幅<12%（取消1板优先与振幅5~8%） | `sealed=279, open_at_lim=242, no_candidate=1, cap=49, timing=279` | 63025.81 | 1045 |
| `strategy_txt_result_v1.json` | k=1 最低价≥+9%无法买；非一字且盘中触及涨停按涨停价代理买入，其余按开盘价 | 优先1板、20日涨幅<40%、close/MA5−1<8%、振幅5~8% | `sealed=282, no_candidate=2, cap=0, timing=159` | 904807075.28 | 1138 |
| `strategy_txt_result_c0x095.json` | k=1 最低价≥+9%无法买；全部非一字板按 `c0×0.95` 挂限价买单（不使用是否触及涨停的未来信息） | 同 v1（旧排序） | `sealed=642, limit_miss=1342, no_candidate=4, cap=151, timing=449` | 11782.45 | 749 |
| `strategy_txt_result_c0x1095_oldrank.json` | 同 c0x095 但挂单价 `c0×1.095` | 同 v1（旧排序） | `sealed=285, limit_miss=0, no_candidate=1, cap=65, timing=289` | 70109.25 | 1052 |

- **时间范围/更新方式/单位口径**：`['2022-08-26','2026-12-18']`（1045 日，受温度数据起点约束），初始 100,000 元，单边 0.01%/往返 0.02%，最多持仓 3 只、单票 20% 净值；主文件 `stop` 为后 20 日内相对 c0 −3% 止损、跌破 MA5 按 MA5 卖出、同日取最高价、一字跌停顺延；补仓严格按昨日「后」判定；全量重算 `[代码确认]`。
- **调用示例**：`rqalpha_vectorbt_verify.py:17`；`build_strategy_txt_html.py:16`；`build_strategy_txt_html_v1.py:9`；`gene_analysis/report_strategy_comparison.md:4-5`。
- **已知限制/不一致**：四版本成本口径（0.02% 往返）与 `backtest_r12_2020_2026.json`（0.3% 往返）差 15×，绝对收益不可直接横向相减；`orders` 异构键集要求下游按 `.get()` 容错；`report_strategy_comparison.md` 引用的是 `_v1` 数值却链接主文件（§8 #1）。

### 2.12 `gene_analysis/strategy_txt_engine_check.json`

- **生成脚本与行号**：`rqalpha_vectorbt_verify.py:214`；输入 `strategy_txt_result.json`(:17)、`data/daily_bw.parquet`(:25-28)、`rqalpha_strategy_txt.pkl` / `rqalpha_strategy_txt_dbg.pkl`(:125-137，**存在即复用缓存，不自动重算 Rqalpha**)、`rqalpha` 6.5.1(:110-124)、`vectorbt` 1.2.3(:150-196)。
- **顶层键（6 个，实测逐字）**：`engines`, `rqalpha`, `vectorbt_metrics`, `vectorbt_orders_check`, `self_summary`, `verdict`。
  - `engines`：`{rqalpha:'rqalpha 6.5.1 + 自定义本地数据源（后复权日线）', vectorbt:'vectorbt 1.2.3（收益指标 + 订单复算）', self:'backtest_strategy_txt.py 逐日事件驱动'}`。
  - `rqalpha`（6）：`{final_equity=68506.58, corr_vs_self=-0.237131, max_abs_diff=119068.95, mean_diff=12228.05, n_days=1045, n_orders_sent=2091}`。
  - `vectorbt_metrics`（10）：`{total_return_pct=-36.97, final_value=63025.81, max_drawdown_pct=-90.73, sharpe_ratio=-0.097, sortino_ratio=-0.133, calmar_ratio=-0.164, win_rate_pct=49.67, best_day_pct=6.78, worst_day_pct=-9.19, monthly_returns_pct}`（`monthly_returns_pct` 为 53 个月键）。
  - `vectorbt_orders_check`（5）：`{total_return_pct=-64.49, final_value=35514.91, max_drawdown_pct=-5482.57, n_orders_accepted=2089, note}`。
  - `self_summary`（13）：同 `strategy_txt_result.json::summary`（`final=63025.81`）；`verdict`（4）：`primary`, `vectorbt_from_orders`, `rqalpha`, `t_plus_1`。
- **时间范围/更新方式/口径**：与 `strategy_txt_result.json` 同步（2022-08-26~2026-12-18）；全量重算但 pkl 缓存可复用 `[代码确认]`；`verdict.primary` 主引擎与 VectorBT `from_holding` 逐日净值零误差；`verdict.vectorbt_from_orders` 订单复算 35,514.91 元与主引擎差 −43.7%（同日买卖资金可用时序与手续费记账差异）；`verdict.rqalpha` 指出 `current_bar` 按收盘价撮合限价单，不支持日内触及涨停价成交，仅作账户/撮合约束参照；`verdict.t_plus_1` 主引擎与 Rqalpha 同受 T+1 约束。
- **调用示例**：`build_strategy_txt_html.py:17,629` 与 `result` 组装成 `PAYLOAD`；`report_strategy_comparison.md:5,98` 引用（但引用的是 v1 时代数值，见 §8 #2）。

---

## 3. Parquet 输出接口（2 个，实测 Arrow schema）

### 3.1 `gene_analysis/genes.parquet`

- **生成脚本**：`gene_analysis_1.py:135`（DuckDB `COPY ... (FORMAT PARQUET, COMPRESSION ZSTD)`）；输入 `data/daily_bw.parquet`(:42)、`data/stocks.parquet`(:93)、`data/limitup_days.parquet`(:96)、`data/lhb.parquet`(:99)。
- **行数**：13,590（=基因段数）；**0 null**；parquet metadata：`created_by=DuckDB version v1.5.6 (build 069cc9f9b5)`，1 row group。
- **精确 schema**：

| 列 | Arrow dtype |
|---|---|
| `symbol` | `string` |
| `gid` | `double` |
| `g_start` | `date32[day]` |
| `g_end` | `date32[day]` |
| `n_days` | `int64` |
| `n_hit` | `double` |
| `g_lo` | `int64` |
| `g_hi` | `int64` |

- **口径/更新方式**：基因＝每只股票三层颜色(zone)中连续 `cover=true` 亮色段；`n_hit` 为该段代表碱基命中数；全量重算 `[代码确认]`。
- **调用示例**：`gene_analysis_2.py:21`、`gene_analysis_condA.py:23`、`gene_analysis_search.py:26`。

### 3.2 `gene_analysis/bases.parquet`

- **生成脚本**：`gene_analysis_1.py:292`（`bases_df.to_parquet(..., index=False)`）；输入同 3.1，另有 `data/lhb.parquet` JOIN(:120)、`data/daily_bw.parquet` 派生 `fhsl_pct`(:127-128)、`computeChips` 复刻(:146-149)、滚动窗口计数(:270-284)、`future3_lhb`(:289)。
- **行数**：55,733（基因最右侧 ≤5 代表碱基全字段表）；pandas index `RangeIndex int64`；parquet metadata：`created_by=parquet-cpp-arrow version 19.0.1`，1 row group。
- **精确 schema（45 列）**：

| 列 | Arrow dtype | nulls | 列 | Arrow dtype | nulls |
|---|---|---:|---|---|---:|
| `symbol` | `string` | 0 | `p50` | `double` | 3600 |
| `gid` | `double` | 0 | `limup_m1` | `int32` | 0 |
| `base_rank` | `int64` | 0 | `lhb_m1` | `int32` | 0 |
| `dt` | `string` | 0 | `limup_m3` | `int32` | 0 |
| `pos` | `int64` | 0 | `lhb_m3` | `int32` | 0 |
| `open` / `high` / `low` / `close` | `double` ×4 | 0 | `limup_m6` | `int32` | 0 |
| `volume` / `amount` | `double` ×2 | 0 | `lhb_m6` | `int32` | 0 |
| `ma5` / `ma10` / `ma20` / `ma30` / `ma60` / `ma120` / `ma250` | `double` ×7 | 0 | `limup_y1` | `int32` | 0 |
| `fhsl` | `double` | 2834 | `lhb_y1` | `int32` | 0 |
| `fhsl_ma5` | `double` | 2834 | `limup_y2` | `int32` | 0 |
| `rank_n` | `int32` | 4097 | `lhb_y2` | `int32` | 0 |
| `rank_total` | `int64` | 0 | `limup_y3` | `int32` | 0 |
| `is_limitup` | `bool` | 0 | `lhb_y3` | `int32` | 0 |
| `on_lhb` | `bool` | 0 | `future3_lhb` | `bool` | 0 |
| `name` | `string` | 0 | `free_shares` | `int64` | 2834 |
| `free_float_mv` | `double` | 2834 | `fhsl_pct` | `double` | 4097 |
| `profit` | `double` | 3600 | `c70` | `double` | 3600 |
| `c90` | `double` | 3600 | | | |

- **口径/更新方式**：`fhsl_pct=round(100*(1-(rank_n-1)/rank_total),2)`；`profit`/`c70`/`c90`/`p50` 来自 `computeChips` 600 档三角分布衰减（`profit` 0–1 小数，`c90=(q90hi-q90lo)/(q90hi+q90lo)*100`）；滚动窗口为自然日含当日 30/90/180/365/730/1095，涨停按 symbol、龙虎按 6 位 code 去重日；全量重算 `[代码确认]`。
- **调用示例**：`gene_analysis_2.py:20`、`gene_analysis_condA.py:22`、`gene_analysis_optimize.py:32`、`gene_analysis_limitup_refine.py:24`、`gene_analysis_emotion_path.py:202`、`gene_analysis_reclassify_pattern.py:73`、`verify_round61.py:14`/`verify_round63.py:12`/`verify_round65.py:24` 逐行对照 `daily_bw.parquet` 派生列；`docs/FILTER.md:243` 记载 12 个窗口列逐行对照最大误差 0.0。
- **已知限制**：`dt` 为 `string` 而非 `date32`（与 genes.parquet 的 `g_start/g_end` 类型不同）；`future3_lhb` 属未来标签，不可用于事前决策（`research_gaps_1_3_5_8.py` 明确排除）。

---

## 4. NPZ 位集缓存接口（1 个）

### 4.1 `gene_analysis/market_bits.npz`

- **生成脚本**：`gene_analysis_optimize.py:138`（`np.savez(CACHE, bm=BM, bcover=BCOVER, names=np.array(NAMES), nu=np.int64(NU))`）；命中缓存时 `:98-103` 校验 `names` 一致性与 0.011 覆盖率容差后直接复用。输入 `bases.parquet`(:32)、`results_condition_A.json`(:33)、`daily_bw.parquet`/`limitup_days.parquet`/`lhb.parquet`（仅缓存未命中路径 :105-140）。
- **精确数组（实测，`allow_pickle=False` 可直接加载）**：

| 数组名 | shape | dtype | 含义 |
|---|---|---|---|
| `bm` | `(194, 971231)` | `uint8` | 194 条件 × ceil(7,769,843/8) 字节；`np.packbits(..., bitorder="little")` 位打包逐行股票-日布尔命中 |
| `bcover` | `(971231,)` | `uint8` | 亮色 `cover` 列的同口径 little-endian 位打包 |
| `names` | `(194,)` | `<U11` | 194 条件名（如 `C>MA5`, `C>MA10`, `C>MA20`, `C>MA30`, `C>MA60`, `C>MA120`, `C>MA250`, `MA5>MA10`） |
| `nu` | `()` | `int64` | 全市场股票-日行数 = `7769843` |

- **口径/更新方式**：一次性归档缓存；**仅当文件不存在时才全量重建**（`gene_analysis_optimize.py:97-103`），不会随 `daily_bw.parquet` 增量更新自动失效 `[代码确认]`。
- **调用示例**：
  - `gene_analysis_optimize.py:98-103,143`：`_z=np.load(CACHE)` → `BM=_z["bm"]`, `BCOVER=_z["bcover"]`, `NU=int(_z["nu"])`, `UB=np.unpackbits(BM, axis=1, bitorder="little")[:NU, :]`。
  - `backtest_r12_overnight.py:33`、`backtest_strategy_txt.py:48`、`backtest_strategy_txt_v1.py:45`、`gene_analysis_daily_trends.py:28`、`gene_analysis_emotion_path.py`、`gene_analysis_limitup_refine.py:73`、`gene_analysis_ohlc_path.py:29`、`gene_analysis_ohlc_path_20.py:30`、`gene_analysis_r12_universe_path.py:28`、`gene_analysis_reclassify_pattern.py:187`、`fix_research_errors.py:31`、`research_gaps_1_3_5_8.py:57`。
- **已知限制**：位序必须 `bitorder="little"`，与行序和 `daily_bw.parquet` 全表顺序强绑定；任何上游行数/排序变化需手动删除重建，现有代码只校验 `names` 与覆盖率容差 0.011。

---

## 5. HTML 报告与内嵌数据契约（8 个）

### 5.1 `gene_analysis/backtest_r12_2020_2026.html`（内嵌数据契约）

- **生成脚本**：`build_backtest_html.py`；读取 `backtest_r12_2020_2026.json`(:9)，模板 `<script id="PAYLOAD" type="application/json">__PAYLOAD__</script>`(:266)，`:616` `json.dumps(DATA, ensure_ascii=False, separators=(",", ":"))` 替换，`:617` 写盘；JS 消费 `var D=JSON.parse(...)`(:270)、`var days=D.daily, trades=D.trades, P=D.params, S=D.summary;`(:260)、`var NAME=D.names||{};`(:486)。
- **契约实测**：`PAYLOAD`（3,670,540 字符）顶层键 `params, summary, daily, trades, names`，与 `backtest_r12_2020_2026.json` **JSON 逐字相等（`True`）**。
- **交互**：净值曲线按 `daily`（累计 `ret_pct`）、交易明细按 `trades` + `names` 映射简称；标题「低热大阳板 · 隔夜打板模拟实盘 | 2020–2026」。

### 5.2 `gene_analysis/strategy_txt_backtest.html`（内嵌数据契约）

- **生成脚本**：`build_strategy_txt_html.py`；读取 `strategy_txt_result.json`(:16)、`strategy_txt_engine_check.json`(:17)；模板 `<script id="PAYLOAD">`(:284)；`:629` `payload={"result": RES, "check": CHK}`；`:630-631` 写盘；JS 消费 `var R=D.result, C=D.check`（约 :1235373）、`var days=R.daily, trades=R.trades, orders=R.orders, P=R.params, S=R.summary;`(:271)、`var vtb=C.vectorbt_metrics||{}, vo=C.vectorbt_orders_check||{}, rq=C.rqalpha||{};`(:329)。
- **契约实测**：`PAYLOAD`（1,217,330 字符）顶层键 `result`, `check`；`result` 与 `strategy_txt_result.json` **相等（`True`）**，`check` 与 `strategy_txt_engine_check.json` 同快照（rqalpha.final_equity=68506.58, self_summary.final=63025.81）。
- **交互**：亮/暗双主题、净值曲线（收益率%/金额元、对数/线性、年份缩放、框选、悬浮）、「交易明细窗口」（日期选择器+前后日+左中右买入/持有/卖出卡片，按 `orders` 与 `positions` 重建）、成交记录表、参数与校验卡片（读 `check`）。

### 5.3 `gene_analysis/strategy_txt_backtest_v1.html`（内嵌数据契约，无现存写盘脚本）

- **疑似生成脚本**：`build_strategy_txt_html_v1.py`（读 `strategy_txt_result.json`:9、`strategy_txt_engine_check.json`:10；模板 `<script id="PAYLOAD">`:225；`:511-512` 写盘）——但当前 HTML 对应的 `result` 是 `strategy_txt_result_v1.json`，说明生成时磁盘上的 `strategy_txt_result.json` 尚为 v1 版，事后被主脚本覆盖 `[推断]`。
- **契约实测**：`PAYLOAD`（1,047,256 字符）顶层键 `result`, `check`；`result` 与 `strategy_txt_result_v1.json` **相等（`True`）**，与当前 `strategy_txt_result.json` 不同；`check` 内嵌快照为 `rqalpha.final_equity=64468.86`、`self_summary.final=904807075.28`，**与当前盘上 `strategy_txt_engine_check.json`（68506.58 / 63025.81）不一致**（§8 #2）。
- **交互**：与 5.2 同构（JS `var days=R.daily...` 约 :1060538）；标题「交易策略.txt · 模拟实盘回测 | 2022–2026」。

### 5.4 `gene_analysis/report_limitup_refine.html`（双内嵌数据契约 + ECharts）

- **生成脚本**：初写 `gene_analysis_report_limitup_refine.py:668`（读取 `results_limitup_refine.json`:12、`results_daily_trends.json`:13、`results_optimal_selection.json`:14、`web/vendor/echarts.min.js`:15）；后续 `gene_analysis_report_emotion.py:744`、`gene_analysis_report_ohlc.py:465`、`gene_analysis_report_pattern_new.py:159` 原位追加章节并同步内嵌数据；`gene_analysis_verify_pattern.py:10-13`、`gene_analysis_verify_ohlc.py:12-20` 校验一致性。
- **契约实测（两个 `<script type="application/json">`）**：
  - `#trends-data`（869,666 字符）：顶层键 `meta, dates, series`，与 `results_daily_trends.json` **相等（`True`）**。
  - `#ep-data`（5,830,432 字符）：顶层键 `meta, t1, t2, t3, t4`，与 `results_emotion_path.json` **相等（`True`）**（`gene_analysis_verify_pattern.py:12` 会先替换 `\u003c`/`\u003e`/`\u0026` 再比对）。
- **交互数据契约**：JS 变量 `PALETTE`, `THCOLORS`, `dateIdx`, `defSel`, `series`, `ths`, `ECOL`, `PCOL`, `PC`, `PCROSS`, `U_CATALOG`, `CAT`, `CH`, `METRIC_LAB`, `data`, `U5_MLAB`, `U5_COL`, `ms`, `ds`, `ps`；下拉框 DOM id 含 `ep-patsel`, `ep-mpatsel`, `u3-patsel`, `u3-mpatsel`, `u3-qpatsel`, `u4-patsel-open`, `u4-patsel-high`, `u4-patsel-low`（`gene_analysis_verify_pattern.py:38-42` 断言三分类选项完整）。

### 5.5 静态 HTML 报告（无内嵌数据契约，4 个）

| 文件 | 生成脚本 | 实测结构 | 说明 |
|---|---|---|---|
| `gene_analysis/report.html` | `gene_analysis_3.py:754`（读 `results.json`:9） | 0 `<script>`、0 `application/json`、7 `<svg>`、20 `<table>` | 主升浪前期共性分析报告（阈值 60%），纯静态 HTML |
| `gene_analysis/report_condition_A.html` | `gene_analysis_condA.py:677` | 0 `<script>`、10 `<svg>`、15 `<table>` | 条件 A 约束下最大共性池分析报告，纯静态 |
| `gene_analysis/report_optimize.html` | `gene_analysis_report_optimize.py:329`（读 `results_optimize.json`:11） | 0 `<script>`、3 `<svg>`、6 `<table>` | 数据驱动缩窄条件搜索报告，纯静态 |
| `gene_analysis/strategy_r12_executable.html` | 无现存脚本 `[推断]` 手工/外部 | 0 `<script>`、0 `<svg>`、4 `<table>` | R12 涨停锚点可执行交易策略实证研究；`research_audit_and_future_directions.md:23` 以 `#L111`/`#L146` 行锚引用 |

---

## 6. Markdown 分析产物与辅助数据

### 6.1 gene_analysis/ 下 4 个 Markdown 分析报告

| 文件 | 标题 | 关联数据接口 | 主题/性质 |
|---|---|---|---|
| `gene_analysis/report_error_fix.md`（89 行） | `# 前期研究错误修复报告（第一批：时序、口径、标签、时点、情绪、指标）` | `results_error_fix.json`, `backtest_r12_2020_2026.json` | 分析结论报告；L4 明确声明未重跑/未改写旧回测 |
| `gene_analysis/report_gaps_1_3_5_8.md`（91 行） | `# 研究空白 ① ③ ⑤ ⑧ 专项报告` | `results_gaps_1_3_5_8.json`, `market_bits.npz` | 分析结论报告；L3 声明未改写旧回测；L6 指向机器可读 JSON |
| `gene_analysis/report_strategy_comparison.md`（151 行） | `# 两套涨停策略对比评价：可行性、优势劣势与回测结果` | 声称 `backtest_r12_2020_2026.html/.json` + `strategy_txt_backtest.html` / `strategy_txt_result.json` + `strategy_txt_engine_check.json` | 分析结论报告；**数值实际对应 v1 时代输出，与当前文件冲突（§8 #1/#2）** |
| `gene_analysis/research_audit_and_future_directions.md`（155 行） | `# 前期研究审计：错误、未考究之处与后续研究方向` | `results_limitup_refine.json`, `results_daily_trends.json`, `backtest_r12_2020_2026.*` | 方法论审计与建议；L4 口径（32/15 箱）与实际数据一致 |

### 6.2 辅助/非接口产物

- `gene_analysis/rqalpha_strategy_txt.pkl`（631,637 B）、`rqalpha_strategy_txt_dbg.pkl`（714,817 B）：`rqalpha_vectorbt_verify.py:112-129` 的 Rqalpha `sys_analyser.output_file` 缓存；存在即复用，属 Rqalpha 内部 pickle，不作为对外接口。
- `gene_analysis/_dbg.log`（315,046 B）：调试运行日志，非数据接口。
- `gene_analysis/新建 文本文档.txt`（0 B）：空文件，非数据接口。

### 6.3 artifacts/ 与 logs/ 中含接口说明的产物

- `artifacts/perf_before.json`、`artifacts/perf_after.json`：第 54 轮 `bench_round54.py:64` 生成的接口性能基准，顶层 25 键（均为 `{first, median, min, bytes}` 结构）：`meta`, `counts`, `trade_dates`, `stocks`, `search`, `stock_info`, `day_hits`, `similar`, `watchlist_pool`, `sim_pool`, `build_status`, `lhb_meta`, `lhb_day`, `lhb_days`, `lhb_stock`, `mainline_meta`, `mainline_day`, `limitup`, `limitups`, `stock_day_bw`, `stock_day_fw`, `stock_week_bw`, `stock_week_fw`, `stock_month_bw`, `stock_month_fw`；`verify_round54.py:212-213` 读取比对。仅记录 REST 接口耗时与响应字节，不描述 gene_analysis 产物。
- `artifacts/*.png`、`logs/*.png`：历史验收截图，无接口说明。
- `logs/app_new.err.log`（4 行，Uvicorn 启动信息）、`logs/app_new.out.log`（14,429 B）：服务运行日志，无接口说明。
- 上游数据接口元数据（非本次产物，但被所有回测读取）：`data/meta.json`（实测当前 `rows_bw=7769843, stocks=3402, days=2672, hit_days=2643, hit_pairs=133108, date_min='2016-01-04', date_max='2026-12-18'`，另含 `caliber` 文本）、`data/shape_meta.json`、`data/source_paths.json`。

---

## 7. 已有接口文档归位

### 7.1 项目全部已有文档清单

| 路径 | 标题/主题 | 是否描述数据接口 | 是否过时或与实现冲突 | 归位建议 |
|---|---|---|---|---|
| `README.md`（557 行） | `# 投研可视化系统（主板 · max20_gt50）`；目录结构、数据口径、运行方式、交互说明、第 1–80 轮变更记录 | 部分：描述 REST `/api/*`、Parquet 主表与 `meta.json`；**完全未描述 gene_analysis 产物接口** | **过时/冲突**：L34、L56 引用不存在的 `docs/CALIBER.md`；L55 写筹码「200 bin」而 L404 与 `PROJECT_INDEX.md:112` 为 N=600；L7–37 目录树未含 `gene_analysis/`、`docs/FILTER.md`、`PROJECT_INDEX.md`、`SESSION_RULES.md`、`logs/`；L18 写「三副图」而当前为两副图 | **归入接口体系的「项目口径总览」**，但需补建 `CALIBER.md` 或修正引用、补 `gene_analysis/` 接口章节入口；轮次变更记录单独保留 |
| `docs/PROJECT_INDEX.md`（475 行） | `# gaofengxian 项目索引（检索优先）`；GFX-ID 索引：目录职责、数据源、Parquet schema、JSON 元数据、后端接口、模拟交易、前端、验收状态 | 是（REST API 与 `data/*.parquet`/JSON 元数据）；**未收录 gene_analysis/ 任何产物** | **过时/冲突**：L4 标「2026-12-25（第73轮更新）」，落后于 README 第80轮；L39/L42 引用不存在的 `docs/CALIBER.md`；L74 `GFX-DATA-daily_bw` schema 仅列 19 列，少了后续物化的 21 列（`c70`/`c90`/`profit_pct`/`free_float_mv`/`fhsl_pct`/12 个滚动窗口计数等，现 40 列）；L127 `GFX-GAP-readme-old` 自认口径不同步；全文件无 `GFX-FILE-gene_analysis` 条目 | **归入接口体系的主索引**，需新增 `GFX-FILE-gene_analysis*` 与本次 22 个接口条目并修正 §3.3 schema 与版本号 |
| `docs/FILTER.md`（256 行，v1.7） | `# filter — 条件选股规范（v1.9）`（标题内版本 v1.9 与 §8 末尾 v1.7 不一致）；数据源字段、运算符、AI 输出 JSON schema、接口接入、共性池映射 | 是：`POST /api/sim/filter/plan`、`POST /api/sim/filter/run`、`GET /api/watchlist/pool` 与字段契约；并引用 `gene_analysis/results.json`、`bases.parquet`、`report.html` | **局部冲突**：标题写 v1.9 而 L255 版本末尾为 v1.7；L179「最大共性池（阈值 ≥60%，共 25 条）」与 `results.json::pool` 58 条不一致（25 为筛选后的规范子集）；L214/L216/L221 小节标题仍保留「字段缺失」但正文已「已支持」 | **归入接口体系**（条件选股 API + 字段口径），保留第 7 节与 `results.json` 的映射说明 |
| `docs/SESSION_RULES.md`（16 行） | `# gaofengxian 会话条例`；12 条文档维护规则 | 否（仅维护规范） | **冲突**：L6、L10 要求同步不存在的 `docs/CALIBER.md` | 保留为项目规范，不归入数据接口目录；需修正/补建 `CALIBER.md` 引用 |
| `docs/高收益分析.txt`（17 行） | 用户需求提示词：基因/碱基定义、70% 共性池阈值、输出格式 | 否（需求输入，非接口契约） | **过时**：L7 写「以70%作为共性入池的阈值」，实现 `results.json::meta.pool_threshold=60.0`（70% 仅保留 `pool_70`）；L16 输出格式与 `results.json` 字段结构无对应 | 作为**历史需求原文**单独归档，不归入接口文档体系 |
| `docs/高收益分析前提示词.txt`（5 行） | 前置任务提示词 | 否 | 无接口冲突 | 历史提示词，单独保留 |
| `docs/模拟交易训练提示词.txt`（10 行） | 模拟交易界面调整提示词（「在首页里，删除数据口径卡片…」） | 否 | 无接口冲突 | 历史提示词，单独保留 |
| `gene_analysis/report_error_fix.md`（89 行） | 前期研究错误修复报告 | 引用 `results_error_fix.json`，但本身非接口契约 | 与实现一致（L4–6 口径与 `results_error_fix.json::meta` 一致） | **归入分析报告类单独保留**（作为 `results_error_fix.json` 的解读，不进接口体系） |
| `gene_analysis/report_gaps_1_3_5_8.md`（91 行） | 研究空白 ①③④⑤⑧ 专项报告 | 引用 `results_gaps_1_3_5_8.json` | 与实现基本一致（L4–6 锚点/口径一致）；L17「末期单笔 5.23 亿元 ≈170.38% ADV20」与 `results_gaps_1_3_5_8.json::participation_by_order_notional['52300万元']` 一致 | **归入分析报告类单独保留** |
| `gene_analysis/report_strategy_comparison.md`（151 行） | 两套涨停策略对比评价 | 引用 4 个回测/校验 JSON/HTML，但**是数值解读而非字段契约** | **严重过时/冲突**：引用 v1 时代数值与规则（详见 §8 #1/#2/#10） | **分析报告单独保留并标注「对应 v1 时代快照」**，或待重跑后更新；不得作为当前接口说明依据 |
| `gene_analysis/research_audit_and_future_directions.md`（155 行） | 前期研究审计与后续方向 | 引用 `results_limitup_refine.json`、`results_daily_trends.json`、`backtest_r12_2020_2026.*` 数值 | L4「精细 32 箱与聚合 15 箱」与实测一致；与 `results_emotion_path.json::meta.t4_note`「29/16 箱」冲突 | **分析报告单独保留**（同时作为 t4 分箱口径的佐证） |
| `artifacts/*.png`、`artifacts/perf_*.json` | 验收截图与接口性能基准 | `perf_*.json` 记录 REST 接口耗时键名 | 无接口契约冲突 | 性能基准归入验收附录，不进数据接口主体系 |
| `logs/app_new.err.log`、`logs/app_new.out.log`、`logs/*.png` | 服务日志/截图 | 否 | 无 | 不归入 |

### 7.2 归位结论

- **应归入本次接口文档体系**：`README.md`（口径/目录总览部分）、`docs/PROJECT_INDEX.md`（主索引，需补 gene_analysis 条目）、`docs/FILTER.md`（条件选股 API 与字段口径，含与 `results.json`/`bases.parquet` 映射）；本次新建 `docs/data_interfaces/analysis_outputs.md` 作为 gene_analysis 与回测/校验输出接口的权威清单。
- **应作为分析报告单独保留**：`gene_analysis/report_error_fix.md`、`report_gaps_1_3_5_8.md`、`report_strategy_comparison.md`、`research_audit_and_future_directions.md`，以及 `report*.html` 中的分析结论；它们消费接口但不定义接口字段契约。
- **应作为历史需求/规范/性能材料保留**：`docs/高收益分析.txt`、`高收益分析前提示词.txt`、`模拟交易训练提示词.txt`、`docs/SESSION_RULES.md`、`artifacts/perf_*.json`。

---

## 8. 已知限制、不一致与证据清单（12 项）

1. **对比报告引用 v1 结果却链接当前主文件（严重）**：`gene_analysis/report_strategy_comparison.md:4` 链 `strategy_txt_backtest.html` + `strategy_txt_result.json`，`:14,17,18,34,37,53,56,67,73,98,118,119,123` 通篇使用 v1 数值（`final=904,807,075.28`、`n_trades=1138`、`win_rate=46.84%`、`max_dd=-47.40%`、buy「非一字盘中触及涨停按涨停价代理买入」、ranking「振幅5~8%」）；但当前 `strategy_txt_result.json`（12-27 15:43）与 `strategy_txt_backtest.html`（15:52）为修订版（`final=63025.81`、`n_trades=1045`、`win_rate=39.71%`、`max_dd=-90.73%`），v1 数值实际保存在 `strategy_txt_result_v1.json`。
2. **引擎校验快照与 v1 HTML、对比报告三方不一致**：当前 `gene_analysis/strategy_txt_engine_check.json`（15:47）为 `rqalpha.final_equity=68506.58`、`vectorbt_metrics.final_value=63025.81`、`vectorbt_orders_check.final_value=35514.91`（差 −43.7%）、`vectorbt_metrics.sharpe_ratio=-0.097`；`strategy_txt_backtest_v1.html#PAYLOAD.check` 为 `rqalpha.final_equity=64468.86`、`self_summary.final=904807075.28`；`report_strategy_comparison.md:98` 写「2,277 笔订单复算 810,592,803.29 元，差 10.4%」「Sharpe 6.165」「Rqalpha 期末 64,468.86 元」。三组均不同。
3. **四版本 `strategy_txt_result*.json` 无生成脚本且存在覆盖风险**：`backtest_strategy_txt_v1.py:5` docstring 与 `:337` 仍写 `strategy_txt_result.json`（不是 `strategy_txt_result_v1.json`），重跑会覆盖修订版主结果；`_v1`/`_c0x095`/`_c0x1095_oldrank` 三份文件无对应写盘语句（全项目 grep 确认）；`build_strategy_txt_html_v1.py:9` 同样读主文件名。
4. **`docs/CALIBER.md` 被引用但不存在**：`README.md:34,56`、`docs/PROJECT_INDEX.md:39,42,127`、`docs/SESSION_RULES.md:6,10` 均引用 `docs/CALIBER.md`；实测 `docs/` 仅 6 个文件（含新建 `data_interfaces/`），无 `CALIBER.md`。
5. **`PROJECT_INDEX.md` 严重滞后**：L4 版本为「2026-12-25（第73轮更新）」，README 已到第80轮（12-27）；L74 `daily_bw.parquet` schema 仅列 19 列，实际已 40 列（README L404/L411/L426/L443、`docs/FILTER.md:26-28,243`）；无 `gene_analysis/` 目录与 22 个接口条目。
6. **`README.md` 口径表过时**：L55 写筹码「200 bin 微分三角形」，而 L404 与 `PROJECT_INDEX.md:112`、`docs/FILTER.md:27` 为 N=600；L7–37 目录树遗漏 `gene_analysis/` 与多个 docs 文件；L18「三副图」与当前两副图不一致。
7. **`results_emotion_path.json::meta.t4_note` 分箱数与实测冲突**：`meta.t4_note` 写「精细29箱与聚合16箱」，`gene_analysis_ohlc_path_20.py:4` 写「3 价格 × 190 (d,m) 组合 × 16 分箱 = 9,120 单元」；实测 `t4.impact_bins` 32、`t4.impact_agg_bins` 15，`gene_analysis_verify_ohlc.py:15` 断言 32/15，`research_audit_and_future_directions.md:4` 亦记 32/15；`gene_analysis_report_ohlc.py:161` 记 171 个 (d,m) 组合 = 570 组。
8. **`gene_analysis_search.py` 声明的两个产物缺失**：`:12`、`:283`、`:496` 输出 `results_search.json` 与 `report_search.html`，两文件在 `gene_analysis/` 中均不存在 `[实测目录列举]`。
9. **`docs/FILTER.md` 版本与小节标题不一致**：标题行写「v1.9」，§8 末尾 L255 为「v1.7」；L179 写「最大共性池（阈值 ≥60%，共 25 条）」而 `results.json::pool` 为 58 条、`pool_70` 为 33 条；L214/L216/L221 标题仍写「字段缺失」但正文为「已支持」。
10. **`docs/高收益分析.txt:7` 70% 阈值与实现 60% 不同**：需求提示词以 70% 为共性池阈值，`results.json::meta.pool_threshold=60.0`、`prev_pool_threshold=70.0`（历史需求变更，应在文档中标注「已按 60% 实现」）。
11. **容量数字归因冲突**：`report_strategy_comparison.md:85` 写「A 末期单笔 6.44 亿元 ≈170.38% ADV20」，但 `results_gaps_1_3_5_8.json::participation_by_order_notional['52300万元']` 与 `report_gaps_1_3_5_8.md:17` 中 170.38% 对应 5.23 亿元（实测 `backtest_r12_2020_2026.json::trades` 最后一笔 `buy_amount=522836341.17` @2026-12-17；6.44 亿元实为全区间最大单笔 `643999596.0` @2026-12-01）。
12. **成本与时序口径跨接口不可比**：`backtest_r12_2020_2026.json` 往返 0.3%/k=0 涨停价必成交/起始 5 万/2020-01-02 起；`strategy_txt_result*.json` 往返 0.02%/k=1 开盘判定/起始 10 万/2022-08-26 起；`results_error_fix.json` 与 `results_gaps_1_3_5_8.json` 往返 0.3%/不复利/2016-01-07~2026-11-20、`anchors=33234`。`verify_round76.py` 用前者作 oracle 时仅比对代码+score，不比对收益。

---

## 9. 附录：探测与复现说明

- 所有 schema 均由 `D:\Softwares\miniconda3\envs\stock\python.exe` 实测读取：`json.load` / `pyarrow.parquet.read_schema` / `pandas.read_parquet` / `numpy.load(..., allow_pickle=False)` / `re.search(r'<script id="...")'` + `json.loads`。
- 探测临时脚本位于 `%TEMP%\probe_gaofengxian_*.py`，探测输出 `%TEMP%\gaofengxian_probe*.txt`，均未写入项目目录；项目内唯一新增文件为本草稿 `docs\data_interfaces\analysis_outputs.md`。
- 校验脚本可直接复跑：`gene_analysis_verify_pattern.py`（`ep-data` 与 `results_emotion_path.json` 逐字比对、形态三分类、交叉样本数）、`gene_analysis_verify_ohlc.py`（t4 顶层键/锚点数/32+15 分箱断言）、`verify_round76.py`（`backtest_r12_2020_2026.json` 与前端 score_top3 对照）、`verify_round61.py`/`63.py`/`65.py`（`bases.parquet` 与 `daily_bw.parquet` 派生列对照）。
