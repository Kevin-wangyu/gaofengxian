# gaofengxian — 数据文件、parquet/JSON/npz/DuckDB 读取入口与构建管线逐接口核对

> 仅文档产出；本次核对未改动任何现有数据、代码或前端功能，未启动常驻服务。
> 探测解释器：`D:\Softwares\miniconda3\envs\stock\python.exe`（pyarrow / duckdb / numpy），`$env:PYTHONIOENCODING='utf-8'`；探测方式为 `pyarrow.parquet.ParquetFile`（schema / 行数 / row_group / created_by）、DuckDB `min/max/count(DISTINCT)`、`json.load`、`np.load`。以下所有行数、dtype、日期范围、JSON 键与数组形状均为实测，未凭猜测填值。

## 0. 范围与约定

- 项目根 `PROJ = D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\gaofengxian`，`DATA = PROJ\data`；下文相对路径均相对 `PROJ`。
- `data/` 下共核对 **27 个文件**：根目录 19 个（含 2 个 DuckDB、10 个 Parquet、7 个 JSON）、`data/eltdx/` 4 个、`data/sim_trade/` 4 个；另核对 3 个外部源目录与 `gene_analysis/` 下 3 个被分析/回测脚本直接读取的派生文件（`market_bits.npz`、`bases.parquet`、`genes.parquet`）。
- 外部源目录按 `data/source_paths.json` 与 `build_*.py` / `eltdx_source.py` 实际引用核对：`D:\Users\KFish\Documents\Data\quantdb`、`D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\mainline-scraper\mainline_data`、`D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\lhb-scraper\lhb_data`。注意后两者位于 `projects\` 下，而非任务描述中的 `default-workspace\mainline_data` / `default-workspace\lhb_data`；`source_paths.json` 与代码记录的是 `projects\...` 路径（见 §11）。
- 口径标注规则：**[代码确认]** = 由脚本源码常量/公式直接确认；**[实测]** = 由实际文件 schema/统计确认；**[推断]** = 由代码与数据表现推断，源码无显式声明。

## 1. 数据文件总览

| 路径（相对 PROJ，除注明外） | 类型 | 行数 / 条目 | 日期范围（实测） | 生成 / 维护方 |
|---|---|---|---|---|
| `data/daily_bw.parquet` | Parquet | 7,769,843 × 40 列 | dt 2016-01-04 ~ 2026-12-18（2,663 日，3,402 股） | `build_data.py` + `filter_fields.py`；`eltdx_source.py` 增量补尾 |
| `data/daily_fw.parquet` | Parquet | 7,605,928 × 16 列 | dt 2016-01-04 ~ 2026-12-18（2,663 日） | `build_data.py`；`eltdx_source.py` 增量补尾 |
| `data/daily_counts.parquet` | Parquet | 2,643 × 2 列 | dt 2016-01-04 ~ 2026-11-20 | `build_data.py`；`eltdx_source.py`/`repair_eltdx_extras.py` |
| `data/day_hits.parquet` | Parquet | 133,108 × 2 列 | dt 2016-01-04 ~ 2026-11-20（2,643 日） | `build_data.py`；`eltdx_source.py` |
| `data/limitup_days.parquet` | Parquet | 7,424,809 × 3 列 | dt 2016-01-04 ~ 2026-12-18（2,663 日） | `build_data.py`；`eltdx_source.py` 增量补尾 |
| `data/lhb.parquet` | Parquet | 118,503 × 12 列 | day 2020-01-02 ~ 2026-12-25（1,685 日） | `build_lhb.py` |
| `data/mainline.parquet` | Parquet | 1,035 × 8 列 | day 2022-08-26 ~ 2026-12-25（1,035 日） | `build_mainline.py` |
| `data/shape_feats.parquet` | Parquet | 6,612,054 × 6 列 | dt 2017-01-11 ~ 2026-12-11（2,408 日，字符串） | `build_shapes.py` |
| `data/shape_pairs.parquet` | Parquet | 3,550,995 × 5 列 | dt 2017-01-11 ~ 2026-11-13（2,380 日，字符串） | `build_shapes.py` |
| `data/stocks.parquet` | Parquet | 3,402 × 6 列 | list_date 19901219 ~ 20261103（字符串） | `build_data.py` |
| `data/build.duckdb` | DuckDB | 34,851,794,944 bytes，30 张表 | 承载全量中间表（至 2026-12-18） | `build_data.py` / `filter_fields.py` |
| `data/build_shapes.duckdb` | DuckDB | 645,935,104 bytes，2 张表 | 2017-01-11 ~ 2026-12-11 | `build_shapes.py` |
| `data/meta.json` | JSON | 8 个顶层键 | date_min 2016-01-04 / date_max 2026-12-18 | `build_data.py:347-366` |
| `data/quantdb_state.json` | JSON | 6 个顶层键 | built_at 2026-12-19 | `app.py:1657` |
| `data/lhb_state.json` | JSON | 6 个顶层键 | built_at 2026-12-26（指纹 1,685 文件） | `app.py:1836` |
| `data/mainline_state.json` | JSON | 7 个顶层键 | last_month 2026-12 | `build_mainline.py:107-114` / `app.py` |
| `data/shape_meta.json` | JSON | 4 个顶层键 | —（2026-12-11 前批次） | `build_shapes.py:136-139` |
| `data/source_paths.json` | JSON | 3 组路径（current/options） | — | `app.py:397-414` 用户配置 |
| `data/stock_name_fallback.json` | JSON | 22 个代码→简称映射 | — | 手工维护常量，供 `build_data.py` |
| `data/eltdx/daily_bw.parquet` | Parquet | 15,939 × 40 列 | dt 2026-12-21 ~ 2026-12-25（5 日，3,193 股） | `eltdx_source.py` + `repair_eltdx_extras.py` |
| `data/eltdx/daily_fw.parquet` | Parquet | 15,939 × 16 列 | dt 2026-12-21 ~ 2026-12-25 | `eltdx_source.py` |
| `data/eltdx/limitup_days.parquet` | Parquet | 15,939 × 3 列 | dt 2026-12-21 ~ 2026-12-25 | `eltdx_source.py` |
| `data/eltdx/meta.json` | JSON | 11 个顶层键 | last_date 2026-12-25 / base_max_date 2026-12-18 | `eltdx_source.py` |
| `data/sim_trade/profiles.json` | JSON | 3 个模拟档配置 | start_date 2023-02-27 / 2026-12-14 等 | `sim_trade.py` |
| `data/sim_trade/p-*.json` ×3 | JSON | 每档状态与成交明细 | 事后逐日更新 | `sim_trade.py` |
| `gene_analysis/market_bits.npz` | NPZ | 4 数组 | 对齐 `daily_bw.parquet` 7,769,843 行（至 2026-12-18） | `gene_analysis_optimize.py:138` |
| `gene_analysis/bases.parquet` | Parquet | 55,733 × 45 列 | 代表碱基（高收益段）表 | `gene_analysis_1.py:292` |
| `gene_analysis/genes.parquet` | Parquet | 13,590 × 8 列 | g_start/g_end date32 | `gene_analysis_1.py:135` |

---

## 2. 外部源目录逐接口

### 2.1 `D:\Users\KFish\Documents\Data\quantdb`（quantdb 基线）

**出处**：`data/source_paths.json::quantdb.current`、`build_data.py:19-31`、`eltdx_source.py:57-65`、`app.py:430/1645`（`GFX_SRC_QUANTDB` 环境变量可覆盖）。`quantdb_state.json::path` 同值。

| 子接口（相对 quantdb 根） | 结构与实测 | 读取方 / 口径 |
|---|---|---|
| `1_kline_data\daily_backward\dt=YYYYMMDD\data.parquet` | 2,663 个 `dt=*` 目录，实测 `dt=20160104` ~ `dt=20261218`；末端目录 5,583 行；schema `symbol:string, time:timestamp[ns], open/high/low/close/volume/amount:double` | `build_data.py:24,126-140` 通配读取，取后复权生成 `daily_bw.parquet`；`eltdx_source.py:142-149` 用 `daily_unadjusted` 同日 close 计算复权因子 |
| `1_kline_data\daily_forward\dt=YYYYMMDD\data.parquet` | 同样 2,663 目录，同 schema | `build_data.py:25,126-140` 生成 `daily_fw.parquet` |
| `1_kline_data\daily_unadjusted\dt=YYYYMMDD\data.parquet` | 同样 2,663 目录，同 schema | `build_data.py:26,126-140` 生成 `ua` 表；`filter_fields.py` 计算自由流通市值；`eltdx_source.py` 计算 `hfq_f=bw.close/ua.close`、`qfq_f=fw.close/ua.close`；`gene_analysis_1.py:102` `ATTACH build.duckdb` 读 `build.ua` |
| `2_base_sector\trading_calendar\trading_days.parquet` | 2,672 行，`TradingDate:large_string, IsTradingDay:int64`（全部为 1），20160104 ~ 20261231 | `build_data.py:27,117-122` 过滤 `IsTradingDay = 1` 并生成 `pos`（交易日序号）；`eltdx_source.py:404` 重建增量时同样过滤 |
| `2_base_sector\instrument_detail\instrument_list.parquet` | 5,586 行 × 66 列；关键列 `Symbol, Name, HqDate, HSStockKind, J_zgb, BelongHS300, BelongHSGT, BelongRZRQ, BelongHasKQZ, IsSTGP, IsQuitGP, IsHKGP, J_start, FreeLtgb, ActiveCapital, emp_num...`；[实测] `Name` 按 UTF-8 解码为乱码（GBK 编码问题） | `build_data.py:28,50-55,99-111` 取 `Symbol,Name,J_start,FreeLtgb,IsSTGP,IsQuitGP` 并过滤 `MAIN_PREFIX=r"^(000|001|002|003|600|601|603|605)"`；乱码由 `stock_name_fallback.json` + `lhb.parquet` 简称兜底 |
| `3_financial_data\capital\*.parquet` | 5,559 个文件；实测 `000001.SZ.parquet` 51 行；schema `m_timetag:large_string, m_anntime:large_string, total_capital:int64, circulating_capital:int64, restrict_circulating_capital:int64, Symbol:large_string, circulating_b_shares:int64, circulating_h_shares:int64, free_float_shares:int64` | `build_data.py:29,71-76` 按 `arg_max(free_float_shares, m_timetag)` 取最新自由流通股本 `cap_fill` |

**更新方式**：全量扫描上述目录重算 `build.duckdb` 与全量 Parquet；`quantdb_state.json` 记录 `files=13550, max_mtime=1797662155.6339672, bytes=1134306315, built_at=2026-12-19`，由 `app.py:482` 读取指纹与目录对比决定是否需要重建；重建成功后 `app.py:1657` 写回新指纹。基 lines 数据本身只读，不被 eltdx 增量覆盖（`eltdx_source.py:93`）。

### 2.2 `D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\mainline-scraper\mainline_data`

- **出处**：`build_mainline.py:23`（`SRC = os.environ.get("GFX_SRC_MAINLINE") or PROJ.parent/"mainline-scraper"/"mainline_data"`）、`data/source_paths.json::mainline`、`data/mainline_state.json::path`。
- **结构**：85 个月度 JSON `????-??.json`（2020-01 ~ 2026-12）；`build_mainline.py:33-47` 按 `mtime,size` 扫描；每个文件顶层 `timeline`（列表），其中每项含 `date, emotion, temperature, overall_leader{name, code, raw, boards}`（`build_mainline.py:57-105` 实际抽取字段）。[代码确认]
- **时间范围**：`data/mainline.parquet` 覆盖 2022-08-26 ~ 2026-12-25，1,035 日；`gene_analysis_emotion_path.py:44/54` 与 `gene_analysis_report_emotion.py:123` 直接读取 `timeline` 并注明与 `mainline.parquet` 逐日一致。
- **依赖/调用**：`json.loads` / DuckDB `read_json_auto` 由 `build_mainline.py` 使用；状态见 `data/mainline_state.json`。

### 2.3 `D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\lhb-scraper\lhb_data`

- **出处**：`build_lhb.py:25`（`SRC = os.environ.get("GFX_SRC_LHB") or PROJ.parent/"lhb-scraper"/"lhb_data"`）、`data/source_paths.json::lhb`、`data/lhb_state.json::path`。
- **结构**：每日一个 JSON `????-??-??.json`，文件名为交易日（`day = stem`）；`build_lhb.py:32` 扫描；[实测] 实际目录含 1,687 个日文件（2020-01-02 ~ 2026-12-25）；`lhb_state.json` 指纹记录 `files=1685, bytes=138635964, built_at=2026-12-26`（见 §11 不一致项）。单日 JSON 内为龙虎榜条目列表，每项含 `code,name,chg,net,buy,sell,turn,reason,span,buy_seats,sell_seats` 等；`buy_seats/sell_seats` 经 `build_lhb.py:88-100::_norm_seats` 规范化为 `yz_name`（取 `g` 非空）。
- **时间范围 / 更新**：增量检测由 `app.py:550-584/1811-1850` 比对目录文件数与 mtime，触发 `build_lhb.py` 全量重建 `data/lhb.parquet`，成功后写 `lhb_state.json`。

---

## 3. `data/` 根目录 19 个文件逐接口详情

### 3.1 `data/daily_bw.parquet`（后复权日线 + 全派生字段，主宽表）

- **代码出处**：写出 `build_data.py:317-318`（`COPY ... TO 'data/daily_bw.parquet' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 122880, ORDER_BY symbol, dt)`），派生列由 `filter_fields.py:234-295` 回填；`app.py:269-298` 建 `daily_bw_view`；`eltdx_source.py:92-98::parquet_list` 拼双源读列表。
- **来源与生成**：quantdb `1_kline_data/daily_backward` → `bw` → `bw_ma` → `bw_sig` → `bw_turn`/`bw_valid`/`bw_rank` → `bw_sig2`/`bw_rank2` → `hits`/`hits2`/`hits3` → `seg_range`/`seg_window`/`seg_peak`/`cover_map`/`zone_map` → `bw_final` → `build_extras_table`/`merge_into_bw_final`（在 `build.duckdb` 内计算），再导出 Parquet。全量重建；`eltdx_source.py` 仅向 `data/eltdx/daily_bw.parquet` 写增量日，不改本基线文件。
- **输入参数**：`GFX_SRC_QUANTDB`（默认 `D:\Users\KFish\Documents\Data\quantdb`）；读取列见 §8；无 CLI 日期参数，按 quantdb 全目录扫描。
- **返回字段与结构 [实测]**：7,769,843 行，64 row_groups，869,139,096 bytes，`DuckDB version v1.5.6 (build 069cc9f9b5)` / ZSTD；无分区目录，排序 `(symbol, dt)`；40 列：
  - 基础 8：`symbol:string, dt:date32[day], open/high/low/close/volume/amount:double`
  - 均线 7：`ma5, ma10, ma20, ma30, ma60, ma120, ma250:double`
  - 换手/排名/段 8：`fhsl:double, fhsl_ma5:double, rank_n:int32, rank_total:int64, max20_gt50:bool, cover:bool, zone:int32, pos:int64`
  - 基因窗口 12：`limup_m1, limup_m3, limup_m6, limup_y1, limup_y2, limup_y3, lhb_m1, lhb_m3, lhb_m6, lhb_y1, lhb_y2, lhb_y3:int32`
  - `filter_fields.py` 派生 5：`free_float_mv, fhsl_pct, c70, c90, profit_pct:double`
- **时间范围与更新**：dt min 2016-01-04，max 2026-12-18，distinct 2,663，distinct symbol 3,402。基线全量重建由 `app.py:1645-1659` 触发并写 `quantdb_state.json`；尾部新交易日由 `eltdx_source.py` 写入 `data/eltdx/` 并由 `parquet_list()` 联合读取。
- **单位与计算口径 [代码确认]**：后复权价（quantdb `daily_backward` 原值）；`fhsl = volume / free_shares * 100`（%）；`fhsl_ma5` 为 5 行均值；`rank_n/rank_total` 为当日 `fhsl_ma5` 有效值排名/总数；`max20_gt50` 要求未来 20 交易日最高价 / 当日收盘 > 1.5（即 >50%），亮色区 `cover` 为相邻命中段 `pos` 间距 ≤10 合并后的覆盖区间，热点段 `zone` 为 2、段起点到段峰为 1、其余 0；`limup_*`/`lhb_*` 为 6 个自然日窗口内 `(is_limitup / on_lhb)` 次数（`m1/m3/m6/y1/y2/y3 = 30/90/180/365/730/1095` 天）；`free_float_mv = ua.close * free_shares / 1e8`（亿元）；`fhsl_pct = 100*(1-(rank_n-1)/rank_total)`（%）；筹码 `c70=(P85-P15)/(P85+P15)*100`，`c90=(P95-P5)/(P95+P5)*100`，`profit_pct` 为 close 以下筹码占比 ×100（三角分布按 `fhsl/100` 衰减，clip 0..0.95）。
- **依赖与调用示例**：
  ```python
  import duckdb
  con = duckdb.connect(":memory:")
  con.execute("CREATE VIEW daily_bw_view AS SELECT * FROM read_parquet(['<PROJ>/data/daily_bw.parquet', '<PROJ>/data/eltdx/daily_bw.parquet'])")
  df = con.execute("SELECT symbol, dt, close, fhsl FROM daily_bw_view WHERE dt = DATE '2026-12-18'").df()
  ```
  pandas 读取：`pd.read_parquet(ROOT / "data" / "daily_bw.parquet", columns=["symbol","dt","close",...])`（`gene_analysis_optimize.py:105-110`）。
- **已知限制与假设**：`eltdx/daily_bw.parquet` 的 `dt` 为 `timestamp[ns]` 而基线为 `date32[day]`， DuckDB 联合读取需按 `CAST(dt AS DATE)` 对齐（`eltdx_source.py:143-149`）；每日上限后 20 交易日无 `max20_gt50`，故 `daily_counts/day_hits` 止于 2026-11-20；`fhsl` 分母 `free_shares` 取最新 `cap_fill`，对历史段为 **[推断]** 静态股本近似。

### 3.2 `data/daily_fw.parquet`（前复权日线 + 均线）

- **代码出处**：`build_data.py:321-326`；`sim_trade.py:143-144`（交易与后台价格口径统一用前复权）；`app.py:269-298` 建 `daily_fw_view`。
- **来源与生成**：quantdb `1_kline_data/daily_forward` → `fw` → `fw_ma` → 导出；全量重建 + eltdx 增量补尾。
- **输入参数**：同 `build_data.py`，无额外 CLI 参数；分析脚本按需 `columns=[...]`。
- **返回字段与结构 [实测]**：7,605,928 行，62 row_groups，576,407,198 bytes，DuckDB v1.5.6 / ZSTD；16 列：`symbol:string, dt:date32[day], open/high/low/close/volume/amount:double, ma5/ma10/ma20/ma30/ma60/ma120/ma250:double`。
- **时间范围与更新**：dt 2016-01-04 ~ 2026-12-18（2,663 日）。行数比 `daily_bw` 少 163,915 行（复权源覆盖差异）。
- **单位与计算口径 [代码确认]**：前复权价（quantdb `daily_forward`）；均线为对应复权 close 的均值。
- **依赖与调用示例**：
  ```sql
  SELECT close FROM daily_fw_view WHERE symbol=? AND dt=CAST(? AS DATE)   -- sim_trade.py:217
  ```
- **已知限制与假设**：`eltdx_source.py` 用 `qfq_f = fw.close / ua.close` 在基线最后共同交易日把不复权增量换算为前复权价；起点日前的历史复权因子未重算（`eltdx_source.py:139-150`）。

### 3.3 `data/daily_counts.parquet`（每日亮色命中计数）

- **代码出处**：`build_data.py:333-335`（`COPY ... WHERE max20_gt50 FROM hits`）；`eltdx_source.py:302/311` 增量重建。
- **来源与生成**：`daily_bw` 的 `max20_gt50` 按 dt 聚合 `count(*)`；全量重建 / 增量日重算。
- **输入参数**：`dt` 过滤（增量时 `dt > bm`）。
- **返回字段与结构 [实测]**：2,643 行，1 row_group，9,557 bytes；`dt:date32[day], cnt:int64`。
- **时间范围与更新**：2016-01-04 ~ 2026-11-20（2,643 日，恰为 2,663 期减去需未来 20 日确认的末 20 期）。
- **单位与计算口径 [代码确认]**：`cnt` = 当日 `max20_gt50 = true` 的股票数（只计个股数，单位：只）。
- **依赖与调用示例**：`sim_trade.py:145` 建 `daily_counts_view`；`eltdx_source.py:311` 聚合增量 `inc` 写入。
- **已知限制与假设**：末 20 个交易日无统计值（未来窗口未完整）。

### 3.4 `data/day_hits.parquet`（每日亮色命中股票明细）

- **代码出处**：`build_data.py:338-340`；`eltdx_source.py:313`。
- **来源与生成**：`daily_bw` 中 `max20_gt50=true` 的 `(dt, symbol)` 明细；与 `daily_counts` 同源。
- **输入参数**：`max20_gt50` 过滤；增量 `CAST(dt AS DATE) > DATE '{bm}'`。
- **返回字段与结构 [实测]**：133,108 行，2 row_groups，157,607 bytes；`dt:date32[day], symbol:string`；与 `meta.json::hit_pairs=133108` 一致。
- **时间范围与更新**：2016-01-04 ~ 2026-11-20（2,643 日）。
- **单位与计算口径 [代码确认]**：一行 = 一个股票交易日的 `max20_gt50` 命中（未来 20 日最高价 / 当日 close > 1.5）。
- **依赖与调用示例**：`app.py:291` 建 `day_hits_view`；增量写入见 `eltdx_source.py:313`。
- **已知限制与假设**：同 §3.3，末端 20 日无数据；无 `hit_id` 主键，联合键 `(dt, symbol)` 唯一。

### 3.5 `data/limitup_days.parquet`（逐日涨停标记）

- **代码出处**：`build_data.py:158-163,343-344`；`eltdx_source.py:59/218/224`；`gene_analysis_optimize.py:114-118`。
- **来源与生成**：`ua` 按 `(symbol, dt)` 用 `lag(close)` 与前收比较，全量重建；增量新交易日写入 `data/eltdx/limitup_days.parquet`。
- **输入参数**：`vol > 0 AND prev_c IS NOT NULL`；`c >= round(prev_c * 1.098, 2) - 0.01`。
- **返回字段与结构 [实测]**：7,424,809 行，61 row_groups，1,529,408 bytes；`symbol:string, dt:date32[day], is_limitup:bool`。
- **时间范围与更新**：2016-01-04 ~ 2026-12-18（2,663 日）；增量联合读取 `['data/limitup_days.parquet','data/eltdx/limitup_days.parquet']`。
- **单位与计算口径 [代码确认]**：不复权（`ua`）涨停阈值 **1.098**（`round(prev_c * 1.098, 2) - 0.01`）；布尔标记；注意与 `app.py` 的 1.095 涨停判定不同（见 §9、§11）。
- **依赖与调用示例**：`pd.read_parquet(ROOT/"data"/"limitup_days.parquet", columns=["symbol","dt","is_limitup"])`；`eltdx_source.py:59` `WHERE is_limitup IS TRUE`。
- **已知限制与假设**：不含 ST 5%、科创/创业 20% 差异化涨幅，统一 9.8% 阈值（[代码确认] 常量固定）。

### 3.6 `data/lhb.parquet`（龙虎榜明细）

- **代码出处**：`build_lhb.py:25-100`；写出见 `build_lhb.py` DuckDB COPY；`app.py:550-584/1811-1850` 增量触发。
- **来源与生成**：外部 `lhb_data\????-??-??.json` 全量重建（幂等，`day = 文件名`）；`_norm_seats` 归一买卖席位为 `yz_name`。
- **输入参数**：`GFX_SRC_LHB` 或 `source_paths.json::lhb.current`；单日 JSON 全量扫描。
- **返回字段与结构 [实测]**：118,503 行，1 row_group，41,327,750 bytes；12 列：`day:date32[day], code:string, name:string, chg:double, net:double, buy:double, sell:double, turn:double, reason:string, span:int32, buy_seats:string, sell_seats:string`。席位列为序列化 JSON 字符串。
- **时间范围与更新**：2020-01-02 ~ 2026-12-25，distinct `day` = 1,685；由 `app.py` 根据外部目录指纹变化触发重建并写 `lhb_state.json`。
- **单位与计算口径 [代码确认/推断]**：`code` 为 6 位代码（无 `.SZ/.SH` 后缀，与 `daily_bw.symbol` 关联需 `split('.')[0]`，见 `gene_analysis_optimize.py:119-122`）；`net/buy/sell` 为龙虎榜金额（[推断] 元，源码未显式写单位换算）；`chg` 涨跌幅（[推断] %）；`turn` 换手率；`span` 榜单类型/跨度代码（[推断]，原 JSON 字段直出）。
- **依赖与调用示例**：
  ```sql
  SELECT DISTINCT code, day FROM read_parquet('<PROJ>/data/lhb.parquet') ORDER BY code, day  -- build_data.py:191
  ```
  `sim_trade.py:647` 按日缓存 `lhb_view` 行以避免重复扫 39MB 文件。
- **已知限制与假设**：`lhb_state.json` 指纹（1,685 文件 / built_at 2026-12-26）落后于实际目录 1,687 文件；`code` 6 位与基线 `symbol` 带后缀格式不一致；席位列需二次 JSON 解析。

### 3.7 `data/mainline.parquet`（主线情绪/温度/龙头）

- **代码出处**：`build_mainline.py:23-114`。
- **来源与生成**：外部 `mainline-scraper\mainline_data\????-??.json` 的 `timeline` 列表，按 `month` 汇总后覆盖写出；增量由 `app.py:1955-2080` 依据目录 mtime/size 变化触发。
- **输入参数**：`GFX_SRC_MAINLINE` 或 `source_paths.json::mainline.current`；抽取 `date, emotion, temperature, overall_leader.{name,code,raw,boards}`。
- **返回字段与结构 [实测]**：1,035 行，1 row_group，20,778 bytes；8 列：`day:date32[day], month:string, emotion:string, temperature:int32, leader_name:string, leader_code:string, leader_raw:string, leader_boards:int32`。
- **时间范围与更新**：2022-08-26 ~ 2026-12-25，distinct `day` = 1,035（逐日唯一）；`emotion` 分布 [实测]：情绪退潮期 244、情绪修复期 232、情绪冰点期 173、情绪高潮期 151、情绪降温期 101、情绪升温期 88、情绪混沌期 45、空串 1；`temperature` 5 ~ 501；`leader_name` 1,035 行全非空；[实测] `leader_code` 与 `leader_boards` 全为 NULL。
- **单位与计算口径 [实测/推断]**：`temperature` 为整数温度值（1~501 区间，[推断] 源站温度分，无换算代码）；`day` 相对回测常取 `t-2` 情绪（`backtest_r12_overnight.py:281` 注 "t−2 情绪"）。
- **依赖与调用示例**：
  ```python
  ml = pd.read_parquet(ROOT / "data" / "mainline.parquet")  # backtest_strategy_txt.py:98
  ```
  `app.py` 建 `mainline_view`（仅文件存在时）；`gene_analysis_emotion_path.py:44` 读 `day,emotion,temperature`。
- **已知限制与假设**：仅 2022-08-26 起有数据，`backtest_strategy_txt.py:11` 明确此前不臆造温度、回测从温度覆盖首日开始；`leader_code/leader_boards` 整列为空，不可用于龙头代码统计；脚本注释中的 "2026-12-18 / 1,030 日" 为旧批次文本，实际文件已更新到 1,035 日 / 2026-12-25。

### 3.8 `data/shape_feats.parquet`（形态特征）

- **代码出处**：`build_shapes.py:79-80`（`COPY ... TO 'data/shape_feats.parquet'`）；`app.py:285` 建 `shape_feats_view`。
- **来源与生成**：`build_shapes.duckdb::feat` 由 `daily_bw.parquet` 计算（滞后 5/10/20/30/60/120/250 日 close 与 TR14），全量重建。
- **输入参数**：`SIM_THRESHOLD=0.80`、`TOP_N=50`（`build_shapes.py:24-25`）；特征过滤 `c5/c250/atr14raw IS NOT NULL`（`L63`）。
- **返回字段与结构 [实测]**：6,612,054 行，54 row_groups，195,524,356 bytes；`symbol:string, dt:string, short:double, atr14:double, mid:double, long:double`。
- **时间范围与更新**：dt（字符串）2017-01-11 ~ 2026-12-11，distinct 2,408 日；无分区目录。
- **单位与计算口径 [代码确认]**：`short_pct = (p5+p10+p20+p30+p60)/5.0`，`atr14 = avg(TR14)/c*100`，`mid_pct = p120`，`long_pct = p250`（均为相对百分比）；`scale = greatest(1.0, stddev_samp)`。
- **依赖与调用示例**：`build_shapes.py:104-122` 使用 `feat` 表和 `scale` 表做相似度；`app.py` 以后续视图接入前端形态选股。
- **已知限制与假设**：`dt` 为字符串（非 date32），与基线日期比较需显式转换；只覆盖至 2026-12-11，落后于 `daily_bw` 的 2026-12-18。

### 3.9 `data/shape_pairs.parquet`（形态相似对）

- **代码出处**：`build_shapes.py:128-135`（pyarrow 写出）。
- **来源与生成**：`feat` 表自连接，`sim = exp(-0.5 * d2)`，`d2 = sum(((X_a - X_b)/scale)^2)`，筛 `sim >= 0.80`，每 `(dt, symbol)` 按 `(d2, symbol)` 取 `TOP_N = 50`。
- **输入参数**：`SIM_THRESHOLD=0.80`, `TOP_N=50`；候选条件 `sims >= 0.80`。
- **返回字段与结构 [实测]**：3,550,995 行，4 row_groups，60,582,944 bytes，`parquet-cpp-arrow version 19.0.1`；`dt:string, symbol:string, other:string, dist:double, sim:double`。
- **时间范围与更新**：2017-01-11 ~ 2026-11-13（2,380 日字符串）；全量重建，不随 eltdx 增量更新。
- **单位与计算口径 [代码确认]**：`dist` 为标准化欧氏距离平方 `d2`，`sim` 为 `(0,1]` 相似度（0.80 阈值）。
- **依赖与调用示例**：`app.py:286` 建 `shape_pairs_view`。
- **已知限制与假设**：日期末端 2026-11-13 显著早于形态特征 2026-12-11 与主行情 2026-12-18；`dt` 字符串类型。

### 3.10 `data/stocks.parquet`（股票池主数据）

- **代码出处**：`build_data.py:99-111,329-330`；`eltdx_source.py:101-110/166-171`。
- **来源与生成**：quantdb `instrument_list.parquet` 过滤 `MAIN_PREFIX` + `J_start` 作为 `list_date` + `FreeLtgb` 作为 `free_shares` + `IsSTGP` 作为 `is_st` + `cap_fill` 补 `free_shares` + `lhb`/`stock_name_fallback.json` 补名称；全量重建。
- **输入参数**：`GFX_SRC_QUANTDB`；主板代码前缀 `^(000|001|002|003|600|601|603|605)`。
- **返回字段与结构 [实测]**：3,402 行，1 row_group，82,995 bytes；`symbol:string, name:string, list_date:string, free_shares:int64, is_st:string, is_delisted:string`。[实测] `list_date` 为 `YYYYMMDD` 字符串，范围 19901219 ~ 20261103；`is_st`：`'0'` 3,261 / `'1'` 141；`is_delisted` 全为 `'0'`。
- **时间范围与更新**：随 `build_data.py` 全量重建；`eltdx_source.py::universe()` 以此表定义增量股票池（`6` 开头映射 `sh`，其余 `sz`）。
- **单位与计算口径 [代码确认]**：`free_shares` 单位为股（来自 `FreeLtgb` 或 `cap_fill.free_float_shares`，与 `volume / free_shares * 100` 换算 `%` 一致）；`is_st`/`is_delisted` 为字符串 `'0'/'1'`。
- **依赖与调用示例**：
  ```sql
  SELECT symbol FROM read_parquet('.../data/stocks.parquet') ORDER BY symbol   -- eltdx_source.py:106
  ```
- **已知限制与假设**：`is_delisted` 全 0，已退市股在池中仍标未退市；`name` 依赖兜底表修正 quantdb GBK 乱码，兜底表仅 22 只。

### 3.11 `data/build.duckdb`（全量构建中间表库）

- **代码出处**：`build_data.py:34,42-45`；`filter_fields.py:161-223` 读取本库逐 symbol 回填；`eltdx_source.py` / `repair_eltdx_extras.py` 构造临时库。
- **来源与生成**：`duckdb.connect(DATA/"build.duckdb")`，`SET threads=10`、`memory_limit='14GB'`、`preserve_insertion_order=false`；全量重建（表 `CREATE OR REPLACE`），不追加。
- **输入参数**：见 §2.1 quantdb 各子目录与 `data/lhb.parquet`、`data/stock_name_fallback.json`。
- **返回字段与结构 [实测]**：34,851,794,944 bytes，main schema 30 张表、0 个用户视图：
  - `bw, bw_extras, bw_final, bw_ma, bw_rank, bw_rank2, bw_sig, bw_sig2, bw_turn, bw_turn2, bw_valid`：约 7,769,843 行/表
  - `fw, fw_ma`：7,605,928 行/表；`ua, ua_lag, limitup_days`：7,424,809 行/表
  - `hits, hits2, hits3`：133,108 行/表；`cover_map`：148,629 行
  - `seg_peak, seg_range`：13,709 行；`seg_window`：417,661 行
  - `hist, stocks`：3,402 行；`snap`：3,194 行；`cal`：2,672 行；`cap_fill`：4 行
- **时间范围与更新**：承载 2016-01-04 ~ 2026-12-18 全量中间结果；只有重建 quantdb 基线时更新，eltdx 增量不写入本文件。
- **单位与计算口径**：同 §3.1（本库是 `daily_bw.parquet` 的计算过程）。
- **依赖与调用示例**：
  ```python
  con = duckdb.connect(str(DATA / "build.duckdb"))   # build_data.py:42
  ```
  `gene_analysis_1.py:102` 以 `ATTACH ... (READ_ONLY)` 读取 `build.ua`；`filter_fields.py` 通过 `duckdb.connect(db_file)` 逐 symbol 读取。
- **已知限制与假设**：体积约 34.9 GB，`filter_fields.py` 将本库绝对路径硬编码为流式输入源，导致 eltdx 增量日派生字段为 NULL，需 `repair_eltdx_extras.py` 修复（§7.4）。

### 3.12 `data/build_shapes.duckdb`（形态计算中间库）

- **代码出处**：`build_shapes.py:32-34`。
- **来源与生成**：`duckdb.connect(DATA/"build_shapes.duckdb")`，`SET threads=8`、`memory_limit='12GB'`；由 `daily_bw.parquet` 全量建 `feat` 与 `scale`。
- **输入参数**：`daily_bw.parquet`、`SIM_THRESHOLD=0.80`、`TOP_N=50`。
- **返回字段与结构 [实测]**：645,935,104 bytes，2 张表：
  - `feat`：6,612,054 行，`symbol VARCHAR, dt VARCHAR, short_pct DOUBLE, atr14 DOUBLE, mid_pct DOUBLE, long_pct DOUBLE`
  - `scale`：1 行，`ss, sa, sm, sl DOUBLE`（实测 `ss=11.272405279190233, sa=1.6759858252676798, sm=32.712923102162634, sl=50.37441813534043`）
- **时间范围与更新**：2017-01-11 ~ 2026-12-11；仅 `build_shapes.py` 全量重建时更新。
- **单位与计算口径**：同 §3.8。
- **依赖与调用示例**：`build_shapes.py:104-122` 在库内完成相似度自连接；导出至 `shape_feats.parquet` / `shape_pairs.parquet` 后由 `app.py` 视图读取。
- **已知限制与假设**：`dt` 字符串；只保存标准化 scale，不保存原始 OHLC。

### 3.13 `data/meta.json`（基线元数据）

- **代码出处**：`build_data.py:347-366`。
- **来源与生成**：`build_data.py` 成功重建后写出，含 8 个顶层键 [实测]：`rows_bw=7769843, stocks=3402, days=2672, hit_days=2643, hit_pairs=133108, date_min="2016-01-04", date_max="2026-12-18", caliber={...}`。
- **`caliber` 子键**：`universe`（主板前缀股票池）、`price`（后复权）、`max20_gt50`（未来 20 日最高 / close > 1.5）、`fhsl`、`fhsl_ma5`、`rank_total`、`lit`、`limitup`（涨停 1.098 阈值）等文本口径说明。
- **输入参数**：无；由构建过程统计值写入。
- **时间范围与更新**：`date_min/date_max` 对应基线 quantdb 覆盖；随 `build_data.py` 全量重建更新，eltdx 增量不更新本文件。
- **依赖与调用示例**：`json.loads((DATA/"meta.json").read_text(encoding="utf-8"))`。
- **已知限制与假设**：`days=2672` 来自 `cal` 表（trading_days 全部 `IsTradingDay=1`，含 20261231 未来日期），而 `daily_bw` 实际有行情的 distinct dt 为 2,663；两者相差 9 日（[推断] 日历含无行情交易日/未来日期）。

### 3.14 `data/quantdb_state.json`（quantdb 重建指纹）

- **代码出处**：`app.py:430-482,1657-1659`。
- **来源与生成**：`app.py` 成功执行 `build_data.py` 后写入 `{**cur, "built_at": date.today().isoformat()}`；`cur` 由目录扫描得到文件数、最大 mtime、总字节数。
- **顶层键 [实测]**：`files=13550, max_mtime=1797662155.6339672, bytes=1134306315, path="D:\\Users\\KFish\\Documents\\Data\\quantdb", built_at="2026-12-19"`。
- **输入参数**：`quantdb` 目录路径（`source_path("quantdb")`）。
- **时间范围与更新频率**：事件驱动（用户触发/检测到 quantdb 目录指纹变化），非固定周期；重建成功后清 `app.py` 全部内存缓存并重建 DuckDB 视图。
- **依赖与调用示例**：`app.py:482` `return json.loads(QUANTDB_STATE_FILE.read_text(encoding="utf-8"))`。
- **已知限制与假设**：仅存单一指纹，不记录逐文件哈希；`max_mtime` 为 Unix 秒。

### 3.15 `data/lhb_state.json`（龙虎榜重建指纹）

- **代码出处**：`app.py:550-584,1811-1850`。
- **来源与生成**：`app.py` 成功执行 `build_lhb.py` 后写入 `{**cur, "built_at": date.today().isoformat()}`（L1836-1838）；失败时仅更新内存 `LHB_STATE["last_ok/last_error/log"]`，不写状态文件。
- **顶层键 [实测]**：`files=1685, max_mtime=1798251418.8658483, bytes=138635964, path="D:\\Users\\KFish\\Documents\\deepseek-harness\\default-workspace\\projects\\lhb-scraper\\lhb_data", built_at="2026-12-26"`。
- **时间范围与更新频率**：外部目录文件数/mtime 变化时触发全量重建；实际目录已有 1,687 个日文件（至 2026-12-25），指纹落后 2 个文件（§11）。
- **依赖与调用示例**：`app.py:584` 读文件，`app.py:1862` 返回 `{**st, ...}` 给 API。
- **已知限制与假设**：无逐文件校验；`running/last_ok/last_error/log/finished_at` 仅内存态。

### 3.16 `data/mainline_state.json`（主线增量状态）

- **代码出处**：`build_mainline.py:25,33-47,107-114`；`app.py:1955-2080`。
- **来源与生成**：月度 JSON 扫描结果写入；顶层键 [实测]：`last_month="2026-12", last_mtime, last_size, files`（85 个月文件映射）, `path="D:\\Users\\KFish\\Documents\\deepseek-harness\\default-workspace\\projects\\mainline-scraper\\mainline_data", built_at`。
- **输入参数**：`GFX_SRC_MAINLINE` 或 `source_paths.json::mainline.current`。
- **时间范围与更新频率**：按 `last_month + last_mtime + last_size` 检测月度文件更新后重建 `mainline.parquet`；非固定周期。
- **依赖与调用示例**：`json.loads((DATA/"mainline_state.json").read_text(encoding="utf-8"))`（`app.py:1981`）。
- **已知限制与假设**：`files` 仅记录每月 JSON 的 mtime/size，不校验日级 timeline 内容；`app.py` 另维护内存 `MAINLINE_STATE` 的运行日志字段。

### 3.17 `data/shape_meta.json`（形态参数与 scale 记录）

- **代码出处**：`build_shapes.py:136-139`。
- **顶层键 [实测]**：`sim_threshold=0.8, top_n=50, scale={short: 11.272405279190233, atr14: 1.6759858252676798, mid: 32.712923102162634, long: 50.37441813534043}, definition="..."`（定义说明字符串）。
- **来源与生成**：`build_shapes.py` 写出 `build_shapes.duckdb::scale` 的同时写本 JSON。
- **时间范围与更新**：与 `build_shapes.py` 全量重建同步；无日期键。
- **依赖与调用示例**：`app.py` / 文档读取参数与标准化 scale。
- **已知限制与假设**：`scale` 是构建批次统计值，若重跑 `build_shapes.py` 会变化；当前值对应 `shape_feats.parquet` 的 6,612,054 行批次。

### 3.18 `data/source_paths.json`（外部源路径配置）

- **代码出处**：`app.py:360,397,414` 读写；`eltdx_source.py:41-65` 读取；`build_*.py` 通过 `GFX_SRC_*` 环境变量或默认路径定位。
- **顶层键 [实测]**：`quantdb, lhb, mainline` 三组，每组含 `current` 与 `options`（候选路径列表）。当前值：
  - `quantdb.current = D:\Users\KFish\Documents\Data\quantdb`
  - `lhb.current = D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\lhb-scraper\lhb_data`
  - `mainline.current = D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\mainline-scraper\mainline_data`
- **来源与生成**：前端/API 配置写入（`app.py:414` `SOURCE_CFG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2))`）。
- **输入参数**：用户所选源路径；`eltdx_source.source_dir()` 还使用 `eltdx.current` 键（缺省回退 `DATA/eltdx`）。
- **时间范围与更新**：用户切换数据源时更新；非自动定时。
- **依赖与调用示例**：`json.loads(SOURCE_CFG_FILE.read_text(encoding="utf-8"))`（`app.py:397`）。
- **已知限制与假设**：`eltdx_source.py` 读取 `quantdb.current` 失败时回退固定绝对路径 `D:\Users\KFish\Documents\Data\quantdb`；`build_data.py` 只认环境变量 `GFX_SRC_QUANTDB` 或固定默认路径，不直接解析 `source_paths.json`（由 `app.py:1645` 注入环境变量）。

### 3.19 `data/stock_name_fallback.json`（退市股简称兜底）

- **代码出处**：`build_data.py:31,82-97`。
- **结构 [实测]**：22 个 6 位代码 → 简称的 JSON 对象，如 `"000022":"深赤湾A"` 等（含 000033/000043/000418/000511/000693/000748/000916/000979/002018/002070/002143/002477/002680/600005/600270/600401/600432/600656/600680/600747/600806）。
- **来源与生成**：手工维护，用于修正 quantdb `instrument_list.parquet::Name` GBK 乱码与退市股名称缺失；`build_data.py` 将其与 `lhb.parquet` 中 `arg_max(name, day)` 合并生成 `name_pairs` 写入 `stocks.parquet`。
- **输入参数**：无；构建时全表读取。
- **时间范围与更新**：静态文件，不含日期；需人工增删。
- **依赖与调用示例**：`json.loads(NAME_FALLBACK_FILE.read_text(encoding="utf-8"))`（`build_data.py`）。
- **已知限制与假设**：仅覆盖 22 只，其余乱码/缺失股票仍依赖龙虎榜简称或保留乱码。

---

## 4. `data/eltdx/`（eltdx 在线增量，4 个文件）

### 4.1 增量机制总览

**出处**：`eltdx_source.py:1-706`、`repair_eltdx_extras.py:1-106`、`app.py` 对应 API。

- **来源**：`eltdx.Client().bars.get(codes, period="day", adjust="none", count=25, all_pages=False)`（`eltdx_source.py:113-136`）；批量每 100 只一组；`volume = float(b.volume_lots)*100`、`amount = round(float(b.amount)/1e4, 2)`（单位：股、万元）。
- **生成方式**：基线 quantdb Parquet 只读不覆盖，仅补 `dt > max(base_max_date, meta.last_date)` 的新交易日（`eltdx_source.py:207`）；`plan()` 只读探查，`ITEMS=("kline_bw","kline_fw","limitup","indicators","chips","genes")`（L30）。增量复权通过基线最后共同交易日 `hfq_f = bw.close/ua.close`、`qfq_f = fw.close/ua.close` 换算（`_overlap_factors`, L139-150）。代码中另有写 `source_dir()/daily_counts.parquet` 的增量聚合逻辑（`eltdx_source.py:302/311`），但当前 `data/eltdx/` 目录未落地该文件。
- **联合读取入口**：`eltdx_source.py:92-98::parquet_list(base_name, inc_name)` 返回 `[ '<DATA>/<base_name>', '<source_dir>/<inc_name>' ]`，**quantdb 基线在前、eltdx 增量在后**；`app.py:269-298`、`sim_trade.py:141-150` 与 `repair_eltdx_extras.py` 全部经此函数构造 `read_parquet([...])`。
- **`data/eltdx/meta.json` [实测]**：`ok=true, skipped=false, dates=["2026-12-21"..."2026-12-25"], date_range=["2026-12-21","2026-12-25"], last_date="2026-12-25", base_max_date="2026-12-18", rows={"daily_bw.parquet":15939,"daily_fw.parquet":15939,"limitup_days.parquet":15939}, symbols=3193, updated_at="2026-12-25T16:14:46", source="eltdx"`（11 个顶层键）。由 `eltdx_source.py` 在增量成功后写入；`base_max_date()` 读基线 `daily_bw.parquet` 的最大 dt（L75）。
- **状态/更新频率**：事件驱动（在线探测到新交易日时手动/API 触发，`plan()` 先用 `000001` count=10 快速短路 L200-203）。

### 4.2 `data/eltdx/daily_bw.parquet`

- **结构 [实测]**：15,939 行，1 row_group，2,913,778 bytes，`parquet-cpp-arrow version 19.0.1`（pandas 写）；40 列与 `data/daily_bw.parquet` 同名，但 `dt:timestamp[ns]`，`rank_n/rank_total/zone/pos:int64`（基线为 `int32/int64/int32/int64`），`limup_*/lhb_*:int32`，其余 `double/bool`；含 pandas schema metadata（`index_columns: []`）。
- **时间范围**：2026-12-21 ~ 2026-12-25，5 distinct dt，3,193 distinct symbol（15,939/3,193 ≈ 5）。
- **来源与口径**：前复权/后复权按 `_overlap_factors` 换算；17 个 `EXTRA_COLUMNS`（`filter_fields.py:32`）曾为 NULL，由 `repair_eltdx_extras.py` 修复。
- **调用示例**：`read_parquet(['.../data/daily_bw.parquet', '.../data/eltdx/daily_bw.parquet'])`；对齐日期需 `CAST(dt AS DATE)`。
- **已知限制与假设**：增量日 `max20_gt50`/`cover`/`zone` 依赖未来 20 日窗口，增量落地时无法回填；`dt` 类型与基线不同；股票池仅 3,193 只，少于基线 3,402 只（`eltdx_source.py::universe()` 映射或在线数据覆盖差异）。

### 4.3 `data/eltdx/daily_fw.parquet`

- **结构 [实测]**：15,939 行，1 row_group，1,332,932 bytes；16 列与基线 `daily_fw.parquet` 同名，`dt:timestamp[ns]`，其余 `symbol:string` + OHLCV/amount/ma5..ma250 `double`。
- **时间范围**：2026-12-21 ~ 2026-12-25。
- **口径**：前复权价由 `qfq_f` 换算；`sim_trade.py:144` 的 `daily_fw_view` 联合读取本文件，因此交易价格口径已覆盖至增量末端。
- **已知限制与假设**：`dt` 类型差异同上。

### 4.4 `data/eltdx/limitup_days.parquet`

- **结构 [实测]**：15,939 行，1 row_group，34,420 bytes；`symbol:string, dt:timestamp[ns], is_limitup:bool`。
- **时间范围**：2026-12-21 ~ 2026-12-25。
- **口径**：由增量不复权价按 1.098 阈值判定；`eltdx_source.py:224` 用 `(symbol, dt)` 三文件键判重。
- **已知限制与假设**：`dt` 类型差异；与 `daily_bw` 增量对齐需 `CAST`。

---

## 5. `data/sim_trade/`（模拟交易状态，4 个文件）

- **出处**：`sim_trade.py:23-24`（`DATA=PROJ/data`, `TRADE_DIR=DATA/"sim_trade"`）；`sim_trade.py:120-199` 行情入口；`sim_trade.py` 各 API 读写档位 JSON。
- **依赖**：模拟行情取 `daily_bw_view`（`fhsl`）、`daily_fw_view`（成交/盈亏价）、`daily_counts_view`、`stocks_view`、`lhb_view`（全部经 `ES.parquet_list`），交易日历 `trading_dates()` = `SELECT DISTINCT strftime(dt,'%Y-%m-%d') FROM daily_bw_view ORDER BY dt`（L187-189）。
- **时间范围 / 更新**：每交易日按 `trading_dates()` 推进，逐笔买/卖追加至 `trades` 数组并更新 `cash/positions/diamonds/last_date/updated_at`；非批量构建产物。

### 5.1 `data/sim_trade/profiles.json`

- **结构 [实测]**：列表，3 个档位配置，每项键 `id, name, initial_cash, stamp_rate, start_date, created_at`：
  - `p-20261222-112116-6d9c01`「2万哥」`initial_cash=20000.0, stamp_rate=0.0, start_date="2023-02-27"`
  - `p-20261222-211238-0565b9`「r54-equivalence」`initial_cash=1000000.0, stamp_rate=0.0001, start_date="2026-12-14"`
  - `p-20261223-102528-031867`「r55验证」`initial_cash=100000.0`
- **已知限制与假设**：`stamp_rate` 可分档不同（0 与 0.0001）；档位以 `id` 关联独立状态文件。

### 5.2–5.4 `data/sim_trade/p-*.json`（3 个档位状态文件）

- **顶层键 [实测]**：`id, cash, positions, today_buys, position, trades, stock_stats, diamonds, last_date, today_buy, cleared, updated_at`。
- **成交明细 `trades[]` 键 [实测]**：`id, date, side, symbol, name, quantity, price, amount, fee, stamp_tax, commission, cash_after, realized_pnl, diamonds_earned`。
- **单位与口径**：`price` 取 `daily_fw_view.close`（前复权，代码确认 `sim_trade.py:143`）；`stamp_rate` 按档位用于 `stamp_tax`；`quantity` 为股数（[推断]，由 `amount=quantity*price` 关系）；`diamonds/diamonds_earned` 为项目自定义积分（[推断]，源码无单位说明）。
- **已知限制与假设**：JSON 单文件整读整写，非数据库；`last_date` 表示已结算到的交易日；`position` 与 `positions` 并存（历史/当前持仓表达，[推断]）。

---

## 6. `gene_analysis/` 派生读取入口（npz + 2 parquet）

### 6.1 `gene_analysis/market_bits.npz`

- **代码出处**：写出 `gene_analysis_optimize.py:132-138`；读取 `gene_analysis_optimize.py:98-102`、`gene_analysis_daily_trends.py:28`、`gene_analysis_emotion_path.py`、`gene_analysis_limitup_refine.py:73`、`gene_analysis_ohlc_path.py:29`、`gene_analysis_ohlc_path_20.py:30`、`gene_analysis_r12_universe_path.py:28`、`gene_analysis_reclassify_pattern.py:187`、`backtest_r12_overnight.py:33`、`backtest_strategy_txt.py:48`、`backtest_strategy_txt_v1.py:45`、`fix_research_errors.py:31`、`research_gaps_1_3_5_8.py:57`。
- **来源与生成**：`np.savez`，从 `daily_bw.parquet`（全市场 38+ 条件列）、`limitup_days.parquet`、`lhb.parquet` 计算 194 条布尔条件并按行 `np.packbits(..., bitorder="little")` 位压缩；存在缓存则直接复用（`L97-103`），缓存校验 `names == NAMES`。
- **返回字段与结构 [实测]**：4 个数组：
  - `bm`: `(194, 971231)` `uint8`，194 个条件 × `ceil(7769843/8)=971231` 字节（末 5 bit 补零）
  - `bcover`: `(971231,)` `uint8`，`daily_bw.cover` 位压缩；解包后 `sum = 148,629`（与 `build.duckdb::cover_map` 行数一致）
  - `names`: `(194,)` `<U11`，条件注册表名，前 5 个 `['C>MA5','C>MA10','C>MA20','C>MA30','C>MA60']`
  - `nu`: `()` `int64`，值 `7,769,843`（对应 `daily_bw.parquet` 行数）
- **时间范围与更新**：与 `daily_bw.parquet` 对齐（2016-01-04 ~ 2026-12-18）；仅在 `gene_analysis_optimize.py` 手动重跑且缓存缺失/注册表变化时重建，eltdx 增量不会自动更新本 npz。
- **单位与计算口径 [代码确认]**：位集 1=条件成立；`bitorder="little"`；`nu` 为有效行数，使用时需 `np.unpackbits(bm, axis=1, bitorder="little")[:, :NU]`（`L143`）。
- **调用示例**：`_z = np.load(OUT/"market_bits.npz"); BM=_z["bm"]; BCOVER=_z["bcover"]; names=_z["names"].tolist(); NU=int(_z["nu"])`。
- **已知限制与假设**：研究/回测脚本硬编码此缓存，故其样本截止 2026-12-18，不含 eltdx 的 2026-12-21~25 增量日。

### 6.2 `gene_analysis/bases.parquet` 与 `gene_analysis/genes.parquet`

- **代码出处**：写出 `gene_analysis_1.py:135,292`；读取 `gene_analysis_2.py:20-21`、`gene_analysis_condA.py:22-23`、`gene_analysis_search.py:25-26`、`gene_analysis_optimize.py:32`、`gene_analysis_limitup_refine.py:24`、`gene_analysis_emotion_path.py:202`、`gene_analysis_reclassify_pattern.py:73`。
- **结构 [实测]**：
  - `bases.parquet`：55,733 行 × 45 列，`symbol:string, gid:double, base_rank:int64, dt:string, pos:int64, open/high/low/close/volume/amount:double, ma5..ma250:double, fhsl/fhsl_ma5:double, rank_n:int32, rank_total:int64, is_limitup:bool, on_lhb:bool, name:string, free_shares:int64, free_float_mv/fhsl_pct/profit/c70/c90/p50:double, limup_m1..y3:int32, lhb_m1..y3:int32, future3_lhb:bool`。
  - `genes.parquet`：13,590 行 × 8 列，`symbol:string, gid:double, g_start:date32[day], g_end:date32[day], n_days:int64, n_hit:double, g_lo:int64, g_hi:int64`。
- **来源**：由 `gene_analysis_1.py` 从 `daily_bw.parquet`（max20_gt50 亮色段）、`stocks.parquet`、`limitup_days.parquet`、`lhb.parquet`、`build.duckdb(ua)` 汇算得到；194 条条件身份卡见 `gene_analysis_search.py:429`。
- **已知限制与假设**：不是 `data/` 官方产物；`bases.parquet` 中 `fhsl_pct`、`free_float_mv` 与全市场 `daily_bw.parquet` 同名字段存在差异（`gene_analysis_report_optimize.py:320` 明确提示），回测/研究不可混用。

---

## 7. 构建管线与更新方式

### 7.1 全量基线管线（quantdb → build.duckdb → 全量 Parquet）

`app.py:1645-1659` 注入 `GFX_SRC_QUANTDB=str(source_path("quantdb"))` 调用 `build_data.py`（超时 3600s）：
1. `build_data.py:42-76` 建 `build.duckdb`，导入 `snap`（instrument_list）、`cap_fill`（capital）、`name_pairs`（lhb + fallback）、`stocks`、`cal`、`bw/fw/ua`。
2. `build_data.py:158-291` 逐层生成 `limitup_days`、7 条均线、`max20_gt50`、`fhsl`/`fhsl_ma5`、排名、亮色段、`cover_map`、`zone_map`、`bw_final`。
3. `filter_fields.py:234-295` `build_extras_table()` / `merge_into_bw_final()` 回填 17 个派生列（6 窗口 × 2 基因 + `free_float_mv, fhsl_pct, c70, c90, profit_pct`）。
4. `build_data.py:317-366` 导出 6 个 Parquet + `meta.json`。
5. `app.py:1656-1674` 成功后写 `quantdb_state.json::built_at` 并清空 `_con`/扫描/行情/LHB/涨停/主线/评分等全部缓存。
- **模式**：全量重建（非增量）。

### 7.2 龙虎榜与主线管线

- `build_lhb.py`：外部 `lhb_data` 全部日 JSON → `data/lhb.parquet`（全量幂等重建），由 `app.py:1811-1850` 触发并写 `lhb_state.json`。
- `build_mainline.py`：外部 `mainline_data` 月度 JSON `timeline` → `data/mainline.parquet`（全量覆盖写，依据 `mainline_state.json` 指纹决定是否执行），`app.py:2033-2067` 写内存日志。

### 7.3 形态管线

`build_shapes.py`：`data/daily_bw.parquet` → `build_shapes.duckdb::feat + scale` → `shape_feats.parquet` + `shape_pairs.parquet` + `shape_meta.json`。全量重建，独立于 eltdx 增量。

### 7.4 eltdx 增量管线与派生列修复

- `eltdx_source.py:191-255 plan()`：只读探查待补日期 / 标的 / 数据项，不写入。
- `eltdx_source.py` 执行阶段：在线抓取 `adjust="none"` 日线（25 根）→ 按 `_overlap_factors` 复权 → 写 `data/eltdx/{daily_bw,daily_fw,limitup_days}.parquet` 与 `meta.json`。
- `repair_eltdx_extras.py:1-106`：因 `filter_fields.py::_stream_tasks` 硬编码连接 `build.duckdb`（不含增量日），导致 eltdx 增量 `daily_bw.parquet` 的 17 个 `EXTRA_COLUMNS` 全为 NULL；本脚本用 `ES.parquet_list` 的基线+增量双源 Parquet 与 `ua` 构造最小 `_repair.duckdb`，重跑 `build_extras_table()` 后仅替换这 17 列，断言无 NULL。
- 联合读取：`app.py:269-298`、`sim_trade.py:124-158`（cache key 含 `eltdx` 目录及内部 parquet 的 `st_mtime_ns`）均通过 `ES.parquet_list()` 建视图；`sim_trade.invalidate_views()`（L166-176）在增量落地后强制重建。

---

## 8. 脚本读取入口逐脚本清单（读哪些文件、哪些列）

### 8.1 构建 / 服务 / 交易脚本

| 脚本 | 读取的数据文件与列 / 入口（行号） | 写出 |
|---|---|---|
| `build_data.py` | quantdb `daily_backward/daily_forward/daily_unadjusted/dt=*/data.parquet` 全列 (`symbol,time,open,high,low,close,volume,amount`, L24-26/126-151)；`trading_days.parquet(TradingDate,IsTradingDay)` L27/117；`instrument_list.parquet(Symbol,Name,J_start,FreeLtgb,IsSTGP,IsQuitGP)` L28/50-55；`capital/*.parquet(m_timetag,free_float_shares,...)` L29/71-76；`data/lhb.parquet(code,name,day)` L30/82-97；`data/stock_name_fallback.json` L31 | `data/build.duckdb`、`data/{daily_bw,daily_fw,daily_counts,day_hits,limitup_days,stocks}.parquet`、`data/meta.json` |
| `filter_fields.py` | 通过 `duckdb.connect(db_file)` 读 `build.duckdb`（或 `_work.duckdb`）中 `bw_final`、`stocks`、`limitup_days`、`ua`、`cal`（L161-223）；`EXTRA_COLUMNS` L32 | 回填 `bw_extras`/`bw_final`，支撑 `daily_bw.parquet`；提供 `backfill` CLI L303 |
| `build_shapes.py` | `data/daily_bw.parquet` 的 `symbol,dt,close,high,low`（滞后 5..250 + TR14，L48-63） | `data/build_shapes.duckdb`、`data/{shape_feats,shape_pairs}.parquet`、`data/shape_meta.json` |
| `build_lhb.py` | 外部 `lhb_data/????-??-??.json` 全量（L32-63） | `data/lhb.parquet` |
| `build_mainline.py` | 外部 `mainline_data/????-??.json::timeline(date,emotion,temperature,overall_leader)`（L23/57-105）、`data/mainline_state.json` | `data/mainline.parquet`、`data/mainline_state.json` |
| `eltdx_source.py` | `data/stocks.parquet(symbol)` L106/169；`data/daily_bw.parquet`、`data/daily_fw.parquet`、`data/eltdx/*.parquet`（`symbol,dt`, L145-160）；quantdb `daily_unadjusted/dt=<bm>/data.parquet(symbol,time,close)` L142-149；`data/source_paths.json` L41-65；`data/meta.json`/`data/eltdx/meta.json` | `data/eltdx/{daily_bw,daily_fw,limitup_days}.parquet`、`data/eltdx/meta.json`、`data/eltdx/daily_counts.parquet`（修复流程） |
| `repair_eltdx_extras.py` | 经 `ES.parquet_list` 读基线+增量 `daily_bw.parquet`、`daily_fw.parquet`、`limitup_days.parquet`、`stocks.parquet`、quantdb `daily_unadjusted` L39-70 | 仅替换 `data/eltdx/daily_bw.parquet` 的 17 个 `EXTRA_COLUMNS` |
| `filter_engine.py` | `daily_bw_view.close`（t−3 基准价，L50-54）、`limitup_view.is_limitup`（L815） | 选股条件/评分结果，不写数据文件 |
| `app.py` | `source_paths.json` L360/397；`quantdb_state.json` L430/482；`lhb_state.json` L550/584；`mainline_state.json` L1955/1981；`con()` L269-298 建 8 个视图：`daily_bw_view, daily_fw_view, stocks_view, daily_counts_view, day_hits_view, limitup_view, shape_feats_view, shape_pairs_view`，以及按需 `lhb_view, mainline_view` | 状态 JSON 与 API 响应 |
| `sim_trade.py` | `_master_duck()` L124-158：`daily_bw_view`（`fhsl` L690/752/804）、`daily_fw_view`（`close` L217、L230）、`daily_counts_view`、`stocks_view(name,fhsl)`、`lhb_view`（按日缓存 L647）；`trading_dates()` L187-189；`data/sim_trade/profiles.json` 与各 `p-*.json` | 更新 `data/sim_trade/p-*.json` |

### 8.2 `gene_analysis_*.py` 与 `backtest_*.py`（只读消费）

| 脚本 | 读取文件与列（行号） |
|---|---|
| `gene_analysis_1.py` | `data/daily_bw.parquet`（`symbol,dt,pos,open,high,low,close,volume,amount,ma5..ma250,fhsl,fhsl_ma5,rank_n,rank_total,max20_gt50,cover,zone`）L42；`data/stocks.parquet(*)` L93；`data/limitup_days.parquet(*)` L96；`data/lhb.parquet(*)` L99；`ATTACH data/build.duckdb READ_ONLY` 读 `build.ua`；写出 `gene_analysis/{bases,genes}.parquet` L135/292 |
| `gene_analysis_2.py` | `gene_analysis/bases.parquet`、`gene_analysis/genes.parquet`（全列）L20-21 |
| `gene_analysis_condA.py` | `bases.parquet`、`genes.parquet` L22-23 |
| `gene_analysis_search.py` | `bases.parquet`、`genes.parquet` L25-26；`results_condition_A.json` L27 |
| `gene_analysis_optimize.py` | `bases.parquet` L32、`results_condition_A.json` L33；命中缓存读 `market_bits.npz(names,nu,bm,bcover)` L97-102；否则 `daily_bw.parquet(symbol,dt,close,cover + ma{m} + fhsl,rank_n,rank_total,free_float_mv,fhsl_pct,c70,c90,profit_pct + 12 个 limup_*/lhb_*)` L105-110、`limitup_days.parquet(symbol,dt,is_limitup)` L114、`lhb.parquet(code,day)` L119，写 `market_bits.npz` L138 |
| `gene_analysis_daily_trends.py` | `market_bits.npz(names,nu,bm)` L28；`daily_bw.parquet(symbol,dt,high,close)` L37 |
| `gene_analysis_emotion_path.py` | `../mainline-scraper/mainline_data/????-??.json::timeline` L44；`bases.parquet` L202；`daily_bw.parquet(symbol,pos,close)` L242、`(symbol,dt,pos,open,high,low,close)` L264 |
| `gene_analysis_limitup_refine.py` | `bases.parquet` L24，`results_condition_A.json` L25，`results_optimize.json` L26，`market_bits.npz(names,nu,bm,bcover)` L73 |
| `gene_analysis_ohlc_path.py` / `_20.py` | `market_bits.npz` L29 / L30；`daily_bw.parquet(symbol,dt,open,high,low,close)` L36 / `(symbol,open,high,low,close)` L37 |
| `gene_analysis_r12_universe_path.py` | `market_bits.npz` L28；`daily_bw.parquet(symbol,dt,open,high,low,close)` L36 |
| `gene_analysis_reclassify_pattern.py` | `daily_bw.parquet(symbol,dt,pos,open,high,low,close)` L49；`bases.parquet` L73；`market_bits.npz` L187 |
| `fix_research_errors.py` | `market_bits.npz` L31；`daily_bw.parquet(symbol,dt,open,high,low,close)` L37；`mainline.parquet(day,emotion)` L199 |
| `research_gaps_1_3_5_8.py` | `market_bits.npz` L57 及 `daily_bw.parquet` |
| `backtest_r12_overnight.py` | `stocks.parquet(symbol,name)` L28；`market_bits.npz` L33；`daily_bw.parquet(symbol,dt,open,high,low,close)` L39；`mainline.parquet` L58 |
| `backtest_strategy_txt.py` / `_v1.py` | `daily_bw.parquet(symbol,dt,open,high,low,close,ma5,ma10,ma20,ma120,ma250,free_float_mv,fhsl_pct,c70,profit_pct,limup_m1,cover,zone,pos,max20_gt50)` L39 / L36；`market_bits.npz` L48 / L45；`daily_bw.parquet(symbol,dt)` L57 / L54；`mainline.parquet` L98 / L95；`stocks.parquet(symbol,name)` L107（v1 无该读取） |

---

## 9. 单位与计算口径汇总（标明确认强度）

| 项目 | 阈值 / 公式 | 标注 |
|---|---|---|
| 行情复权 | `daily_bw` = 后复权（`daily_backward`）；`daily_fw` = 前复权（`daily_forward`）；`sim_trade` 成交价用前复权；eltdx 增量不经复权拉取，按基线末日 `bw.close/ua.close`、`fw.close/ua.close` 换算 | [代码确认] |
| 价格 / 成交量 / 成交额 | quantdb OHLC 与复权价为元（[推断]，无换算代码）；`volume` 为股（eltdx `volume_lots * 100`）；`amount` 为万元（eltdx `float(amount)/1e4`，`round(...,2)`） | [代码确认] eltdx 换算；单位中文名 [推断] |
| 涨停标记 `limitup_days.is_limitup` | 不复权 `ua`：`c >= round(prev_c * 1.098, 2) - 0.01`，且 `vol>0`、`prev_c IS NOT NULL` | [代码确认] `build_data.py:158-163` |
| 平台涨停判定 `classify_limitup_board` | `cl >= pc * 1.095` 为前提；`eps = 0.0005*pc`；一字板 `abs(op-cl)<=eps & abs(hi-cl)<=eps & abs(lo-cl)<=eps`；T字板 = 开/高=涨停、最低 < 涨停（`lo < cl - eps`）；地天板 `lo <= pc*0.9/1.1*1.01`；下影 ≥ 2×实体 → 长下影板（影 ≥3×实体且实体/pc*100<3 称锤头板）或长下影板；影 < 2×实体 → 大阳板 `(cl/op-1)*100 >= 5`，否则普通实体板 | [代码确认] `app.py:80-108` |
| 研究/回测涨停形态 | 一字=开盘涨幅>9% 且最低涨幅≥9%；T字=开盘涨幅≥7% 非一字；大阳=开盘涨幅<7%（后复权前收）；`backtest_r12_overnight.py:78` `lim=c>=p*1.095`；`backtest_strategy_txt.py:293` `k=1` 涨停 `high/c0-1 > 0.098`，开板打板 `c0*1.095` | [代码确认] |
| 连板与 R12 score | 连板数按 `c0 >= prev_c*1.095` 递推（`app.py:140-160`）；`_r12_score_at`：仅一字/T字，`ma5 = mean(closes[i-4:i+1])`, `twenty_pct = (c0/c20-1)*100`, `ma5_pct = (c0/ma5-1)*100`, `score = twenty_pct + ma5_pct + 10*lb`, 低热 `twenty_pct<40.0 and ma5_pct<8.0` | [代码确认] `app.py:111-137` |
| 亮色 / 覆盖 / 分区 | `max20_gt50`：未来 20 交易日 `max(lead(high,1..20))/c > 1.5`（>50%）；命中段 `pos` 间距 ≤10 合并；`cover` 覆盖段全部 `pos`；`zone=2` 覆盖、`1` 段起点→段峰、`0` 其余 | [代码确认] `build_data.py:178-291` |
| 换手与排名 | `fhsl = volume / free_shares * 100`（%）；`fhsl_ma5` 5 行均值；`rank_n/rank_total` 当日 `fhsl_ma5` 有效值排名/比例；`fhsl_pct = 100*(1-(rank_n-1)/rank_total)`（%） | [代码确认] `build_data.py:201-226`、`filter_fields.py:143-146` |
| 基因窗口 | 6 窗口 `m1/m3/m6/y1/y2/y3 = 30/90/180/365/730/1095` 自然日，含当日 `[dt-(days-1), dt]`，统计 `is_limitup` / `on_lhb` 次数 | [代码确认] `filter_fields.py:29-30,107-113` |
| 自由流通市值 / 筹码 | `free_float_mv = round(ua_c * free_shares / 1e8, 2)`（亿元）；`c70=(P85-P15)/(P85+P15)*100`；`c90=(P95-P5)/(P95+P5)*100`；`profit_pct` = close 以下筹码占比 ×100；三角筹码分布按 `fhsl/100` 衰减并 clip 至 0..0.95 | [代码确认] `filter_fields.py:36-91,135-140` |
| 形态相似度 | `short_pct=(p5+p10+p20+p30+p60)/5`、`atr14=avg(TR14)/c*100`、`mid_pct=p120`、`long_pct=p250`；`scale=greatest(1.0,stddev_samp)`；`d2=sum(((X_a-X_b)/scale)^2)`，`sim=exp(-0.5*d2)`，阈值 `0.80`，每键 `TOP_N=50` | [代码确认] `build_shapes.py:24-25,48-122` |
| 基准价与涨停基因条件 | `filter_engine.py` 基准价 = `daily_bw_view.close[t-3]`（锚点日前第 3 个交易日），`(锚点close/前3日close-1)*100`；涨停基因窗口口径为前收×1.098 自然日含当日 | [代码确认] `filter_engine.py:50-54,806`；`app.py:1619,2137` |
| 印花税 / 积分 | `sim_trade` 各档 `stamp_rate`（0 或 0.0001）；`diamonds_earned` 自定义积分 | [代码确认] 费率；积分含义 [推断] |

---

## 10. 依赖与调用示例

```python
# 1) pyarrow 只读探测 schema
import pyarrow.parquet as pq
pf = pq.ParquetFile(r"<PROJ>\data\daily_bw.parquet")
print(pf.metadata.num_rows, pf.metadata.num_row_groups, pf.schema_arrow)

# 2) 基线 + eltdx 增量联合读取（DuckDB），quantdb 在前
import duckdb, sys
sys.path.insert(0, r"<PROJ>")
import eltdx_source as ES
con = duckdb.connect(":memory:")
bw_list = ES.parquet_list("daily_bw.parquet", "daily_bw.parquet")
con.execute(f"CREATE VIEW daily_bw_view AS SELECT * FROM read_parquet({bw_list})")

# 3) app.py 只读 DuckDB 连接串（含 4GB 内存限制）
con = duckdb.connect(":memory:")
con.execute("SET threads=4")
con.execute("SET memory_limit='4GB'")

# 4) sim_trade 复用主连接（按 mtime 失效）
# sim_trade.py:124-158  ->  con.cursor() 共享 VIEW

# 5) JSON / NPZ 读取
import json, numpy as np
meta = json.loads((Path(r"<PROJ>\data") / "meta.json").read_text(encoding="utf-8"))
z = np.load(r"<PROJ>\gene_analysis\market_bits.npz")
bm, names, NU = z["bm"], z["names"].tolist(), int(z["nu"])
```

- 连接串（DuckDB）：全量构建 `duckdb.connect(str(DATA/"build.duckdb"))`（10 线程 / 14GB）；形态 `duckdb.connect(str(DATA/"build_shapes.duckdb"))`（8 线程 / 12GB）；服务与交易均为 `duckdb.connect(":memory:")` + `CREATE VIEW ... AS SELECT * FROM read_parquet(...)`（`app.py:269-298`、`sim_trade.py:139-150`）；分析脚本 `duckdb.connect()`（隐式内存库）与 `pd.read_parquet(..., columns=[...])`。

---

## 11. 已知限制、假设与发现的不一致项

1. **外部路径与任务描述不一致**：任务列出 `default-workspace\mainline_data` 与 `default-workspace\lhb_data`，但 `data/source_paths.json`、`mainline_state.json`、`lhb_state.json` 与 `build_mainline.py:23` / `build_lhb.py:25` 实际指向 `default-workspace\projects\mainline-scraper\mainline_data` 与 `default-workspace\projects\lhb-scraper\lhb_data`。
2. **涨停阈值三套并存**：`limitup_days.parquet` 用 1.098（`build_data.py:158-163`），`app.py:80-108` 形态分类用 1.095，`gene_analysis_optimize.py` 位集直接复用 `limitup_days.is_limitup`。`backtest_strategy_txt.py:293` 同时出现 0.098 与 1.095 两处，按场景区分（k=1 涨停 vs 开板打板）。
3. **状态文件指纹滞后**：`data/lhb_state.json` 记录 `files=1685, bytes=138635964, built_at=2026-12-26`，而实际 `lhb_data` 已有 1,687 个日 JSON（至 2026-12-25）；`data/lhb.parquet` 为 1,685 distinct day，与状态文件一致而落后外部目录 2 日。
4. **日期末端不齐**：`daily_bw/daily_fw/limitup_days` 止于 2026-12-18，`eltdx/*` 补至 2026-12-25；`daily_counts/day_hits` 因未来 20 日窗口止于 2026-11-20；`shape_feats` 止于 2026-12-11，`shape_pairs` 止于 2026-11-13；`mainline.parquet` 至 2026-12-25。跨表 join 需按日期对齐，不能假设同一末端。
5. **`dt` 类型混用**：基线 parquet 的 `dt` 为 `date32[day]`，`eltdx/*.parquet` 为 `timestamp[ns]`，`shape_feats/shape_pairs/bases.parquet` 为 `string`。DuckDB 联合读取需 `CAST(dt AS DATE)`，pandas 侧需 `astype(str)` 统一。
6. **`meta.json::days=2672` vs `daily_bw` 2,663 distinct dt**：`trading_days.parquet` 有 2,672 行 `IsTradingDay=1`（至 20261231），而实际行情目录 `dt=20160104..dt=20261218` 共 2,663 个；9 日差异 [推断] 为日历中无行情/未来交易日。
7. **`filter_fields.py` 硬编码 `build.duckdb`**：导致 eltdx 增量 17 个派生列为 NULL，须运行 `repair_eltdx_extras.py` 修复；`eltdx_source.py` 的 `parquet_list` 顺序（基线在前）保证不覆盖 quantdb 基线，但增量日仅覆盖 `dt > base_max_date`。
8. **研究缓存与增量脱节**：`gene_analysis/market_bits.npz`（`nu=7,769,843`）及 `bases/genes.parquet` 截至 2026-12-18，未随 eltdx 增量自动重建；`backtest_strategy_txt.py:11` 与 `gene_analysis_emotion_path.py:348` 注释中的 "2026-12-18 / 1,030 日" 为旧批次表述，当前 `mainline.parquet` 已为 1,035 日 / 2026-12-25。
9. **字段空值/编码**：`mainline.parquet::leader_code` 与 `leader_boards` 整列 NULL；`stocks.parquet::is_delisted` 全 `'0'`；quantdb `instrument_list.parquet::Name` GBK 乱码，仅 22 只由 `stock_name_fallback.json` 兜底；`lhb.parquet::code` 为 6 位无后缀，关联 `symbol` 需截取前缀。
10. **金额/温度单位未在源码显式声明**：`lhb.parquet` 的 `net/buy/sell`、`mainline.parquet::temperature` 与 `sim_trade` 的 `diamonds` 无显式单位注释，文中相应单位标为 [推断]，未臆造换算。
