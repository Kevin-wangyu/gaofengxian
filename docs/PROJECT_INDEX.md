# gaofengxian 项目索引（检索优先）

> 项目根：`D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\gaofengxian`
> 文档版本：2026-12-23（第55轮更新）。依据：实际读取当前源码、数据文件 schema 与当前 meta 值。
> 用法：先在本文件检索 ID / 符号名 / 关键词，再按「定位」打开对应文件；条目中的定位格式统一为 `相对项目根的路径::符号名`。
> ID 约定：§1–§7 表格的 ID 列是唯一定义；§8 中出现的 ID 是对应条目的引用，不是新条目。
> 会话必读条例另存于 `docs/SESSION_RULES.md`（理由：条例要每次整段复制进新会话，必须保持极短；本文件负责完整索引，不重复条例全文）。
> 标注：`待确认`＝本次未读到或无法验证；`已知缺口`＝源码/数据中确实存在的限制。

## 1. 项目定位与总体结构

| ID | 主题 | 关键词/别名 | 说明 |
| --- | --- | --- | --- |
| `GFX-OVERVIEW` | 项目定位 | 投研可视化、max20_gt50、模拟交易训练 | A股主板「未来20日最高涨幅>50%」研究可视化 + 模拟交易训练。后端 FastAPI + DuckDB；前端静态 HTML/JS，无打包步骤。 |
| `GFX-ARCH-FLOW` | 数据流 | 数据流、架构 | 源数据 → 构建脚本 → `data/*.parquet`/JSON → `app.py` DuckDB TEMP VIEW → `/api/*` → 页面 JS；UI 偏好与画线在浏览器 localStorage；模拟交易状态由 `sim_trade.py` 写 JSON。 |
| `GFX-ARCH-PAGES` | 页面结构 | 首页、分析、详情、模拟 | `/`=home.html（搜索入口）；`/analysis`=index.html（收益全景）；`/detail`=detail.html（股池+K线+副图+筹码+涨停基因+画线）；`/simulator`=simulator.html（模拟训练，内部 iframe 嵌入 detail.html）。 |
| `GFX-ARCH-STACK` | 技术栈 | 技术栈 | Python 3 / FastAPI / Uvicorn / DuckDB / Pandas / PyArrow；前端 Lightweight Charts（K线）+ ECharts（分析/收益曲线），库在 `web/vendor/`，离线可用。 |

## 2. 目录与文件职责

| ID | 定位 | 关键词 | 职责 |
| --- | --- | --- | --- |
| `GFX-FILE-app` | `app.py` | 后端、路由、FastAPI | FastAPI 应用：静态路由、页面路由、全部 `/api/*`、DuckDB VIEW 与查询、数据更新触发与状态、增量指纹、数据源配置、uvicorn 入口（127.0.0.1:8765）。 |
| `GFX-FILE-simtrade` | `sim_trade.py` | 模拟交易、T+1、建档、下单 | 模拟交易领域逻辑：档案 CRUD、下单/卖出、T+1、费用、钻石、每日净值序列、条件股池；JSON 持久化在 `data/sim_trade/`。 |
| `GFX-FILE-builddata` | `build_data.py` | quantdb、构建、Parquet | 读 quantdb 日线/交易日历/股票清单/股本，生成 `daily_bw.parquet`、`daily_fw.parquet`、`stocks.parquet`、`daily_counts.parquet`、`day_hits.parquet`、`limitup_days.parquet`、`meta.json`。 |
| `GFX-FILE-buildlhb` | `build_lhb.py` | 龙虎榜、lhb | 扫描 `lhb_data/YYYY-MM-DD.json`，幂等重建 `data/lhb.parquet`。 |
| `GFX-FILE-buildmainline` | `build_mainline.py` | 总龙头、mainline | 扫描 `mainline_data/YYYY-MM.json` 的 `timeline`，幂等重建 `data/mainline.parquet` 与 `mainline_state.json`。 |
| `GFX-FILE-buildshapes` | `build_shapes.py` | 形态相似、sim | 预计算形态特征与相似股对（DuckDB+numpy），写 `shape_feats.parquet`、`shape_pairs.parquet`、`shape_meta.json`、`build_shapes.duckdb`。 |
| `GFX-FILE-verify` | `verify_round2.py`、`verify_round4.py`、`verify_round5.py`、`verify_round7.py`、`verify_round9.py`、`verify_round35.py`、`verify_round36.py`、`verify_round51.py`、`quick_check.py`、`verify_lit.py`、`diag_limitup.py` | 回归、校验 | 各轮回归/口径/接口检查脚本；`verify_round9.py`、`verify_round35.py`、`verify_round36.py` 依赖本地服务 8765；`verify_round35.py` 覆盖模拟交易 4 项修复（含临时档案买/清仓/重买生命周期），`verify_round36.py` 覆盖模拟交易下一日增量、设置即时生效、日期存档、B/S 标记与钻石判定；第37轮界面修复用浏览器实测（见 §9.2 `GFX-VERIFY-r37`）。 |
| `GFX-FILE-r5js` | `r5_browser_check.js`、`r5_browser_check2.js`、`r5_index_check.js` | 浏览器检查 | 历史浏览器临时校验脚本，不是运行入口。 |
| `GFX-FILE-home` | `web/home.html` | 首页、搜索 | 首页：搜索框（代码/名称归一化）、功能盒（高收益分析/模拟交易训练）、数据范围提示。 |
| `GFX-FILE-index` | `web/index.html` | 分析页、全景 | 高收益分析：5 段（2 年一段）折线/面积图，点击日期跳详情。 |
| `GFX-FILE-detail` | `web/detail.html` | 详情、K线、画线、副图、筹码 | 单页大文件：股池、K线、两个副图、筹码、涨停基因、画线层、均线设置、指标设置、与模拟模式协作。 |
| `GFX-FILE-simulator` | `web/simulator.html` | 模拟训练、看板、交易 | 开始页/建档弹窗/模拟看板（iframe 嵌 detail）、交易悬浮球与面板、后台收益看板。 |
| `GFX-FILE-theme-js` | `web/theme.js` | 主题、亮暗 | 全局主题：ThemeName 与 light/dark，读写 localStorage，派发 `gfx-themechange`；`GFXTheme` API。`apply()` 在亮态加 `light-mode`、暗态加 `dark-mode` 类（html/body 同步），供 CSS 覆盖层使用。 |
| `GFX-FILE-theme-css` | `web/theme.css` | 主题变量 | CSS 变量（`--page-bg`、`--panel`、`--txt`、`--dim`、`--line`、`--card` 等）与五套主题/亮暗样式；`.light-mode` 亮色覆盖层 + `:root[data-theme="pure"].dark-mode, :root[data-theme="silver"].dark-mode` 深色覆盖层（第44轮补，仅浅色原生主题切暗生效，accent 保留主题色）。 |
| `GFX-FILE-settings-js` | `web/settings.js` | 全局设置、悬浮按钮 | 设置弹窗与悬浮 ⚙ 按钮：股池默认展示、龙虎榜/信息框开关、K线颜色、数据源与增量更新、主题/亮暗、关于；`GSettings` API；按钮可拖动并持久化位置。 |
| `GFX-FILE-settings-css` | `web/settings.css` | 设置样式 | 悬浮按钮/设置弹窗样式；按钮 fixed 定位、`touch-action:none` 等。 |
| `GFX-FILE-caliber` | `docs/CALIBER.md` | 口径说明 | 数据口径与交互规则说明（与 README 口径一致；如与代码冲突以代码为准并标注）。 |
| `GFX-FILE-readme` | `README.md` | 项目说明、轮次 | 项目介绍、目录、口径、运行方式、交互说明、各轮变更记录。 |
| `GFX-FILE-data` | `data/` | 数据目录 | Parquet、JSON 元数据/状态、源配置、模拟交易档案、构建用 duckdb；`build.duckdb` 约 34.8GB，非服务运行时必需（服务用 parquet）。 |
| `GFX-FILE-docs` | `docs/` | 文档 | `CALIBER.md`、本索引、会话条例。 |
| `GFX-FILE-artifacts` | `artifacts/` | 截图 | 历史验收截图（`.png`）。 |
| `GFX-FILE-logs` | `logs/` | 日志/截图 | 历史运行日志与截图。 |
| `GFX-FILE-vendor` | `web/vendor/` | 本地库 | `echarts.min.js`、`lightweight-charts.min.js`。 |

## 3. 数据源、文件与口径

### 3.1 外部数据源与路径配置

| ID | 数据源 | 默认路径 | 说明 |
| --- | --- | --- | --- |
| `GFX-SRC-quantdb` | quantdb | `D:\Users\KFish\Documents\Data\quantdb` | 日线（后复权/前复权/未复权）、交易日历、股票清单、股本。环境变量 `GFX_SRC_QUANTDB` 可覆盖 `build_data.py` 读入路径。 |
| `GFX-SRC-lhb` | 龙虎榜 | `..\lhb-scraper\lhb_data` | 按日 JSON；环境变量 `GFX_SRC_LHB` 可覆盖 `build_lhb.py` 路径。 |
| `GFX-SRC-mainline` | 总龙头 | `..\mainline-scraper\mainline_data` | 按月 JSON；环境变量 `GFX_SRC_MAINLINE` 可覆盖 `build_mainline.py` 路径。 |
| `GFX-SRC-config` | 源配置 | `data/source_paths.json` | 三个数据源各有 `current`/`options`；`app.py::load_sources/save_sources/source_path` 读写；设置页可切换路径。 |
| `GFX-SRC-python` | Python 解释器 | `D:\Softwares\miniconda3\envs\stock\python.exe` | `app.py::python_exe` 读取 `STOCK_PYTHON` 环境变量，缺省用 conda stock 解释器；构建页与手动命令均用此环境。 |
| `GFX-SRC-state` | 增量指纹 | `data/quantdb_state.json`、`data/lhb_state.json`、`data/mainline_state.json` | 记录文件指纹/构建时间，供“有增量才更新”短路。 |

### 3.2 构建脚本与产物

| ID | 入口 | 输入 | 输出 | 关键点 |
| --- | --- | --- | --- | --- |
| `GFX-BUILD-data` | `build_data.py::main` | quantdb 后复权/前复权/未复权日线、交易日历、`instrument_list.parquet`、`capital/*.parquet`；`data/lhb.parquet`、`data/stock_name_fallback.json`（名称回填） | `daily_bw.parquet`、`daily_fw.parquet`、`stocks.parquet`、`daily_counts.parquet`、`day_hits.parquet`、`limitup_days.parquet`、`meta.json`、`build.duckdb` | 全量重建；先建 `stocks`（主板前缀、名称回填、自由股本补齐），再算均线/涨停/未来高点/换手/排名/zone；写 meta 口径文本。 |
| `GFX-BUILD-lhb` | `build_lhb.py::build` | `lhb_data/????-??-??.json` | `data/lhb.parquet` | 解析日 JSON 的 `code/name/chg/net/buy/sell/turn/reason/span/seats`；席位补 `yz_name`；坏文件计数；临时文件原子替换。 |
| `GFX-BUILD-mainline` | `build_mainline.py::build` | `mainline_data/????-??.json` 的 `timeline` | `data/mainline.parquet`、`mainline_state.json` | 只取 timeline（date/emotion/temperature/overall_leader）；不接 matrix；`overall_leader.code` 通常为空，靠 `leader_name` 匹配。 |
| `GFX-BUILD-shapes` | `build_shapes.py::main` | `daily_bw.parquet`、`day_hits.parquet` | `shape_feats.parquet`、`shape_pairs.parquet`、`shape_meta.json`、`build_shapes.duckdb` | 特征 short=mean(pct5/10/20/30/60)、atr14=14日TR均值/close×100、mid=pct120、long=pct250；按全样本 std 标准化；sim≥0.80，每源每日 top50；`sim=exp(-0.5Σ((a-b)/scale)²)`。 |
| `GFX-BUILD-verify` | `verify_*.py` | 本地 `http://127.0.0.1:8765` | 终端输出 PASS/FAIL | 改接口/页面/口径后按对应轮运行；`verify_round9.py` 检查页面 token、`/api/day_hits`、`/api/stock`、`/health`；`verify_round35.py` 检查模拟交易 4 项修复与持仓股池 30 日保留生命周期。 |

### 3.3 Parquet 字段（当前实际 schema）

| ID | 文件 | 字段（类型） | 说明/口径 |
| --- | --- | --- | --- |
| `GFX-DATA-daily_bw` | `data/daily_bw.parquet` | `symbol VARCHAR, dt DATE, open/high/low/close/volume/amount DOUBLE, ma5/ma10/ma20/ma30/ma60/ma120/ma250 DOUBLE, fhsl DOUBLE, fhsl_ma5 DOUBLE, rank_n INTEGER, rank_total BIGINT, max20_gt50 BOOLEAN, cover BOOLEAN, zone INTEGER, pos BIGINT` | 研究主表（后复权）。`pos` 为全局交易日序号；`zone` 2/1/0；`cover`=亮区。 |
| `GFX-DATA-daily_fw` | `data/daily_fw.parquet` | `symbol, dt, open/high/low/close/volume/amount, ma5..ma250` | 前复权日线，仅用于 K 线复权切换展示；`pct` 仍取后复权。 |
| `GFX-DATA-stocks` | `data/stocks.parquet` | `symbol VARCHAR, name VARCHAR, list_date VARCHAR, free_shares BIGINT, is_st VARCHAR, is_delisted VARCHAR` | 主板股票清单（含 ST/退市股）；名称缺失时用龙虎榜名称回填，再回退 `stock_name_fallback.json`，最后回退代码。 |
| `GFX-DATA-daily_counts` | `data/daily_counts.parquet` | `dt DATE, cnt BIGINT` | 各交易日股票池命中数量（分析图/日期导航用）。 |
| `GFX-DATA-day_hits` | `data/day_hits.parquet` | `dt DATE, symbol VARCHAR` | 各交易日满足 `max20_gt50` 的股票池。 |
| `GFX-DATA-limitup` | `data/limitup_days.parquet` | `symbol VARCHAR, dt DATE, is_limitup BOOLEAN` | 未复权日线自算涨停标记。 |
| `GFX-DATA-lhb` | `data/lhb.parquet` | `day DATE, code VARCHAR, name VARCHAR, chg DOUBLE, net DOUBLE, buy DOUBLE, sell DOUBLE, turn DOUBLE, reason VARCHAR, span INTEGER, buy_seats VARCHAR, sell_seats VARCHAR` | 龙虎榜日数据；`code` 为 6 位；席位 JSON 对象含 `n/b/s/yz/g/yz_name` 等字段。 |
| `GFX-DATA-mainline` | `data/mainline.parquet` | `day DATE, month VARCHAR, emotion VARCHAR, temperature INTEGER, leader_name VARCHAR, leader_code VARCHAR, leader_raw VARCHAR, leader_boards INTEGER` | 总龙头/情绪温度；`leader_code` 源数据常为 NULL；展示时按名称匹配股票。 |
| `GFX-DATA-shape_feats` | `data/shape_feats.parquet` | `symbol VARCHAR, dt VARCHAR, short DOUBLE, atr14 DOUBLE, mid DOUBLE, long DOUBLE` | 形态特征；`dt` 为字符串 `YYYY-MM-DD`。 |
| `GFX-DATA-shape_pairs` | `data/shape_pairs.parquet` | `dt VARCHAR, symbol VARCHAR, other VARCHAR, dist DOUBLE, sim DOUBLE` | 相似股对（sim≥0.80）。 |

### 3.4 JSON 元数据/状态

| ID | 文件 | 关键内容 |
| --- | --- | --- |
| `GFX-JSON-meta` | `data/meta.json` | 当前实际值：`rows_bw=7769843`、`stocks=3402`、`days=2672`、`hit_days=2643`、`hit_pairs=133108`、`date_min=2016-01-04`、`date_max=2026-12-18`；`caliber` 文本描述。`/api/meta` 会附加 `ma_list` 与 `shape_meta`。 |
| `GFX-JSON-shape` | `data/shape_meta.json` | `sim_threshold=0.8`、`top_n=50`、`scale`（short/atr14/mid/long 当前值约 11.2724/1.6760/32.7129/50.3744）、`definition` 文本。 |
| `GFX-JSON-lhb-state` | `data/lhb_state.json` | 龙虎榜增量指纹/构建时间。 |
| `GFX-JSON-ml-state` | `data/mainline_state.json` | 总龙头最后月份文件指纹/构建时间/文件列表。 |
| `GFX-JSON-qdb-state` | `data/quantdb_state.json` | quantdb 构建时分区文件数/最大 mtime/总字节/构建时间。 |
| `GFX-JSON-sources` | `data/source_paths.json` | 三数据源 current/options（见 3.1）。 |
| `GFX-JSON-namefallback` | `data/stock_name_fallback.json` | 少量已退市股票名称回退表（构建 `stocks.parquet` 时使用）。 |

### 3.5 数据口径与展示规则

| ID | 口径项 | 规则（实现/关键词） |
| --- | --- | --- |
| `GFX-CAL-universe` | 股票范围 | 仅主板（代码前缀 `000/001/002/003/600/601/603/605`），保留 ST 与退市股；退市后无行情自然不参与排名。`build_data.py` 的 `MAIN_PREFIX`。 |
| `GFX-CAL-price` | 价格/复权 | 研究/展示默认后复权；前复权仅用于 K 线切换；`pct` 无论显示复权与否都按后复权收盘价计算。`app.py::api_stock`。 |
| `GFX-CAL-ma` | 均线 | 5/10/20/30/60/120/250 日；前后复权各自按各自收盘价算；日/周/月默认勾选不同；配置存 localStorage `gfx_ma_cfg_v1`。`build_data.py`、`web/detail.html`。 |
| `GFX-CAL-max20` | max20_gt50 | `max(high[t+1..t+20])/close[t]-1 > 50%`，窗口不含当日，且必须有满 20 个未来交易日；`build_data.py` 用 `lead(high,1..20)`。 |
| `GFX-CAL-fhsl` | 自由换手率 | `volume / 自由流通股本(FreeLtgb) × 100`；快照缺 libre shares 的退市股用 `capital.free_float_shares` 最新值补齐；缺失时前端以空白点占位，不伪造 0。`build_data.py`、`app.py::api_stock`。 |
| `GFX-CAL-rank` | 排名分位 | 当日主板有效样本（上市满 5 日且 5 日均换手率有效）按 5 日均自由换手率降序；`rank_n`/`rank_total`；前端展示分位 `100×(1-(N-1)/Total)`。 |
| `GFX-CAL-zone` | 亮暗分区 zone | 命中日按交易日间隔≤10 合并成段；段内覆盖命中日 `zone=2`（亮，cover=true）；段首至该段最高 high 首次出现日为 `zone=1`（中亮）；其余 `zone=0`（暗）；周/月取组内最高级（2>1>0）。`build_data.py`、`app.py::api_stock`。 |
| `GFX-CAL-limitup` | 涨停基因 | 未复权日线自算：主板统一 10%，`close >= round(前收×1.098,2)-0.01` 且成交量>0；ST 历史状态不可得也按 10%。窗口为自然日含当日：1/3/6 月=30/90/180 天，1/2/3 年=365/730/1095 天。`build_data.py`、`app.py::api_limitup/api_limitups`。 |
| `GFX-CAL-wm` | 周/月线 | 由后复权日线按自然周/自然月聚合；K 线 time 用组内最后交易日；zone 取组内最高级；成交量求和；均线取组内最后交易日值。`app.py::api_stock`。 |
| `GFX-CAL-readout` | 读数/十字线 | 主图均线、两副图读数跟随鼠标十字光标日期；离开回退到最后有效日期；两条十字线以鼠标位置为中心（竖线对应日期、横线对应鼠标价格），虚线。`web/detail.html::Panel`。 |
| `GFX-CAL-window` | 详情默认窗口 | 日线 D 前 800、后 200；周/月 D 前 120、后 40；切股/切周期/切复权重新定位；缩放/拖动可改可视区。`web/detail.html::loadStock`。 |
| `GFX-CAL-chips` | 筹码分布 | 界面2右侧独立列：N=600 档价格微分成 J 型三角分布 + 自由换手率衰减（`keep=1-turn`），当日 close 以下红色获利筹码、蓝底轨道、黄色 50% 线、青/紫 70%/90% 区间线；随鼠标日期刷新；独立列不覆盖 K 线价格坐标。`web/detail.html::computeChips/drawChips`。 |
| `GFX-CAL-pool` | 股票池排序 | `/api/day_hits` 按当日 `fhsl` 降序（NULL 最后），同值按 symbol；龙虎榜/游资/强势筛选见 `sim_trade.py::filter_pool`；`mode=holdings`（持仓股）只含当前持仓（白）+ 清仓后灰色保留股，不随择股池变化；持仓股模式自带 `pinLeader=false`，禁止总龙头置顶补票。 |
| `GFX-CAL-sim-exec` | 模拟撮合 | 1 手=100 股；服务端用当日收盘价覆盖前端价；可同时持有多只股票（`positions` 字典按 symbol 独立记录成本/数量/浮盈，兼容旧 `position`）；买入费用=`成交额*COMMISSION_RATE(0.0001)+成交额*stamp_rate`；卖出同费率并可含用户设定印花税；T+1：当日买入的股票当日不可卖（`today_buys[symbol]` 锁定，按股独立）；卖出实现盈亏=成交额-费用-成本基数。`sim_trade.py::place_order`。 |
| `GFX-CAL-sim-cleared` | 清仓保留 | 清仓（`pos["quantity"] == 0`）写入 `state.cleared[symbol] = {symbol,name,cleared_date}`；持仓股池显示带 `cleared:true` 的灰色项（`.item.cleared`），保留 `CLEARED_KEEP_DAYS=30` 自然日（含清仓当日，`0 <= (锚点日期-清仓日).days <= 30`），第 31 日从池内消失；重新买回同一股票买入时 `cleared.pop(symbol)` 移除灰色，下次清仓重新起算 30 日。`sim_trade.py::place_order/filter_pool`。 |
| `GFX-CAL-sim-diamond` | 钻石 | 每只股票收益=累计已实现盈利 + 当前持仓浮盈（`quantity*(mark-cost)`，mark 取传入价/持仓 last_price/cost）；按 `int(profit / buy_cost // 0.5)` 计，单股累计收益每 50% 得 1 枚；每只股票的 `stock_stats[symbol].diamond_units` 只增不减，股价回落不收回已得钻石；`profile_snapshot`/`advance_date`/`place_order` 均按当前持仓价重算。`sim_trade.py::_recalc_diamonds/profile_snapshot/advance_date/place_order`。 |
| `GFX-CAL-sim-series` | 每日净值 | 从 start_date 到 last_date，逐日先应用当日交易再按收盘价估值；输出 profit、profit_pct、position_pct、持仓/买/卖/首次买入标记。`sim_trade.py::daily_series`。 |
| `GFX-CAL-sim-nextday` | 模拟下一日 | `Sim.nextDay` 先用 `/api/sim/advance` 存档新日期：`holdings` 股池走 iframe `simAdvanceDate(next)`，在已缓存的 `simFull` 完整 K 线上只增量揭示到下一交易日（不重取 `/api/stock`、不重拉 `/api/sim/pool`、不整页刷新），`simReveal` 保持原可视区左边界（第一根 K 线不裁掉）并把右边界扩到 `n-1`，使新增一根 K 线直接可见于最右侧；其它股池走 `simSetDate(next)` + `applyFilter(mode)` 按新日期刷新股池；两者随后都刷新账户快照与交易面板。 |
| `GFX-CAL-name` | 名称回填 | `stocks.parquet` 名称优先 `instrument_list`，缺失时用 `lhb.parquet` 最新名称和 `stock_name_fallback.json` 回填；仍缺则保留代码。`build_data.py`。 |

### 3.6 已知数据缺口 / 待确认

| ID | 内容 | 影响/备注 |
| --- | --- | --- |
| `GFX-GAP-free-shares` | 少数已退市且不在 `capital` 快照的股票缺自由流通股本（如 002336、600225 在 2022-12-02 的 `fhsl` 为 NULL）。 | 这些股票在页面显示 K 线/名称，但换手率副图无柱；不伪造数据。 |
| `GFX-GAP-mainline-code` | `mainline.parquet` 的 `leader_code` 常为 NULL（源数据如此）。 | 页面用 `leader_name` 与股票池名称匹配置顶/标注。 |
| `GFX-GAP-readme-old` | README/CALIBER 中部分旧表述与当前代码不完全同步（如筹码曾写 200 bin，现代码 N=600；旧轮次的模块数）。 | 以代码与当前轮次记录为准；维护时同步更新文档。 |
| `GFX-GAP-sim-data` | `data/sim_trade/` 当前有 2 个开发测试档案。 | 生产交付前可按需删除；不影响接口逻辑。 |
| `GFX-GAP-ai-config` | 第42轮左下设置已支持 OpenAI 兼容配置（提供商/基础 URL/API 密钥/实时模型下拉），配置存浏览器 localStorage + 进程内存；但 xdpool 网关（`http://127.0.0.1:8383/v1`）实测时未启动，模型列表无法获取、模型未选定。 | 未选模型时 `/api/ai/config` 返回 `configured=false`，条件选股仍返回 503 `AI_NOT_CONFIGURED`，不伪造默认条件或假结果。需用户启动 xdpool 网关并在设置中「获取模型」选定后，才能启用自然语言选股。 |
| `GFX-GAP-filter-rules` | `docs/FILTER.md` 已知筛选规则缺口：龙虎榜游资席位字段未纳入白名单、仅支持扁平 AND/OR。 | 复杂嵌套/游资条件需先扩文档与后端白名单；AI 输出不得直出 SQL。 |
| `GFX-GAP-lines` | 本索引不写固定行号，只用路径+符号定位。 | 行号会漂移；需要精确行时用符号搜索。 |

## 4. 后端 `app.py`：接口与函数

### 4.1 公共/工具函数

| ID | 定位 | 参数/返回 | 用途 |
| --- | --- | --- | --- |
| `GFX-FN-con` | `app.py::con()` | 返回 `duckdb.DuckDBPyConnection` | 惰性创建内存 DuckDB，注册所有 parquet VIEW（lhb/mainline 存在时才建）。 |
| `GFX-FN-rows` | `app.py::rows(sql, params)` | SQL→`list[dict]` | 加 `DB_LOCK` 串行查询。 |
| `GFX-FN-scalar` | `app.py::scalar(sql, params)` | SQL→标量/None | 加锁取首行首列。 |
| `GFX-FN-check` | `app.py::check_ready()` | 无；缺 `daily_bw.parquet` 抛 503 | 数据未构建时拒绝业务接口。 |
| `GFX-FN-sources` | `app.py::load_sources/save_sources/source_path` | 配置读写 | 三个数据源路径配置（`source_paths.json`）。 |
| `GFX-FN-python` | `app.py::python_exe()` | 返回解释器路径 | 读 `STOCK_PYTHON`，默认 conda stock Python。 |
| `GFX-FN-search` | `app.py::normalize_search/find_stock/stock_catalog` | 归一化/查找/缓存 | 首页搜索与代码查询；NFKC、去符号、大写；精确命中优先，再前缀。 |
| `GFX-FN-scans` | `app.py::quantdb_scan/quantdb_has_increment/lhb_scan/lhb_has_increment/mainline_scan/mainline_has_increment` | 指纹 dict/bool | 三个数据源的增量判断。 |
| `GFX-FN-buildrefresh` | `app.py::api_build_refresh` | POST，无 body | quantdb 增量更新：无增量直接返回 `skipped`；有增量后跑 `build_data.py`，写状态/指纹。 |
| `GFX-FN-lhbrefresh` | `app.py::api_lhb_refresh` | POST | 跑 `build_lhb.py`，更新 `lhb_state.json`。 |
| `GFX-FN-mlrefresh` | `app.py::api_mainline_refresh` | POST | 跑 `build_mainline.py`，更新 `mainline_state.json`。 |

### 4.2 页面路由

| ID | 方法与路径 | Handler | 返回 |
| --- | --- | --- | --- |
| `GFX-PAGE-HOME` | `GET /` | `index()` | `web/home.html` |
| `GFX-PAGE-ANALYSIS` | `GET /analysis` | `analysis()` | `web/index.html` |
| `GFX-PAGE-DETAIL` | `GET /detail` | `detail()` | `web/detail.html` |
| `GFX-PAGE-SIM` | `GET /simulator` | `simulator()` | `web/simulator.html`（内部 iframe 再请求 `/detail?dt=...&_sim=...`） |

### 4.3 股票/数据接口

| ID | 方法与路径 | 入参 | 返回/说明 |
| --- | --- | --- | --- |
| `GFX-API-STOCKS` | `GET /api/stocks` | 无 | 全股票目录（symbol/name/symbol6/latest）。 |
| `GFX-API-STOCK-INFO` | `GET /api/stock-info` | `symbol` | 单股名称/最新交易日。 |
| `GFX-API-SEARCH` | `GET /api/search` | `q` | `{query, normalized, exact, matches}`；代码前缀/名称包含，最多 30。 |
| `GFX-API-META` | `GET /api/meta` | 无 | `meta.json` + `ma_list` + `shape_meta`。 |
| `GFX-API-COUNTS` | `GET /api/counts` | 无 | `[{dt, cnt}]`（按日期升序）。 |
| `GFX-API-DAY-HITS` | `GET /api/day_hits` | `dt` | `[{symbol,name,fhsl}]`，按 fhsl 降序、NULL 最后。 |
| `GFX-API-SIMILAR` | `GET /api/similar` | `dt, symbol` | 相似股池 `[{symbol,name,sim,dist,fhsl}]`；缺 `shape_pairs` 返回 503。 |
| `GFX-API-STOCK` | `GET /api/stock` | `symbol, anchor, adj=backward|forward, period=day|week|month` | `{symbol,anchor,anchor_pos,name,period,adj,ma_list,bars,secondary,indicator,meta}`；bars 字段：time/open/high/low/close/volume/lit/zone/hit/pct/maN；secondary：time/fhsl/fhsl_ma5/rank_n/rank_total；周/月 bars 还有 group/days。第51轮：周/月 secondary 的 fhsl=当周/月全部日换手率之和、rank_n/rank_total=该聚合值在同期全市场横截面中的排名/样本数（`_period_sec_ranks()` 缓存，口径同日线但按周期分组），不再沿用日线末根或组内均值；`fhsl_ma5` 在第53轮改为按时间顺序取当前及前4个周期的聚合 fhsl 均值（5周/5月，不足5根沿用窗口均值），日线仍是 `daily_bw_view.fhsl_ma5`；fhsl 恒取 `daily_bw_view`（`daily_fw` 无 fhsl 列），前后复权下副图数值一致。 |
| `GFX-API-LIMITUPS` | `GET /api/limitups` | `symbol, dt` | `{symbol,dt,counts:{1m,3m,6m,1y,2y,3y}}`（自然日窗口）。 |
| `GFX-API-LIMITUP` | `GET /api/limitup` | `symbol, dt` | `{symbol,dt,m1,m3,m6,y1,y2,y3}`（另一个键名风格的涨停计数，detail 侧栏使用）。 |
| `GFX-API-HEALTH` | `GET /health` | 无 | `{ok:true, data_ready:bool}`。 |

### 4.4 模拟交易 API

| ID | 方法与路径 | Handler / 说明 |
| --- | --- | --- |
| `GFX-API-SIM-PROFILES` | `GET /api/sim/profiles` | `sim_trade.list_profiles()`；列表含 asset/return_pct/diamonds/last_date。 |
| `GFX-API-SIM-CREATE` | `POST /api/sim/profile` | `sim_trade.create_profile(name, initial_cash, stamp_rate, start_date)`；body 同名字段；返回档案元数据。 |
| `GFX-API-SIM-DELETE` | `DELETE /api/sim/profile/{pid}` | `sim_trade.delete_profile`。 |
| `GFX-API-SIM-GET` | `GET /api/sim/profile/{pid}?dt=` | `sim_trade.profile_snapshot(pid, dt)`；含持仓视图/现金/资产/交易。 |
| `GFX-API-SIM-ORDER` | `POST /api/sim/order` | `sim_trade.place_order(pid, dt, side, symbol, name, quantity, price)`；返回成交记录。 |
| `GFX-API-SIM-NEXT` | `GET /api/sim/next-date?dt=` | `sim_trade.next_trade_date(dt)` → `{next}`。 |
| `GFX-API-SIM-ADVANCE` | `POST /api/sim/advance` | `sim_trade.advance_date(pid, dt)`；推进日期并自动写 `last_date`、解锁 T+1、按新日收盘价更新持仓估值与钻石，返回 `{ok,date,diamonds}`。 |
| `GFX-API-SIM-DAILY` | `GET /api/sim/daily/{pid}` | `sim_trade.daily_series(pid)`；后台收益看板数据。 |
| `GFX-API-SIM-PRICE` | `GET /api/sim/price?symbol=&dt=` | `sim_trade.close_price(symbol, dt)` 的前复权收盘价（与 K线 adj 显示模式无关）；第46轮新增，供交易窗显示/下单价与后台估值统一取前复权口径。 |
| `GFX-API-TRADE-DATES` | `GET /api/trade_dates` | `app.py` 第50轮新增：从 `daily_bw_view` 返回全历史交易日字符串数组（2663 条、末日 2026-12-18），供 K 线翻页日历；与 `/api/counts`（仅命中日、11-20 截断）区分。`sim_trade.py::trading_dates()` 同步改读 `daily_bw_view`，消除模拟推进在 11-20 截断。 |
| `GFX-KLINE-PERIOD-MA` | `app.py::api_stock` 周/月分支 | 第50轮：周/月线均线改为按聚合后 K 线的收盘序列滚动均值计算（MA_LIST 5/10/20/30/60/120/250），不再抄日线末根的 ma 值；口径与日线 `build_data.py::avg(c) OVER ROWS BETWEEN n-1 PRECEDING` 一致，起始不足 n 根取已有根均值、无 null；前后复权两口径均正确，不改 K 线 OHLC 聚合与数据口径。 |
| `GFX-UI-LHB-WINDOW` | `web/detail.html::toggleLhbWin/bindGlobal` | 第50轮：龙虎榜从贴 K 线的 `.lhb-box` fixed 定位改为全局独立浮窗 `#lhb-win`（fixed left120/top72/700×360，标题栏 `#lhb-win-head` pointerdown/move/up 拖动、右下 `#lhb-win-resize` 把手缩放，min 240×140 且 clamp 到视口）；controls 中「两股对比」左侧新增 `#lhb-toggle` 开关，`toggleLhbWin()` 开时按 `lastHoverT||lastHoverTime||D||rightEdgeTime()` 渲染、关时清内容；hover 只更新浮窗内容不再自动弹窗、鼠标移出不再清空（持久窗口）；窗口 1/2 两栏内容与显示开关不变，不影响简称点击与股池联动。 |
| `GFX-UI-MA-READOUT-COLOR` | `web/detail.html::renderReadout` | 第47轮：左上角当日信息框的 MA5/10/20/30/60/120/250 名称与数值统一用主图均线颜色常量 `MA_COLOR[n]`（line 412，唯一配置源，主图 `addLineSeries` 亦用它）内联着色，信息框不再写死颜色、不改主图颜色；实测两页多股颜色逐一与 `maSeries[n].options().color` 一致。 |
| `GFX-SET-POOL-WIDTH` | `web/settings.js::getPoolWidths/savePoolWidth/getPoolWidth` + `web/detail.html::measurePoolWidth` | 第47轮：悬浮设置模块③为四种股票池展示模式（both/name/code/collapsed）各加默认宽度输入（84–600px，留空=自动测量），持久化 `gfx_pool_widths_v1`（`{both,name,code,collapsed}` 每模式独立、互不串扰）；`emit()` 带 `poolWidths`，relay 进 iframe；`measurePoolWidth(mode)` 优先读 GSettings 该模式配置值、否则按内容自动测量；设置变更清 `poolUserWidth` 拖动覆盖让新默认立即生效；刷新/展台 iframe 均保持。 |
| `GFX-UI-KLINE-TODAY-MARKER` | `web/detail.html::Panel.refreshLhbMarkers` | 第49轮：所有 K 线界面（详情主页/两股对比右栏/展台 `#sc-frame` iframe/模拟看板 `#board-frame` iframe，全部复用 detail.html 的 `Panel`）在当前日期 D 对应 K 线上方标注「今」字——在 `refreshLhbMarkers()` 内统一注入 `{time:D, position:'aboveBar', shape:'circle', color:'#00e5ff', size:1, text:'今'}`，仅当本面板 bars 含 D 时标注（停牌/无数据不错位），走 `withToday()` 同时覆盖早退分支与龙虎榜主分支；setMarkers 全量替换故旧日期的「今」字随下次刷新自动移除，不残留/不重复。D 随三条下一日路径（普通页 `gotoDate` 整页重载 / 模拟 `simAdvanceDate` 增量揭示 / 展台 iframe 重载）更新，且在刷新前先 `simSetDate` 更新 D，故「今」字随下一日同步移动。不改 K 线计算口径/股池筛选排序选择/K线数量设置。 |
| `GFX-UI-POOL-COLLAPSED-OCHL` | `web/detail.html::applyPoolMode/renderReadout` | 第48轮：① 股池展示方式「完全收起」(collapsed) 时 CSS `.pool.collapsed{display:none}` 整栏不渲染、不占位、无残影，该模式宽度设置不适用（`applyPoolMode` 在 collapsed 清空 `style.width/minWidth`，其余模式宽度配置照旧）；② 左上角当日信息框增 OCHL（`<br>O 开 C 收 H 高 L 低`，按 O→C→H→L 顺序，前置 `f()` 两位小数），随当前股票/日期经 `renderReadout` 同步更新。 |
| `GFX-UI-SIM-HOME-TRADELOG` | `web/simulator.html::renderProfiles/renderTradePanel/nextDay` | 第48轮：① 模拟训练首页游戏化（多层 radial/网格背景 + 光斑 + hero 卡片），开始档案/读取档案/设置三按钮纵向排列、默认同色无特殊底色、仅 hover 按钮显高亮，读取档案卡片显示「当前档案日期」(`p.last_date`)；② 交易记录按当前股票 `t.symbol===c.symbol` 过滤并以表格展示（表头 操作/日期/股票简称/交易量/交易价格/交易费用），切股同步过滤；③ 自选股 nextDay 与持仓股同走 `simAdvanceDate` 增量快分支，不再整段重取当日股池，消除卡顿。 |
| `GFX-SET-KLINE-COUNT` | `web/settings.js::getKlineCount` + `web/detail.html::klineWindow/reapplyKlineWindow` | 第48轮：左下设置模块新增「默认显示K线数量」下拉，严格 120/360/540/720/960 五档，持久化 `gfx_kline_count_v1`；未设置时 selectedIndex=-1、沿用原口径（日线 before=800/after=200，其它 120/40）；设置后 `klineCount` 生效（total=档位，80% 左 20% 右），`reapplyKlineWindow()` 即时重设可视窗口、不重取数据不改口径，`emit()` 带 `klineCount` relay 进 iframe。 |
| `GFX-SET-KLINE-ADJ` | `web/settings.js::getKlineAdj` + `web/detail.html::defKlineAdj` | 第51轮：K线数量下方新增「默认 K 线复权」下拉，严格 forward/backward 两档，持久化 `gfx_kline_adj_v1`；未设置时 selectedIndex=-1、沿用页面现有默认（后复权）；设置后首屏 `#adj` value 应用该档，`emit()` 带 `klineAdj` relay 进 iframe（showcase/simulator 已转发），详情页 `gfx-settingschange` 即时更新下拉并重载各面板（改主图 OHLC 显示、不动副图换手率/分位口径）。 |
| `GFX-API-SIM-POOL` | `GET /api/sim/pool?dt=&mode=&profile_id=` | `sim_trade.filter_pool(dt, mode, profile_id)`；mode=`all|lhb|yz|limitup|holdings|watchlist`；第42轮新增 `all`（当日全部主板股票，fhsl 降序）与 `yz` 按 `net` 净买入额降序（NULL 最后、稳定排序），其余池排序口径不变；`holdings` 需传 `profile_id`。 |
| `GFX-API-SIM-FILTER-PLAN` | `POST /api/sim/filter/plan` | `{query,dt}`；AI 未配置返回 503 `AI_NOT_CONFIGURED` + missing 键名；配置后调用 AI 生成只读 JSON 计划（`docs/FILTER.md` schema/白名单）。 |
| `GFX-API-SIM-FILTER-RUN` | `POST /api/sim/filter/run` | `{plan,dt}`；`filter_engine.validate_plan` 二次校验后 `build_query` 生成参数化 SELECT（禁写操作），返回 `{count,rows}`（`symbol,name,fhsl`）。 |
| `GFX-API-WATCHLIST-POOL` | `GET /api/watchlist/pool?dt=&symbols=` | 只读查询自选股 `{symbol,name,fhsl}`，symbols 为逗号分隔代码正则校验、最多 200；不写档案、不改 day_hits/持仓口径。 |
| `GFX-API-AI-CONFIG` | `GET/POST /api/ai/config` | 左下设置 OpenAI 兼容配置（provider/baseUrl/apiKey/model）：GET 返回公开投影 `{provider,baseUrl,model,configured,apiKeySet}`，**密钥绝不下发**；POST 保存到进程内存（不落文件）。SSRF 防护：仅 http(s)、http 仅回环、禁 userinfo/查询串。 |
| `GFX-API-AI-MODELS` | `POST /api/ai/models` | 用配置里的 baseUrl+apiKey 实时请求 OpenAI 兼容 `/models`，返回 `data[].id` 去重模型列表；无默认/虚构模型；网关未启动返回 503、不回显密钥。 |
| `GFX-ROUTE-SHOWCASE` | `GET /showcase` | A股主板展台：iframe 复用 detail 版面（顶部/K线/筹码/涨停基因一致，带 `embed=showcase`），注入只读股池按钮条（全部/自选股/当日龙虎榜/当日游资榜/条件选股），无模拟账户 UI；展台态返回链接文案/目标为「← 返回首页」→ `/`（`target=_top` 跳出 iframe），日期切换保留 `embed=showcase` 且由外壳按当前模式刷新股池；展台跳过 detail 默认 `/api/day_hits` 加载以避免覆盖，两股对比右栏相似股池复用 detail 的 `/api/similar` 实现并在股池切换时联动刷新。第44轮：外壳监听父 window 的 `gfx-themechange`/`gfx-settingschange` 并 relay 到 iframe（主题/亮暗/股池展示/K线颜色/信息框即时生效）。第45轮：展台注入股池前先 `await leftPanel.loadLhbDay()`（展台态跳过 detail 默认 loadPool，否则 lhbDayCodes 为空），使当日上榜股票简称右侧显示带圈龙字（复用 detail 既有 `.lhb-badge` 判断 `showLhb && lhbDayCodes`），仅当日上榜显示、其他界面不变。 |
| `GFX-API-SIM-ERR` | 异常映射（`_sim_error`） | ValueError→400、KeyError→404、RuntimeError→409（FastAPI `HTTPException` JSON detail）。 |

### 4.5 数据更新/源/龙虎榜/总龙头接口

| ID | 方法与路径 | 说明 |
| --- | --- | --- |
| `GFX-API-BUILD-STATUS` | `GET /api/build/status` | quantdb 构建状态（running/last_ok/last_error/log/built/has_increment）。 |
| `GFX-API-BUILD-REFRESH` | `POST /api/build/refresh` | 增量/触发构建；无增量短路。 |
| `GFX-API-SOURCES-GET` | `GET /api/sources` | 读取三源 current/options。 |
| `GFX-API-SOURCES-SET` | `POST /api/sources` | 设置某源 current（写 `source_paths.json`）。 |
| `GFX-API-LHB-META` | `GET /api/lhb/meta` | 龙虎榜构建元信息（行数/日期范围/增量）。 |
| `GFX-API-LHB-REFRESH` | `POST /api/lhb/refresh` | 触发 `build_lhb.py`（有增量才跑）。 |
| `GFX-API-LHB-STATUS` | `GET /api/lhb/status` | 龙虎榜构建状态。 |
| `GFX-API-LHB-DAY` | `GET /api/lhb/day?dt=` | 当日龙虎榜列表。 |
| `GFX-API-LHB-DAYS` | `GET /api/lhb/days?symbol=` | 某股票上榜日期列表。 |
| `GFX-API-LHB-STOCK` | `GET /api/lhb/stock?symbol=&dt=` | 某股票某日龙虎榜明细/席位。 |
| `GFX-API-ML-META` | `GET /api/mainline/meta` | 总龙头元信息。 |
| `GFX-API-ML-REFRESH` | `POST /api/mainline/refresh` | 触发 `build_mainline.py`。 |
| `GFX-API-ML-STATUS` | `GET /api/mainline/status` | 总龙头构建状态。 |
| `GFX-API-ML-DAY` | `GET /api/mainline/day?dt=` | 当日情绪/温度/总龙头（按名称匹配 `leader_symbol`）。 |

## 5. 模拟交易模块 `sim_trade.py`

### 5.1 存储与状态结构

| ID | 文件/对象 | 字段 | 说明 |
| --- | --- | --- | --- |
| `GFX-SIM-INDEX` | `data/sim_trade/profiles.json` | 数组，元素 `{id,name,initial_cash,stamp_rate,start_date,created_at}` | 档案索引；原子写。 |
| `GFX-SIM-STATE` | `data/sim_trade/p-*.json` | `{id,cash,positions,today_buys,position,today_buy,trades,stock_stats,diamonds,last_date,cleared}` | 档案状态。`positions` 为 symbol→`{symbol,name,quantity,cost,last_price}` 字典（支持同时持有多股）；`today_buys[symbol]` 为各股 T+1 锁定买入量；`position`/`today_buy` 为兼容旧字段（跟随第一只持仓，读写时 `_sync_compat` 同步）；`stock_stats[symbol]`：buy_qty/buy_cost/sell_qty/realized；`cleared` 为 `{symbol: {symbol,name,cleared_date}}`（已清仓灰色保留记录，重新买回即移除）。旧档案缺字段时 `_normalize` 自动迁移并写回。 |
| `GFX-SIM-TRADE` | 交易记录（state.trades 元素） | `id,date,side,symbol,name,quantity,price,amount,fee,stamp_tax,commission,cash_after,realized_pnl,diamonds_earned` | `side=buy|sell`；`realized_pnl` 买入为 null；`diamonds_earned` 本次新增钻石。 |
| `GFX-SIM-VIEW` | `_position_view`/`_positions_view` 返回值 | symbol/name/quantity/available/cost/amount/cost_amount/profit/profit_pct/last_price | `available=quantity-today_buys[symbol]`（T+1 按股独立）；profit 未扣卖出费用；`_positions_view` 返回按 symbol 排序的列表。 |
| `GFX-SIM-SERIES` | `daily_series` 元素 | date/cash/asset/profit/profit_pct/position_pct/holdings/symbol/name/quantity/price/holding_amount/cost/buys/sells/first_buy | 每日先成交后估值；`holdings` 为当日各持仓明细数组（symbol/name/quantity/cost/price/holding_amount/profit），兼容顶层字段取第一只持仓与总量；无持仓时 position_pct=0。 |

### 5.2 函数

| ID | 定位（签名） | 说明 |
| --- | --- | --- |
| `GFX-SIM-create` | `sim_trade.py::create_profile(name, initial_cash, stamp_rate, start_date) -> dict` | 校验名称/资金>0/税率0~0.05/起始日期在交易日范围；写索引+状态；初始 cash=initial_cash、positions={}、today_buys={}（兼容 position=None/today_buy=0）、diamonds=0、last_date=start_date、cleared={}（起始日可非交易日，如档案2 的 2022-02-01）。 |
| `GFX-SIM-list` | `sim_trade.py::list_profiles() -> list[dict]` | 读索引+状态，附加 asset/return_pct/diamonds/last_date。 |
| `GFX-SIM-delete` | `sim_trade.py::delete_profile(pid) -> bool` | 从索引移除并删除状态文件。 |
| `GFX-SIM-get` | `sim_trade.py::get_profile(pid) -> dict` | 合并 meta+state+asset/return_pct；不存在抛 KeyError。 |
| `GFX-SIM-snapshot` | `sim_trade.py::profile_snapshot(pid, dt=None) -> dict` | 指定日期快照；`date>=last_date` 时用该日收盘价刷新各持仓 last_price 并重算浮盈/钻石（历史日期查询不覆盖最新价）；返回 `dt`/`positions` 列表 + 兼容 `position`/现金/资产/`return_pct`/钻石/交易。 |
| `GFX-SIM-advance` | `sim_trade.py::advance_date(pid, dt) -> dict` | 推进交易日（不能回过去）；日期实际推进时写 `last_date`、清空 `today_buys` 解锁全部 T+1、按新日收盘价逐股更新 last_price 与钻石；返回 `{ok,date,diamonds}`。 |
| `GFX-SIM-order` | `sim_trade.py::place_order(pid, dt, side, symbol, name, quantity, price) -> dict` | 校验方向/整手/价格/交易日/起始日；服务端以 close 覆盖价格；按 symbol 独立校验资金/持仓/T+1；更新现金/持仓/cost/realized；成交后按多股最新持仓重算浮盈与钻石；买入时 `s["cleared"].pop(symbol, None)`，清仓时写 `cleared[symbol]={symbol,name,cleared_date:dt}`（供持仓股池灰色保留 30 日）；写交易。允许同时持有多只股票。 |
| `GFX-SIM-daily` | `sim_trade.py::daily_series(pid) -> list[dict]` | 逐日净值/仓位/多股持仓明细（`holdings`）、买卖记录/首次买入标记。 |
| `GFX-SIM-multipos` | `sim_trade.py::_positions/_today_buys/_sync_compat/_normalize/_positions_view` | 多股内部辅助：取持仓/锁定字典、同步兼容字段、旧档案迁移、生成持仓视图列表。 |
| `GFX-SIM-pool` | `sim_trade.py::filter_pool(dt, mode, profile_id=None) -> list[dict]` | `lhb`：当日龙虎榜；`yz`：席位含 `yz=1` 或 `g` 非空；`limitup`：当日 `max20_gt50`；`holdings`：需 `profile_id`，只含当前持仓（`cleared=false`）+ 清仓未满 30 自然日（`0 <= (锚点-清仓日).days <= CLEARED_KEEP_DAYS`）的灰色股（`cleared=true,cleared_date`），重新买回已移除记录；同代码去重，只保留 stocks/daily 口径内主板股票并补名称/fhsl（无当日行情 fhsl=None）；未知 mode 抛 ValueError。 |
| `GFX-SIM-mech` | 其他辅助 | `trading_dates/next_trade_date/prev_trade_date/close_price/_close_map/total_asset/_recalc_diamonds/_atomic_write/_duck`。`next_trade_date(dt)` 返回严格晚于 dt 的第一个交易日（dt 可非交易日，非交易日 dt 也能推进），`prev_trade_date(dt)` 返回严格早于 dt 的最后一个交易日；均不再依赖当前股池是否有票。 |

## 6. 前端页面与核心逻辑

### 6.1 `web/home.html`

| ID | 定位/元素 | 说明 |
| --- | --- | --- |
| `GFX-HOME-search` | `#search-form`/输入框/`suggest` | 输入代码或名称；调 `/api/search`；精确命中直达 `/detail?symbol=...&single=1`，多候选下拉选择。 |
| `GFX-HOME-box` | `#box-analysis`、`#box-sim` | 功能盒：高收益分析 `/analysis`；模拟交易训练 `/simulator`。 |
| `GFX-HOME-meta` | `loadMeta`（home.html） | 调 `/api/meta` 显示主板股票数/日期范围；设置按钮由 `settings.js` 注入。 |

### 6.2 `web/index.html`（/analysis）

| ID | 定位 | 说明 |
| --- | --- | --- |
| `GFX-ANALYSIS-segments` | `SEGMENTS`（index.html） | 5 段：2016–17、2018–19、2020–21、2022–23、2024–26。 |
| `GFX-ANALYSIS-data` | `/api/counts`、`/api/meta` | 拉每日 `cnt` 与元数据。 |
| `GFX-ANALYSIS-click` | ECharts `getZr().on('click')`/`convertFromPixel` | 点击图中任意位置 → 最近日期 → `location.href='/detail?dt=...'`；`gfx-themechange` 重绘。 |

### 6.3 `web/detail.html`（/detail）

| ID | 定位/元素 | 说明 |
| --- | --- | --- |
| `GFX-DETAIL-params` | `URLSearchParams`；`D`、`singleMode`、`singleSymbol`、`SIM_CTX` | 正常页：`D=dt`、`single=1&symbol=` 单股态；模拟页：`_sim` 参数存在时 `SIM_CTX=true`（见 6.4）。 |
| `GFX-DETAIL-layout` | 页头/股池/主图/副图/右列 | 左：股票池（`pool-mode`、`pool-title`、`pool-current`、`pool-list`）；中：K 线（`kline`）+ 副图 `turn`/`rank` + 右列（`chip-resize`、`chip-canvas`、`side-content`）；顶部日期选择器、两股对比、周期/复权、均线设置。 |
| `GFX-DETAIL-constants` | `ZONE_RGB`、`VOL_RGB`、`ZONE_ALPHA`、`MA_N`、`MA_COLOR`、`MA_DEFAULT`、`IND_CHOICES`、`IND_PARAM_DEFAULT`、`IND_NAMES`、`DRAW_KEY`、`DRAW_TOOLS`、`TEMP_LEVELS`、`POOL_MODES` | 颜色/指标/画线/温度档位配置；详见第 7 节。 |
| `GFX-DETAIL-DrawLayer` | `class DrawLayer` | 画线覆盖层：工具 `hand/cursor/line/ray/hline/segment/arrow/rect/delete/clear`；自动吸附最近 bar 的 high/close/open/low（可关）；localStorage 键 `gfx_draw_v1|symbol|period`；删除模式已画线红色边缘、hover 选中、点击删除；一次绘制 commit 后回 cursor；hand 模式隐藏十字/读数并让 Panel 用最右 K 线。 |
| `GFX-DETAIL-DrawLayer-methods` | `bindToolbar/setTool/bindHotzone/resolvePoint/hitTest/commitDraft/deleteShape/onDown/onMove/onWheel/paint/redraw` | 工具栏 hover 渐隐、坐标换算、命中测试（线/射线/水平线/矩形，阈值约14px）、滚轮缩放转发、重绘。 |
| `GFX-DETAIL-Panel` | `class Panel(suffix, root, mode)` | 每个分析栏：初始化三图（主 K/副图×2）、时间轴同步、主题、柱色、筹码、均线、副图、读数、龙虎榜、股池、缩放联动、跨栏日期联动。 |
| `GFX-DETAIL-indicators` | `computeChips/emaSeries/rmaSeries/indicatorData/loadSubData/setSubIndicator/getIndData/subValue` | 筹码 N=600；指标：turn（换手率柱+MA5）、rank（分位柱，分位 ≥ `indParams.rank.hotPct` 的柱子标红，默认 95 即原前 5%，阈值可在副图设置里改）、macd（hist+DIF+DEA）、atr（最近 n 日 TR 简单均线，前 n-1 空值用空白点占位保证日期轴对齐）。 |
| `GFX-DETAIL-indparam` | `openIndParamModal`/`indParams`/`indMax`/`PARAM_LABELS` | 副图设置按钮：MACD 默认 short=12,long=26,m=9；ATR 默认 n=14；**rank（换手率分位数）默认 hotPct=95（分位 ≥ 95 的柱子标红，等价原前 5%），范围 1–100，参数名显示为「标红分位阈值（%）」**；每个指标可设固定最大纵坐标；参数/最大值存 localStorage；改参数后重算并保持窗口。 |
| `GFX-DETAIL-ma` | `loadMaCfg/saveMaCfg/buildMaPanel/applyMaVisibility` | 日/周/月均线勾选独立；右侧均线数值显示开关 `maValVisible`；面板内 MA 系列按勾选显隐。 |
| `GFX-DETAIL-pool` | `renderPool/loadPool/setPoolMode/applyPoolMode/updatePoolCurrent/refreshSimilar` | 股池模式 both/name/code/collapsed；默认 `/api/day_hits`，单股用 `/api/stock-info`，对比右栏用 `/api/similar`；模拟页由 `Sim` 注入股池并调用 `leftPanel.renderPool/loadStock`；项带 `cleared` 时加 `.item.cleared` 灰色（`#6b7280`/代码 `#4b5563`）并在 title 标注 `已清仓 日期（灰色保留 30 日）`；`pinLeader===false` 时 `mlPinned` 为 false（持仓股池不补置顶总龙）。 |
| `GFX-DETAIL-stock` | `loadStock(symbol)` | 拉 `/api/stock`，校验 bars/secondary，建立 time→idx，算筹码，重绘颜色/均线/副图，定位默认窗口；**不再默认激活最右 K 线读数/龙虎榜/涨停基因**（清空 `readout`/隐藏 `lhb-box`/侧栏占位/作废在途 `limitupSeq`/`drawChips(null)`）；仅用户主动悬停/十字线/抓手触发 `activateAt`；模拟模式下在截断前缓存完整 K 线到 `this.simFull`，只保留 `time <= D` 的 bars/secondary（后续 K 线不显示）。 |
| `GFX-DETAIL-readout` | `renderReadout/scheduleLimitup/renderSide/renderLhb` | 读数（日期、涨跌幅、均线值、换手率/分位）；模拟交易当日成交按 `this.simTrades` 在左上角追加“买入/卖出 N 股 @ 价格”；涨停基因调 `/api/limitups`；龙虎榜调 `/api/lhb/*`；鼠标离开清空/回退最右。 |
| `GFX-DETAIL-events` | `bindGlobal/bindEvents/gfx-themechange/gfx-settingschange` | 周期/复权切换、单股态、两股对比克隆栏、主题重绘、设置变更（股池/龙虎/读数/K线颜色/显示开关）；模拟外壳通过 `relayThemeToFrame/relaySettingsToFrame` 把外层事件转给 iframe。 |
| `GFX-DETAIL-settings` | `showLhb/showReadout/showLhb1/showLhb2`、`maValVisible`、`klineColorMode` | 由 `window.GSettings` 初始化并经 `gfx-settingschange` 更新；`klineColorMode` 影响 `zoneColors` 的透明度；设置变更时立即 `applyTheme/refreshLhbMarkers/setPoolMode`，不需要重进页面。 |
| `GFX-DETAIL-simctx` | `SIM_CTX`、`simSetDate`、`simAdvanceDate`、`simReveal`、`simTrades` | 存在则 K 线截断到 `D`，页头日期标题隐藏；画线/副图/筹码仍按截断后的数据工作；`simSetDate(next)` 只切换日期并加载当日总龙头/龙虎榜；`simAdvanceDate(next)` 在 `simFull` 上增量揭示下一交易日、清理超 30 日灰色股、刷新 B/S/龙虎标记；`simReveal` 保持可视区左边界并只把右边界扩到 `n-1`，新增 K 线直接显示于最右侧且首日不被裁掉；内嵌态 `updateDateNav` 的“下一日”不因股票池为空而禁用，点击委托 `/parent.Sim.nextDay()` 推进模拟日期（上一日/日期选择器仍按交易日全集）。 |
| `GFX-DETAIL-compare` | 两股对比 | 克隆 `PANEL_TEMPLATE`（id 加 `-r`），创建右 `Panel`；右栏股池来自 `/api/similar`；两栏缩放/日期联动，模拟页由 simulator 禁用。 |

### 6.4 `web/simulator.html`（/simulator）

| ID | 定位/元素 | 说明 |
| --- | --- | --- |
| `GFX-SIM-start` | `#start-page`、`#profile-list` | 开始页：开始训练/读取存档/设置/档案卡片（选择进入、删除）。 |
| `GFX-SIM-create` | `#init-form`、`#btn-create` | 新建档案：名称、初始资金、是否收印花税及税率、起始日期（可随机）。 |
| `GFX-SIM-board` | `#board`、`#account-bar`、`#board-frame`、`#btn-dashboard` | 看板：账户横条（总资产/可用资金/钻石/总收益）+ 右上角「后台数据」按钮（`margin-left:auto` 靠右）+ iframe 加载 `/detail?dt=...&_sim=...`；`html.board-mode` 在 head 同步脚本/进入档案时立即隐藏 `#start-page`/`#init-modal`，避免先闪现初始页再进入档案。 |
| `GFX-SIM-iframe` | `Sim.onFrameLoad/applyFilter/frameEval/syncTrades/relayThemeToFrame/relaySettingsToFrame` | iframe 加载后隐藏对比/禁用日期选择器与上一日、重写返回链接、插入 sim-filters（持仓股/自选股/当日龙虎榜/当日游资榜/条件选股；持仓股与自选股在龙虎榜前，原「当日强势」已改为「条件选股」），默认 `applyFilter(this.mode||'lhb')` 后刷新交易面板；`Sim.mode` 初始取 URL `?mode=`，`applyFilter(mode,overrideList,overrideLabel)` 请求带 `profile_id`，`holdings`/`watchlist` 时注入 `leftPanel.pinLeader=false`（禁止总龙头置顶补票）；`syncTrades(showDate)` 注入当前档案交易；外层 `gfx-themechange`/`gfx-settingschange` 通过 relay 立即转发 iframe。 |
| `GFX-SIM-trade` | `#trade-orb`、`#trade-panel`、`Sim.renderTradePanel/setSide/syncQty/syncMoney/quick/submitOrder` | 悬浮球可拖动，点击开关交易窗；显示当前股票/价格/成本/持仓/可卖/金额/收益/记录；持仓来自 `positions`（`positionOf(symbol)`），`pinnedSymbol` 使指定股票（如从持仓面板点「卖出」）不被 iframe 换股覆盖；买卖量手与金额联动；下单 POST `/api/sim/order`；成交后 `refresh+renderTradePanel`+`renderPositionsPanel`，同步 `simTrades` 使 K 线出现 B/S 并在左上角显示成交数量/价格；若当前 `mode=holdings` 立即重新拉取持仓股池（清仓转灰、重买回白）；快捷比例。 |
| `GFX-SIM-dashboard` | `#dashboard`、`#dash-pane-profit`、`#profit-chart`、`#asset-chart`、`#pos-chart`、`#dash-body`、`#sim-home` | 后台数据页：账户统计 + 三张独立 ECharts（收益曲线/资产曲线/仓位曲线，各自一条 series、独立标题与 yAxis、相同日期与 dataZoom）+ 逐日表格（按 `holdings` 逐股展开）；四个 tab（profit/holdings/trades/stats）均已实装：持仓明细/交易记录/数据统计各有统计卡与明细表；左上角 `#sim-home` 在后台态切换为「返回看板」（`Sim.setHomeMode`），四个 tab 下点击均调用 `Sim.closeDashboard()` 回到看板；原卡片右上角 `#dash-close`/`.dash-back` 已移除。 |
| `GFX-SIM-methods` | `Sim.showStart/enterBoard/loadProfile/refresh/nextDay/currentStock/openDashboard/closeDashboard/setHomeMode/renderDashChart/dashGranularity/dashBucket/aggregateDashSeries/openFilterDialog/closeFilterDialog/submitFilterDialog/watchSymbols/stockLabel/renderDashTable/renderHoldingsPane/renderTradesPane/renderStatsPane/renderPositionsPanel/togglePositionsPanel/focusStock/positionOf/...` | 档案加载/看板进入/账户刷新/下一交易日/读取 iframe 当前股票/收益看板渲染；状态存在于 `Sim.state`。`loadProfile` 先加 `board-mode`，恢复 `p.last_date`（URL 指定更晚日期才推进），调用 `/api/sim/advance` 自动存档；底部 `if(Sim.profileId)` 自动进入档案。`stockLabel(s)` 统一输出「名称 代码」（名称优先、空格分隔），供逐日表格与 tooltip 显示持仓/卖出股票。第41轮新增粒度聚合、条件选股弹窗与自选股代码读取方法。 |
| `GFX-SIM-positions` | `#positions-orb`、`#positions-panel`、`Sim.renderPositionsPanel/togglePositionsPanel/focusStock` | 独立持仓管理悬浮球（交易球上方）与面板：持仓只数/持仓市值/浮动盈亏/收益率/可用资金统计，逐股表格（代码/持仓·可卖/成本/现价/市值/浮盈）与「交易/卖出」按钮；点击「卖出」自动切换到交易面板 sell 方向并锁定当前股票；成交后自动刷新；进档案显示、回开始页隐藏，与交易面板互斥。 |
| `GFX-SIM-close` | `Sim.nextDay` | 不再整页跳转：先 POST `/api/sim/advance` 写 `last_date`，`holdings` 股池调用 iframe `simAdvanceDate(next)`（只增量多显示一根 K 线，不重取 `/api/stock`/`/api/sim/pool`），其它股池调用 `simSetDate(next)` + `applyFilter(mode)` 刷新股池，最后 `refresh()` 更新账户与交易面板；`filter` 模式若有已保存计划则调用 `POST /api/sim/filter/run` 按下一交易日重跑。 |
| `GFX-SIM-gran` | `Sim.dashGranularity/aggregateDashSeries`、`renderDashChart` | 后台收益/资产/仓位三图共享局部聚合：N≤120 日、120<N≤500 月、500<N≤1200 半年、N>1200 年；每组取组内最后交易日（期末快照），tooltip 标快照粒度；`/api/sim/daily` 与逐日表/统计仍全量口径。 |
| `GFX-SIM-filter` | `Sim.openFilterDialog/submitFilterDialog`、`docs/FILTER.md`、`app.py::api_sim_filter_plan/api_sim_filter_run`、`filter_engine.py::validate_plan/build_query/ai_config_missing` | 「条件选股」取代「当日强势」：自然语言弹窗 → `POST /api/sim/filter/plan`（AI 输出 JSON 计划）→ 白名单重建参数化只读 SQL → `POST /api/sim/filter/run` → `applyFilter('filter',rows,label)`；只查 stocks/daily_bw/lhb 白名单字段，禁原生 SQL 与写操作；项目无既有 AI 接入，`GFX_AI_ENDPOINT`/`GFX_AI_MODEL`/`GFX_AI_API_KEY` 待填，未配置时 503 `AI_NOT_CONFIGURED`。 |
| `GFX-SIM-watch` | `WATCH_KEY='gfx_watchlist_v1'`、`window.Watchlist.toggleWatch`、`app.py::api_watchlist_pool`、`.watch-btn` | 股池项右侧 `＋/－` 按钮（`<button>` 不干扰 `measurePoolWidth`），localStorage 同源 iframe 共享；「持仓股」右侧「自选股」按钮调只读 `GET /api/watchlist/pool`（dt+symbols）按 D 日返回 `{symbol,name,fhsl}`；不写档案、不改 day_hits/持仓口径，四种展示方式均可见。 |

### 6.5 主题与全局设置

| ID | 定位/键 | 说明 |
| --- | --- | --- |
| `GFX-THEME-ls` | `THEME_KEY='gfx_home_theme_v1'`、`MODE_KEY='gfx_home_mode_v1'`（theme.js） | 主题（blue-black/black-gold/cyber/pure/gray 等见 theme.css）与 light/dark；`GFXTheme` 提供 `getTheme/isLight/setTheme/toggleLight/apply/dispatch`。 |
| `GFX-THEME-event` | `gfx-themechange` | `theme.js::dispatch` 派发；detail/index/simulator 监听重绘。 |
| `GFX-SET-keys` | `settings.js` 常量 | `KEY_POOL=gfx_pool_default_v1`、`KEY_LHB=gfx_show_lhb_v1`、`KEY_READOUT=gfx_show_readout_v1`、`KEY_LHB1=gfx_show_lhb1_v1`、`KEY_LHB2=gfx_show_lhb2_v1`、`KEY_KLINE_COLOR=gfx_kline_color_v1`、`KEY_FAB_POS=gfx_gset_fab_pos_v1`。 |
| `GFX-SET-api` | `getPoolMode/hasCustomPoolMode/getShowLhb/getShowReadout/getShowLhb1/getShowLhb2/getKlineColorMode/emit/init` | `window.GSettings`；`emit()` 派发 `gfx-settingschange`，detail 数据：`{poolMode,showLhb,showReadout,showLhb1,showLhb2,klineColorMode}`；模拟外壳监听该事件并转发给看板 iframe，设置修改即时生效。 |
| `GFX-SET-ui` | `settings.js::html/init` | 悬浮 ⚙ 按钮（fixed，可拖拽，位置存 localStorage）；**仅在顶层窗口初始化**（`isEmbedded()` 为真即早退，iframe 内不再渲染第二个 ⚙ 与设置弹窗，`GSettings` 读取 API 仍可用；模拟看板只保留外壳唯一设置按钮）；设置弹窗模块：主题风格、亮暗模式、股票池默认展示、龙虎榜/信息框/读数/两栏显示开关、K线颜色（three/single）、数据源路径、三项数据更新、关于。第44轮：展台 `showcase.html` 与模拟看板 `simulator.html` 均把父 window 的 `gfx-themechange`/`gfx-settingschange` relay 到各自 iframe，使设置①–⑤在 iframe 内即时生效。 |
| `GFX-SET-update` | `startUpdate/poll/loadSources/loadMeta/bindPathSelects` | 触发 `/api/build/refresh`、`/api/lhb/refresh`、`/api/mainline/refresh`；轮询 status；切换源路径 POST `/api/sources`。 |

## 7. 关键变量、参数与 localStorage 索引

### 7.1 前端常量/变量

| ID | 名称 | 位置 | 含义/取值 |
| --- | --- | --- | --- |
| `GFX-VAR-zonecolors` | `ZONE_RGB`, `VOL_RGB`, `ZONE_ALPHA`, `klineColorMode`, `zoneColors(zone,isVol)` | `web/detail.html` | 类型：`ZONE_RGB/VOL_RGB: {up:string,down:string}`、`ZONE_ALPHA: {2:number,1:number,0:number}`、`klineColorMode: 'three'|'single'`。涨 RGB `255,31,45`、跌 `0,255,157`；成交量 `255,74,87`/`77,255,184`；三档 alpha 1/0.55/0.32；`single` 模式 alpha 恒 1。 |
| `GFX-VAR-ma` | `MA_N`, `MA_COLOR`, `MA_DEFAULT`, `maCfg`, `maValVisible` | `web/detail.html` | 类型：`MA_N: number[]`、`MA_COLOR: Record<number,string>`、`MA_DEFAULT: {day:number[],week:number[],month:number[]}`、`maCfg: object`、`maValVisible: boolean`。均线周期、颜色、三周期默认勾选；配置/开关见 localStorage。 |
| `GFX-VAR-ind` | `IND_CHOICES`, `IND_PARAM_DEFAULT`, `IND_NAMES`, `PARAM_LABELS`, `subInd`, `indParams`, `indMax`, `subHeights` | `web/detail.html` | 类型：`IND_CHOICES: string[]`、`IND_PARAM_DEFAULT: object`、`PARAM_LABELS: object`、`subInd: {turn:string,rank:string}`、`indParams: object`、`indMax: object`、`subHeights: object`。副图可选 `turn/rank/macd/atr`；默认 MACD `{short:12,long:26,m:9}`、ATR `{n:14}`、**rank `{hotPct:95}`**（标红分位阈值，1–100）；固定纵轴；副图高度。 |
| `GFX-VAR-draw` | `DRAW_KEY`, `DRAW_TOOLS`, `DrawLayer` | `web/detail.html` | 类型：`DRAW_KEY: string`、`DRAW_TOOLS: string[]`、`DrawLayer: class`。画线键前缀；工具列表（无多段线/文字）；吸附阈值等。 |
| `GFX-VAR-pool` | `POOL_MODES` | `web/detail.html` | 类型：`string[]`；值 `['both','name','code','collapsed']`。 |
| `GFX-VAR-simctx` | `SIM_CTX` | `web/detail.html` | 类型：`boolean`；URL 是否带 `_sim`；控制截断到 D 与隐藏日期标题；内嵌态下一日点击委托父页 `Sim.nextDay()`（不再受当前股池是否为空影响）。 |
| `GFX-VAR-temp` | `TEMP_LEVELS`, `tempLevel(t)` | `web/detail.html` | 类型：`TEMP_LEVELS: {max:number,icon:string,...}[]`、`tempLevel: (t:number)=>level`；情绪温度档位/颜色。 |
| `GFX-VAR-time` | `D`, `tradeDates`, `singleMode`, `singleSymbol` | `web/detail.html` | 类型：`D: string`、`tradeDates: string[]`、`singleMode: boolean`、`singleSymbol: string`。日期锚点、交易日列表、单股态。 |

### 7.2 localStorage 键

| ID / 键 | 默认/取值 | 使用位置 | 说明 |
| --- | --- | --- | --- |
| `gfx_home_theme_v1` | 默认 `blue-black`；另见 theme.css | `theme.js` | 全局主题。 |
| `gfx_home_mode_v1` | `dark`/`light`（未设置默认 dark） | `theme.js` | 亮暗。 |
| `gfx_pool_default_v1` | `both`；可选 both/name/code/collapsed | `settings.js`/`detail.html` | 股票池默认展示方式。 |
| `gfx_show_lhb_v1` | 默认 true（'1'/'0'） | `settings.js`/`detail.html` | 龙虎榜三类展示总开关。 |
| `gfx_show_readout_v1` | 默认 true | `settings.js`/`detail.html` | 左上读数显示。 |
| `gfx_show_lhb1_v1` | 默认 true | `settings.js`/`detail.html` | 左栏龙虎标记/信息框显示。 |
| `gfx_show_lhb2_v1` | 默认 true | `settings.js`/`detail.html` | 右栏（或对比栏）龙虎显示。 |
| `gfx_kline_color_v1` | `three`/`single` | `settings.js`/`detail.html` | K线颜色三层次/单层次。 |
| `gfx_gset_fab_pos_v1` | JSON `{x,y}` | `settings.js` | 悬浮设置按钮位置。 |
| `gfx_ma_cfg_v1` | JSON `{day:[],week:[],month:[]}` | `detail.html` | 均线勾选配置。 |
| `gfx_ma_val_v1` | `'1'`/`'0'`，默认 true | `detail.html` | 右侧均线数值显示。 |
| `gfx_sub_ind_v1` | JSON `{turn:key,rank:key}` | `detail.html` | 两个副图的指标选择。 |
| `gfx_ind_params_v1` | JSON `{macd:{...},atr:{...},rank:{hotPct:95}}` | `detail.html` | 指标参数（周期为正整数；rank 标红分位阈值 1–100）。 |
| `gfx_ind_max_v1` | JSON 每个指标固定最大纵坐标（或 null） | `detail.html` | 副图纵轴固定最大值。 |
| `gfx_sub_height_v1` | JSON 副图高度 | `detail.html` | 副图拖拽高度持久化。 |
| `gfx_draw_v1|symbol|period` | JSON 画线数组 | `detail.html` | 画线按股票+周期永久保存；`symbol`/`period` 未绑定时为 `_`。 |

### 7.3 后端关键常量

| ID | 名称/位置 | 类型/取值 | 含义 |
| --- | --- | --- | --- |
| `GFX-VAR-backend-paths` | `app.py::PROJ/DATA/WEB` | `pathlib.Path` | 项目根、`data/`、`web/`。 |
| `GFX-VAR-backend-ma` | `app.py::MA_LIST` | `tuple[int,...]` | 均线周期 `(5,10,20,30,60,120,250)`。 |
| `GFX-VAR-backend-lock` | `app.py::DB_LOCK` | `threading.RLock` | DuckDB 共享连接锁。 |
| `GFX-VAR-backend-sources` | `app.py::SOURCE_CFG_FILE/_DEFAULT_SOURCES` | `Path` / `dict` | 数据源配置路径与默认 current/options。 |
| `GFX-VAR-sim-const` | `sim_trade.py::COMMISSION_RATE/DIAMOND_STEP/PROFIT_KEEP/CLEARED_KEEP_DAYS/TRADE_DIR/INDEX_FILE/LOCK` | `float`：1e-4/0.5/0.0；`int`：30；`Path`；`RLock` | 固定佣金、钻石步长、利润留存、清仓股灰色保留自然日数（30）、档案目录/索引文件、档案锁。 |
| `GFX-VAR-build-const` | `build_data.py::MAIN_PREFIX/ROOT/DATA`；`build_shapes.py::SIM_THRESHOLD/TOP_N` | regex/Path/float/int | 主板前缀正则；quantdb 根目录；形态阈值 0.80；每源每日 top50。 |

### 7.4 其它可检索契约

- 设置事件 detail：`poolMode, showLhb, showReadout, showLhb1, showLhb2, klineColorMode`。
- 主题事件 detail：`GFXTheme.apply()` 返回值（主题/亮暗等，具体字段见 `theme.js`）。
- URL 参数：`dt`（锚点日期，`YYYY-MM-DD`）、`symbol`、`single=1`、`_sim`（模拟 iframe 标记）、`profile`（模拟档案 id，simulator 用）、`mode`（模拟股池筛选 `holdings|lhb|yz|limitup`，simulator 用并跨下一日保留）。
- 模拟时间推进：`GET /api/sim/next-date` → `POST /api/sim/advance` 或整页重载 `/simulator?profile=...&dt=...&mode=...`；`profile_snapshot`/`place_order` 自动刷新 `last_date`；`next_trade_date` 取严格大于 dt 的首个交易日（非交易日起始日如 2022-02-01 也能推进到 2022-02-07）。

## 8. 常见任务 → 代码位置 → 需同步更新的文档条目

| 任务 | 先看这些文件/符号 | 改完同步更新 |
| --- | --- | --- |
| 改数据口径（范围/复权/均线/max20/换手/排名/zone/涨停） | `build_data.py`（`MAIN_PREFIX`、SQL 段落）、`docs/CALIBER.md`、`README.md` 口径表 | `GFX-CAL-*`、`GFX-DATA-*`、`GFX-BUILD-data`、`GFX-JSON-meta` |
| 改 `/api/stock` 返回或周/月聚合 | `app.py::api_stock` 及 `daily_bw_view`/`indicator` 构造 | `GFX-API-STOCK`、`GFX-CAL-wm`、`GFX-CAL-zone` |
| 新增/改股票接口 | `app.py` 对应 `@app.get/post` 函数；`sim_trade.py` 若涉模拟 | 第 4.3/4.4 节新增/修改 `GFX-API-*` 行 |
| 改模拟交易规则（费用/T+1/钻石/多股持仓/股池） | `sim_trade.py::place_order/_recalc_diamonds/advance_date/filter_pool/daily_series/_positions/_sync_compat/_normalize/_positions_view`；`app.py` sim 路由 | `GFX-CAL-sim-*`、`GFX-SIM-*`、`GFX-API-SIM-*` |
| 加/改副图指标或参数 | `detail.html::IND_CHOICES/IND_PARAM_DEFAULT/indicatorData/loadSubData/setSubIndicator/openIndParamModal` | `GFX-DETAIL-indicators`、`GFX-DETAIL-indparam`、`GFX-VAR-ind`、localStorage 表 |
| 改画线工具栏/吸附/删除/保存 | `detail.html::DRAW_TOOLS/DrawLayer`（`setTool/resolvePoint/hitTest/paint`） | `GFX-DETAIL-DrawLayer`、`GFX-VAR-draw`、`GFX-CAL-ui` 中画线说明 |
| 改股票池筛选（龙虎/游资/强势） | `sim_trade.py::filter_pool`；`app.py::api_sim_pool`；`simulator.html::applyFilter` | `GFX-SIM-pool`、`GFX-API-SIM-POOL`、`GFX-CAL-pool` |
| 改首页/搜索 | `web/home.html`、`app.py::normalize_search/find_stock/api_search` | `GFX-PAGE-HOME`、`GFX-API-SEARCH`、`GFX-HOME-*` |
| 改分析图/日期跳转 | `web/index.html`、`/api/counts` | `GFX-PAGE-ANALYSIS`、`GFX-ANALYSIS-*` |
| 改主题/设置/数据更新 | `web/theme.js/css`、`web/settings.js/css`、`app.py` sources/build/lhb/mainline 路由 | `GFX-THEME-*`、`GFX-SET-*`、`GFX-API-SOURCES-*`、`GFX-API-BUILD-*`、`GFX-API-LHB-*`、`GFX-API-ML-*` |
| 改构建/增量 | `build_data.py`、`build_lhb.py`、`build_mainline.py`、`build_shapes.py`、`app.py` 增量扫描/刷新 | 对应 `GFX-BUILD-*`、`GFX-FN-scans`、`GFX-SRC-*`、`GFX-JSON-*` |
| 改数据源路径/默认 | `app.py::_DEFAULT_SOURCES/source_path`、`build_*.py` 的 `GFX_SRC_*` | `GFX-SRC-*`、`GFX-FN-sources`、`GFX-JSON-sources` |
| 跑验收/回归 | `verify_round*.py`、`verify_round9.py`、`/health` | 第 9 节状态；若接口/页面 token 变化更新对应测试说明 |

**维护最小动作**：改完代码后，按上表找到受影响的 ID，更新对应行的字段/定位/口径说明；若新增文件，在 §2 加一行 `GFX-FILE-*`；若新增 API，在 §4 加一行 `GFX-API-*`；若新增 localStorage 键，在 §7.2 加一行；若某项不确定，标 `待确认`，不要猜。

## 9. 运行方式、验收与当前状态

### 9.1 标准命令（conda stock）

```powershell
cd D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\gaofengxian
# 首次/重建数据（按需）
& "D:\Softwares\miniconda3\envs\stock\python.exe" build_data.py
& "D:\Softwares\miniconda3\envs\stock\python.exe" build_lhb.py
& "D:\Softwares\miniconda3\envs\stock\python.exe" build_mainline.py
& "D:\Softwares\miniconda3\envs\stock\python.exe" build_shapes.py
# 启动服务（任务完成后必须关闭后台进程）
& "D:\Softwares\miniconda3\envs\stock\python.exe" app.py
```

- 健康检查：`GET http://127.0.0.1:8765/health`；页面：`/`、`/analysis`、`/detail`、`/simulator`。
- 回归：`& "D:\Softwares\miniconda3\envs\stock\python.exe" verify_round9.py`（先起服务）；其它脚本同理。

### 9.2 验收/测试脚本

| ID | 文件 | 检查内容 |
| --- | --- | --- |
| `GFX-VERIFY-r9` | `verify_round9.py` | `detail.html` 必要 token/已移除 tooltip、`/api/day_hits` 字段、`/api/stock` bars/secondary、`/health`。 |
| `GFX-VERIFY-r35` | `verify_round35.py` | 模拟交易 4 项修复：settings.js 内嵌早退、下一日与股池解耦（2022-02-01→2022-02-07）、loadStock 不再默认展示最右 K 线信息、持仓股池生命周期（仅持仓/清仓灰色保留 30 日/第 31 日消失/重买移除并重新起算），并检查下一日保留当前股池筛选且不整页刷新；含临时档案买/卖/再买/再卖 API 回归并自动清理。 |
| `GFX-VERIFY-r36` | `verify_round36.py` | 模拟交易 5 项修复：持仓股下一日增量揭示（simFull/simReveal/simAdvanceDate）、非持仓池才 applyFilter、设置事件转发 iframe 与首帧 board-mode 无初始页闪现、last_date 自动存档恢复、成交 B/S 标记与左上角数量价格、浮盈超过 50% 获得钻石（含临时档案 2025-11-14 买 → 2025-12-02 得 1 枚并清理）。 |
| `GFX-VERIFY-r37` | 浏览器实测（agent-browser，临时档案 `p-20261221-163432-a25917`） | 第37轮两项界面修复：持仓股模式连续点击下一日验证 `range.from` 保持 680、`range.to=n-1`、新 K 线在最右可见、左边界首根仍可见、无整页 reload、`/api/stock` 与 `/api/sim/pool` 零重复请求；非持仓池切换仍触发股池刷新；看板三张独立 ECharts 实例（series/dataZoom/日期范围各自核对）、逐日表格「名称 代码」；回归上一轮 5 项（单一设置 fab、持仓股按钮顺序、B/S 标记、日期存档重载后恢复、股池与日期解耦）。 |
| `GFX-VERIFY-r38` | 浏览器实测（agent-browser，会话 `gfx-r38-th`，`/detail?dt=2022-02-08`） | 第38轮换手率分位数标红阈值可配置：副图2 ⚙ 弹窗新增「标红分位阈值（%）」输入框（默认 95，范围 1–100）；默认红柱数=分位≥95 的柱数（319/2659）；改为 99 后红柱数=分位≥99 的柱数（114/2659）、`gfx_ind_params_v1.rank.hotPct=99` 持久化；刷新页面后阈值与红柱数不变；非法值 101/0 被拒绝并保持原值；恢复默认 95 后红柱回到 319；截图确认弹窗字段与底部红柱。 |
| `GFX-VERIFY-r39` | `verify_round39.py` + 浏览器实测（agent-browser 会话 `gfx-r39-2d5f67d14d11`，临时档案 `p-20261221-173444-a13937`） | 第39轮多股模拟交易：两只股票同时持仓、逐股 T+1、清仓保留、旧档案自动迁移；浏览器实测持仓面板/独立卖出/多股看板四 tab/逐日表展开；`verify_round9/35/36` 回归 PASS。 |
| `GFX-VERIFY-r40` | 浏览器实测（agent-browser 会话 `gfx-r40-2d5f67d14d11`，档案 `p-20261221-173444-a13937`） | 第40轮后台入口与返回控件：右上角「后台数据」按钮定位实测 `right=1236 / viewport=1254`；进入后台后左上角变「返回看板」、右上角按钮数为 0；四个 tab 逐一点击左上角均回到看板且 URL 保持档案态；看板态左上角「首页」仍跳 `/`；`node --check`/`py_compile` 与 `verify_round39/9/35/36` 全 PASS。 |
| `GFX-VERIFY-r41` | `verify_round40.py` + 浏览器实测（agent-browser 会话 `gfx-r41-bbde1f8492a4`，档案 `p-20261220-205623-23485b` 等） | 第41轮三项改造：① 后台三曲线粒度实测 27/247/1092/1703 点分别日/月/半年/年（x 轴 27/13/9/7 点，期末快照，三图对齐）；② 条件选股弹窗、503 `AI_NOT_CONFIGURED` 阻塞提示、结构化计划结果接入；③ 自选股增删/持久化/四种展示方式/自选股池；④ 导航右上后台数据与左上返回看板、多股持仓视图、503 与多股无回归；`py_compile`/`node --check`/`verify_round40/39/9/35/36` 全 PASS。 |
| `GFX-VERIFY-r42` | `verify_round42.py` + 浏览器实测（agent-browser 会话 `r42-2d5f67d14d11`） | 第42轮三项改造：① 左下设置新增⑦ AI 配置（提供商/基础 URL/API 密钥/模型下拉），实测可保存、密钥不回显（`/api/ai/config` 无 apiKey 字段）、网关未启动时「获取模型」显示友好错误且模型下拉无伪造项；② 当日游资榜按净买入额降序，展台 47 只（top3 康强电子 258028874.45 / 东信和平 182558554.93 / 荣联科技 182188774.9）与模拟训练 39 只均严格降序，龙虎榜等其他池排序不变；③ 首页三卡展台在最左（left 157 < 分析 475），点击进 `/showcase`，iframe 复用 detail（K线/筹码/涨停基因/顶部一致），5 按钮含「全部」展示当日 3193 只、池标题「展台股池（3193）· 全部」；条件选股弹窗与 503 阻塞提示正常；多股档案持仓 2 档/资产 1000518.74、后台数据导航与返回看板均无回归。`py_compile`/`node --check`/`verify_round42/40/39/9/35/36` 全 PASS。 |
| `GFX-VERIFY-r43` | 浏览器实测（agent-browser 会话 `gfx-r43-2d5f67d14d11`）+ `node --check` + 全量回归 | 第43轮三项修复：① 展台返回链接文案/目标改为「← 返回首页」→ `/`（`target=_top`），实测点击后整页跳 `http://127.0.0.1:8765/`；高收益分析路径 `/detail?dt=...` 仍为「← 返回高收益分析」→ `/analysis`，未受影响。② 自选股模式日期联动：修复前切到 2026-12-17 后标题变「当日股票池（0）· 换手降序」且按钮 active 仍为自选股；修复后标题「展台股池（3）· 自选股」、按钮 active 自选股、3 只股票、无二次刷新（detail 展台态跳过默认 loadPool）。③ 两股对比右栏相似股池与高收益分析一致：数据源 `/api/similar`、参数 `dt,symbol`、sim≥0.8、标题「形态相似股池（N）· 基准 X · sim≥th」；展台股池切换到游资榜后右栏基准由 002119.SZ 联动为 000678.SZ。`py_compile`/`node --check`/`verify_round42/40/39/9/35/36` 全 PASS。 |
| `GFX-VERIFY-r55` | 浏览器实测（agent-browser 会话 `gfx-r55-bbde1f8492a4`，临时 mock AI 网关 18383）+ `py_compile`/`node --check`/全量回归 | 第55轮三项交互优化：① 展台日期记忆：`web/showcase.html` 用 `gfx_showcase_date_v1`（`?dt=` 优先、`pagehide` 保存）、`web/detail.html` 展台态与 `gotoDate()` 同步写回，返回首页/刷新均恢复最后日期；② `web/detail.html` 新增 `#kline-reset`「还原」与 `resetKlineView()`，全部 Panel 主图/双副图右价格轴恢复 `autoScale:true`+默认 `scaleMargins`、`timeScale` 恢复 `rightOffset:6,barSpacing:6` 并 `reapplyKlineWindow()`，不改数据与 marker；③ `web/settings.js` 新增 `GSavedFilters`（`gfx_saved_filters_v1`，展台/模拟 iframe 共享），`web/showcase.html` 与 `web/simulator.html` 条件选股弹窗 AI 成功后显示「＋」保存自然语言与计划，chip 点击或刷新恢复后仅 `POST /api/sim/filter/run` 按当前日期重筛、不调 `/api/sim/filter/plan`；修复模拟 iframe 首载保存栏时序。实测展台 11-18→11-17 重筛首股 002905.SZ、模拟 11-18→11-19 重筛 30 只逐项与直调接口一致、拖纵轴后四界面（展台 iframe/普通 detail/两股对比/模拟 iframe）点击还原均恢复自适应与默认窗口且今/龙 marker 不变；`py_compile`、`node --check`（settings.js+五页内联脚本）、`verify_round2/9/35/36/39/40/42/46/51/53/54` 全 PASS。剩余风险：已保存计划依赖白名单字段；模拟页刷新后需点 chip 才切回条件模式。 |
| `GFX-VERIFY-r54` | 性能基线/复测 `artifacts/perf_before.json` vs `artifacts/perf_after.json`（`bench_round54.py`）+ 语义等价/回归 `verify_round54.py` + 浏览器实测（会话 `gfx-r54-after-2d5f67d14d11`） | 第54轮全站性能优化（业务口径零改动）：改 `app.py`（`_symbol_bundle`/`_STOCK_RESP_CACHE` 单股 K 线与最终 JSON 缓存、`_SCAN_CACHE`/`_LATEST_DAY_CACHE`/`_LHB_META_CACHE` 目录扫描缓存、`_CATALOG_INDEX` O(1) 名称检索、`_LIMITUP_CACHE` 6窗口合并一次聚合、`_lhb_index`/`_mainline_index` 查找表、`quantdb_has_increment` 3s TTL）、`sim_trade.py`（`_DUCK_CACHE` 复用主连接与视图、`_duck()` 返回 cursor 兼容 close、`_TRADING_DATES_CACHE`/`_STOCKS_BY6_CACHE`/`_DAY_FHSL_CACHE`/`_LHB_DAY_CACHE` 批量元数据替代逐条 LIKE+JOIN）、`web/detail.html`（`computeChips` 懒计算+单次遍历、rAF resize 节流）。13 端点×3 重复中位数总和 21.766s→1.190s（18.3×）：build_status 7.254→0.099s、sim_pool 3.129→0.032s、stock_week_bw 5.036→0.033s、stock_day_bw 0.940→0.028s、lhb_meta 0.483→0.037s、search 0.093→0.015s。浏览器 detail DCL 308→207ms、/api/stock 894→61ms、筹码首次计算 200~330→75ms 且加载期不再计算、longtasks 峰值 330→132ms、切周期/复权/重载「今」marker 正确、home/analysis/详情设置面板 console 无错误。语义等价：`verify_round54.py` 以 git HEAD 逐端点对比 46 例 diff=0、filter_pool 4 个兼容模式一致、computeChips Node 逐值一致；标准回归 `verify_round2/9/35/36/39/40/42/46/51/53` 全 PASS。剩余风险：周/月 `rank()` 在浮点并列下存在 DuckDB 并行之和尾差（HEAD 原有）、`filter_pool` limitup 模式两版均因 daily_bw 无 name 列报错（既有问题）。 |
| `GFX-VERIFY-r53` | 独立核验脚本 `verify_round53.py` + 浏览器实测（会话 `gfx-r53-2d5f67d14d11`）+ `py_compile`/`node --check`/全量回归 | 第53轮周/月 `fhsl_ma5` 改5周期滚动均值：仅改 `app.py::api_stock` 周/月 secondary 末尾的 `fhsl_ma5`（当前周期及前4个周期聚合 fhsl 的均值，不足5根沿用已有窗口均值、NULL 忽略同 SQL `avg() OVER ROWS 4 PRECEDING`）。独立 SQL 逐 bar 校验 3 股×周/月×前后复权 `fhsl/fhsl_ma5/rank_n/rank_total` 与日线整条 secondary 共 4161 项 fail=0；样例 000001.SZ 周 2026-12-14 fhsl=8.43928 / ma5=9.482144（近5周均值）、月 2026-12 fhsl=22.782077 / ma5=28.159119（近5月均值）；600376.SH 周线末根 ma5=30.360922（截图副图「5日均 30.36」一致）、前后复权一致。切日/周/月、切复权、刷新重载稳定、console/errors 无错误；`py_compile`、`node --check`（settings.js+detail 内联）、`verify_round2/9/35/36/39/40/42/46/51/53` 全 PASS。 |
| `GFX-VERIFY-r52` | 浏览器实测（agent-browser 会话 `gfx-r52-2d5f67d14d11`，拦截 `setMarkers` 只读探针）+ `node --check` + 全量回归 | 第52轮 周/月「今」标志补齐：仅改 `web/detail.html::Panel.refreshLhbMarkers()` 的 todayMarker 定位逻辑——日线仍 `bar.time===D`，周/月按当前日期所在周期区间包含判断（week：ISO 周一 `localDate(new Date(y,m,d-((getDay()+6)%7)))` 对齐 `bar.group`；month：`D.slice(0,7)` 对齐 `bar.group`），取该唯一 bar 的 `time` 作为 marker time，文本/样式/位置/显示条件与日线完全一致（`{position:'aboveBar',shape:'circle',color:'#00e5ff',size:1,text:'今'}`）。实测 D=2026-12-16：day=12-16、week=12-18、month=12-18 各恰 1 个；D=2026-11-18：day=11-18、week=11-20、month=11-30 各恰 1 个；切前/后复权、关龙虎榜开关（仅剩 1 个今 marker）、刷新重载均稳定，console 无错误；`node --check`（settings.js + detail 内联脚本）、`py_compile`、`verify_round2/9/35/36/39/40/42/46/51` 全 PASS。 |
| `GFX-VERIFY-r51` | 独立横截面核验脚本 `verify_round51.py` + 浏览器实测（agent-browser 会话 `gfx-r51-2d5f67d14d11`）+ `node --check` + `py_compile` | 第51轮两项改动：① 周/月副图换手率与分位数改按周期聚合：`app.py` 新增 `_period_sec_ranks(period)` 缓存（按连接对象身份失效），对 `daily_bw_view` 全市场按自然周/月分组、`SUM(fhsl)` 聚合、`rank() OVER(PARTITION BY grp ORDER BY sf DESC)` 排名、`count(*) OVER(PARTITION BY grp)` 样本数；`api_stock` 周/月分支 secondary 的 fhsl/rank_n/rank_total 由该缓存取（key=(group,symbol)），fhsl_ma5 沿用「组内日线5日均换手率均值」不变；日线口径/OHLC聚合/均线/其他指标零改动。实测 000001.SZ 周 2026-12-14 聚合 fhsl=8.43928（=5 日 2.384723+1.188927+1.40096+1.696695+1.767975）、rn=2242/rt=3193，月 2026-12 fhsl=22.782077/rn=2547/rt=3194，与独立 SQL 逐值一致；`verify_round51.py` 3 股×周/月×前后复权×全 bar 共 4161 项检查 fail=0（含前后复权 secondary 完全一致、日线末根等于 daily_bw_view 当日行、周/月 7 均线=聚合收盘滚动均值）。② 设置新增「默认 K 线复权」：`web/settings.js` 模块④加 `#gset-kline-adj`（forward/backward 两档、持久化 `gfx_kline_adj_v1`、emit 带 klineAdj），`web/detail.html` 首屏读 `defKlineAdj` 应用、settingschange 即时更新下拉并重载面板；实测默认未设置时 selectedIndex=-1 且 adj=backward，设 forward 后即时切 adj=forward 且刷新保持、clear 后回退 backward，`gset-kline-count` 仍严格 5 档 selectedIndex=-1 无回归。`py_compile`/`node --check`（settings.js+detail 内联脚本）=0、浏览器周线切 period 无 console 错误、截图确认周线换手/分位副图正常渲染。 |
| `GFX-VERIFY-r50` | 浏览器实测（agent-browser 会话 `gfx-r50-2d5f67d14d11`）+ `node --check` + `py_compile` + 全量回归 | 第50轮三项改动：① 周/月线均线按周期聚合计算（再按聚合收盘序列滚动均值）：`app.py::api_stock` 周/月分支删去「抄日线末根 ma」改为 bars 构建完后 `for n in MA_LIST: for i,b in enumerate(bars): win=[x.close for x in bars[max(0,i-n+1):i+1]]; b[f'ma{n}']=sum(win)/len(win)`，口径与日线 `build_data.py::avg(c) OVER ROWS BETWEEN n-1 PRECEDING` 一致、起始不足 n 根取已有根均值无 null；实测周线 560 根、月线 132 根 ×7 均线（5/10/20/30/60/120/250）全等于各自聚合收盘滚动均值，且与日线末根 ma5 明显不同（周 19.9474/月 19.3396/日 19.5382），前后复权两口径均验证。`app.py` 新增 `GET /api/trade_dates` 返回 `daily_bw_view` 全历史交易日，`sim_trade.py::trading_dates()` 由 `daily_counts_view` 改 `daily_bw_view`。② 交易日历截断修复：`web/detail.html` 的 `updateDateNav` 取日历源由 `/api/counts`（仅命中日 2643 条、11-20 截断）改 `/api/trade_dates`（2663 条、末日 2026-12-18），兼容字符串/对象两种返回；实测 11-20 下一日可点、11-23 上一日落到 11-20、12-18 下一日禁用，切日前方箭头整页重载 URL 同步。③ 龙虎榜改独立可拖动/缩放小窗：`web/detail.html` 删去贴 K 线的 `.lhb-box` fixed 定位改全局 `#lhb-win`（fixed left120/top72/700×360，标题栏拖动、右下把手缩放、min 240×140），「两股对比」按钮左侧新增 `#lhb-toggle` 开关，`toggleLhbWin()` 打开时按 `lastHoverT||lastHoverTime||D||rightEdgeTime()` 渲染、关闭清内容，hover 只更新内容不再自动弹窗/移出不再清空（持久窗口）；实测开关位置在两股对比左侧、点击开/关窗口 show 态与 clear 正确、标题栏拖动 +100/+60、把手缩放 +60/+50、鼠标移出内容保留 3898 字符/2 栏、命中日 603324.SH@11-20 显示真实龙虎榜数据（买入 7888.70 万/卖出 1.21 亿/净 -4164.32 万）、关闭再开内容重渲染，不遮挡 K 线版面（独立浮窗可拖至任意位置）。`py_compile`（app/sim_trade/filter_engine）=0、`node --check`（detail 内联脚本）=0、`verify_round2/9/35/36/39/40/42/46` 全 PASS。 |
| `GFX-VERIFY-r49` | 浏览器实测（agent-browser 会话 `gfx-r49-2d5f67d14d11`，档案 `p-20261222-113717-4e567f`）+ `node --check` + 全量回归 | 第49轮「今」字标记：全部 K 线界面复用 detail.html 的 `Panel`，在 `refreshLhbMarkers()` 统一注入。实测：① 详情主页 `detail?dt=2026-11-20` 初始「今」={time:2026-11-20,color:#00e5ff,aboveBar,circle} 恰 1 个（bar 延至 2026-12-18 但标记正确落 D 非末根）；② 点 `#dt-next`→D=2026-11-19，「今」从 11-18 移到 11-19、jinCount=1；③ 切股 002771.SZ→605577.SH 后「今」仍 D=11-19、jinCount=1；④ 日期选择器跳 11-10（整页重载）后「今」=11-10、jinCount=1；⑤ 两股对比右栏（similar 模式 002775.SZ）「今」=11-10、jinCount=1；⑥ 模拟看板 `#board-frame` iframe（dt=11-10）「今」=11-10、jinCount=1，`Sim.nextDay()`→D=11-11 后「今」=11-11、jinCount=1；⑦ 展台 `#sc-frame` iframe（dt=12-18）「今」=12-18、jinCount=1，`gotoDate('12-17')` 重载后「今」=12-17、jinCount=1。全程 `errors` 空、无 console 错误；`node --check`（detail 内联脚本）=0、`py_compile`/`verify_round9/35/36/39/40/42/46` 全 PASS。 |
| `GFX-VERIFY-r48` | 浏览器实测（agent-browser 会话 `gfx-r48-2d5f67d14d11`，档案 `p-20261222-092248-23a39f`）+ `node --check` + 全量回归 | 第48轮六项改动逐项实测：① 完全收起：`setPoolMode('collapsed')` 后 `.pool` display=none/宽高 0/styleWidth 空，写入 collapsed 宽度 480 也不占位（emit 回 both=300 是设置模块默认 poolMode 所致、非缺陷），切回 both 恢复 300px。② OCHL：模拟 iframe 内 `simShowTrade('2021-05-12')` 后 readout 文本「O 9.70 C 9.96 H 10.05 L 9.40」，与 bar.open/close/high/low 逐一吻合（000625.SZ@05-12 开22.56 收24.82 高24.82 低22.31；000650.SZ@05-11 开8.78 收9.69 高9.69 低8.70），切股切日同步。③ 首页游戏化：三按钮 `#btn-start/#btn-load/#btn-settings` flex-direction=column、y=215/279/343 纵向，默认三按钮同底色 rgb(17,23,34)、hover 仅悬停按钮变高亮 rgb(38,198,218)+weight700+translateY(-2px)，背景多层 radial/网格，读取档案卡片显示「当前档案日期：2021-05-12」(=last_date)。④ 交易记录：截页取 `#t-log table` 表头「操作 日期 股票简称 交易量 交易价格 交易费用」；000625 仅 1 行长安汽车买入、切到 000650 后仅 2 行仁和药业（卖出 05-12/买入 05-11），无他股记录。⑤ 自选股下一日效率：patch `Sim.applyFilter`/`Sim.api` 计数，holdings 与 watchlist 均 applyFilter=0、端点一致（next-date/advance/profile/price，不再重取当日股池），交替 6 轮耗时 491–787ms 同量级无系统性差异，功能一致。⑥ K线数量：下拉严格 120/360/540/720/960、未设置 selectedIndex=-1；选 360 后 localStorage=`360`、iframe `klineCount=360`、`klineWindow()`={before:288,after:72} 总 360、reapplyKlineWindow 即时重设可视窗口不重取数据（D 在末根时 span 288 是数据边界截断、非缺陷）。测试后 localStorage 已清空、console 无错误；`node --check`（settings.js/detail+simulator 内联脚本）全 0、`py_compile`/全量回归 PASS。 |
| `GFX-VERIFY-r47` | 浏览器实测（agent-browser 会话 `gfx-r47-2d5f67d14d11`）+ `node --check` + 全量回归 | 第47轮两项界面改动：① 当日信息框均线颜色复用主图 `MA_COLOR[n]`：实测默认股池末根 bar 与单股态 600519.SH 两页，MA5/10/20/60/120/250 名称 span 与数值 b 的 color 逐一等于 `maSeries[n].options().color`（#fff3a0/#f5c542/#ff9e64/#60a5fa/#34d399/#f472b6），主图 series 颜色未变。② 各模式默认宽度：设置模块③四模式各一输入框（84–600/留空自动），设 both=300/name=180/code=140/collapsed=95 后 `getPoolWidths()` 与 localStorage 一致且切模式 pool 宽逐一 300/180/140/95px；刷新后保持；拖动覆盖 420 后改设置→清覆盖并应用新宽 320；展台 iframe 同源读到 both=320 且 pool 宽 320px；清空 both 回退自动测量 250px 且其他模式不变。测试后 localStorage 已清空。`node --check`（settings.js/detail 内联脚本）=0，`py_compile`/`verify_round42/40/39/9/35/36/46` 全 PASS。 |
| `GFX-VERIFY-r46` | `verify_round46.py` + 浏览器实测（agent-browser 会话 `gfx-r46-2d5f67d14d11`）+ `node --check` + 全量回归 | 第46轮四项改动：① 条件选股代码统一按六位规范化：`filter_engine.py` 新增 `_CODE6_RE/_CODE6_LIKE_RE/_norm_code6()`，`validate_plan()` 对 symbol/code 字段 =/!=/IN/LIKE 的值去后缀取前6位并置 `code6=True`，`build_query()` 对 code6 字段用 `SUBSTR(expr,1,6)` 比较，`ai_plan()` 提示词要求六位无后缀；实测 000001/000001.SZ/600519/600519.SH 四种输入均命中同一只，count=1。② 交易模拟前复权口径：`sim_trade.py` 的 `close_price()/_close_map()` 由 `daily_bw_view` 改 `daily_fw_view`，`app.py` 新增 `GET /api/sim/price` 返回前复权价，`simulator.html` 的 `Sim.fwPrice()`+`currentStock()` 改从该接口取价（不再读随 adj 变化的 iframe bars）；实测 000650.SZ@2021-05-11 前复权 7.708/后复权 9.693，切 iframe adj 到 forward 后交易窗价仍 7.708、成交价/盈亏按前复权不变。③ 交易窗代码输入框：`.trade-head` 只留「模拟交易」，新增 `#trade-sym`（默认六位无后缀）+ `#trade-name` 右侧简称 + `#trade-code-msg`，`Sim.queryCodeInput()` 正则校验→`/api/search` 热查询→命中则 pinnedSymbol+loadStock+fwPrice+renderTradePanel 切换、失败仅提示不切换；实测默认 000650/仁和药业，填 600519→贵州茅台、000001.SZ→平安银行切换成功，999999→「未查询到该股票」、abc123→格式提示均不切换。④ 后台三图 tab+日期范围：新增 `.dash-chart-toolbar`（三 tab profit/asset/pos + 七档 all/1m/3m/6m/1y/2y/custom + 自定义起止），`renderDashChart()` 用 `applyChartRange()` 过滤 series 且只渲染当前一幅（`dashCharts` 恒1）；实测三 tab 切换 charts=1、基准日 2021-05-11 的 1m/3m/6m/1y/2y 起点为 04-11/02-11/2020-11-11/2020-05-11/2019-05-11、自定义 05-10~05-11 后三图 x 轴均只剩两天。`verify_round46.py` 7 项全 PASS，`py_compile`/`node --check` 与全量回归 PASS。 |
| `GFX-VERIFY-r45` | 浏览器实测（agent-browser 会话 `gfx-r45-2d5f67d14d11`）+ `node --check` + 全量回归 | 第45轮两项界面改动：① 所有股票池右边缘可拖动：`web/detail.html` 的 `.pool` 加 `.pool-resize` 把手（镜像 chip-resize）+ Panel 内 `poolUserWidth` 覆盖值，`applyPoolMode()` 有覆盖值时优先用它，双击把手恢复自动定宽；实测 detail 左池 250→330、右池 94→154、展台 iframe 池 250→320、模拟看板 iframe 池 250→300 均可拖动（pointerdown/move/up），拖动后 main 相应收窄、body 无横向溢出、股池条目数不变、滚动/简称点击/联动未受影响，双击恢复 250。② 展台龙虎榜龙字：`web/showcase.html` 的 `applyFilter` 在注入股池前 `await leftPanel.loadLhbDay()`，复用 detail 既有 `.lhb-badge`（`showLhb && lhbDayCodes`），实测 2026-12-18 展台「全部」池 3193 只中 49 只带龙字且与 `/api/lhb/day` 的 76 个上榜代码交集完全一致（49/49、无漏无误），「当日龙虎榜」模式 49/49 全带龙字、「当日游资榜」47/47 全带龙字，非上榜股票无龙字、其他界面（首页/分析页/模拟/普通 detail）未新增龙字，带龙字简称点击可正常切换个股。`node --check`（detail/showcase 内联脚本）/ `py_compile` / `verify_round42/40/39/9` 全 PASS。 |
| `GFX-VERIFY-r44` | 浏览器实测（agent-browser 会话 `gfx-r44-2d5f67d14d11`）+ `node --check` + 全量回归 | 第44轮两项修复：① 展台设置 ①–⑤ 即时生效：根因是设置弹窗由父页面 `showcase.html` 渲染、事件只派发在父 window，图表/面板在 `#sc-frame` 的 `detail.html` 内监听 iframe window，事件从未到达（simulator.html 早有 relay，展台缺失）；`showcase.html` 增加 `relayThemeToFrame`（先 `fw.GFXTheme.apply()` 再派发 `gfx-themechange`）+ `relaySettingsToFrame`（派发 `gfx-settingschange`）。实测主题切 pure 后父子 `data-theme`/`dark-mode` 同步、亮暗切换同步、股池展示改「仅代码」后 iframe 下拉同步且股池 3193 只不变、K线颜色/信息框/龙虎榜开关均派发到 iframe（探针捕获 3 次 `gfx-settingschange`，detail 含 `kline=single`/`pool=code`/`readout=true`），无 console 错误。② 纯净/银灰暗模式：`theme.css` 原生 pure/silver 为浅色且只有 `.light-mode` 亮色覆盖层，切暗只是移除该类、仍留浅色原生值；`theme.js::apply()` 暗态加 `dark-mode` 类、`theme.css` 新增 `:root[data-theme="pure"].dark-mode, :root[data-theme="silver"].dark-mode` 深色覆盖层（仅浅色主题生效、accent 保留）。实测 pure 暗态 `--bg=#0b0e14`、silver 暗态 `--bg=#0b0e14`/`--accent=#5a6b7b` 保留。`py_compile`/`node --check`/`verify_round42/40/39/9/35/36` 全 PASS。 |
| `GFX-VERIFY-others` | `verify_round2/4/5/7.py`、`quick_check.py`、`verify_lit.py`、`diag_limitup.py` | 历史轮次口径/亮暗/对比/涨停回归与诊断；改动对应模块后运行。 |
| `GFX-VERIFY-browser` | 手动/agent-browser | 真实浏览器验证界面交互、localStorage、iframe 模拟流程、设置弹窗等。 |

### 9.3 当前状态/交付提示

- 本索引依据 2026-12-23 的源码与数据（第55轮已更新）；`data/meta.json` 当前最大日期 2026-12-18。
- 最近完成轮次：第55轮 三项交互优化（展台日期记忆 / K线还原按钮 / 已保存自然语言选股条件）：仅改 `web/settings.js`（共享 `GSavedFilters`）、`web/detail.html`（`#kline-reset`/`resetKlineView` + 展台日期写回）、`web/showcase.html`（`gfx_showcase_date_v1` + 条件保存/一键重筛）、`web/simulator.html`（条件保存/一键重筛与首载渲染时序修复）；后端与数据口径零改动。详见 `GFX-VERIFY-r55`。此前第54轮 全站性能与交互流畅度优化（业务口径零改动）：13 端点中位数总和 21.766s→1.190s（18.3×），详情首次 DCL 308→207ms、/api/stock 894→61ms、筹码改懒计算 200~330→75ms，46 例接口语义等价 diff=0、标准回归全 PASS。详见 `GFX-VERIFY-r54`。此前第53轮 周/月副图「5日均换手率」改为5周期滚动均值：仅改 `app.py::api_stock` 周/月分支 `fhsl_ma5`，按时间顺序取当前及前4周/前4月聚合 fhsl 求均值（不足5根沿用窗口均值），日线与其余数据零改动。详见 `GFX-VERIFY-r53`。此前第52轮 周/月 K 线补齐「今」标志：仅改 `web/detail.html::Panel.refreshLhbMarkers()` 中 todayMarker 定位——日线 `bar.time===D`，周/月按 D 所在自然周/月区间包含（`bar.group` 为周一 ISO 日期 / `YYYY-MM`，与后端聚合同口径）定位唯一一根 bar，复用日线同一文本/样式/位置/显示条件。实测 D=2026-12-16 与 D=2026-11-18 两日 × 日/周/月 × 前后复权各恰 1 个「今」且位置正确、切周期/复权/刷新重载稳定、无 console 错误。详见 `GFX-VERIFY-r52`。此前第51轮 两项改动（周/月副图换手率与分位数按周期聚合 / 设置新增默认K线复权）：`app.py` 新增 `_period_sec_ranks()` 缓存，周/月 secondary 的 fhsl=当周/月日换手率之和、rank_n/rank_total=该聚合值全市场横截面排名/样本数（fhsl 恒取 `daily_bw_view`，前后复权一致），日线口径/OHLC/均线零改动；`web/settings.js` 模块④加「默认 K 线复权」两档（forward/backward，持久化 `gfx_kline_adj_v1`），`web/detail.html` 首屏应用 + settingschange 即时重载面板。实测 4161 项独立核验 fail=0、前后复权 secondary 一致、设置默认档与保存生效/回退均正确，详见 `GFX-VERIFY-r51`。此前第50轮 三项改动（周/月线均线按周期聚合计算 / 交易日历完整交易日修复11-20截断 / 龙虎榜独立可拖动缩放小窗+两股对比左侧开关）：`web/detail.html` 的 `updateDateNav` 日历源由 `/api/counts`（仅命中日、11-20 截断）改 `/api/trade_dates`（全历史交易日 2663 条），`app.py` 新增 `GET /api/trade_dates` 且 `api_stock` 周/月分支删「抄日线末根 ma」改按聚合收盘序列滚动均值（与日线 `avg(c) OVER ROWS BETWEEN n-1 PRECEDING` 同口径），`sim_trade.py::trading_dates()` 数据源改 `daily_bw_view`；龙虎榜从贴 K 线 fixed 框改全局 `#lhb-win` 独立浮窗（标题栏拖动、右下把手缩放、min 240×140），controls 中「两股对比」左侧新增 `#lhb-toggle` 开关，`toggleLhbWin()` 控制显隐、hover 只更新内容且移出不清空（持久窗口）。实测周/月线 7 均线全等于聚合收盘滚动均值且与日线末根不同、前后复权均验证；11-20 下一日可点/11-23 上一日落到 11-20/12-18 下一日禁用；龙虎榜开关位置/拖 +100+60/缩放 +60+50/移出内容保留/命中日真实数据/关闭再开重渲染全通过、不遮挡 K 线。详见 `GFX-VERIFY-r50`，`node --check`/`py_compile`/全量回归 PASS。此前第49轮 所有 K 线界面「今」字标注：全部 K 线界面（详情主页/两股对比右栏/展台 iframe/模拟看板 iframe）复用 `web/detail.html::Panel`，在 `refreshLhbMarkers()` 统一注入 `{time:D, aboveBar, circle, #00e5ff, text:'今'}`，仅当本面板 bars 含 D 时标注、早退与龙虎榜两分支都覆盖，setMarkers 全量替换使旧「今」字随刷新自动移除；三条下一日路径（普通 `gotoDate` 整页重载/模拟 `simAdvanceDate` 增量/展台 iframe 重载）均在更新 D 后重刷标记，故「今」字随下一日同步移动，切股/切日/重绘不丢失不重复。实测逐界面初始标注与下一日移动全通过、console 无错误，详见 `GFX-VERIFY-r49`，`node --check`/`py_compile`/全量回归 PASS。此前第48轮 六项改动（完全收起股池彻底不显示 / 当日信息框 OCHL / 模拟首页游戏化 / 交易记录按股票过滤表格 / 自选股下一日效率对齐 / 设置默认K线数量）：`web/detail.html` 把 `.pool.collapsed` 改 display:none 并在 `applyPoolMode` 清空内联宽、`renderReadout` 增加 O/C/H/L 四位读数（随切股切日同步）；`web/simulator.html` 首页多层渐变网格背景+hero 卡片、三按钮纵向默认同色仅 hover 高亮、读取档案卡片显示「当前档案日期」(=last_date)，`renderTradePanel` 交易记录按 `t.symbol===c.symbol` 过滤改表格（表头 操作/日期/股票简称/交易量/交易价格/交易费用）、`nextDay` 自选股与持仓股同走 `simAdvanceDate` 增量快分支；`web/settings.js` 模块新增加 `gfx_kline_count_v1` 五档（120/360/540/720/960），`web/detail.html::klineWindow/reapplyKlineWindow` 即时重设可视窗口。实测六项全通过、console 无错误，详见 `GFX-VERIFY-r48`，`node --check`/`py_compile`/全量回归 PASS。此前第47轮 两项界面改动（信息框均线颜色复用主图 / 按显示模式配置股池默认宽度）：`web/detail.html::renderReadout` 把 MA 名称与数值统一用主图颜色常量 `MA_COLOR[n]` 内联着色（唯一配置源、不改主图），`web/settings.js` 模块③四种展示模式各加默认宽度输入（84–600、留空自动）持久化 `gfx_pool_widths_v1`（按模式独立、互不串扰）、`emit()` 带 `poolWidths` relay 进 iframe，`web/detail.html::measurePoolWidth` 优先读该模式配置值、设置变更清 `poolUserWidth` 拖动覆盖。实测两页多股颜色与主图逐一一致、四模式宽度独立生效并保持、刷新与展台 iframe 同源生效、留空回退自动。详见 `GFX-VERIFY-r47`，`node --check`/`py_compile`/全量回归 PASS。此前第46轮 四项改动（条件选股六位代码规范化 / 交易模拟前复权口径 / 交易窗代码输入框 / 后台三图 tab+日期范围）：`filter_engine.py` 新增 `_norm_code6()` 把 symbol/code 字段的 =/!=/IN/LIKE 值去后缀取前6位、`build_query()` 用 `SUBSTR(expr,1,6)` 比较，带后缀与不带后缀均命中；`sim_trade.py` 的 `close_price()/_close_map()` 改读 `daily_fw_view`（前复权），`app.py` 新增 `GET /api/sim/price`，`simulator.html` 的 `Sim.fwPrice()/currentStock()` 统一从该接口取价，切 K线 adj 不影响成交价/盈亏/后台口径；交易窗 `.trade-head` 只留「模拟交易」，新增 `#trade-sym`（默认六位无后缀）/右侧 `#trade-name`/`#trade-code-msg`，`Sim.queryCodeInput()` 正则校验 + `/api/search` 热查询命中才切换、失败仅提示；后台新增 `.dash-chart-toolbar`（三 tab + 七档日期范围 + 自定义），`renderDashChart()` 用 `applyChartRange()` 过滤且只渲染当前一幅。实测见 `GFX-VERIFY-r46`，`verify_round46.py` 7 项全 PASS、`py_compile`/`node --check`/全量回归 PASS。此前第45轮 股池右边缘可拖动 / 展台龙虎榜龙字：`web/detail.html` 给 `.pool` 加 `.pool-resize` 把手（镜像 chip-resize）+ Panel 内 `poolUserWidth` 覆盖值（`applyPoolMode()` 优先用它、双击把手恢复自动定宽），拖动只改 pool 显示宽度、不改股池口径/筛选/排序/选择/滚动/联动；因所有股池（左/右对比/展台 iframe/模拟看板 iframe）共用 detail 的 `.pool` 代码，一处覆盖全部界面。`web/showcase.html` 的 `applyFilter` 在注入股池前 `await leftPanel.loadLhbDay()`（展台态跳过 detail 默认 loadPool，否则 lhbDayCodes 为空），复用 detail 既有 `.lhb-badge`（`showLhb && lhbDayCodes`）使当日上榜股票简称右侧显示带圈龙字，仅当日上榜显示、其他界面不变。浏览器实测见 `GFX-VERIFY-r45`，`node --check`（detail/showcase 内联脚本）/ `py_compile` / `verify_round42/40/39/9` 全 PASS。此前第44轮 展台设置即时生效 / 纯净银灰暗模式：`web/showcase.html` 增加 `relayThemeToFrame`（先 `fw.GFXTheme.apply()` 再在 iframe 派发 `gfx-themechange`）+ `relaySettingsToFrame`（在 iframe 派发 `gfx-settingschange`），覆盖设置 ①–⑤（主题/亮暗/股池展示/K线颜色/信息框）即时联动，修复「设置选了不生效」；`web/theme.js::apply()` 暗态给 html/body 加 `dark-mode` 类，`web/theme.css` 新增 `:root[data-theme="pure"].dark-mode, :root[data-theme="silver"].dark-mode` 深色覆盖层（仅浅色原生主题切暗生效、accent 保留），修复「纯净主题没有暗模式」。`node --check`（theme.js/showcase 内联脚本）/ `py_compile` / `verify_round42/40/39/9/35/36` 全 PASS，浏览器实测见 `GFX-VERIFY-r44`。此前第43轮 展台三项修复：`web/detail.html` 新增 `SHOWCASE_CTX`（`embed=showcase`），展台态返回链接改「← 返回首页」→`/`（`target=_top` 跳出 iframe）、日期切换保留 `embed=showcase`、跳过默认 `/api/day_hits` 加载以避免覆盖展台股池（消除自选股日期切换被刷成「当日全部股票」及二次刷新）；`web/showcase.html` 的 iframe src 带 `embed=showcase`，并在股池切换时复用 detail 的 `rightPanel.refreshSimilar()` 使两股对比右栏相似股池基准联动（与高收益分析界面同一 `/api/similar` 实现，不另起一套）。浏览器实测见 `GFX-VERIFY-r43`，`py_compile`/`node --check`/`verify_round42/40/39/9/35/36` 全 PASS。此前第42轮 设置接入 OpenAI 兼容 AI + 游资榜净买入降序 + A股主板展台：`web/settings.js` 左下设置新增⑦ AI 配置（provider/baseUrl/apiKey/model，`gfx_ai_config_v1`），`filter_engine.py` 新增运行时配置与实时 `/models` 拉取（SSRF 白名单、密钥不回显），`app.py` 新增 `/api/ai/config`/`/api/ai/models`/`/showcase`；`sim_trade.py` 的 `filter_pool` 新增 `all` 模式、yz 按 `net` 降序（NULL 最后），其余池排序不变；`web/home.html` 高收益分析左侧新增「A股主板展台」卡片（三卡布局），新建 `web/showcase.html` 用 iframe 复用 detail 版面并注入只读股池按钮条（全部/自选股/龙虎榜/游资榜/条件选股），无模拟账户 UI。浏览器实测见 `GFX-VERIFY-r42`，`verify_round42/40/39/9/35/36` 全 PASS。待用户：启动 xdpool 网关（`http://127.0.0.1:8383/v1`）并在设置中「获取模型」选定，才能启用自然语言选股（当前不伪造模型或结果）。此前第41轮 曲线自适应粒度 / 条件选股 / 自选股：`web/simulator.html` 三图共用 N≤120 日、≤500 月、≤1200 半年、>1200 年期末快照聚合（逐日表/API 全量不变）；「当日强势」改「条件选股」自然语言弹窗，`docs/FILTER.md` + `filter_engine.py` 白名单重建只读 SQL，AI 接口/模型/鉴权未配置时 503 阻塞不伪造结果；股池右侧加 `＋/－` 自选按钮（`gfx_watchlist_v1`）+「持仓股」右侧「自选股」池（`GET /api/watchlist/pool`）。验证 `verify_round40/39/9/35/36`、`py_compile`、`node --check` 全 PASS，浏览器实测见 `GFX-VERIFY-r41`。此前第40轮 后台入口与返回控件调整：`web/simulator.html` 将「后台看板」改为右上角「后台数据」（账户横条 `margin-left:auto`），后台页标题改「后台数据 · …」；进入后台后左上角「首页」切换为「返回看板」（`Sim.setHomeMode` + `Sim.closeDashboard`），删除后台卡片右上角 `#dash-close`/`.dash-back` 共 4 个返回按钮；四个 tab 下左上角返回均回到看板，看板态首页仍跳 `/`。验证：`node --check`/`py_compile`、`verify_round39/9/35/36` 全 PASS，浏览器实测见 `GFX-VERIFY-r40`。此前第39轮 多股模拟交易与界面补全：`sim_trade.py` 从单持仓改为 `positions` 字典多股持仓（T+1 按股独立、逐日 `holdings` 明细、钻石/资产/股池按多股计算，旧档案自动迁移并保留兼容字段）；`web/simulator.html` 新增独立持仓管理悬浮面板（逐股可一键切到卖出），后台看板「持仓明细/交易记录/数据统计」三 tab 全部实装，逐日收益表按持仓逐股展开；验证：`verify_round39.py` PASS，`verify_round9/35/36` 回归 PASS，`node --check`/`py_compile` 通过，浏览器实测多股下单/卖出/看板四 tab 均通过，详见 `GFX-VERIFY-r39`。此前第38轮 换手率分位数标红阈值可配置：`web/detail.html` 的 `IND_PARAM_DEFAULT` 增加 `rank:{hotPct:95}`，`openIndParamModal` 在 rank 设置弹窗新增「标红分位阈值（%）」输入（1–100、默认 95=原前 5%），`loadSubData` 按 `rankVal(b)>=hot` 着色；阈值持久化到 `gfx_ind_params_v1`，改后即时重算副图。验证：`node --check` detail.html 内联脚本通过，浏览器实测默认/改 99/重载/非法值/恢复默认均通过，详见 `GFX-VERIFY-r38`。此前第37轮两项界面修复见 `GFX-VERIFY-r37`（持仓下一日新增 K 线在右侧可见且首日不裁、看板三图分离与「名称 代码」），第36轮 5 项修复见 `GFX-VERIFY-r36`；`verify_round9.py`、`verify_round35.py`、`verify_round36.py` 在第37轮均 PASS。
- 已知待确认/缺口见 §3.6；若数据重建或轮次变更，先更新本节与相关条目。
- 后台任务：模拟服务与构建任务用后台进程启动时，任务结束必须关闭（含 app.py），避免残留进程占用 8765 端口。
