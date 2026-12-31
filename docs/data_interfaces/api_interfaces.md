# gaofengxian — HTTP API 与前后端数据契约逐接口核对

> 文件路径：`D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\gaofengxian\docs\data_interfaces\api_interfaces.md`
> 核对对象：`app.py`（2157 行）、`web/` 全部文件、`start.bat`、`README.md`、`data/meta.json`、`data/source_paths.json`、`sim_trade.py`、`filter_engine.py`、`eltdx_source.py`
> 核对方式：静态源码逐行核对 + 以 `D:\Softwares\miniconda3\envs\stock\python.exe` 只读检查 parquet/json 实况（未启动常驻服务、未改动任何数据/代码/前端）
> 证据标注约定：**[代码已确认]** = 源码中逐字可见；**[实况已确认]** = 只读读取本地文件/parquet/schema 得到；**[假设/待确认]** = 代码未写死或需业务确认（例如外部源目录内容、AI 服务实际返回值、前端样式映射细节）

---

## 0. 总览

### 0.1 框架与运行

| 项目 | 值 | 证据 |
|---|---|---|
| Web 框架 | **FastAPI**（不是 Flask；无 `@app.route` / `add_url_rule`） | `app.py:2` `from fastapi import FastAPI, HTTPException, Query, Response`，`app.py:226` `app = FastAPI(title="投研工作台 API")` [代码已确认] |
| 路由装饰器 | 62 个 `@app.get` / `@app.post` / `@app.delete`（其中 `POST /api/eltdx/integrity` 与 `GET /api/eltdx/integrity` 共用 `api_eltdx_integrity` 函数，位于 `app.py:L1761`、`L1762`） | AST 枚举 [代码已确认] |
| 唯一 `(method, path)` | **62 个**；唯一路径 **59 个**（含 `app.mount("/vendor")`；`/api/sim/profile/{pid}`、`/api/ai/config`、`/api/eltdx/integrity`、`/api/sources` 各有 2 个方法） | AST 枚举 [代码已确认] |
| 静态挂载 | `app.mount("/vendor", StaticFiles(directory=str(WEB / "vendor")), name="vendor")` → `app.py:L230`，合计 **63 个路由单元** | `app.py:230` [代码已确认] |
| 中间件 | `@app.middleware("http")` → `app.py:L253`，函数名 `add_no_store`，为所有响应添加 `Cache-Control: no-store` 类头（详见 §0.5） | `app.py:253` [代码已确认] |
| 监听地址 | `uvicorn.run(app, host="127.0.0.1", port=8765, log_level="info")` → `app.py:2155`（`__main__`）；`start.bat:89` `"!PYTHON_EXE!" app.py %*` | [代码已确认] |
| Python 探测 | `start.bat` 优先 `.python_path` → `CONDA_PREFIX`（需含 `\envs\stock`）→ `conda env list` → `conda info --base` → `%USERPROFILE%\.conda\envs\stock`；`app.py:634 python_exe()` 优先 `STOCK_PYTHON` 环境变量，再试 `D:\Softwares\miniconda3\envs\stock\python.exe` 等候选 | `start.bat:12-85`、`app.py:634-647` [代码已确认] |
| 依赖包 | `fastapi`, `uvicorn`, `duckdb`, `pyarrow`（parquet）, `numpy`, `pandas`, `requests`（`filter_engine.py` AI HTTP 调用） | `app.py:1-40`、`filter_engine.py`、`requirements.txt` [代码已确认] |
| 辅助模块 | `sim_trade.py`（模拟交易股池/账户）、`filter_engine.py`（AI 条件选股与公式白名单）、`eltdx_source.py`（eltdx 增量构建与完整性校验）、`build_data.py` / `build_shapes.py` / `build_mainline.py` / `build_lhb.py`（外部重建脚本，由子进程调用） | `app.py` import / subprocess 调用 [代码已确认] |

### 0.2 完整路由总表（63 项，逐行号）

| # | 方法 | 路径 | app.py 行号 | 处理函数 | 分组 |
|---|---|---|---|---|---|
| 1 | MOUNT | `/vendor` | `app.py:L230` | `StaticFiles(directory=WEB/vendor)` | A 静态 |
| 2 | GET | `/theme.css` | `app.py:L233` | `theme_css` | A 静态 |
| 3 | GET | `/theme.js` | `app.py:L238` | `theme_js` | A 静态 |
| 4 | GET | `/settings.css` | `app.py:L243` | `settings_css` | A 静态 |
| 5 | GET | `/settings.js` | `app.py:L248` | `settings_js` | A 静态 |
| 6 | GET | `/` | `app.py:L649` | `index` → `web/home.html` | A 页面 |
| 7 | GET | `/analysis` | `app.py:L655` | `analysis` → `web/index.html` | A 页面 |
| 8 | GET | `/detail` | `app.py:L661` | `detail` → `web/detail.html` | A 页面 |
| 9 | GET | `/simulator` | `app.py:L666` | `simulator` → `web/simulator.html` | A 页面 |
| 10 | GET | `/showcase` | `app.py:L672` | `showcase` → `web/showcase.html` | A 页面 |
| 11 | GET | `/api/sim/profiles` | `app.py:L691` | `api_sim_profiles` | B 模拟交易 |
| 12 | POST | `/api/sim/profile` | `app.py:L696` | `api_sim_create` | B |
| 13 | DELETE | `/api/sim/profile/{pid}` | `app.py:L707` | `api_sim_delete` | B |
| 14 | GET | `/api/sim/profile/{pid}` | `app.py:L713` | `api_sim_get` | B |
| 15 | POST | `/api/sim/order` | `app.py:L721` | `api_sim_order` | B |
| 16 | GET | `/api/sim/price` | `app.py:L733` | `api_sim_price` | B |
| 17 | GET | `/api/sim/next-date` | `app.py:L742` | `api_sim_next_date` | B |
| 18 | POST | `/api/sim/advance` | `app.py:L747` | `api_sim_advance` | B |
| 19 | GET | `/api/sim/daily/{pid}` | `app.py:L755` | `api_sim_daily` | B |
| 20 | GET | `/api/sim/pool` | `app.py:L763` | `api_sim_pool` | B |
| 21 | GET | `/api/watchlist/pool` | `app.py:L771` | `api_watchlist_pool` | B |
| 22 | GET | `/api/ai/config` | `app.py:L793` | `api_ai_config_get` | C AI/选股 |
| 23 | POST | `/api/ai/config` | `app.py:L799` | `api_ai_config_set` | C |
| 24 | POST | `/api/ai/models` | `app.py:L808` | `api_ai_models` | C |
| 25 | POST | `/api/sim/filter/plan` | `app.py:L819` | `api_sim_filter_plan` | C |
| 26 | POST | `/api/sim/filter/formula` | `app.py:L836` | `api_sim_filter_formula` | C |
| 27 | POST | `/api/sim/filter/formula/run` | `app.py:L848` | `api_sim_filter_formula_run` | C |
| 28 | POST | `/api/sim/filter/run` | `app.py:L869` | `api_sim_filter_run` | C |
| 29 | GET | `/api/stocks` | `app.py:L956` | `api_stocks` | D 基础数据 |
| 30 | GET | `/api/stock-info` | `app.py:L965` | `api_stock_info` | D |
| 31 | GET | `/api/search` | `app.py:L979` | `api_search` | D |
| 32 | GET | `/api/meta` | `app.py:L1012` | `api_meta` | D |
| 33 | GET | `/api/counts` | `app.py:L1027` | `api_counts` | D |
| 34 | GET | `/api/trade_dates` | `app.py:L1033` | `api_trade_dates` | D |
| 35 | GET | `/api/day_hits` | `app.py:L1042` | `api_day_hits` | D |
| 36 | GET | `/api/pool/metrics` | `app.py:L1062` | `api_pool_metrics` | E 股池指标 |
| 37 | GET | `/api/similar` | `app.py:L1265` | `api_similar` | E |
| 38 | GET | `/api/stock` | `app.py:L1399` | `api_stock` | F 个股 K 线 |
| 39 | GET | `/api/limitups` | `app.py:L1617` | `api_limitups` | F |
| 40 | GET | `/api/build/status` | `app.py:L1624` | `api_build_status` | G 重建/源 |
| 41 | POST | `/api/build/refresh` | `app.py:L1631` | `api_build_refresh` | G |
| 42 | GET | `/api/eltdx/meta` | `app.py:L1692` | `api_eltdx_meta` | G |
| 43 | GET | `/api/eltdx/plan` | `app.py:L1710` | `api_eltdx_plan` | G |
| 44 | GET | `/api/eltdx/status` | `app.py:L1725` | `api_eltdx_status` | G |
| 45 | POST | `/api/eltdx/apply` | `app.py:L1730` | `api_eltdx_apply` | G |
| 46 | POST | `/api/eltdx/integrity` | `app.py:L1761` | `api_eltdx_integrity` | G |
| 47 | GET | `/api/eltdx/integrity` | `app.py:L1762` | `api_eltdx_integrity` | G |
| 48 | GET | `/api/sources` | `app.py:L1773` | `api_sources_get` | G |
| 49 | POST | `/api/sources` | `app.py:L1780` | `api_sources_set` | G |
| 50 | GET | `/api/lhb/meta` | `app.py:L1801` | `api_lhb_meta` | H 龙虎榜 |
| 51 | POST | `/api/lhb/refresh` | `app.py:L1807` | `api_lhb_refresh` | H |
| 52 | GET | `/api/lhb/status` | `app.py:L1856` | `api_lhb_status` | H |
| 53 | GET | `/api/lhb/day` | `app.py:L1905` | `api_lhb_day` | H |
| 54 | GET | `/api/lhb/days` | `app.py:L1912` | `api_lhb_days` | H |
| 55 | GET | `/api/lhb/stock` | `app.py:L1920` | `api_lhb_stock` | H |
| 56 | GET | `/api/mainline/meta` | `app.py:L2023` | `api_mainline_meta` | H 总龙头 |
| 57 | POST | `/api/mainline/refresh` | `app.py:L2029` | `api_mainline_refresh` | H |
| 58 | GET | `/api/mainline/status` | `app.py:L2073` | `api_mainline_status` | H |
| 59 | GET | `/api/mainline/days` | `app.py:L2110` | `api_mainline_days` | H |
| 60 | GET | `/api/mainline/day` | `app.py:L2120` | `api_mainline_day` | H |
| 61 | GET | `/api/limitup` | `app.py:L2135` | `api_limitup` | F 涨停基因 |
| 62 | GET | `/health` | `app.py:L2147` | `health` | H 健康检查 |
| 63 | GET | `/favicon.ico` | `app.py:L2151` | `favicon` | A 静态 |

### 0.3 数据库视图、来源文件与实际列（[代码已确认] + [实况已确认]）

`con()`（`app.py:269-298`）使用**内存 DuckDB**（`duckdb.connect(":memory:")`），`SET threads=4`、`SET memory_limit='4GB'`，以 `CREATE VIEW <name> AS SELECT * FROM read_parquet(<list>)` 建立下列视图；`ES.parquet_list(base_name, inc_name)`（`eltdx_source.py:92-98`）返回 `[data/<base>, data/eltdx/<inc>]` 列表（增量文件存在时追加在后，**运行时不做去重或日期过滤**）。`lhb_view` / `mainline_view` 仅在对应 parquet 存在时惰性创建。

| 视图 | 主要来源 parquet | 行数 / 日期覆盖（实况，2026-12-27 只读检查） | 实际列名 |
|---|---|---|---|
| `daily_bw_view` | `data/daily_bw.parquet` + `data/eltdx/daily_bw.parquet` | 基线 7,769,843 行 `2016-01-04 ~ 2026-12-18`；增量 15,939 行 `2026-12-21 ~ 2026-12-25`；合并视图 **7,785,782 行 `2016-01-04 ~ 2026-12-25`** | `symbol, dt, open, high, low, close, volume, amount, ma5, ma10, ma20, ma30, ma60, ma120, ma250, fhsl, fhsl_ma5, rank_n, rank_total, max20_gt50, cover, zone, pos, limup_m1, limup_m3, limup_m6, limup_y1, limup_y2, limup_y3, lhb_m1, lhb_m3, lhb_m6, lhb_y1, lhb_y2, lhb_y3, free_float_mv, fhsl_pct, c70, c90, profit_pct`（40 列） |
| `daily_fw_view` | `data/daily_fw.parquet` + `data/eltdx/daily_fw.parquet` | 基线 7,605,928 行 `2016-01-04 ~ 2026-12-18`；增量 15,939 行 | `symbol, dt, open, high, low, close, volume, amount, ma5, ma10, ma20, ma30, ma60, ma120, ma250`（15 列） |
| `stocks_view` | `data/stocks.parquet` | 3,402 行 | `symbol, name, list_date, free_shares, is_st, is_delisted` |
| `daily_counts_view` | `data/daily_counts.parquet` + `data/eltdx/daily_counts.parquet` | — | 由 `api_counts` 使用 `dt, cnt` |
| `day_hits_view` | `data/day_hits.parquet` + `data/eltdx/day_hits.parquet` | 133,108 行 `2016-01-04 ~ 2026-11-20` | `dt, symbol` |
| `limitup_view` | `data/limitup_days.parquet` + `data/eltdx/limitup_days.parquet` | — | 含 `symbol, dt, is_limitup`（`api_pool_metrics`/`filter_engine` 使用） |
| `shape_feats_view` | `data/shape_feats.parquet` | — | 供形态特征使用 |
| `shape_pairs_view` | `data/shape_pairs.parquet` | 3,550,995 行 `2017-01-11 ~ 2026-11-13`（`dt` 为字符串） | `dt, symbol, other, dist, sim` |
| `lhb_view` | `data/lhb.parquet` | 118,503 行 `2020-01-02 ~ 2026-12-25` | `day, code, name, chg, net, buy, sell, turn, reason, span, buy_seats, sell_seats` |
| `mainline_view` | `data/mainline.parquet` | 1,035 行 `2022-08-26 ~ 2026-12-25` | `day, month, emotion, temperature, leader_name, leader_code, leader_raw, leader_boards` |
| 外部直读 | `data/build.duckdb` 表 `ua` | `_ua_close_map` 读 `close` 列（`app.py:1408` 附近） | 以 `data/build.duckdb` 为准，非内存视图 |
| 外部直读 | `data/eltdx/meta.json`、`data/source_paths.json`、`data/quantdb_state.json`、`data/lhb_state.json`、`data/mainline_state.json`、`data/eltdx_state.json` | `source_paths.json` 当前 quantdb=`D:\Users\KFish\Documents\Data\quantdb`；`quantdb_state.json` `built_at="2026-12-19"`；`lhb_state.json` `built_at="2026-12-26"`；`eltdx/meta.json` `last_date="2026-12-25"`、`updated_at="2026-12-25T16:14:46"`、`base_max_date="2026-12-18"` | [实况已确认] |

> **重要数据分层说明**：`data/meta.json` 与 `data/daily_bw.parquet` 基线仍停在 `2026-12-18`（`rows_bw=7769843, date_max="2026-12-18"`），但 `data/eltdx/daily_bw.parquet` / `daily_fw.parquet` / `limitup_days.parquet` 补齐了 `2026-12-21 ~ 2026-12-25`，故 served `daily_bw_view` 实际 `date_max = "2026-12-25"`。**`day_hits_view` 与 `shape_pairs_view` 仍停在 2026-11-20 / 2026-11-13**，由增量链未覆盖这两张表导致。[实况已确认]

### 0.4 全局口径（单位 / 复权 / 阈值 / 时间）

| 口径 | 实现与来源 | 证据 |
|---|---|---|
| 价格复权 | `daily_bw_view` = **后复权**（展示研究主口径）；`daily_fw_view` = **前复权**（仅 `/api/stock?adj=forward` 及 `/api/pool/metrics.fclose`、`sim_trade` 收盘价使用）；`pct` 在日/周/月均按后复权收盘价计算（`bw_c / prev_bw - 1` × 100）。`data/meta.json::caliber.price` 与 `README.md:39-60` 一致 | `app.py:1464-1465,1498-1500`、`data/meta.json` [代码已确认] |
| `max20` / `max20_gt50` | `(max(high[t+1..t+20]) / close[t] - 1) * 100`，窗口**不含当日、需满 20 个未来交易日**，否则 `None`；`max20_gt50` 为 `> 50%` 布尔标记 → **未来函数**（用于亮区/命中标记展示，非预测） | `app.py:1066-1067`、`data/meta.json::caliber.max20_gt50`、`README.md:46` [代码已确认] |
| `fhsl` / `fhsl_ma5` | `fhsl = volume / 自由流通股本(FreeLtgb) * 100`（%），逐日重算；`fhsl_ma5` = 含当日过去 5 个交易日均值；`rank_total` = 当日主板有效样本数（上市满 5 日且有 5 日均换手率） | `data/meta.json::caliber` [代码已确认/文档确认] |
| `free_float_mv` | 单位 **亿元**：`round(free_shares * ua_close[ds] / 100000000.0, 2)`，其中 `ua_close` 来自 `data/build.duckdb::ua` 未复权收盘价 | `app.py:1431-1435` [代码已确认] |
| 涨停判定（基线） | 未复权日线自算：主板统一 10%，`close >= round(前收*1.098, 2) - 0.01` 且 `volume > 0`；ST 历史状态不可得按 10% 处理 | `data/meta.json::caliber.limitup`、`README.md:56` [文档确认] |
| 涨停类别（第81轮展示分类） | `classify_limitup_board`：`limit_up=close`、`prev_c=lag(close)`、`limit_down=prev_c*0.9/1.1`、`eps=0.0005*prev_c`；仅 `limitup_view.is_limitup IS TRUE` 时给出 6 类：`一字板` / `T字板` / `地天板` / `长下影板`（锤头板子标签）/ `大阳板` / `普通实体板`；采用后复权同尺度比例/价差 | `app.py:79-108`、`app.py:1071-1079` [代码已确认]；`README.md:511-512` 第74轮旧口径与之**不一致** |
| 连板数 `limitup_streak` | 截至锚点日连续 `limitup_view.is_limitup IS TRUE` 的交易日数（含当日）；实现按 40 交易日一档向前回溯 | `app.py:1080`、`app.py:1217-1228` [代码已确认] |
| `ret3` | `(close[t] / close[t-3] - 1) * 100`（%，后复权，最近 3 个已完成交易日前收为基准，不足 3 日 `None`） | `app.py:1069-1070` [代码已确认] |
| `score` / `score_rank` / `score_top3` | 第81轮：`_r12_score_at` 仅一字板/T字板计算；`score = 20日涨幅*100 + (close/MA5-1)*100 + 10*连板数`；`low_heat = 20日涨幅<40% 且 close/MA5-1<8%`；低热优先组在前、组内 score 升序；`score_top3` 取 `score_rank <= 3` | `app.py:111-137`、`app.py:1081`、`app.py:1250-1252,1262` [代码已确认]；`README.md:529,549` 第76/79轮口径（含振幅<12%、大阳板）**已过时** |
| 三层次亮暗分区 | `zone=2` 亮区（`cover`，命中日按交易日间隔 `<=10` 合并区间，区间内所有交易日覆盖）；`zone=1` 中亮（主升段首至段内最高 high 首次出现日）；`zone=0` 暗区；全历史显示，不按 D 日截断；周/月内任一日达到取最高级 `max(zone)` | `app.py:1409-1410,1496-1497`、`data/meta.json::caliber.lit` [代码已确认] |
| 情绪温度 `temperature` / 总龙头 | 来自 `mainline.parquet` 的 `emotion`、`temperature` 字段，仅展示标注，**不参与选股口径**；`leader_boards` 为连板数 | `app.py:294-297,2120-2132`、`README.md:295` [代码已确认] |
| 筹码指标 `c70` / `c90` / `profit_pct` | 列存在于 `daily_bw_view`；`c70`/`c90` 在股池排序与展示中以 `%` 口径使用（README 称筹码集中度）；`profit_pct` 由 `eltdx_source` 增量补算，**后端 HTTP 接口未直接返回该列** | `app.py:1243-1244`、`eltdx_source.py`、`data/daily_bw.parquet` schema [代码已确认] |
| 模拟交易费用 | `COMMISSION_RATE` 与账户 `stamp_rate`；下单价格以服务端 `close_price(symbol, dt)` 为准（误差 `>1e-6` 强制覆盖为收盘价）；T+1 以 `today_buys` 控制；`CLEARED_KEEP_DAYS` 清仓保留 30 自然日 | `sim_trade.py:458-564,698-747`、`README.md:295` [代码已确认] |

### 0.5 全局中间件、错误处理与缓存机制

- **无缓存中间件**：`app.py:253-260 @app.middleware("http") async def no_cache_frontend(request, call_next)`：当响应 `content-type` 以 `text/html` 或 `application/javascript` 开头时加 `Cache-Control: no-store`（注释说明为防止旧 `settings.js` 与新页面混用导致「已保存条件：undefined」）；JSON 响应不添加该头。[代码已确认]
- **统一就绪检查**：`check_ready()`（`app.py:353-355`）仅判断 `data/daily_bw.parquet` 是否存在，否则 `HTTPException(503, "数据尚未生成，请先运行 build_data.py")`。
- **模拟交易异常映射**：`_sim_error`（`app.py:683-688`）将 `ValueError → 400`、`KeyError → 404`、`RuntimeError → 409`，响应为 `{"detail": str(exc)}`（FastAPI 默认 HTTPException 结构）。
- **条件选股异常**：`filter_engine.FilterBlocked → JSONResponse({"ok": False, "code": e.code, "message": e.message, "missing": e.missing}, status_code=503)`；`filter_engine.FilterError → HTTPException(422, str(e))`；未配置 AI 时 `README.md:255-256` 明确为 `503 AI_NOT_CONFIGURED`，不伪造默认条件。
- **连接与缓存失效**：全局 `_con`（内存 DuckDB）由 `DB_LOCK`（`threading.RLock`）串行化；数据重建时将 `_con = None` 并清空 **12 个缓存**（`app.py:1660-1675` 附近，包括 `_POOL_METRICS_CACHE` `_POOL_METRICS_MAX=128`、`_SCORE_RANK_CACHE`、`_SYM_LOCK`/`_STOCK_RESP_CACHE`、`_SEC_RANK_CACHE`、`_LIMITUP_CACHE`、`_STOCK_CATALOG_CACHE`、`_LHB_META_CACHE`、`_LHB_INDEX_CACHE`、`sim_trade._DUCK_CACHE`、`_TRADING_DATES_CACHE` 等），缓存键以 `id(con())` 判定失效。[代码已确认]
- **数据更新方式**：3 条独立增量链（`quantdb` 基线 → `build_data.py`、`lhb` → `build_lhb.py`、`mainline` → `build_mainline.py`），加 `eltdx` 增量链（`eltdx_source.py`，写入 `data/eltdx/*.parquet` 并由视图合并），均由前端 POST 触发后台 `threading.Thread` + `subprocess.run([python_exe(), script])`，前端 `settings.js` 轮询 `STATUS_URL`（`app.py:317` 附近，`/api/*/status`）获取 `running / last_ok / log / last_error`。`quantdb_state.json`、`lhb_state.json`、`mainline_state.json` 记录 `built_at` / 文件指纹用于增量短路。[代码已确认 + 实况已确认]

---

## 1. 逐接口契约

> 调用示例中统一以 `BASE=http://127.0.0.1:8765` 表示 `app.py:2155` 的监听地址（[代码已确认]）；前端 fetch 片段均摘自 `web/` 源码逐字或等价形式。

### A 组：静态文件与页面路由（11 项）

#### A1. `MOUNT /vendor` — `app.py:L230`
- **来源**：`web/vendor/` 静态文件目录（`StaticFiles(directory=str(WEB / "vendor"))`）。[代码已确认]
- **输入**：任意 `GET` 子路径，如 `/vendor/echarts.min.js`；无参数、无校验。
- **返回**：对应静态文件字节（200）；不存在返回 404（Starlette StaticFiles 默认）。
- **时间范围/更新**：随磁盘文件；无缓存机制（100% [代码已确认]）。
- **单位/口径**：不适用。
- **依赖**：`fastapi.staticfiles.StaticFiles`、`web/vendor/`。
- **调用示例**：`curl -s http://127.0.0.1:8765/vendor/echarts.min.js | head -c 80`。
- **已知限制/假设**：`web/vendor/` 具体文件清单见目录；经检查 vendor 内无额外业务 `fetch` 调用。[代码已确认]

#### A2. `GET /theme.css` — `app.py:L233-235` (`theme_css`)
- **来源**：`web/theme.css`；`return FileResponse(str(WEB / 'theme.css'), media_type='text/css')`。
- **输入**：无参数。
- **返回**：CSS 文件，200；无 JSON 字段。
- **时间范围/更新**：随磁盘文件；前端主题切换由 `web/theme.js` 通过 `data-theme` 属性驱动，不请求该路由获取参数。
- **依赖**：`web/theme.css`。
- **调用示例**：`<link rel="stylesheet" href="/theme.css">`（各页面 HTML）。
- **限制**：`content-type: text/css`，命中 `no_cache_frontend` 的 `no-store` 条件仅含 `text/html`/`application/javascript`，故 CSS 不附加 `no-store`。[代码已确认]

#### A3. `GET /theme.js` — `app.py:L238-240` (`theme_js`)
- **来源**：`web/theme.js`；`FileResponse(..., media_type='application/javascript')`。
- **输入/返回/更新**：同 A2；JS 响应命中 `Cache-Control: no-store`。
- **依赖**：`web/theme.js`（主题切换、localStorage、跨 iframe 同步）。
- **调用示例**：`<script src="/theme.js"></script>`。

#### A4. `GET /settings.css` — `app.py:L243-245` (`settings_css`)
- **来源**：`web/settings.css`；`FileResponse(..., media_type='text/css')`。输入/返回/更新同 A2。

#### A5. `GET /settings.js` — `app.py:L248-250` (`settings_js`)
- **来源**：`web/settings.js`；`FileResponse(..., media_type='application/javascript')`。输入/返回/更新同 A3；`no-store` 专门为防止旧 settings.js 与新版页面混用 (`app.py:255`)。

#### A6. `GET /` — `app.py:L649-652` (`index`, `response_class=HTMLResponse`)
- **模板/注入**：`FileResponse(str(WEB / 'home.html'))`；**无 Jinja2 模板渲染、无服务端注入字段**，全部数据由前端 fetch `/api/*` 获取。
- **输入**：无参数；**前端未使用 `#adj` 或任何 query string**（`README.md:317` 称复权唯一来自左下角设置）。
- **返回**：`web/home.html` 字节（200，text/html，含 `no-store`）。
- **前端调用点**：`web/home.html:94,114 /api/search?q=`、`web/home.html:123 /api/meta`。
- **依赖**：`web/home.html`、`web/theme.js`、`web/settings.js`、`web/vendor/`。

#### A7. `GET /analysis` — `app.py:L655-658` (`analysis`, `HTMLResponse`)
- **模板/注入**：`FileResponse(str(WEB / 'index.html'))`；无注入字段。
- **前端调用点**：`web/index.html:73 /api/counts`、`web/index.html:74 /api/meta`。
- **其余**：同 A6。[代码已确认]

#### A8. `GET /detail` — `app.py:L661-663` (`detail`, `HTMLResponse`)
- **模板/注入**：`FileResponse(str(WEB / 'detail.html'))`；无注入字段。
- **前端调用点**：`web/detail.html` 13 处 fetch（详见 §2）；为全站 API 消费最多的页面。
- **其余**：同 A6。[代码已确认]

#### A9. `GET /simulator` — `app.py:L666-669` (`simulator`, `HTMLResponse`)
- **模板/注入**：`FileResponse(str(WEB / 'simulator.html'))`；无注入字段。
- **前端调用点**：`web/simulator.html` 约 19 处 fetch（详见 §2）。

#### A10. `GET /showcase` — `app.py:L672-675` (`showcase`, `HTMLResponse`)
- **模板/注入**：`FileResponse(str(WEB / 'showcase.html'))`；无注入字段。
- **前端调用点**：`web/showcase.html` 约 10 处 fetch（详见 §2）。

#### A11. `GET /favicon.ico` — `app.py:L2151-2153` (`favicon`, `include_in_schema='False'`)
- **来源/输入**：无；`return Response(status_code=204)`。
- **返回**：HTTP 204 空体；不出现在 OpenAPI schema 中。
- **依赖/限制**：无。[代码已确认]

---

### B 组：模拟交易与自选股池（11 项）

> 账户持久化在 `data/trade/` 下的 `index.json` 与 `{pid}.json`（由 `sim_trade.py` 读写），非 parquet；价格读 `daily_fw_view.close`（**前复权**，`sim_trade.py:213-220 close_price`），交易日历读 `daily_bw_view` 或 `daily_fw_view` 的日期序列（`sim_trade.py:182-191 trading_dates`）。所有 B 组端点经 `app.py:683 _sim_error` 映射：`ValueError→400 {"detail": ...}`、`KeyError→404 {"detail": ...}`、`RuntimeError→409 {"detail": ...}`。[代码已确认]

#### B1. `GET /api/sim/profiles` — `app.py:L691-693` (`api_sim_profiles`)
- **来源**：`sim_trade.list_profiles()`（`sim_trade.py:274-287`）：遍历 `data/trade/index.json` 的每条 `meta`，读 `{pid}.json`，计算 `asset = total_asset(meta, s)`。
- **输入**：无 query / body / 路径参数。
- **返回**：`list[dict]`（按 `index.json` 原顺序，非排序），每元素键：`id, name, initial_cash, stamp_rate, start_date, created_at, asset, return_pct, diamonds, last_date`。其中 `asset`、`return_pct` 保留 2 位小数，`return_pct = round((asset / initial_cash - 1) * 100, 2)`（%）；`last_date` 回退 `m['start_date']`。
- **时间范围/更新**：`start_date ~ last_date`；随下单/推进实时写 JSON。
- **依赖**：`sim_trade.py`、`data/trade/index.json`、`{pid}.json`、`daily_fw_view`。
- **调用示例**：`curl -s http://127.0.0.1:8765/api/sim/profiles`；前端 `web/simulator.html:409`。
- **消费字段（前端）**：`id, name, asset, initial_cash, start_date, last_date, diamonds, return_pct`。
- **限制/假设**：`created_at`、`stamp_rate` 后端返回但 `simulator.html:409` 未使用；无分页/过滤参数。[代码已确认]

#### B2. `POST /api/sim/profile` — `app.py:L696-704` (`api_sim_create`)
- **来源**：`sim_trade.create_profile(payload.get('name'), payload.get('initial_cash'), payload.get('stamp_rate', 0), payload.get('start_date'))`（`sim_trade.py:238-271`）。
- **输入（JSON body，`payload: dict`）**：
  - `name`：`str(name or "").strip()`，空 → `ValueError("账户名称不能为空")` → 400
  - `initial_cash`：`float(initial_cash)`，必须有限且 `> 0`，否则 `ValueError("初始资金必须大于 0")` → 400；缺失触发 `TypeError`（FastAPI 未捕获 → 500）
  - `stamp_rate`：默认 `0`，`float(stamp_rate or 0)`，范围 `0 ~ 0.05`（即 0~5%），否则 `ValueError("印花税需在 0 ~ 5% 之间")` → 400
  - `start_date`：`str`，与 `trading_dates()` 首末日比较，需 `dates[0] <= start_date <= dates[-1]`，否则 `ValueError(f"起始日期需在 {dates[0]} ~ {dates[-1]} 之间")` → 400；交易日历空 → `RuntimeError("交易日历为空")` → 409
  - `pid`：`'p-' + datetime.now().strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]`（服务端生成，不接受客户端指定）
- **返回**：`meta` dict，键 `id, name, initial_cash, stamp_rate, start_date, created_at`；同时写入 `state`：`id, cash=initial_cash, positions={}, today_buys={}, position=None, trades=[], stock_stats={}, diamonds=0, last_date=start_date, today_buy=0, cleared={}`。
- **单位**：`initial_cash`/`cash` 元；`stamp_rate` 小数比率（0.0005 = 0.05%，前端以数值传入）；`created_at` ISO秒。
- **调用示例**：`curl -X POST ... -H "Content-Type: application/json" -d '{"name":"T1","initial_cash":100000,"stamp_rate":0.0005,"start_date":"2026-12-18"}'`；前端 `web/simulator.html:436`。
- **消费字段**：`meta.id`（`simulator.html:436`）。
- **限制**：无重复名校验；`stamp_rate` 与 `start_date` 无格式正则校验（仅区间比较）。[代码已确认]

#### B3. `DELETE /api/sim/profile/{pid}` — `app.py:L707-710` (`api_sim_delete`)
- **路径参数**：`pid: str`（档案 id，如 `p-20261219-120000-a1b2c3`），无格式校验。
- **来源**：`sim_trade.delete_profile(pid)`（`sim_trade.py:290-298`）：从 `index.json` 移除并删除 `{pid}.json`。
- **返回**：`{'ok': True}`；`pid` 不存在时也静默返回 `{'ok': True}`（**不返回 404**）。
- **调用示例**：`curl -X DELETE .../api/sim/profile/p-...`；前端 `web/simulator.html:424`。
- **限制**：无权限/确认校验，删除不可逆。[代码已确认]

#### B4. `GET /api/sim/profile/{pid}` — `app.py:L713-718` (`api_sim_get`)
- **路径参数**：`pid: str`；**query 参数**：`dt: str | None = None`。
- **来源**：`sim_trade.profile_snapshot(pid, dt)`（`sim_trade.py:360-389`）读 `{pid}.json`；当 `dt` 提供时按当日收盘价重估持仓，否则用 `last_price`。
- **返回**：`{**p, 'dt': date, 'cash': round(s['cash'], 2), 'positions': _positions_view(s), 'position': _position_view(...), 'diamonds': s.get('diamonds', 0), 'asset': round(asset, 2), 'return_pct': round((asset / p['initial_cash'] - 1) * 100, 2), 'trades': s.get('trades', [])}`；其中 `p = get_profile(pid)` 含 `meta` 与 `state` 全部键（含 `stock_stats`、`cleared`、`today_buys` 等）。
  - `positions` 为按 `symbol` 升序的列表，每项键：`symbol, name, quantity, available, cost, amount, cost_amount, profit, profit_pct, last_price`（`sim_trade.py:321-347`）；`position` 为第一只持仓的同结构 dict 或 `None`。
  - `trades` 每项键见 B7 `trade`。
- **错误**：档案不存在 → `KeyError("档案不存在")` → 404；状态丢失 → 404。
- **调用示例**：`curl .../api/sim/profile/p-...?dt=2026-12-25`；前端 `web/simulator.html:705`（带 `dt`）与 `web/simulator.html:446`（不带 `dt`，取 `p.last_date`）。
- **消费字段**：`stamp_rate, asset, cash, diamonds, return_pct, trades, positions, position, last_date, start_date`。
- **限制**：`dt` 未校验是否为交易日；`stock_stats`、`cleared`、`today_buys` 等后端返回字段前端未用。[代码已确认]

#### B5. `POST /api/sim/order` — `app.py:L721-730` (`api_sim_order`)
- **输入（JSON body）**：`payload.get('profile_id')`, `payload.get('date')`, `payload.get('side')`, `payload.get('symbol')`, `payload.get('name')`, `payload.get('quantity')`, `payload.get('price')`（`app.py:724`）。
- **来源与校验（`sim_trade.py:458-564`）**：
  - `side = str(side).lower()`，仅 `buy` / `sell`，否则 `ValueError("交易方向只能是 buy 或 sell")` → 400
  - `qty = int(quantity)`，必须 `> 0` 且 `qty % 100 == 0`，否则 `ValueError("成交量必须为 100 的整数倍（1 手 = 100 股）")` → 400
  - `price = float(price)`，有限且 `> 0`，否则 `ValueError("成交价必须大于 0")` → 400
  - `dt in trading_dates()`，否则 `ValueError("非交易日")`；`dt < start_date` → `ValueError("早于起始日期")`；`dt < last_date` → `ValueError("不能回到过去交易日交易")`；`dt > last_date` 时清空 `today_buys` 并推进 `last_date`
  - `market_price = close_price(symbol, dt)`（前复权收盘价）；`None` → `ValueError("该日无此股票行情")`；`abs(market_price - price) > 1e-6` 时**强制 `price = market_price`**（服务端收盘价为准）
  - 买入校验资金（`ValueError(f"资金不足：需要 {need:.2f} 元，可用 {s['cash']:.2f} 元")`）；卖出校验 T+1（`ValueError(f"可卖数量不足（T+1）：可卖 {available} 股，请求 {qty} 股")`）
  - `fee = amount * stamp_rate + amount * COMMISSION_RATE`；`_recalc_diamonds` 更新钻石数
- **返回 `trade` dict**：`id`（`uuid.uuid4().hex[:10]`）, `date, side, symbol, name, quantity, price`（round 4）, `amount`（round 2）, `fee`（round 2）, `stamp_tax`（round 2）, `commission`（round 2）, `cash_after`（round 2）, `realized_pnl`（卖出为 round 2，买入为 `None`）, `diamonds_earned`。
- **时间范围/更新**：`start_date ~ last_date`；写 `{pid}.json`（含 `trades` 追加）。
- **单位**：`price` 元/股（前复权）、`amount/fee/cash_after/realized_pnl` 元、`quantity` 股（100 整数倍）。
- **调用示例**：`curl -X POST .../api/sim/order -H "Content-Type: application/json" -d '{"profile_id":"p-...","date":"2026-12-25","side":"buy","symbol":"000001.SZ","name":"平安银行","quantity":100,"price":11.5}'`；前端 `web/simulator.html:913`（`{profile_id,date,side,symbol,name,quantity,price}`，**丢弃响应体**）。
- **限制**：前端传入的 `price` 仅用于展示/校验，实际成交价恒为服务端前复权收盘价；无单笔数量上限。[代码已确认]

#### B6. `GET /api/sim/price` — `app.py:L733-739` (`api_sim_price`)
- **输入**：`symbol: str = Query(...)`, `dt: str = Query(...)`（均必填，无格式校验）。
- **来源**：`sim_trade.close_price(symbol, dt)` → `SELECT close FROM daily_fw_view WHERE symbol=? AND dt=CAST(? AS DATE)`（前复权收盘价）。
- **返回**：`{'symbol': symbol, 'dt': dt, 'price': <float|None>}`；无行情时 `price: None`（**不返回 404**）。
- **调用示例**：`curl '.../api/sim/price?symbol=000001.SZ&dt=2026-12-25'`；前端 `web/simulator.html:745` → `j.price`。
- **限制**：`dt` 非交易日同样返回 `price: None`；`README.md:295` 明确「交易模拟与 /api/sim/price 用前复权」。

#### B7. `GET /api/sim/next-date` — `app.py:L742-744` (`api_sim_next_date`)
- **输入**：`dt: str = Query(...)` 必填。
- **来源**：`sim_trade.next_trade_date(dt)`（`sim_trade.py:194-199`）对 `trading_dates()` 取下一个交易日。
- **返回**：`{'next': <'YYYY-MM-DD'|None>}`；已是最后一日或无后续时 `None`。
- **调用示例**：前端 `web/simulator.html:718` → `j.next`。

#### B8. `POST /api/sim/advance` — `app.py:L747-752` (`api_sim_advance`)
- **输入（JSON body）**：`payload.get('profile_id')`, `payload.get('date')`。
- **来源**：`sim_trade.advance_date(pid, dt)`（`sim_trade.py:392-420`）：校验档案/日期并推进 `last_date`，清空当日买入标记。
- **返回**：`{'ok': True, 'date': dt, 'diamonds': s.get('diamonds', 0)}`；档案不存在 → 404，非法日期/早于 `last_date` → 400（以具体 `ValueError` 文本为准）。
- **调用示例**：前端 `web/simulator.html:721`（`{profile_id, date}`）与 `web/simulator.html:450`。
- **限制**：不接受跨多日批量推进。[代码已确认]

#### B9. `GET /api/sim/daily/{pid}` — `app.py:L755-760` (`api_sim_daily`)
- **路径参数**：`pid: str`。
- **来源**：`sim_trade.daily_series(pid)`（`sim_trade.py:568-637`）按档案 `start_date ~ last_date` 的交易日逐日回放 `trades` 并用前复权收盘价估值。
- **返回**：`list[dict]`，每元素键：`date, cash, asset, profit, profit_pct, position_pct, symbol, name, quantity, price, holding_amount, cost, holdings, buys, sells, first_buy`。
  - `holdings`：多股逐日组合快照列表，每项 `symbol, name, quantity, cost, price, holding_amount, profit`；
  - `buys` / `sells`：当日成交 trade 列表；`symbol/name/price/cost` 四个标量字段保留第一只持仓语义以兼容既有看板。
- **排序**：按 `date` 升序；单位 `profit_pct`/`position_pct` 为 %，`asset/cash/profit/holding_amount` 为元。
- **错误**：档案不存在/状态丢失 → 404。
- **调用示例**：前端 `web/simulator.html:940` → `asset, profit_pct, position_pct` 等。
- **限制**：缺失行情日用 `h['cost']` 兜底估值（`sim_trade.py:609-610`）；`buys/sells/holdings/first_buy` 前端是否全量消费需按 `simulator.html:940` 附近确认（**假设/待确认**：前端主要消费净值曲线三字段）。

#### B10. `GET /api/sim/pool` — `app.py:L763-768` (`api_sim_pool`)
- **输入**：`dt: str = Query(...)`, `mode: str = Query('lhb')`, `profile_id: str | None = None`。
- **来源**：`sim_trade.filter_pool(dt, mode, profile_id)`（`sim_trade.py:698-810`）：
  - `mode='holdings'`：读 `{pid}.json` 持仓 + `cleared`（30 自然日灰色保留，`CLEARED_KEEP_DAYS`），需 `profile_id`（缺 → `ValueError("持仓股模式需要 profile_id")` → 400），`dt` 需 `YYYY-MM-DD`（`ValueError("日期格式错误，需 YYYY-MM-DD")`）；
  - `mode='all'`：`SELECT b.symbol, s.name, b.fhsl FROM daily_bw_view b LEFT JOIN stocks_view s ON s.symbol=b.symbol WHERE b.dt=CAST(? AS DATE) ORDER BY b.fhsl DESC NULLS LAST, b.symbol`；
  - `mode='lhb'` / `mode='yz'`：读 `data/lhb.parquet` 当日记录（`_lhb_day_rows`），`yz` 额外要求 `buy_seats` 或 `sell_seats` 中 `int(s.get("yz") or 0)==1 or str(s.get("g") or "").strip()`；`yz` 按 `net` 降序、`None` 最后；
  - `mode='limitup'`：`WHERE b.dt=CAST(? AS DATE) AND b.max20_gt50 ORDER BY b.fhsl DESC NULLS LAST`；
  - 其他 → `ValueError("未知筛选模式")` → 400。
- **返回**：`list[dict]`
  - `all` / `limitup`：`symbol, name, fhsl, reason`（`'当日全部'` / `'涨停/强势'`），按 `fhsl DESC NULLS LAST, symbol`；
  - `lhb` / `yz`：`symbol, symbol6, name, chg, net, fhsl, reason`（`'龙虎榜'` / `'游资榜'`），`net` 单位**元**，`fhsl` `%`；
  - `holdings`：`symbol, name, fhsl, cleared, cleared_date, reason`（`'持仓'` / `'已清仓'`）。
- **注意**：`app.py` 默认 `mode='lhb'`，而 `sim_trade.filter_pool` 函数本身默认 `mode='all'`（`sim_trade.py:699`）；通过 HTTP 调用时以 FastAPI `Query('lhb')` 为准。[代码已确认]
- **调用示例**：`curl '.../api/sim/pool?dt=2026-12-25&mode=lhb'`；前端 `web/showcase.html:145`、`web/simulator.html:528`（带 `profile_id`）。
- **消费字段**：前端仅取 `list[].symbol`（`showcase.html:145`）；`simulator.html:528` 取股票列表渲染。
- **限制**：`mode` 无枚举校验（非法值经异常映射返回 400）；`holdings` 的 `cleared_date` 是清仓日而非查询日。[代码已确认]

#### B11. `GET /api/watchlist/pool` — `app.py:L771-790` (`api_watchlist_pool`)
- **输入**：`dt: str = Query(...)`, `symbols: str = Query('')`（逗号分隔股票代码字符串）。
- **来源与过滤**：`app.py:776-789`：`codes = [s.strip() for s in symbols.split(',') if s.strip()]`；`codes` 为空时直接返回 `[]`（L783）；否则 `SELECT s.symbol, s.name, b.fhsl FROM stocks_view s LEFT JOIN daily_bw_view b ON b.symbol=s.symbol AND b.dt=CAST(? AS DATE) WHERE s.symbol IN ({ph}) ORDER BY b.fhsl DESC NULLS LAST, s.symbol`，参数 `[dt] + codes`。
- **返回**：`list[dict]`，元素键 `symbol, name, fhsl`（%）；按 `fhsl` 降序、NULL 最后，同值按 `symbol` 升序。
- **时间范围/更新**：当日截面，实时查视图；`dt` 无交易日校验。
- **依赖**：`duckdb`（`rows`）、`stocks_view`、`daily_bw_view`。
- **调用示例**：`curl '.../api/watchlist/pool?dt=2026-12-25&symbols=000001.SZ,600000.SH'`；前端 `web/showcase.html:142`、`web/simulator.html:527`。
- **消费字段**：`list[].symbol`（`showcase.html:142`）；`name`/`fhsl` 后端返回，前端按列展示情况待确认 [假设/待确认]。
- **限制**：**无 codes 数量上限**（与 `/api/pool/metrics` 的 `[:5000]` 不同）；`symbols` 未做格式化（须传完整 `000001.SZ` 形式），传 6 位代码会匹配不到。[代码已确认]

---

### C 组：AI 配置与条件选股（7 项）

> 全部为 `POST`，输入为 JSON body（`payload: dict`）；均先 `check_ready()`。AI 调用基于 `filter_engine.py` 的 OpenAI 兼容 `/chat/completions`（`_chat_endpoint(base)` at `filter_engine.py:703`），`CONFIG_FIELDS = ("baseUrl", "apiKey", "model")`（`filter_engine.py:28`）。条件选股白名单三数据源：`daily_bw_view`、`lhb_view`、`limitup_view`（`filter_engine.py:266-317`）；输出行固定 `SELECT DISTINCT ... AS symbol, ... AS name, b.fhsl AS fhsl`，`ORDER BY <order>, symbol ASC LIMIT ?`，`MAX_LIMIT=DEFAULT_LIMIT=5000`、`MAX_FILTERS` 见 `filter_engine.py`。[代码已确认]

#### C1. `GET /api/ai/config` — `app.py:L793-796` (`api_ai_config_get`)
- **来源**：`filter_engine.public_runtime_config()`（`filter_engine.py:640-649`）+ 环境变量 / `data/ai_config.json` 或内存运行态；不回显 `apiKey` 明文。
- **输入**：无。
- **返回**：`{'provider': cfg.get('provider',''), 'baseUrl': cfg.get('baseUrl',''), 'model': cfg.get('model',''), 'configured': all(cfg.get(k) for k in ('baseUrl','apiKey','model')), 'apiKeySet': bool(cfg.get('apiKey'))}`。
- **调用示例**：`curl .../api/ai/config`；前端 `web/settings.js:119` 的 `GET /api/ai/config`（见 `settings.js` 模块①）。
- **消费字段**：`provider, baseUrl, model, configured, apiKeySet`。
- **限制**：`configured` 与 `apiKeySet` 仅表示字段非空，不验证连通性。[代码已确认]

#### C2. `POST /api/ai/config` — `app.py:L799-805` (`api_ai_config_set`)
- **输入（JSON body）**：`payload` 透传 `filter_engine.set_runtime_ai_config(payload)`（`filter_engine.py:626-633`），字段 `provider, baseUrl, apiKey, model`；`CONFIG_FIELDS = ("baseUrl","apiKey","model")`，`normalize_ai_config(config, require_model=True)` 校验 `_validate_base_url`（`filter_engine.py:686-701`）。
- **返回**：成功返回 `public_runtime_config()`（同 C1）；失败 `JSONResponse({'ok': False, 'code': e.code, 'message': e.message}, status_code=422)`（`filter_engine.FilterError`）。
- **时间范围/更新**：写入运行态并持久化；即时生效，无重建。
- **调用示例**：前端 `web/settings.js:436` `POST /api/ai/config`（消费 `r.ok===false` / `r.message`）。
- **限制**：`apiKey` 可通过 body 明文提交并返回 `apiKeySet` 布尔值而不是明文。[代码已确认]

#### C3. `POST /api/ai/models` — `app.py:L808-816` (`api_ai_models`)
- **输入（JSON body）**：`config = payload` 透传 `filter_engine.fetch_models(config)`（`filter_engine.py:736-758`）。
- **来源**：向 `baseUrl` 请求模型列表（外部 AI 服务，非本地 parquet）。
- **返回**：成功 `{'ok': True, 'models': [...]}`（`list[str]`）；失败 `JSONResponse({'ok': False, 'code': e.code, 'message': e.message, 'missing': e.missing}, status_code=503)`。
- **调用示例**：前端 `web/settings.js:455` `POST /api/ai/models`（消费 `r.ok/models/message`）。
- **限制/假设**：模型列表格式依赖外部服务，**[假设/待确认]** 外部服务响应结构；代码确认仅透传 `fetch_models` 返回值。[代码已确认]

#### C4. `POST /api/sim/filter/plan` — `app.py:L819-833` (`api_sim_filter_plan`)
- **输入（JSON body）**：`query = str(payload.get("query") or "").strip()`、`dt = str(payload.get("dt") or "")`。
- **来源**：`filter_engine.ai_plan(query, dt, filter_engine.get_runtime_ai_config())` → 调用外部 AI 生成结构化计划，再 `validate_plan(plan, dt)`（`filter_engine.py:177-263`）：`anchor = _valid_date(dt or plan.get("anchor_date"))`，`source` ∈ {`daily_bw_view`,`lhb_view`,`limitup_view`}（默认 `daily_bw_view`），`logic` ∈ {`AND`,`OR`}（默认 `AND`），`filters` 0–`MAX_FILTERS` 条（每条 `{field, op, value}` 或 `{field, op, field2}`），`order_by` 最多 2 项（默认 `[{"field":"fhsl","direction":"DESC"}]`），`limit` 1–5000（默认 5000），`explain` 截断 300 字；**禁止 `sql` 字段**（`if "sql" in plan: raise FilterError("计划不得包含原生 sql 字段；只能提交结构化条件")`）。
- **返回**：`{'ok': True, 'plan': plan, 'formula': filter_engine.render_formula(plan, dt)}`（`plan` 为 `validate_plan` 规范化结果：`anchor, source, logic, filters, order, limit, explain`；`formula` 为字面量内联的只读 SQL 展示文本）。
- **错误**：`FilterBlocked → 503 {'ok': False, 'code': e.code, 'message': e.message, 'missing': e.missing}`（AI 未配置时不伪造条件）；`FilterError → HTTPException(422, str(e))`。
- **调用示例**：前端 `web/settings.js:766` 与 `web/showcase.html:369`、`web/simulator.html:678`：`{query: ..., dt: dt || ''}`；消费 `plan.ok/message/plan/formula`。
- **限制**：依赖外部 LLM，结果非确定性；`dt` 传空时回退计划内 `anchor_date`。[代码已确认]

#### C5. `POST /api/sim/filter/formula` — `app.py:L836-845` (`api_sim_filter_formula`)
- **输入（JSON body）**：`plan`（结构化计划对象）、`dt = str(payload.get("dt") or "")`。
- **来源**：`filter_engine.validate_plan(payload.get("plan"), dt)` + `render_formula(plan, dt)`；**不调用 AI、不替换近似字段**。
- **返回**：`{'ok': True, 'plan': <规范化计划>, 'formula': <只读 SQL 文本>}`；`FilterError → HTTPException(422, str(e))`。
- **调用示例**：`curl -X POST .../api/sim/filter/formula -H "Content-Type: application/json" -d '{"plan":{...},"dt":"2026-12-25"}'`。
- **调用示例**：前端 `web/settings.js:762` `post('/api/sim/filter/formula', {plan: entry.plan, dt: dt || ''})` → `data.formula`（保存条件公式同步，见 `ensureSavedFormula`）。
- **限制**：需要 `entry.plan` 为对象；若只有 `entry.formula` 则 `settings.js:752` 直接返回（不发请求）。[代码已确认]

#### C6. `POST /api/sim/filter/formula/run` — `app.py:L848-866` (`api_sim_filter_formula_run`)
- **输入（JSON body）**：`formula = str(payload.get("formula") or "").strip()`、`dryRun = payload.get("dryRun")`。
- **来源**：`filter_engine.parse_formula(formula)`（`filter_engine.py:503-607`，严格白名单反解析为计划）+ `render_formula(plan, "")`；非 dryRun 时 `build_query(plan, "")` → `rows(sql, params)`。
- **返回**：
  - `dryRun` 为真：`{'ok': True, 'plan': plan, 'formula': canonical}`（**无 `list` / `count` / `explain`**）
  - 否则：`{'ok': True, 'list': data, 'count': len(data), 'explain': plan['explain'], 'plan': plan, 'formula': canonical}`
  - `list` 每条：`symbol, name, fhsl`（%）
- **错误**：`FilterError → HTTPException(422, str(e))`。
- **调用示例**：前端 `web/showcase.html:299`、`web/simulator.html:609`（`{formula, dryRun:true}` → `parsed.formula/plan`）；`web/showcase.html:344`、`web/simulator.html:656`（`{formula: q}` → `run.plan/explain/formula/list`）。
- **限制**：`parse_formula` 不接受任意 SQL，必须以白名单只读 SELECT 开头（`filter_engine.py:518`：`公式必须以白名单只读 SELECT 开头（SELECT DISTINCT ... AS symbol, ... AS name, b.fhsl AS fhsl）`）。[代码已确认]

#### C7. `POST /api/sim/filter/run` — `app.py:L869-881` (`api_sim_filter_run`)
- **输入（JSON body）**：`plan`、`dt = str(payload.get("dt") or "")`。
- **来源**：服务端二次 `validate_plan(payload.get("plan"), dt)`，再由 `build_query(payload.get("plan"), dt)` 参数化重建只读 SELECT 并执行 `rows(sql, params)`。
- **返回**：`{'ok': True, 'list': data, 'count': len(data), 'explain': plan['explain'], 'formula': filter_engine.render_formula(plan, dt)}`；`list` 每条 `symbol, name, fhsl`。
- **错误**：`FilterError → HTTPException(422, str(e))`。
- **调用示例**：前端 `web/showcase.html:133,374`、`web/simulator.html:645,680,733`（均传 `{plan, dt}`）；消费 `run.list`、`run.count`、`run.explain`、`run.formula`。
- **限制**：`validate_plan` 结果未回传给 `build_query`（`build_query` 内部再次 `validate_plan`），但两次一致；无分页（靠 `limit` 截断）。[代码已确认]

---

### D 组：基础元数据与检索（7 项）

#### D1. `GET /api/stocks` — `app.py:L956-962` (`api_stocks`)
- **来源**：`stock_catalog()`（`app.py:894-915`）：`SELECT symbol, name, list_date FROM stocks_view ORDER BY symbol` + `SELECT symbol, max(dt) AS dt FROM daily_bw_view GROUP BY symbol`；缓存于 `_STOCK_CACHE`。
- **输入**：无。
- **返回**：`list[dict]`（按 `symbol` 升序），元素键 `symbol, name, symbol6, latest`；`symbol6 = symbol.split(".")[0]`；`latest` 为 `YYYY-MM-DD` 或 `None`（该股无行情）。
- **时间范围/更新**：`latest` 反映合并视图最大日期（实况至 `2026-12-25`）；缓存随 `_con` 失效。
- **调用示例**：`curl .../api/stocks`；前端 `web/` 未见直接 fetch（**后端返回但前端未用**；前端搜索走 `/api/search`）。[代码已确认]

#### D2. `GET /api/stock-info` — `app.py:L965-976` (`api_stock_info`)
- **输入**：`symbol: str = Query(...)` 必填，需完整代码（如 `000001.SZ`），无正则校验。
- **来源**：`SELECT s.symbol, s.name, strftime(max(d.dt), '%Y-%m-%d') AS latest FROM stocks_view s LEFT JOIN daily_bw_view d ON d.symbol=s.symbol WHERE s.symbol=? GROUP BY s.symbol, s.name`。
- **返回**：`{'symbol': ..., 'name': ..., 'latest': ...}`；无匹配行 → `HTTPException(404, "股票不存在")`；有股票但无行情时 `latest: None`。
- **调用示例**：`curl '.../api/stock-info?symbol=000001.SZ'`；前端 `web/detail.html:2533` → `info.latest`。

#### D3. `GET /api/search` — `app.py:L979-1009` (`api_search`)
- **输入**：`q: str = Query('', description="六位代码或股票名称")`。
- **归一化**：`normalize_search(q)`（`app.py:889-891`）= `unicodedata.normalize("NFKC", value or "")` → `_SEARCH_CLEAN_RE.sub("", text).upper()`，其中 `_SEARCH_CLEAN_RE = re.compile(r"[^0-9A-Z\u4e00-\u9fff]")`（`app.py:885`）；空 `key` 直接返回 `{'query': q, 'normalized': '', 'exact': None, 'matches': []}`（L984）。
- **来源**：`_catalog_index()`（基于 `stock_catalog()`）：`find_stock(q)` 精确命中优先顺序 `symbol6 > code_key > name_key`（`app.py:943`），代码注释称前缀 `code>=3 / name>=2` 但实现条件是 `if len(key) >= 2:` 对 `code_key` 与 `name_key` 均生效（`app.py:948-952`）；`code_hits`（`code_key.startswith(key)`，上限 30）+ `name_hits`（`key in name_key` 子串，上限 30）；按 `exact + code_hits + name_hits` 用 `seen` 去重。
- **返回**：`{'query': q, 'normalized': key, 'exact': {...}|None, 'matches': [...]}`；`exact` 与 `matches` 每项键 `symbol, name, symbol6, latest`。
- **排序**：`exact` 置顶，随后代码前缀命中（目录 `symbol` 升序），随后名称子串命中（目录 `symbol` 升序）；最多约 61 条。
- **调用示例**：`curl '.../api/search?q=平安'`；前端 `web/home.html:94,114`、`web/simulator.html:856`。
- **消费字段**：`exact.symbol/name/symbol6/latest`、`matches[].symbol/name/symbol6`。`query` 与 `normalized` 后端返回但前端未用。[代码已确认]

#### D4. `GET /api/meta` — `app.py:L1012-1024` (`api_meta`)
- **来源**：`data/meta.json` 原文 + 运行时覆盖：
  - `meta["ma_list"] = list(MA_LIST)` = `[5,10,20,30,60,120,250]`（`app.py:32`）
  - `meta["base_date_max"] = meta.get("date_max")`（基线 `2026-12-18`）
  - `meta["date_max"] = scalar("SELECT max(strftime(dt, '%Y-%m-%d')) FROM daily_bw_view") or meta.get("date_max")`（实况 `2026-12-25`）
  - `meta["eltdx_last_date"] = ES.eltdx_meta().get("last_date")`（实况 `2026-12-25`）
  - `meta["sources"] = ["quantdb"] + (["eltdx"] if em.get("last_date") else [])`
  - 若 `data/shape_meta.json` 存在，追加 `meta["shape"]`
- **返回顶层键**：`rows_bw, stocks, days, hit_days, hit_pairs, date_min, date_max, caliber, ma_list, base_date_max, eltdx_last_date, sources, shape?`；其中 `caliber` 含 `universe, price, max20_gt50, fhsl, fhsl_ma5, rank_total, lit, limitup`（见 `data/meta.json` 原文 §0.4）。
- **注意**：`rows_bw`（7,769,843）、`days`（2672）、`hit_pairs`（133108）、`date_min/date_max 基线` 仍为基线值，**未随 eltdx 增量更新**；`date_max` 被实时覆盖为合并视图最大日期。[代码已确认 + 实况已确认]
- **调用示例**：`curl .../api/meta`；前端 `web/home.html:123`、`web/index.html:74`、`web/settings.js:287`、`web/detail.html:2971`、`web/showcase.html:421`。
- **消费字段**：`stocks, days, date_min, date_max, base_date_max, hit_pairs, hit_days, eltdx_last_date, shape`（`shapeMeta.sim_threshold`）、`sources` 等由设置面板使用。[代码已确认]

#### D5. `GET /api/counts` — `app.py:L1027-1030` (`api_counts`)
- **来源**：`SELECT strftime(dt, '%Y-%m-%d') AS dt, cnt FROM daily_counts_view ORDER BY dt`。
- **返回**：`list[dict]`，元素键 `dt, cnt`（`cnt` 为当日样本数量，整数）；按 `dt` 升序。
- **调用示例**：`curl .../api/counts`；前端 `web/index.html:73`（统计曲线）、`web/simulator.html:429`（取 `r.dt` 过滤 `>= "2020-01-01"`）。
- **限制**：与 `/api/trade_dates` 解耦（`app.py:1035` 注释）；`daily_counts_view` 由 `daily_counts.parquet` + 增量同名文件组成，实况文件未单独检查 [假设/待确认：增量 `daily_counts.parquet` 日期覆盖]。

#### D6. `GET /api/trade_dates` — `app.py:L1033-1039` (`api_trade_dates`)
- **来源**：`SELECT DISTINCT strftime(dt, '%Y-%m-%d') AS dt FROM daily_bw_view ORDER BY dt`。
- **返回**：`list[str]`（`YYYY-MM-DD` 数组，升序；约 2673 个日期，实况至 `2026-12-25`）。
- **调用示例**：`curl .../api/trade_dates`；前端 `web/detail.html:2950`（兼容字符串数组或 `{dt}` 数组）。
- **限制**：与 `/api/counts` 的日期集合可能不同步（来自不同视图）。

#### D7. `GET /api/day_hits` — `app.py:L1042-1052` (`api_day_hits`)
- **输入**：`dt: str = Query(...)` 必填（如 `2026-11-20`），无交易日校验。
- **来源**：`SELECT h.symbol, s.name, b.fhsl AS fhsl FROM day_hits_view h LEFT JOIN stocks_view s USING (symbol) LEFT JOIN daily_bw_view b ON b.symbol=h.symbol AND b.dt=CAST(h.dt AS DATE) WHERE h.dt = CAST(? AS DATE) ORDER BY b.fhsl DESC NULLS LAST, h.symbol`。
- **返回**：`list[dict]`，元素键 `symbol, name, fhsl`（%）；按 `fhsl` 降序、NULL 最后、同值按 `symbol` 升序。
- **时间范围**：`day_hits.parquet` 实况 `2016-01-04 ~ 2026-11-20`；查询 `2026-11-20` 之后日期恒返回 `[]`。[实况已确认]
- **调用示例**：`curl '.../api/day_hits?dt=2026-11-20'`；前端 `web/detail.html:2544` → `this.pool`。
- **依赖**：`day_hits_view`, `stocks_view`, `daily_bw_view`。
- **限制**：`fhsl` 为 `LEFT JOIN` 结果，若当日无 `daily_bw_view` 行情则为 `None`。[代码已确认]

---

### E 组：股池指标与形态相似（2 项）

#### E1. `GET /api/pool/metrics` — `app.py:L1062-1262` (`api_pool_metrics`)
- **输入**：
  - `dt: str = Query("")`：`.strip()` 后为空则取 `scalar("SELECT max(strftime(dt, '%Y-%m-%d')) FROM daily_bw_view")`（实况 `2026-12-25`）；无格式校验，`date.fromisoformat(eff_dt)` 在 L1135 隐含要求 `YYYY-MM-DD`；
  - `symbols: str = Query("")`：按 `,` 分割并 `.strip()`、去重保序、**截断 `syms[:5000]`**（L1091）。
  - 空 `syms` 或空 `eff_dt` → `return {"dt": eff_dt, "metrics": {}}`（L1094，**注意此分支无 `score_top3` 键**）。
- **来源与 SQL 过滤**（`app.py:1101-1232`）：
  - `hist`：`daily_bw_view WHERE symbol IN (...) AND dt >= hist_lo(eff_dt-180天) AND dt <= eff_dt`，窗口 `lag(close) AS prev_c`、`lag(close,3) AS c3`；
  - `w0`：`daily_bw_view WHERE symbol IN (...) AND dt >= low_dt(eff_dt-20天) AND dt <= high_dt(eff_dt+45天)`，含 `_POOL_LEADS`（`lead(high,1..20)`）与 `fhsl, free_float_mv, c70, c90, open, high, low, close`；
  - `w`：LEFT JOIN `hist`，再 LEFT JOIN `limitup_view l ON l.symbol=w.symbol AND l.dt=w.dt AND l.is_limitup IS TRUE`，`WHERE w.dt = CAST(? AS DATE)`；
  - 停牌 >180 天导致 `prev_c`/`c3` 为 NULL 的个股，按全历史 `rn<=4` 回补并重算 `ret3`/`open_pct`/`low_pct`/`limitup_type`（L1162-1188）；
  - `fw`：`SELECT symbol, close AS fclose FROM daily_fw_view WHERE dt = CAST(? AS DATE) AND symbol IN (...)`（前复权收盘价）；
  - `limitup_streak`：仅对当日涨停股按 `daily_bw_view` 交易日历向前回溯（`40` 交易日一档，`limitup_view.is_limitup IS TRUE` 连续计数，全涨停继续扩展）；
  - `ranking = r12_score_rank(eff_dt)`（第81轮：仅一字板/T字板计算 score，低热优先组在前、组内 score 升序）。
- **返回**：`{'dt': eff_dt, 'metrics': {symbol: {...}}, 'score_top3': [x for x in ranking if x['score_rank'] <= 3]}`；缓存命中分支亦返回 `score_top3`（L1098）。
  - `metrics[symbol]` 固定 13 键：`max20, ret3, fhsl, free_float_mv, c70, c90, fclose, limitup_type, limitup_streak, open_pct, low_pct, score, score_rank`；数值经 `_fnum` 转 `float` 或 `None`，`limitup_type` 为字符串或 `None`；
  - `score_top3` 每项来自 `r12_score_rank`，含 `symbol` 与 `score_rank`（及 `score`、`score_priority` 等排名结构，见 `app.py:111-137` 与 §0.4）。
- **单位/口径**：`max20`/`ret3`/`fhsl`/`c70`/`c90`/`open_pct`/`low_pct` 均为 **%**；`free_float_mv` **亿元**；`fclose` 前复权元；`limitup_streak` 交易日数；`limitup_type` ∈ {`一字板`,`T字板`,`地天板`,`长下影板·锤头板`,`长下影板`,`大阳板`,`普通实体板`} 或 `None`（仅 `is_limitup IS TRUE` 时非空）；`score` 无量纲、`score_rank` 名次整数。
- **缓存**：`_POOL_METRICS_CACHE`，键 `(id(con()), eff_dt, tuple(syms))`，`_POOL_METRICS_MAX=128`。
- **调用示例**：`curl '.../api/pool/metrics?dt=2026-12-25&symbols=000001.SZ,600000.SH'`；前端 `web/detail.html:547` `GET /api/pool/metrics?dt=&symbols=` → `r.dt, r.metrics`。
- **消费字段（前端）**：`metrics` 内 `max20, ret3, fhsl, free_float_mv, c70, c90, fclose, limitup_type, limitup_streak, open_pct, low_pct, score, score_rank` 与 `score_top3`；其中 `score_top3` 见 `web/detail.html` 排序/标记逻辑 [代码已确认]。
- **已知限制/假设**：① 返回键 `score_top3` 在空 `symbols` 分支缺失（前端若按 `r.score_top3` 访问需容错 [假设/待确认]）；② `max20` 使用未来 20 日行情，属**未来函数**；③ `limitup_type` 判定采用后复权同尺度近似，`eps=0.0005*prev_c`（README 第74轮口径已过时）；④ `dt` 非法格式会抛 `ValueError` 未转 422 → 500 [假设/待确认]。

#### E2. `GET /api/similar` — `app.py:L1265-1278` (`api_similar`)
- **输入**：`dt: str = Query(...)`, `symbol: str = Query(...)`（均必填）。
- **来源**：`SELECT p.other AS symbol, s.name, p.sim, p.dist, b.fhsl FROM shape_pairs_view p LEFT JOIN stocks_view s ON s.symbol=p.other LEFT JOIN daily_bw_view b ON b.symbol=p.other AND b.dt=CAST(p.dt AS DATE) WHERE p.dt=? AND p.symbol=? ORDER BY p.sim DESC, p.other`。
- **前置检查**：`check_ready()`；若 `data/shape_pairs.parquet` 不存在 → `HTTPException(503, "形态相似数据尚未生成，请先运行 build_shapes.py")`。
- **返回**：`list[dict]`，元素键 `symbol, name, sim, dist, fhsl`；按 `sim` 降序、`symbol` 升序；`sim` 相似度与 `dist` 距离均无单位，阈值固化于 `build_shapes.py`（`app.py:1267` 注释 + `data/shape_meta.json` 中 `sim_threshold`）。
- **时间范围/更新**：`shape_pairs.parquet` 实况 `2017-01-11 ~ 2026-11-13`（3,550,995 行）；需运行 `build_shapes.py` 更新，三条增量链均不覆盖该表。[实况已确认]
- **调用示例**：`curl '.../api/similar?dt=2026-11-13&symbol=000001.SZ'`；前端 `web/detail.html:2555` → `this.pool` + `shapeMeta.sim_threshold`。
- **限制**：`dt` 为字符串精确匹配（`p.dt=?`），与 `daily_bw_view.dt` 的 DATE 类型不同；查 `2026-11-13` 之后日期恒返回 `[]`。[代码已确认]

---

### F 组：个股 K 线与涨停基因（3 项）

#### F1. `GET /api/stock` — `app.py:L1399-1574` (`api_stock`)
- **输入（逐字签名）**：
  - `symbol: str = Query(...)`（必填，如 `000001.SZ`）
  - `anchor: str = Query(..., description="D日 YYYY-MM-DD")`（必填）
  - `adj: str = Query("backward", pattern="^(backward|forward)$")`（默认后复权，正则校验）
  - `period: str = Query("day", pattern="^(day|week|month)$")`（默认日线，正则校验）
- **来源**（`_symbol_bundle(symbol)` 单次加载并缓存至 `cap=16`）：
  - `daily_bw_view` / `daily_fw_view` OHLCV + MA(`MA_LIST=(5,10,20,30,60,120,250)`)、`fhsl, fhsl_ma5, rank_n, rank_total, max20_gt50, cover, zone, pos, c70, c90, free_float_mv`；
  - `stocks_view` 名称、`data/build.duckdb::ua` 当日未复权收盘价（`_ua_close_map`）；
  - `indicator` 表/列：`dt, pos, fhsl, fhsl_ma5, rank_n, rank_total, max20_gt50, cover, zone, free_float_mv, limup_m1`；
  - `common_by_dt`（共性基因数）、`score_by_dt`（`symbol_score_by_dt` 逐日 score，第76轮加入）；
  - `data/shape_meta.json` 供前端 `sim_threshold`（不在本接口内）。
- **过滤/计算**：
  - `anchor_pos = indicator_by_dt.get(anchor, {}).get("pos")`，为 `None` → `HTTPException(404, "该日无该股票数据")`（L1439）；
  - `adj == "backward"` 用 `bundle["bw"]`，否则用 `bundle["fw"]`（`_fill_null_ohlc` 补空）；
  - `pct` 恒用 `bw_close` 后复权：`(bw_c / prev_bw - 1) * 100`（日线 L1464-1465；周/月取组内最后交易日后复权收盘价 L1498-1500）；
  - `period == "week"` 按自然周分组键 `monday.isoformat()`；`"month"` 按 `f"{dt.year:04d}-{dt.month:02d}"`；`bar["time"] = ds[-1]["dt"]`（组内最后交易日）；`zone = max(...)`；`hit = any(max20_gt50)`；`days = len(g)`；`volume = sum`；周/月 `MA` 按聚合后收盘序列重算（L1519-1522）；
  - 日线 `secondary` 直接取 `ind`；周/月 `secondary.fhsl` 由 `_period_sec_ranks(period)` 全市场横截面 `SUM(fhsl)` + `rank()` 提供，`fhsl_ma5` 为当前周期及前 4 周期聚合 `fhsl` 均值（L1538-1543）。
- **返回顶层键（16 个）**：`symbol, anchor, anchor_pos, name, period, adj, ma_list, bars, secondary, common, score_daily, common_conditions, indicator, meta`。
  - `bars[]`：日线键 `time, open, high, low, close, volume, lit, zone, hit, pct, free_float_mv, ma5, ma10, ma20, ma30, ma60, ma120, ma250`；周/月另加 `group, days`，且仍写入 `ma5..ma250`；`open=ds[0].open, high=max, low=min, close=ds[-1].close`；
  - `secondary[]`：`time, fhsl, fhsl_ma5, rank_n, rank_total`（周/月另加 `group`）；
  - `common[]`：`{time, value}`（共性基因条数，`bundle["common_by_dt"].get(b["time"], 0)`）；
  - `score_daily[]`：`{time, value}`（与 bars 逐根对齐，仅合格交易日有 `value`，否则 `None`）；
  - `common_conditions`：`[c[0] for c in COMMON_GENE_CONDITIONS]`（第81轮 7 条文本条件，见 `app.py:43-50` 附近）；
  - `indicator[]`：`{time, rank_n, rank_total, fhsl_ma5}`；
  - `meta`：`{total_days, lit_days, mid_days, hit_days}`（整数计数，`lit_days = sum(cover)`、`mid_days = sum(zone==1)`、`hit_days = sum(max20_gt50)`）。
- **时间范围/更新**：返回个股**全历史**日线（前端自行拖窗），分区全历史显示不按 D 日截断；响应体缓存 `_STOCK_RESP_CACHE`，键 `(symbol, anchor, adj, period)`，连接变更自动清空。
- **依赖**：`duckdb`、`data/build.duckdb`、`eltdx_source`、`filter_engine`/`COMMON_GENE_CONDITIONS`（计算 score）。
- **调用示例**：`curl '.../api/stock?symbol=000001.SZ&anchor=2026-12-25&adj=backward&period=day'`；前端 `web/detail.html:2597` `GET /api/stock?symbol=&anchor=&adj=&period=`，实际消费 `data.name, data.anchor_pos, data.bars, data.secondary, data.common, data.score_daily, data.meta`（见 `web/detail.html:2606-2628,2661-2662,2680`）；顶层 `anchor, period, adj, ma_list, common_conditions, indicator` 后端返回但前端未用。[代码已确认]
- **已知限制/假设**：① `anchor` 缺数据直接 404，不接受非交易日；② `adj=forward` 时 `pct` 仍按后复权口径（与 `README.md:44`「日/周/月 pct 同样基于后复权收盘价」一致）；③ `free_float_mv` 依赖 `data/build.duckdb::ua`，缺当日未复权收盘价则为 `None`；④ `README.md:317` 称前端复权唯一由设置控制（无 `#adj`），但后端仍保留 `adj` query 参数。[代码已确认 + 文档确认]

#### F2. `GET /api/limitups` — `app.py:L1617-1621` (`api_limitups`)
- **输入**：`symbol: str = Query(...)`, `dt: str = Query(..., description="鼠标日期 YYYY-MM-DD")`。
- **来源**：`_limitup_counts(symbol, dt)`（`app.py:1580-1615` 附近）按 `_LIMITUP_WINDOWS = [("1m",30),("3m",90),("6m",180),("1y",365),("2y",730),("3y",1095)]` 自然日窗口，含当日，查 `limitup_view` / `daily_bw_view`；`_LIMITUP_CACHE` cap 256，键 `(con, symbol, dt)`。
- **返回**：`{'symbol': symbol, 'dt': dt, 'counts': _limitup_counts(symbol, dt)}`；`counts` 键为 `1m, 3m, 6m, 1y, 2y, 3y`（整数涨停次数）。
- **单位/口径**：自然日窗口天数（含当日）；涨停由未复权日线自算 10%（`data/meta.json::caliber.limitup`）。
- **调用示例**：`curl '.../api/limitups?symbol=000001.SZ&dt=2026-12-25'`；**前端 `web/` 未见调用该端点**（前端 `web/detail.html:2106` 调用的是 `/api/limitup`，见 F3）→ 属「后端返回但前端未用」接口，且 `counts` 包装结构与前端 `geneGridHtml` 期望的平铺 `m1/m3/...` 不兼容。[代码已确认]
- **限制/假设**：疑似早期版本接口残留 [假设/待确认：是否为兼容旧客户端保留]。

#### F3. `GET /api/limitup` — `app.py:L2135-2144` (`api_limitup`)
- **输入**：`symbol: str = Query(...)`, `dt: str = Query(..., description="鼠标日期 YYYY-MM-DD")`。
- **来源**：`_limitup_counts(symbol, dt)`（同 F2）；直接把 6 个窗口结果平铺为顶层键。
- **返回**：`{'symbol': symbol, 'dt': dt, 'm1': counts['1m'], 'm3': counts['3m'], 'm6': counts['6m'], 'y1': counts['1y'], 'y2': counts['2y'], 'y3': counts['3y']}`。
- **单位/口径**：同 F2（自然日窗口 30/90/180/365/730/1095 天，含当日）。
- **调用示例**：`curl '.../api/limitup?symbol=000001.SZ&dt=2026-12-25'`；前端 `web/detail.html:2106` `GET /api/limitup?symbol=&dt=` → `geneGridHtml(d,'次')` 消费 `d.m1, d.m3, d.m6, d.y1, d.y2, d.y3`（与返回键完全匹配）。
- **限制**：`dt` 与 `symbol` 仅用于缓存/计数，前端传参需完整代码；无日期范围校验。[代码已确认]

---

### G 组：重建、增量更新与数据源路径（9 项；含 GET/POST 两个 `/api/eltdx/integrity` 装饰器，共 10 个装饰器）

#### G1. `GET /api/build/status` — `app.py:L1624-1628` (`api_build_status`)
- **来源**：`dict(BUILD_STATE)`（`app.py:424`：`running, last_ok, last_error, log, started_at, finished_at`）+ `has_increment = quantdb_has_increment()`。
- **返回**：上述 7 键，`log` 为最近最多 80 行子进程输出（`app.py:1650`）。
- **调用示例**：`curl .../api/build/status`；前端 `web/settings.js:317` 轮询 STATUS_URL。

#### G2. `POST /api/build/refresh` — `app.py:L1631-1684` (`api_build_refresh`)
- **输入**：无参数、无 body。
- **来源/逻辑**：
  - `BUILD_STATE["running"]` → 409 `{"ok": False, "message": "数据更新正在进行中"}`（L1635）；
  - `data/daily_bw.parquet` 存在且 `not quantdb_has_increment(force=True)` → 200 `{"ok": True, "skipped": True, "message": "quantdb 数据已是最新（源分区无新增/变更），无需重建"}`（L1638）；
  - 否则启动后台 `threading.Thread`：`subprocess.run([python_exe(), str(PROJ/"build_data.py")], env={..., "GFX_SRC_QUANTDB": source_path("quantdb")}, timeout=3600)`，成功写 `data/quantdb_state.json`（含 `built_at = date.today().isoformat()`）并重置 `_con = None` 与 12 个缓存；
  - 立即返回 `{"ok": True, "message": "数据更新已启动"}`（L1684）。
- **错误处理**：子进程失败时仅写 `BUILD_STATE["last_ok"]=False`、`last_error`、`log`，HTTP 已返回 200（异步模式）。
- **调用示例**：`curl -X POST .../api/build/refresh`；前端 `web/settings.js:333` REFRESH_URL POST，消费 `r.message/r.msg/r.skipped/r.ok/r.started/r.running`。
- **限制**：`README.md:88` 描述未提增量短路与增量链分离；重建会替换基线 `data/*.parquet`，但 `data/eltdx/*.parquet` 独立，可能需重新启用 eltdx 同步。[代码已确认]

#### G3. `GET /api/eltdx/meta` — `app.py:L1692-1707` (`api_eltdx_meta`)
- **来源**：`ES.eltdx_meta()` 读 `data/eltdx/meta.json`（`eltdx_source.py:81-89`）；`ES.source_dir()`、`ES.base_max_date()` 读 `data/daily_bw.parquet` 最大日期。
- **返回**：`{'built': inc.exists(), 'last_date', 'base_max_date', 'dates', 'rows', 'updated_at', 'source_dir', 'exists', 'skipped'}`；`skipped = True if (inc.exists() and not em.get("dates")) else None`。实况见 §0.3。
- **调用示例**：`curl .../api/eltdx/meta`；前端 `web/settings.js:293` → `m.built/last_date/dates/base_max_date`。

#### G4. `GET /api/eltdx/plan` — `app.py:L1710-1722` (`api_eltdx_plan`)
- **来源**：`ES.plan()`（`eltdx_source.py`）：只读探查待补日期/标的/数据项，结果写 `ELTDX_PLAN_CACHE`。
- **返回**：`pl` dict，前端消费 `p.ok/message/dates/symbol_count/items/pending_cells/skipped_cells/base_max_date/eltdx_max_date`（`web/settings.js:602`）；`ELTDX_STATE["running"]` → 409 `{"ok": False, "message": "eltdx 更新正在进行中"}`；异常 → 500 `{"ok": False, "message": repr(exc)}`。
- **调用示例**：`curl .../api/eltdx/plan`；前端 `web/settings.js:602`。
- **限制/假设**：`ES.plan()` 具体内部键以 `eltdx_source.py` 为准；**[假设/待确认]** 具体 pending_cells 计算依赖外部 eltdx 数据源连通性。

#### G5. `GET /api/eltdx/status` — `app.py:L1725-1727` (`api_eltdx_status`)
- **来源**：`{**ELTDX_STATE, "meta": api_eltdx_meta()}`；`ELTDX_STATE = {"running": False, "last_ok": True, "last_error": None, "log": [], "last_result": None}`（`app.py:1688`）。
- **返回**：`running, last_ok, last_error, log, last_result, meta`（`meta` 结构同 G3）。
- **调用示例**：`curl .../api/eltdx/status`；前端 `web/settings.js:624` → `s.running/log/last_ok/last_error/last_result`（并读取 `lr.written`、`lr.skipped_rows`）。
- **限制**：前端读取的 `lr.written` / `lr.skipped_rows` 与 `ES.apply` 实际返回键需核对（§4.2/§4.3 记录为待确认）。[代码已确认 + 假设/待确认]

#### G6. `POST /api/eltdx/apply` — `app.py:L1730-1758` (`api_eltdx_apply`)
- **输入**：`payload: dict | None = None`；仅认 `confirm` 布尔值：`confirmed = bool((payload or {}).get("confirm"))`，非真 → 400 `{"ok": False, "message": "请先确认更新信息"}`（L1737）；运行中 → 409 `{"ok": False, "message": "eltdx 更新正在进行中"}`。
- **逻辑**：后台线程取 `ELTDX_PLAN_CACHE`（无则 `ES.plan()`）→ `ES.apply(pl, log_fn=...)` → 写 `ELTDX_STATE["last_result"]`/`last_ok`，成功 `ES.reset_connections()`；立即返回 `{"ok": True, "started": True, "message": "eltdx 增量更新已启动"}`。
- **调用示例**：`curl -X POST .../api/eltdx/apply -H "Content-Type: application/json" -d '{"confirm":true}'`；前端 `web/settings.js:618`。
- **限制**：无幂等锁持久化（重启后 `ELTDX_STATE` 重置）；成功时仅重置 eltdx 模块连接，不动 `app.py::_con`（但增量 parquet 文件变更已由 `parquet_list` 在下次 `con()` 重建时读取）[假设/待确认：运行中 `con()` 是否自动感知增量文件变化]。

#### G7. `POST /api/eltdx/integrity` 与 `GET /api/eltdx/integrity` — `app.py:L1761-1769` (`api_eltdx_integrity`)
- **输入**：无；GET/POST 共用同一函数。
- **来源**：`ES.integrity_check()`（`eltdx_source.py:526` 起），检查日期连续性、缺失、重复与源数据一致性；实况见 §0.3（返回 `ok, checked_at, base_max_date, eltdx_last_date, latest_date, total_dates, total_rows, universe, increment_dates, checks{...}, source_sample, issues`）。
- **返回**：成功直接返回该 dict；异常 → 500 `{'ok': False, 'error': repr(exc), 'issues': [{'level': 'error', 'type': 'exception', 'detail': repr(exc)}]}`。
- **调用示例**：`curl .../api/eltdx/integrity`；前端 `web/settings.js:643` POST，消费 `r.issues[].level/type, latest_date, base_max_date, total_rows`。
- **限制**：`integrity_check` 的 `checks` 中含 `fw_bw_alignment=163915`、`lu_bw_alignment=345034` 等计数但 `issues=[]`；这些是校验**计数/比对项**而非错误条目 [实况已确认；语义见 `eltdx_source.py:526`]。

#### G8. `GET /api/sources` — `app.py:L1773-1777` (`api_sources_get`)
- **来源**：`data/source_paths.json` 经 `source_config()`（`app.py:360` 起）合并 `_DEFAULT_SOURCES`（`app.py:361`，4 项：`quantdb, lhb, mainline, eltdx`）。
- **返回**：`{k: {'current': v['current'], 'options': v['options'], 'exists': Path(v['current']).exists()} for k,v in cfg.items()}`。
- **调用示例**：`curl .../api/sources`；前端 `web/settings.js:253`。
- **限制**：`exists` 实时判断路径存在性，不校验内容。[代码已确认]

#### G9. `POST /api/sources` — `app.py:L1780-1797` (`api_sources_set`)
- **输入（JSON body）**：`key = payload.get("key")`, `path = payload.get("path")`（逐字来自 `app.py:1781-1783` 附近）。
- **校验与错误**：
  - `key` 不在配置 → 400 `{'ok': False, 'message': '未知数据源项：' + key}`（L1785）
  - `path` 空 → 400 `{'ok': False, 'message': '路径不能为空'}`（L1787）
  - 非绝对路径 → 400 `{'ok': False, 'message': '请填写绝对路径'}`（L1790）
- **返回**：`{'ok': True, 'key': key, 'current': path, 'exists': p.exists(), 'message': '数据源已切换' + ('（路径有效）' if p.exists() else '（注意：路径不存在）')}`；写回 `data/source_paths.json`。
- **调用示例**：前端 `web/settings.js:273` `POST /api/sources {key, path}` → `r.message`。
- **限制**：切换路径后不自动触发重建，也不重建 `con()` 视图（须手动刷新对应 `/api/*/refresh` 并重启/重建连接）[假设/待确认]。

---

### H 组：龙虎榜、总龙头与健康检查（12 项）

#### H1. `GET /api/lhb/meta` — `app.py:L1801-1804` (`api_lhb_meta`)
- **来源**：`lhb_meta()`（`app.py:606-631`）：`lhb_load_state()` 读 `data/lhb_state.json`，`lhb_scan()` 扫 `source_path("lhb")` 下 `????-??-??.json`；`lhb_view` 统计 `rows, days, date_min, date_max`（按 `_con` 身份缓存 `_LHB_META_CACHE`）。
- **返回**：`{'built': bool, 'source_files': int, 'last_build': str|None, 'has_increment': bool, 'rows'?, 'days'?, 'date_min'?, 'date_max'?}`；实况 `source_files=1685`、`last_build='2026-12-26'`、`rows=118503`、`date_min='2020-01-02'`、`date_max='2026-12-25'`。
- **调用示例**：`curl .../api/lhb/meta`；前端 `web/settings.js:299` → `m.built/date_min/date_max/has_increment`。

#### H2. `POST /api/lhb/refresh` — `app.py:L1807-1853` (`api_lhb_refresh`)
- **输入**：无。
- **逻辑**：`LHB_STATE["running"]` → 409 `{"ok": False, "message": "龙虎榜更新正在进行中"}`；`LHB_PARQUET.exists() and not lhb_has_increment()` → 200 `{"ok": True, "skipped": True, "message": "龙虎榜数据已是最新，无新增文件，无需重建"}`；`cur["files"] == 0` → `RuntimeError("龙虎榜源目录无按日 JSON")`；否则后台跑 `subprocess.run([python_exe(), str(PROJ/"build_lhb.py")], env={..., "GFX_SRC_LHB": source_path("lhb")}, timeout=3600)`，成功写 `data/lhb_state.json`（`built_at`）、`_con = None`；立即返回 `{"ok": True, "message": "龙虎榜增量更新已启动"}`。
- **调用示例**：前端 `web/settings.js:333` 通用 REFRESH_URL POST（按配置项映射，消费 `r.skipped/r.ok/r.message`）。

#### H3. `GET /api/lhb/status` — `app.py:L1856-1868` (`api_lhb_status`)
- **来源**：`dict(LHB_STATE)`（`app.py:552`：`running, last_ok, last_error, log, finished_at`）+ `log` 截取最后 3 行 + `built, source_files, has_increment, last_build`。
- **返回**：上述 9 键。
- **调用示例**：`curl .../api/lhb/status`；前端 `web/settings.js:317` 轮询 STATUS_URL。

#### H4. `GET /api/lhb/day` — `app.py:L1905-1909` (`api_lhb_day`)
- **输入**：`dt: str = Query(...)` 必填。
- **来源**：`_lhb_index()`（`app.py:1874-1902`）：按 `_con` 身份缓存 `lhb_view` 全表，构建 `by_day`（6 位代码列表）、`by_code_days`（升序日期）、`by_day_code`（详情 11 列）。
- **返回**：`{"dt": dt, "codes": list(idx["by_day"].get(dt, [])) if idx["has"] else []}`；`codes` 为 **6 位代码字符串数组**（不含 `.SZ`/`.SH` 后缀）；`lhb_view` 不存在时 `[]`。
- **调用示例**：`curl '.../api/lhb/day?dt=2026-12-25'`；前端 `web/detail.html:2124` → `this.lhbDayCodes = new Set((d.codes||[]).map(c=>String(c).slice(0,6)))`。
- **文档不一致**：`app.py:1907` docstring 写「精简版（code/name/chg/net）」，实际只返回 `codes` 字符串列表。[代码已确认]

#### H5. `GET /api/lhb/days` — `app.py:L1912-1917` (`api_lhb_days`)
- **输入**：`symbol: str = Query(...)`；`code = (symbol or "").split(".")[0][:6]`（接受 `002194.SZ` 或 `002194`）。
- **来源**：`_lhb_index()["by_code_days"].get(code, [])`。
- **返回**：`{"symbol": symbol, "days": [...]}`，`days` 为 `YYYY-MM-DD` 升序数组；无上榜记录为 `[]`。
- **调用示例**：`curl '.../api/lhb/days?symbol=002194.SZ'`；前端 `web/detail.html:2092` → `j.days`（K 线龙虎榜标注）、`web/detail.html:2261` → `d.days`（侧栏龙虎基因 `countByWindows`）。[代码已确认]

#### H6. `GET /api/lhb/stock` — `app.py:L1920-1947` (`api_lhb_stock`)
- **输入**：`symbol: str = Query(...)`, `dt: str = Query(...)` 均必填；`code = (symbol or "").split(".")[0][:6]`。
- **来源**：`_lhb_index()["by_day_code"].get((dt, code))`，对应 `lhb_view` 11 列 `code, name, chg, net, buy, sell, turn, reason, span, buy_seats, sell_seats`。
- **返回**：
  - 未命中 → `{"symbol": symbol, "dt": dt, "hit": False}`（L1927）
  - 命中 → `dict(zip(keys, row))` + 席位归一化 + `d["hit"]=True`, `d["symbol"]=symbol`, `d["dt"]=dt`；键为 `code, name, chg, net, buy, sell, turn, reason, span, buy_seats, sell_seats, hit, symbol, dt`。`buy_seats`/`sell_seats` 为 `json.loads` 后的列表，每条席位保证含 `yz_name`（以 `g` 非空为准，其次取已有 `yz_name`）。
- **单位**：`net/buy/sell` 龙虎榜金额**元**；`chg` 涨跌幅 **%**；`turn` 换手率（源字段口径）；`span` 区间标注文本。
- **调用示例**：`curl '.../api/lhb/stock?symbol=002194.SZ&dt=2026-12-25'`；前端 `web/detail.html:2201` → `paint(d)`（`d.hit`, `d.buy/sell/net/turn/chg/name/reason/buy_seats/sell_seats`，席位 `x.n, x.yz_name || x.g, x.b, x.s`）。
- **限制**：`code`/`span` 字段后端返回但前端 `paint` 未使用 [代码已确认]。

#### H7. `GET /api/mainline/meta` — `app.py:L2023-2026` (`api_mainline_meta`)
- **来源**：`mainline_meta()`（`app.py:2004-2020`）：`mainline_load_state()` 读 `data/mainline_state.json`，`mainline_scan()` 扫 `source_path("mainline")` 下按月 JSON；`mainline_view` 统计 `rows, date_min, date_max`。
- **返回**：`{'built': bool, 'months': int, 'last_source_month': str|None, 'last_build': str|None, 'has_increment': bool, 'rows'?, 'date_min'?, 'date_max'?}`；实况 `rows=1035`、`date_min='2022-08-26'`、`date_max='2026-12-25'`、`last_source_month='2026-12'`。
- **调用示例**：`curl .../api/mainline/meta`；前端 `web/settings.js:305` → `m.built/date_min/date_max/last_source_month/has_increment`。

#### H8. `POST /api/mainline/refresh` — `app.py:L2029-2070` (`api_mainline_refresh`)
- **输入**：无。
- **逻辑**：`MAINLINE_STATE["running"]` → 409 `{"ok": False, "message": "总龙头更新正在进行中"}`；`MAINLINE_PARQUET.exists() and not mainline_has_increment()` → 200 `{"ok": True, "skipped": True, "message": "总龙头数据已是最新（最后一个月无增量），无需重建"}`；`cur["months"] == 0` → `RuntimeError("总龙头源目录无按月 JSON")`；否则后台跑 `build_mainline.py`（`env GFX_SRC_MAINLINE`，`timeout=3600`），成功写 `data/mainline_state.json`、`_con = None`；立即返回 `{"ok": True, "message": "总龙头增量更新已启动"}`。
- **增量判断**：仅依据**最后一个月文件**的 `mtime/size` 是否变化或出现更晚月份（`app.py:1951-1952,2000-2001`）。
- **调用示例**：前端 `web/settings.js:333` 通用 REFRESH_URL POST。

#### H9. `GET /api/mainline/status` — `app.py:L2073-2085` (`api_mainline_status`)
- **来源**：`dict(MAINLINE_STATE)`（`app.py:1957`：`running, last_ok, last_error, log, finished_at`）+ `log` 末 3 行 + `built, months, last_source_month, has_increment, last_build`。
- **返回**：上述 10 键。
- **调用示例**：`curl .../api/mainline/status`；前端 `web/settings.js:317` 轮询 STATUS_URL。

#### H10. `GET /api/mainline/days` — `app.py:L2110-2117` (`api_mainline_days`)
- **来源**：`_mainline_index()`（`app.py:2091-2107`，按 `_con` 身份缓存 `mainline_view` 全表）；视图缺失返回 `{"days": {}}`。
- **返回**：`{"days": {YYYY-MM-DD: {"emotion": ..., "temperature": ...}}}`；仅含这两个展示字段，无 `hit` 或其他键。
- **调用示例**：`curl .../api/mainline/days`；前端 `web/detail.html:796` → `d.days`。
- **时间范围**：`2022-08-26 ~ 2026-12-25`（实况 1035 天）；`README.md:310` 记「1030 天至 2026-12-18」已过时。[实况已确认]

#### H11. `GET /api/mainline/day` — `app.py:L2120-2132` (`api_mainline_day`)
- **输入**：`dt: str = Query(...)` 必填。
- **来源**：`_mainline_index()["by_day"].get(dt)` + `_catalog_index()["name_key"].get(normalize_search(leader_name), {}).get("symbol")`（按名称归一化匹配总龙头代码，`app.py:2128-2129` 注释指出源数据 `overall_leader.code` 恒为 null）。
- **返回**：
  - 未命中 → `{"dt": dt, "hit": False}`（L2126）
  - 命中 → `{"dt": dt, "hit": True, "emotion": row[0], "temperature": row[1], "leader_name": leader_name, "leader_code": row[3], "leader_raw": row[4], "leader_boards": row[5], "leader_symbol": symbol}`
- **单位/口径**：`temperature` 情绪温度数值（源字段，`mainline.parquet` 提供，具体温标 **[假设/待确认]**）；`leader_boards` 连板数；`leader_symbol` 为按名称匹配到的 `000001.SZ` 形式股票代码或 `None`。
- **调用示例**：`curl '.../api/mainline/day?dt=2026-12-25'`；前端 `web/detail.html:819` → `d.hit, leader_symbol, emotion, temperature`。
- **限制**：`leader_name, leader_code, leader_raw, leader_boards` 后端返回但 `detail.html:819` 未见消费 [代码已确认]。

#### H12. `GET /health` — `app.py:L2147-2149` (`health`)
- **输入**：无。
- **来源**：仅检查 `(DATA / 'daily_bw.parquet').exists()`，不查 `eltdx` 增量。
- **返回**：`{'ok': True, 'data_ready': <bool>}`（恒 200）。
- **调用示例**：`curl .../health`。
- **限制**：`data_ready=True` 不代表增量视图已加载；前端无调用。[代码已确认]

---

## 2. 前端 `fetch` / API 调用点逐一核对（65 处）

> 范围：`web/` 下 `home.html`、`index.html`、`detail.html`、`settings.js`、`showcase.html`、`simulator.html`、`theme.js`、`settings.css`、`theme.css`、`vendor/`。经逐文件检索，`theme.js`、`settings.css`、`theme.css`、`vendor/` **无任何 `fetch`/API 调用**。`showcase.html:90-91` (`fetchJson`)、`simulator.html:398` (`api`)、`settings.js:753-759` (`post`) 为封装函数定义，不计入 65 处。

### 2.1 `web/home.html`（3 处）

| 行号 | 方法 / 端点 | 请求参数 | 消费的返回字段 | 契约核对 |
|---|---|---|---|---|
| `web/home.html:94` | GET `/api/search` | `q` = 归一化关键词 | `r.exact.symbol, r.exact.name, r.matches[].symbol, r.matches[].name` | 一致 |
| `web/home.html:114` | GET `/api/search` | `q` | `r.exact.symbol, r.matches[].symbol, r.matches[].symbol6` | 一致；`query`/`normalized`/`latest` 未用 |
| `web/home.html:123` | GET `/api/meta` | 无 | `metaCache.stocks, date_min, date_max` | 一致 |

### 2.2 `web/index.html`（2 处）

| 行号 | 方法 / 端点 | 请求参数 | 消费的返回字段 | 契约核对 |
|---|---|---|---|---|
| `web/index.html:73` | GET `/api/counts` | 无 | `dt, cnt`（曲线） | 一致 |
| `web/index.html:74` | GET `/api/meta` | 无 | `stocks, days, date_min, date_max, hit_pairs, hit_days` | 一致 |

### 2.3 `web/detail.html`（14 处）

| 行号 | 方法 / 端点 | 请求参数 | 消费的返回字段 | 契约核对 |
|---|---|---|---|---|
| `web/detail.html:547` | GET `/api/pool/metrics` | `dt`, `symbols`（`uniq.join(',')`） | `r.dt, r.metrics`（含 `max20, ret3, fhsl, free_float_mv, c70, c90, fclose, limitup_type, limitup_streak, open_pct, low_pct, score, score_rank`），见 `:511-512,526,469` | 一致；空 `symbols` 分支缺 `score_top3`（见 §4.1/§4.2） |
| `web/detail.html:796` | GET `/api/mainline/days` | 无 | `d.days` | 一致 |
| `web/detail.html:819` | GET `/api/mainline/day` | `dt` = `D \|\| ''` | `d.hit, leader_symbol, emotion, temperature` | 一致；`leader_name/code/raw/boards` 未用 |
| `web/detail.html:2092` | GET `/api/lhb/days` | `symbol` | `j.days`（K 线龙虎榜标注） | 一致 |
| `web/detail.html:2106` | GET `/api/limitup` | `symbol`, `dt` = `t` | `geneGridHtml(d,'次')` → `d.m1, d.m3, d.m6, d.y1, d.y2, d.y3` | 一致（与 `/api/limitups` 的 `counts` 不同） |
| `web/detail.html:2124` | GET `/api/lhb/day` | `dt` = `D` | `d.codes` → `Set(codes.map(c=>String(c).slice(0,6)))` | 一致；docstring 描述字段不符 |
| `web/detail.html:2201` | GET `/api/lhb/stock` | `symbol`, `dt` | `paint(d)`：`d.hit, buy, sell, net, turn, chg, name, reason, buy_seats, sell_seats`；席位 `x.n, x.yz_name\|\|x.g, x.b, x.s` | 一致；`code`/`span` 未用 |
| `web/detail.html:2261` | GET `/api/lhb/days` | `symbol` | `d.days` → `countByWindows`（龙虎基因） | 一致 |
| `web/detail.html:2533` | GET `/api/stock-info` | `symbol` | `info.latest` | 一致 |
| `web/detail.html:2544` | GET `/api/day_hits` | `dt` = `D` | `this.pool`（每行 `symbol, name, fhsl`） | 一致 |
| `web/detail.html:2555` | GET `/api/similar` | `dt` = `D`, `symbol` = `src` | `this.pool` + `shapeMeta.sim_threshold`（来自 `/api/meta.shape`） | 一致 |
| `web/detail.html:2597` | GET `/api/stock` | `symbol`, `anchor`, `adj`, `period` | `data.bars, secondary, common, score_daily, indicator, meta, common_conditions, name, anchor_pos, ma_list`；`:2309-2317` 对 `bars/secondary/common/score_daily` `slice(0,n)`；`:1853/1873` `score_daily`；`:2046` `bar.free_float_mv` | 一致；`adj` 来自设置（`getKlineAdj`） |
| `web/detail.html:2950` | GET `/api/trade_dates` | 无 | 字符串数组或 `x.dt` 数组 | 一致（后端返回 `list[str]`） |
| `web/detail.html:2971` | GET `/api/meta` | 无 | `m.shape`（`shapeMeta`） | 一致 |

### 2.4 `web/settings.js`（17 处）

| 行号 | 方法 / 端点 | 请求参数 | 消费的返回字段 | 契约核对 |
|---|---|---|---|---|
| `web/settings.js:119` | **POST** `/api/ai/config` | `cfg = getAiConfig()` → `{provider, baseUrl, apiKey, model}`（仅当 `baseUrl` 与 `apiKey` 非空时发） | 忽略响应 | 一致；**`GET /api/ai/config` 前端从未调用** |
| `web/settings.js:253` | GET `/api/sources` | 无 | `cfg`（按 `key` 读 `current/options/exists`） | 一致 |
| `web/settings.js:273` | POST `/api/sources` | `{key, path}` | `r.message` | 一致 |
| `web/settings.js:287` | GET `/api/meta` | 无 | `m.date_min, date_max, eltdx_last_date, base_date_max` | 一致 |
| `web/settings.js:293` | GET `/api/eltdx/meta` | 无 | `m.built, last_date, dates, base_max_date` | 一致 |
| `web/settings.js:299` | GET `/api/lhb/meta` | 无 | `m.built, date_min, date_max, has_increment` | 一致 |
| `web/settings.js:305` | GET `/api/mainline/meta` | 无 | `m.built, date_min, date_max, last_source_month, has_increment` | 一致 |
| `web/settings.js:317` | GET `STATUS_URL[which]`（`:312` 映射 `/api/build/status`、`/api/lhb/status`、`/api/mainline/status`） | 无 | `s.running, s.last_ok, s.log`（末行）, `s.last_error` | 一致；轮询间隔 1500ms |
| `web/settings.js:333` | POST `REFRESH_URL[which]`（`:328` 映射 `/api/build/refresh`、`/api/lhb/refresh`、`/api/mainline/refresh`） | 无 body | `r.message \|\| r.msg`, `r.skipped`, `r.ok \|\| r.started \|\| r.running` | 一致 |
| `web/settings.js:436` | POST `/api/ai/config` | `cfg = aiPayload()`（`baseUrl, apiKey, model` 等） | `r.ok === false`, `r.message` | 一致 |
| `web/settings.js:455` | POST `/api/ai/models` | `cfg = aiPayload()` | `r.ok, r.models`（数组）, `r.message` | 一致 |
| `web/settings.js:602` | GET `/api/eltdx/plan` | 无 | `p.ok, message, dates, symbol_count, items, pending_cells, skipped_cells, base_max_date, eltdx_max_date` | 一致（以 `ES.plan()` 返回为准） |
| `web/settings.js:618` | POST `/api/eltdx/apply` | `{confirm: true}` | `r.ok, r.message` | 一致 |
| `web/settings.js:624` | GET `/api/eltdx/status` | 无 | `s.running, s.log, s.last_ok, s.last_error, s.last_result`（读取 `lr.written`、`lr.skipped_rows`） | `last_result` 内键待与 `ES.apply` 实测核对 [假设/待确认] |
| `web/settings.js:643` | POST `/api/eltdx/integrity` | 无 body | `r.issues[].level/type, latest_date, base_max_date, total_rows` | 一致 |
| `web/settings.js:762` | POST `/api/sim/filter/formula`（`post` helper `:753`） | `{plan: entry.plan, dt: dt \|\| ''}` | `data.formula` | 一致 |
| `web/settings.js:766` | POST `/api/sim/filter/plan` | `{query: entry.query, dt: dt \|\| ''}` | `data.formula, data.plan` | 一致 |

### 2.5 `web/showcase.html`（8 处）

| 行号 | 方法 / 端点 | 请求参数 | 消费的返回字段 | 契约核对 |
|---|---|---|---|---|
| `web/showcase.html:133` | POST `/api/sim/filter/run` | `{plan: savedPlan, dt}` | `run.list` | 一致 |
| `web/showcase.html:142` | GET `/api/watchlist/pool` | `dt`, `symbols=codes.join(',')` | `list[].symbol` | 一致；`name`/`fhsl` 未用 |
| `web/showcase.html:145` | GET `/api/sim/pool` | `dt`, `mode` | `list[].symbol` | 一致；其余字段未用（默认 `mode='lhb'` 由前端显式传入） |
| `web/showcase.html:299` | POST `/api/sim/filter/formula/run` | `{formula, dryRun: true}` | `parsed.formula, parsed.plan` | 一致 |
| `web/showcase.html:344` | POST `/api/sim/filter/formula/run` | `{formula: q}` | `run.plan, explain, formula, list` | 一致 |
| `web/showcase.html:369` | POST `/api/sim/filter/plan` | `{query, dt}` | `plan.ok, message, plan, formula` | 一致（`FilterBlocked` 503 时 `plan.ok=false`） |
| `web/showcase.html:374` | POST `/api/sim/filter/run` | `{plan, dt}` | `run.explain, formula, list` | 一致 |
| `web/showcase.html:421` | GET `/api/meta` | 无 | `m.date_max` | 一致 |

### 2.6 `web/simulator.html`（21 处）

| 行号 | 方法 / 端点 | 请求参数 | 消费的返回字段 | 契约核对 |
|---|---|---|---|---|
| `web/simulator.html:409` | GET `/api/sim/profiles` | 无 | `id, name, asset, initial_cash, start_date, last_date, diamonds, return_pct` | 一致；`created_at`/`stamp_rate` 未用 |
| `web/simulator.html:424` | DELETE `/api/sim/profile/{id}` | 路径 `b.dataset.id` | 忽略响应 | 一致 |
| `web/simulator.html:429` | GET `/api/counts` | 无 | `r.dt`（过滤 `>= "2020-01-01"`） | 一致；`cnt` 未用 |
| `web/simulator.html:436` | POST `/api/sim/profile` | `{name, initial_cash, stamp_rate, start_date}` | `meta.id` | 一致 |
| `web/simulator.html:446` | GET `/api/sim/profile/{pid}` | 路径 `pid`（无 `dt`） | `p.last_date, p.start_date` | 一致 |
| `web/simulator.html:450` | POST `/api/sim/advance` | `{profile_id: pid, date: this.dt}` | 忽略（`.catch(()=>{})`） | 一致；异常被静默吞掉 |
| `web/simulator.html:527` | GET `/api/watchlist/pool` | `dt`, `symbols=symbols.join(',')` | 股票列表（`symbol` 等） | 一致 |
| `web/simulator.html:528` | GET `/api/sim/pool` | `dt`, `mode`, `profile_id` | 股票列表 | 一致（唯一传 `profile_id` 的前端调用点，支撑 `mode=holdings`） |
| `web/simulator.html:609` | POST `/api/sim/filter/formula/run` | `{formula, dryRun: true}` | `parsed.formula, parsed.plan` | 一致 |
| `web/simulator.html:645` | POST `/api/sim/filter/run` | `{plan: entry.plan, dt: this.dt}` | `run.list, count` | 一致 |
| `web/simulator.html:656` | POST `/api/sim/filter/formula/run` | `{formula: q}` | `run.plan, explain, formula, list` | 一致 |
| `web/simulator.html:678` | POST `/api/sim/filter/plan` | `{query: q, dt: this.dt}` | `p.ok, message, plan, formula` | 一致 |
| `web/simulator.html:680` | POST `/api/sim/filter/run` | `{plan: p.plan, dt: this.dt}` | `run.explain, formula` | 一致 |
| `web/simulator.html:705` | GET `/api/sim/profile/{pid}?dt=` | `dt` | `stamp_rate, asset, cash, diamonds, return_pct, trades, positions, position` | 一致；`stock_stats`/`cleared`/`today_buys` 未用 |
| `web/simulator.html:718` | GET `/api/sim/next-date` | `dt` | `j.next` | 一致 |
| `web/simulator.html:721` | POST `/api/sim/advance` | `{profile_id: this.profileId, date: nd}` | 忽略 | 一致 |
| `web/simulator.html:733` | POST `/api/sim/filter/run` | `{plan: this.filterPlan, dt: this.dt}` | `run.list` | 一致 |
| `web/simulator.html:745` | GET `/api/sim/price` | `symbol`, `dt` | `j.price` | 一致 |
| `web/simulator.html:856` | GET `/api/search` | `q = code6` | `j.exact.symbol6/symbol/name` | 一致 |
| `web/simulator.html:913` | POST `/api/sim/order` | `{profile_id, date, side, symbol, name, quantity, price}` | 忽略响应体 | 一致；`price` 被服务端覆盖为前复权收盘价 |
| `web/simulator.html:940` | GET `/api/sim/daily/{pid}` | 路径 `pid` | `asset, profit_pct, position_pct` 等 | 一致；`buys/sells/holdings/first_buy` 消费情况 [假设/待确认] |

---

## 3. 差异清单

### 3.1 后端返回/提供但前端未用 [代码已确认]

| 类型 | 端点 / 字段 | 后端位置 | 前端实际情况 |
|---|---|---|---|
| 整接口未调用 | `GET /api/stocks` | `app.py:L956` | `web/` 无 fetch；搜索走 `/api/search` |
| 整接口未调用 | `GET /api/limitups` | `app.py:L1617` | `web/` 无 fetch；前端用 `/api/limitup`（`web/detail.html:2106`），且两者返回结构不同（见 §3.2） |
| 整接口未调用 | `GET /api/ai/config` | `app.py:L793` | `web/` 仅 POST 写配置（`web/settings.js:119,436`），不读取回显 |
| 整接口未调用 | `GET /health` | `app.py:L2147` | `web/` 无 fetch（仅运维探针用途） |
| 字段未用 | `/api/meta` 的 `rows_bw, caliber, ma_list, sources` | `app.py:1012-1024` | 前端消费 `stocks, days, date_min, date_max, base_date_max, eltdx_last_date, hit_pairs, hit_days, shape`（`web/index.html:74,79`、`web/settings.js:287`、`web/detail.html:2971`） |
| 字段未用 | `/api/search` 的 `query, normalized`、每项 `latest` | `app.py:1009` | `web/home.html:94,114`、`web/simulator.html:856` 仅消费 `exact/matches[].symbol, name, symbol6` |
| 字段未用 | `/api/counts` 的 `cnt` | `app.py:1029` | `web/index.html:73` 用 `dt, cnt` 画图；`web/simulator.html:429` 只用 `r.dt` |
| 字段未用 | `/api/pool/metrics` 的 `score_top3` | `app.py:1262` | `web/detail.html:534-537` 用 `metrics[sym].score_rank` 而非 `score_top3` |
| 字段未用 | `/api/sim/profiles` 的 `created_at, stamp_rate` | `sim_trade.py` | `web/simulator.html:409` 消费 `id, name, asset, initial_cash, start_date, last_date, diamonds, return_pct` |
| 字段未用 | `/api/sim/profile/{pid}` 的 `stock_stats, cleared, today_buys` 及 `positions[]` 多数指标 | `app.py:713-718`、`sim_trade.py:321-347` | `web/simulator.html:705` 消费 `stamp_rate, asset, cash, diamonds, return_pct, trades, positions, position` |
| 字段未用 | `/api/sim/daily/{pid}` 的 `buys, sells, holdings, first_buy` 等 | `sim_trade.py` | `web/simulator.html:940` 主要消费 `asset, profit_pct, position_pct` [假设/待确认：其余字段是否被图表间接消费] |
| 字段未用 | `/api/stock` 的 `anchor, period, adj, ma_list, common_conditions, indicator` | `app.py:513` | `web/detail.html:2606-2628` 消费 `name, anchor_pos, bars, secondary, common, score_daily, meta` |
| 字段未用 | `/api/mainline/day` 的 `leader_name, leader_code, leader_raw, leader_boards` | `app.py:2120-2132` | `web/detail.html:819` 只用 `hit, leader_symbol, emotion, temperature` |
| 字段未用 | `/api/lhb/stock` 的 `code, span` | `app.py:1920-1947` | `web/detail.html:2201` `paint(d)` 未消费 |
| 字段未用 | `/api/eltdx/integrity` 的 `ok, checked_at, eltdx_last_date, total_dates, universe, increment_dates, checks, source_sample` | `eltdx_source.py:652-665` | `web/settings.js:643` 消费 `issues[].level/type, latest_date, base_max_date, total_rows` |
| 字段未用 | `/api/watchlist/pool`、`/api/sim/pool` 的 `name, fhsl` 及指标字段 | `app.py:771-790`、`sim_trade.py` | `web/showcase.html:142,145` 只取 `list[].symbol` |

### 3.2 前端请求与后端参数/响应不一致 [代码已确认]

1. **`web/settings.js:631-632` ↔ `eltdx_source.py:508-516`（确定性不一致）**：前端读取 `s.last_result.written` 与 `s.last_result.skipped_rows` 以显示「写入 …｜跳过 N 行」；但 `ELTDX_STATE["last_result"] = ES.apply(...)`（`app.py:1744`）返回键为 `ok, skipped, dates, date_range, last_date, base_max_date, rows{daily_bw,daily_fw,limitup_days}, symbols, updated_at, source`（跳过分支见 `eltdx_source.py:329,360` 返回 `ok, skipped, message, last_date`），**全模块无 `written` 或 `skipped_rows` 键** → 该提示文本永不显示。
2. **`/api/limitup` vs `/api/limitups` 同口径双端点结构不兼容**：`app.py:L1617` `/api/limitups` 返回 `{'symbol','dt','counts':{'1m','3m','6m','1y','2y','3y'}}`，`app.py:L2135` `/api/limitup` 返回平铺 `{'symbol','dt','m1','m3','m6','y1','y2','y3'}`；前端 `web/detail.html:2106` 按平铺键消费，若改用 `/api/limitups` 会读不到值。
3. **`POST /api/sim/order` 的 `price` 参数语义不一致**：前端 `web/simulator.html:913` 传 `price`，后端 `sim_trade.py:458-564` 仅在 `abs(market_price - price) <= 1e-6` 时接受，否则**强制覆盖**为 `close_price(symbol, dt)`（前复权收盘价）；前端无法指定成交价。
4. **`GET /api/sim/pool` 的 `mode` 默认值两层不一致**：`app.py:763` 默认 `mode='lhb'`，`sim_trade.py:699` 函数默认 `mode='all'`；前端 `web/showcase.html:145`、`web/simulator.html:528` 均显式传 `mode`，故当前调用不受影响。
5. **`GET /api/pool/metrics` 空分支结构不一致**：`app.py:1094` 空 `syms` 或空 `eff_dt` 返回 `{"dt","metrics"}`，正常分支 `app.py:1262` 返回 `{"dt","metrics","score_top3"}`（键数 3）；前端 `web/detail.html:547` 消费 `r.dt, r.metrics`，未直接读 `score_top3`，但任何外部消费者按正常分支解析会缺键。
6. **`GET /api/lhb/day` docstring 与实际返回不一致**：`app.py:1907` 写「精简版（code/name/chg/net）」，实际 `app.py:1909` 仅返回 `{'dt','codes'}`（6 位代码字符串列表）；前端 `web/detail.html:2124` 按 `codes` 消费正确。

### 3.3 文档（README / docstring）与实现不一致 [代码已确认]

1. **`README.md:105`** 称「只读 DuckDB 连接上创建 TEMP VIEW」；实际 `app.py:269-298` 使用**内存 DuckDB**（`duckdb.connect(":memory:")`）+ `CREATE VIEW ... read_parquet([基线, 增量])`，且 `eltdx_source.py` 会写入 `data/eltdx/*.parquet`。
2. **`README.md:511-512`（第74轮涨停类别口径）** 已过时：文档为一字板 `开盘涨幅>9% 且最低价相对上日涨幅≥9%`、T字板 `开盘涨幅≥7%`、大阳板 `开盘涨幅<7%`；当前 `app.py:79-108` `classify_limitup_board` 为 6 类（一字板/T字板/地天板/长下影板/大阳板/普通实体板），用 `limit_up=close`、`limit_down=prev_c*0.9/1.1`、`eps=0.0005*prev_c` 的后复权同尺度价差。
3. **`README.md:527-549`（第76/79轮 score 口径）** 已过时：文档仍写「一字/T字板 + 20日涨幅<40% + close/MA5−1<8% + 振幅<12%」与「连板数按后复权 `close >= 上日 close×1.095` 连续递推」；当前 `app.py:111-137` `_r12_score_at` **无振幅 <12% 条件**，连板数来自 `limitup_streak`（`limitup_view.is_limitup`，按 40 交易日一档回溯，`app.py:1080,1217-1228`），且 README 最后章节停在第80轮，未记录第81轮实现。
4. **`README.md:310`** 称 `/api/mainline/days` 与 `/api/mainline/day`「完全同源同字段」；实际 `/api/mainline/days` 返回 `{'days': {dt: {'emotion','temperature'}}}`（2 字段），`/api/mainline/day` 命中时返回 8 字段（`emotion, temperature, leader_name, leader_code, leader_raw, leader_boards, leader_symbol, hit`）；且 `README.md:155` 的接口清单漏列 `/api/mainline/days`。
5. **数据范围历史描述过时**：`README.md:138`（龙虎榜 2020-01-02~2026-11-20、1660 文件、116584 行）、`README.md:155`（总龙头 83 月/1016 行）、`README.md:310`（主升 1030 天至 2026-12-18）均落后于实况（1685 文件/118503 行至 2026-12-25；1035 行 2022-08-26~2026-12-25；`README.md:378` 交易日历 2663 条至 12-18 亦落后于实况 2668 条至 12-25）。
6. **`app.py:889-953` `find_stock` 注释与实现**：注释称「前缀 code>=3、name>=2」，实际实现统一 `if len(key) >= 2:`；精确匹配优先级为 `symbol6 > code_key > name_key`。
7. **`app.py:1035` `/api/trade_dates` 注释**称与 `/api/counts` 解耦（前者全历史交易日，后者仅命中日）；`README.md:378` 也记 `daily_counts_view` 曾作交易日历导致 11-20 截断——当前实现已修复，但 `/api/counts` 仍非全交易日列表（`web/simulator.html:429` 自行过滤 `>= "2020-01-01"`）。
8. **`README.md:317` vs `app.py:1399`**：文档称前端复权唯一由设置控制（无 `#adj`），后端仍保留 `adj` query 参数（默认 `"backward"`，正则 `^(backward|forward)$`）。
9. **`app.py:1907` docstring**（同 §3.2 第 6 项）。

---

## 4. 已知限制与假设汇总

### 4.1 代码已确认的限制

- **未来函数**：`max20` / `max20_gt50` 使用 `t+1..t+20` 未来 20 个交易日最高价（`app.py:1066-1067`）；`zone` 亮区由未来命中日回溯覆盖（命中日按交易日间隔 `<=10` 合并区间）。仅用于历史亮区/命中展示，不可作为实时预测信号。
- **数据新鲜度分层**：`daily_bw_view`/`daily_fw_view`/`limitup_view`/`daily_counts_view` 已由 `eltdx` 增量补到 `2026-12-25`，但 `day_hits_view`（止于 `2026-11-20`）、`shape_pairs_view`（止于 `2026-11-13`）未覆盖；`/api/day_hits`、`/api/similar` 的锚点日范围因此受限。`data/meta.json` 的 `rows_bw/days/date_min/date_max` 基线仍为 `2026-12-18`，`api_meta` 仅实时覆盖 `date_max/eltdx_last_date/base_date_max/sources`。
- **增量无去重**：`ES.parquet_list` 简单拼接 `[基线, 增量]`，运行时不按 `(symbol, dt)` 去重（依赖写入端跳过）。
- **无跨客户端锁**：`BUILD_STATE` / `ELTDX_STATE` / `LHB_STATE` / `MAINLINE_STATE` 均为进程内 dict，重启后重置；并发刷新由 409短路保护，非持久化分布式锁。
- **重建期间缓存失效**：`api_build_refresh` 重建成功后 `_con=None` 并清 12 类缓存；`ES.reset_connections()` 另清 `eltdx_source` 自身缓存并调用 `sim_trade.invalidate_views()`。
- **输入校验薄弱**：多数 `Query(...)` 字符串无日期格式校验（如 `/api/pool/metrics.dt`、`/api/stock.anchor` 仅查数据存在性），非法日期在 `datetime.strptime` 或 DuckDB `CAST` 处可能以 500 而非 422 返回；`GET /api/limitup(s)` 的 `symbol` 未做后缀规范化，直接用于 `limitup_view` 匹配。
- **`GET /api/stocks` 无分页**：全量返回 3,402 条。
- **`/api/sim/filter/*` 强依赖外部 AI**：`filter_engine` 未配置 `baseUrl/apiKey` 时 `503 AI_NOT_CONFIGURED`；`CONFIG_FIELDS=("baseUrl","apiKey","model")`，白名单三源 `daily_bw_view / limitup_view / lhb_view`，`limit` 上限 5000、`order_by` 最多 2 项、`filters` 最多 `MAX_FILTERS` 项，禁止 `sql` 字段。
- **模拟交易价格与 T+1**：成交价恒为服务端前复权收盘价；`quantity` 必须 100 的整数倍；`today_buys` 控制 T+1；`CLEARED_KEEP_DAYS=30` 自然日。
- **龙虎榜席位归一化**：`api_lhb_stock` 对 `buy_seats`/`sell_seats` 每条以 `g` 非空为准补 `yz_name`，无 `g` 时保留原 `yz_name` 或空。
- **总龙头代码回填**：`mainline.parquet::leader_code` 恒 null，`api_mainline_day` 通过 `normalize_search(leader_name)` 在 `_catalog_index()["name_key"]` 匹配得到 `leader_symbol`（`app.py:2128-2129`）。
- **健康检查浅**：`/health` 仅看 `data/daily_bw.parquet` 存在性，不校验增量视图就绪。

### 4.2 假设 / 待确认

| # | 项目 | 原因 |
|---|---|---|
| 1 | 外部源目录（quantdb / lhb / mainline / eltdx）最新内容与文件指纹 | 未启动服务、未调用外部数据源；仅读取本地 `data/source_paths.json` 与构建产物状态 |
| 2 | `eltdx_source.ES.apply` 实际写库耗时/并发表现 | 静态核对，未执行增量写入 |
| 3 | `filter_engine` 调用的外部 AI 网关实际返回 JSON 结构及模型列表 | `POST /api/ai/models`、`/api/sim/filter/plan` 的响应取决于外部网关 |
| 4 | `temperature` 的具体温标（0~100 或其他）与 `emotion` 枚举全集 | `mainline.parquet` 仅数值/文本字段，代码未定义温标换算；`TEMP_LEVELS`/`EMOTION_COLORS` 在前端仅作展示映射 |
| 5 | `c70/c90` 的精确百分比定义 | 来自 `build_data.py` 600 档筹码计算，接口仅透传；`profit_pct` 未由 HTTP 接口直接返回 |
| 6 | `web/simulator.html:940` 对 `/api/sim/daily/{pid}` 中 `buys/sells/holdings/first_buy` 等字段的间接消费 | 仅核对直接属性引用；图表绘制逻辑可能经其他变量间接使用 |
| 7 | `data/eltdx/daily_counts.parquet`、`limitup_days.parquet` 的精确日期覆盖与行数 | 只核对了核心 parquet 与 `integrity_check` 汇总，未逐文件展开 |
| 8 | `web/detail.html` 内联 JS 中所有 `fetch(...)` 的拼接变体 | 已用逐行正则枚举 `fetch(`/`api(`/`post(`/`getJson`，可确认 65 处；动态模板字符串变量取值按上下文判定 |

---

## 5. 核对口径与证据链

- **路由完整性**：以 `D:\Softwares\miniconda3\envs\stock\python.exe` 对 `app.py` 做 AST 遍历，枚举全部 `@app.get/post/delete/route`、`@app.mount`、`add_url_rule`，合计 **62 个装饰器（62 个唯一 `(method,path)`）+ 1 个 `app.mount("/vendor")` = 63 个路由单元、59 个唯一路径**；无 Flask 路由。
- **前端调用完整性**：对 `web/` 所有 `.html/.js` 逐行正则检索 `fetch\s*\(|fetchJson\s*\(|api\s*\(\s*['`]|post\s*\(\s*['`]|getJson`，排除 4 处封装函数定义后得 **65 处调用点**，按 `web/*.html`、`settings.js` 分列于 §2。
- **实况只读检查**：用同 Python 解释器只读打开 parquet/json 获取行数、日期范围与列名，未写入、未启动常驻服务、未修改任何现有数据/代码/前端功能。
- **禁止臆造声明**：所有字段、参数、路径、行号均来自上述源码/文件的逐字读取；凡需业务定义或外部服务确认者均显式标注 **[假设/待确认]**。

