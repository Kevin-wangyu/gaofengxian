# gaofengxian 数据接口总索引

> 项目根：`D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\gaofengxian`
> 文档生成：2026-12-27（只读核对，未改动任何现有数据、回测引擎、策略逻辑、前端功能或既有文档）
> 核心方法：以 `D:\Softwares\miniconda3\envs\stock\python.exe` 对源码做 AST/逐行枚举，对 parquet/JSON/NPZ/HTML 内嵌数据做只读实况探测；所有字段、路径、参数与代码逐字一致。

## 1. 范围与接口构成

| 类别 | 范围 | 规模 | 权威文档 |
|---|---|---|---|
| HTTP API 与前后端契约 | `app.py` 全部路由 + `web/` 全部 fetch 调用点 | **62 个路由装饰器（62 个唯一 `(method,path)`）+ 1 个 `app.mount("/vendor")` = 63 个路由单元、59 个唯一路径**；前端 **65 处 fetch 调用点** | [api_interfaces.md](api_interfaces.md) |
| 数据文件与读取入口 | 3 个外部源目录、`data/` 根目录 19 个文件、`data/eltdx/` 4 个、`data/sim_trade/` 4 个、`gene_analysis/` 3 个被脚本直接读取的派生文件；全部构建脚本与读取列 | **27 个 `data/` 文件 + 3 个外部源 + 3 个派生读取入口**，覆盖 10+ 构建/服务/交易脚本与全部 `gene_analysis_*.py`/`backtest_*.py` | [data_sources.md](data_sources.md) |
| 回测/校验与分析产物输出 | `gene_analysis/` 全量文件、`artifacts/perf_*.json`、HTML 内嵌数据契约、Markdown 分析报告 | **18 个机器可读输出接口**（15 JSON + `bases.parquet` + `genes.parquet` + `market_bits.npz`，其中 NPZ 同时属派生读取入口）+ **5 处 HTML 内嵌数据契约**（4 文件）+ 4 静态 HTML + 4 Markdown + 2 性能基准 | [analysis_outputs.md](analysis_outputs.md) |
| 机器可读清单 | 全部上述接口 + 差异清单 | [interfaces.json](interfaces.json) | 本目录 |
| 差异与待确认 | 实现 ↔ 实现、实现 ↔ 文档、字段/时间/口径冲突 | [gaps_and_discrepancies.md](gaps_and_discrepancies.md) | 本目录 |

> **证据强度标注约定**（三份逐接口说明均使用）：
> - **[代码已确认]**：源码中逐字可见；
> - **[实况已确认]**：只读读取本地文件 / parquet schema / JSON 键得到；
> - **[假设/待确认]**：代码未写死、依赖外部服务或需业务定义，不作臆造。
> 凡 [推断] 者均在对应条目显式标出，不得作为既定口径使用。

## 2. 关键运行与数据事实（先读这一节，避免误用）

1. **框架是 FastAPI，不是 Flask**：`app.py:2,226`，`uvicorn` 监听 `127.0.0.1:8765`（`app.py:2155`、`start.bat:89`）；内存 DuckDB `CREATE VIEW ... read_parquet([基线, 增量])`（`app.py:269-298`）。
2. **外部源路径**：以 `data/source_paths.json::current` 为准——quantdb = `D:\Users\KFish\Documents\Data\quantdb`；lhb = `...\default-workspace\projects\lhb-scraper\lhb_data`；mainline = `...\default-workspace\projects\mainline-scraper\mainline_data`。任务描述里提及的 `default-workspace\mainline_data` / `lhb_data` **不是**当前代码实际引用路径。
3. **数据末端不齐**：`daily_bw/daily_fw/limitup_days` 基线止于 `2026-12-18`，`eltdx` 增量补至 `2026-12-25`（合并视图 serving 到 `2026-12-25`）；`daily_counts/day_hits` 止于 `2026-11-20`，`shape_pairs` 止于 `2026-11-13`，`lhb/mainline` 至 `2026-12-25`。`dt` 类型在 `date32[day]` / `timestamp[ns]` / `string` 间混用，跨表 join 需 `CAST(dt AS DATE)`。
4. **未来函数**：`max20`（`t+1..t+20` 最高价）与 `zone` 亮区均由未来行情回溯确定，仅作历史展示/标注，不可作实时预测信号。
5. **口径多版本并存**：涨停阈值 1.098（基线 `limitup_days`）/ 1.095（`app.py` 第81轮形态分类）/ 0.098 与 1.095 场景区分（`backtest_strategy_txt.py`）；策略收益跨文件成本口径差 15 倍（0.3% vs 0.02%），时序和起点也不同，**收益不可直接横向比较**。
6. **Python 环境**：`D:\Softwares\miniconda3\envs\stock\python.exe`（`STOCK_PYTHON` 可覆盖；`start.bat` 优先 `.python_path`）。

## 3. 已有文档归位（不改动原文）

| 已有文档 | 定位 | 归位结论 | 需修订点（详见差异清单） |
|---|---|---|---|
| `README.md` | 项目口径总览 + 目录 + 运行方式 + 轮次记录 | 归入接口体系「项目口径总览」 | 引用不存在的 `docs/CALIBER.md`；筹码 200 bin 与 N=600 冲突；目录树/第74/76/79轮口径过时；无 `gene_analysis/` 接口入口 |
| `docs/PROJECT_INDEX.md` | GFX-ID 主索引（检索优先） | 归入接口体系「主索引」 | 版本停在 2026-12-25 第73轮；`daily_bw.parquet` schema 仅列 19 列（实为 40 列）；引用不存在的 `CALIBER.md`；无 `gene_analysis/` 条目 |
| `docs/FILTER.md` | 条件选股规范（AI JSON 计划 + 白名单） | 归入接口体系（`/api/sim/filter/*` 字段契约） | 标题 v1.9 与末尾 v1.7 冲突；「25 条」与 `results.json::pool` 58 条 / `pool_70` 33 条口径需说明；小节标题「字段缺失」过时 |
| `docs/SESSION_RULES.md` | 会话与文档维护条例 | 保留为项目规范，不进接口目录 | 第 6、10 条引用不存在的 `docs/CALIBER.md` |
| `docs/高收益分析.txt`、`高收益分析前提示词.txt`、`docs/模拟交易训练提示词.txt` | 历史需求提示词原文 | 历史需求归档，非接口契约 | 70% 阈值提示词与实现 `pool_threshold=60.0` 不同（70% 保留为 `pool_70`） |
| `gene_analysis/report_*.md`（4 份）、`research_audit_and_future_directions.md` | 分析结果解读 | 分析报告单独保留，不作接口定义依据 | `report_strategy_comparison.md` 引用 v1 数值却链接当前主文件，应标注「v1 快照」 |
| `artifacts/perf_*.json` | 接口性能基准 | 验收附录 | 与接口契约无冲突 |

> 归位逐条证据见 [analysis_outputs.md §7](analysis_outputs.md)。

## 4. 按任务快速定位

| 想做的事 | 先看 |
|---|---|
| 调取某股票 K 线 / 涨停基因 / 股池指标 | [api_interfaces.md §1 F 组、E 组](api_interfaces.md)，再按 `GET /api/stock`、`/api/pool/metrics`、`/api/limitup` 核对参数 |
| 查某交易日命中股票或每日计数 | `/api/day_hits`、`/api/counts`、`/api/trade_dates`；注意 `day_hits` 末端 `2026-11-20` |
| 模拟交易下单/档案/净值/条件选股 | [api_interfaces.md §1 B、C 组](api_interfaces.md) + `sim_trade.py` + `docs/FILTER.md` |
| 增量更新 / 龙虎榜 / 总龙头 / 数据源切换 | [api_interfaces.md §1 G、H 组](api_interfaces.md) + [data_sources.md §7](data_sources.md) |
| 直接用 parquet 做离线分析 | [data_sources.md §1、§3、§4](data_sources.md)：全列 schema、行数、日期范围与读取示例 |
| 定位基因/碱基/共性池/情绪/回测 JSON 字段 | [analysis_outputs.md §2–§5](analysis_outputs.md)：逐键与逐列实测结构 |
| 在 HTML 报告里找内嵌数据 | [analysis_outputs.md §5](analysis_outputs.md)：`<script id="PAYLOAD">`、`trends-data`、`ep-data` 等值核对 |
| 排查接口报错、字段对不上、文档过时 | [gaps_and_discrepancies.md](gaps_and_discrepancies.md) |

## 5. 清单与一致性说明

- [interfaces.json](interfaces.json) 为本目录的机器可读版本，字段 `id / kind / name / method_or_mode / path / source / inputs / outputs_schema / date_range / update_mode / units_caliber / dependencies / example / limitations / code_refs / strength / detail_doc` 与三份 Markdown 说明一一对应；可按 `kind`（`http_route` / `frontend_fetch` / `data_file` / `analysis_output` / `existing_doc`）筛选。
- 若源码或数据更新，请按 `docs/SESSION_RULES.md` 同步更新本目录与 `docs/PROJECT_INDEX.md`；本目录仅记录 2026-12-27 只读核对时的实况快照。
