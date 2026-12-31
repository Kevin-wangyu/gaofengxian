# gaofengxian 接口差异与待确认清单

> 2026-12-27 只读核对汇总。本清单**仅列事实与建议，不改动现有数据、回测引擎、策略逻辑、前端功能和既有文档**。
> 证据强度：`[代码已确认]` 源码逐字可见；`[实况已确认]` 只读探测得；`[假设/待确认]` 需业务/外部服务确认；`[推断]` 依据现有事实推断。
> 详细逐条证据见 [api_interfaces.md §3–§4](api_interfaces.md)、[data_sources.md §11](data_sources.md)、[analysis_outputs.md §8](analysis_outputs.md)。

## 1. 严重：实现与实现/输出不一致（会直接误导调用与结论）

| # | 项 | 具体表现与出处 | 影响 | 建议 |
|---|---|---|---|---|
| D1 | 对比报告引用 v1 数值却链接当前主文件 | `gene_analysis/report_strategy_comparison.md:4,14,17,18,34,37,53,56,67,73,98,118,119,123` 用 `final=904,807,075.28`、`n_trades=1138`、`win_rate=46.84%`、`max_dd=-47.40%`、v1 买卖/评分规则；但所链 `strategy_txt_backtest.html` 与 `strategy_txt_result.json` 现为 `final=63025.81`、`n_trades=1045`、`win_rate=39.71%`、`max_dd=-90.73%`；v1 数值存于 `strategy_txt_result_v1.json` | 读者会把 v1 收益当作现行策略结果 | 报告标注「对应 v1 时代快照」，或显式改链 `strategy_txt_result_v1.json` / `strategy_txt_backtest_v1.html` |
| D2 | 引擎校验快照三方不一致 | `strategy_txt_engine_check.json`：`rqalpha.final_equity=68506.58`、`vectorbt_metrics.final_value=63025.81`、`vectorbt_orders_check.final_value=35514.91`（差 −43.7%）、`sharpe_ratio=-0.097`；`strategy_txt_backtest_v1.html#PAYLOAD.check`：`rqalpha=64468.86`、`self_summary.final=904807075.28`；`report_strategy_comparison.md:98`：2,277 笔订单复算 `810,592,803.29`、差 10.4%、Sharpe 6.165 | 同一策略存在三套校验值 | 明确「当前修订版 / v1 / 早期报告」对应文件与口径，禁止跨版本混引 |
| D3 | v1 脚本覆盖风险 + 三份 JSON 无写盘脚本 | `backtest_strategy_txt_v1.py:5,337` 与 `build_strategy_txt_html_v1.py:9` 仍写/读主文件名 `strategy_txt_result.json`；`strategy_txt_result_v1.json`、`_c0x095.json`、`_c0x1095_oldrank.json` 全项目 grep 无写盘语句 | 重跑 v1 脚本会覆盖修订版主结果 | 将 v1 脚本输出路径改为 `*_v1.json` 或归档并标注不可直接重跑 |
| D4 | `web/settings.js` 读取不存在的状态键（确定性失效） | `web/settings.js:631-632` 读 `last_result.written` / `skipped_rows`；`ELTDX_STATE["last_result"] = ES.apply(...)`（`app.py:1744`）及 `eltdx_source.py:508-516,329,360` 返回键为 `ok, skipped, dates, date_range, last_date, base_max_date, rows{daily_bw,daily_fw,limitup_days}, symbols, updated_at, source`，全模块无 `written` / `skipped_rows` | 「写入 …｜跳过 N 行」提示永不显示 | 前端改读 `rows` 与 `skipped`，或后端补兼容键（需确认后再改） |
| D5 | 双涨停端点结构不兼容 | `app.py:L1617 /api/limitups` 返回 `{'symbol','dt','counts':{'1m','3m','6m','1y','2y','3y'}}`；`app.py:L2135 /api/limitup` 返回平铺 `{'symbol','dt','m1','m3','m6','y1','y2','3y'}` 中的 `y1,y2,y3`；前端 `web/detail.html:2106` 按平铺键消费 | 直接互换端点会读不到值 | 统一返回结构或明确标注其中一端为旧接口 |
| D6 | 参数/返回结构边界不一致 | ① `POST /api/sim/order` 的 `price` 仅在 `abs(market_price-price)<=1e-6` 时接受，否则 `sim_trade.py:458-564` 强制覆盖为前复权收盘价；② `/api/sim/pool` 默认 `mode`：`app.py:763` `'lhb'` vs `sim_trade.py:699` `'all'`（前端均显式传 `mode`，暂不受影响）；③ `/api/pool/metrics` 空分支 `app.py:1094` 缺 `score_top3`（正常分支 `app.py:1262` 有）；④ `app.py:1907` `/api/lhb/day` docstring 称返回 `code/name/chg/net`，实际 `app.py:1909` 仅返回 `{'dt','codes'}` | 外部调用方按文档/正常分支解析会缺键或语义误判 | 统一默认与空分支结构，修正 docstring |
| D7 | 分箱数元数据与实测冲突 | `results_emotion_path.json::meta.t4_note` 写「精细29箱与聚合16箱」，`gene_analysis_ohlc_path_20.py:4` 写「190 (d,m) × 16 分箱 = 9,120」；实测 `t4.impact_bins=32`、`t4.impact_agg_bins=15`，`gene_analysis_verify_ohlc.py:15` 断言 32/15，`research_audit_and_future_directions.md:4` 亦记 32/15；`gene_analysis_report_ohlc.py:161` 记 171 个 (d,m) = 570 组 | 复现分析时按 29/16 或 190 组会与产物不符 | 以实测 32/15、171 组为准，修订注释与 `t4_note` |
| D8 | `gene_analysis_search.py` 声明产物缺失 | `:12,283,496` 声明 `results_search.json`、`report_search.html`，两文件在 `gene_analysis/` 均不存在 `[实况已确认]` | 按脚本注释找不到输出 | 标注「未生成/缺失」，复跑前先确认脚本是否仍有效 |
| D9 | 容量数字归因冲突 | `report_strategy_comparison.md:85` 把 `170.38% ADV20` 归于 `6.44 亿元` 末期单笔；`results_gaps_1_3_5_8.json::participation_by_order_notional['52300万元']` 与 `report_gaps_1_3_5_8.md:17` 中 `170.38%` 对应 `5.23 亿元`（实测 `backtest_r12_2020_2026.json::trades` 末笔 `buy_amount=522836341.17` @2026-12-17；`643999596.0` @2026-12-01 是全区间最大单笔） | 容量结论引用错单笔 | 对比报告修正归因 |
| D10 | 共性池阈值与文档提示词不一致 | `docs/高收益分析.txt:7` 70% 阈值；实现 `results.json::meta.pool_threshold=60.0`、`prev_pool_threshold=70.0`（`pool_70` 保留 33 条，`pool` 58 条）；`docs/FILTER.md:179`「≥60%，共 25 条」对应规范子集 | 不同文档给不同入池阈值 | 明确「现行 60% / 历史需求 70%（`pool_70`）/ 规范子集 25 条」三者关系 |

## 2. 数据管线与时间/类型口径差异（离线分析必须处理）

| # | 项 | 具体表现与出处 | 建议 |
|---|---|---|---|
| D11 | `docs/CALIBER.md` 被引用但不存在 | `README.md:34,56`、`docs/PROJECT_INDEX.md:39,42,127`、`docs/SESSION_RULES.md:6,10` 均引用 | 补建 `CALIBER.md` 或统一修正引用到本目录文档 |
| D12 | `PROJECT_INDEX.md` 与 `README.md` 过时 | `PROJECT_INDEX.md:4` 停在 2026-12-25 第73轮；`:74` `daily_bw.parquet` schema 仅 19 列（实为 40 列）；全文件无 `gene_analysis/` 条目；`README.md:55` 筹码「200 bin」与 `:404`、`PROJECT_INDEX.md:112`、`docs/FILTER.md:27` 的 N=600 冲突；`README.md:18`「三副图」与当前两副图不符；`README.md:105`「只读 TEMP VIEW」实为内存 DuckDB `CREATE VIEW` | 按实际代码更新索引与口径表；新增 `gene_analysis` 条目 |
| D13 | 外部源路径与任务描述不一致 | 任务提 `default-workspace\mainline_data` / `lhb_data`；实际 `data/source_paths.json`、`build_mainline.py:23`、`build_lhb.py:25` 指向 `projects\mainline-scraper\mainline_data` / `projects\lhb-scraper\lhb_data` | 后续调用一律以 `source_paths.json::current` 为准 |
| D14 | 日期末端不齐 | `daily_bw/daily_fw/limitup_days` 基线 `2016-01-04~2026-12-18`；`eltdx/*` `2026-12-21~2026-12-25`（合并视图到 12-25）；`daily_counts/day_hits` 止 `2026-11-20`；`shape_feats` 止 `2026-12-11`、`shape_pairs` 止 `2026-11-13`；`lhb.parquet` 118,503 行、`mainline.parquet` 1,035 行至 `2026-12-25` | 跨表 join 先做日期对齐；`/api/day_hits`、`/api/similar` 的可用锚点日以各自末端为界 |
| D15 | `dt` 类型混用 | 基线 parquet `date32[day]`、`eltdx/*.parquet` `timestamp[ns]`、`shape_feats/shape_pairs/bases.parquet` `string` | DuckDB 联合读取 `CAST(dt AS DATE)`，pandas 侧统一 `astype(str)` |
| D16 | 增量派生列 NULL 与研究缓存脱节 | `filter_fields.py` 硬编码 `build.duckdb` 致 eltdx 增量 17 个派生列为 NULL，需 `repair_eltdx_extras.py`；`market_bits.npz`（`nu=7769843`）与 `bases/genes.parquet` 停在 `2026-12-18`，未随增量重建；`backtest_strategy_txt.py:11`、`gene_analysis_emotion_path.py:348` 注释「2026-12-18 / 1,030 日」为旧批次，当前 `mainline.parquet` 为 1,035 日 | 增量后按需运行修复/重建脚本；统计时显式区分基线与增量区间 |
| D17 | 状态指纹与字段空值/编码 | `lhb_state.json` 记 `files=1685`（`built_at=2026-12-26`）落后外部目录 1,687 个日 JSON；`meta.json::days=2672` vs `daily_bw` 2,663 个交易日（9 日差 [推断] 为日历无行情/未来交易日）；`mainline.parquet::leader_code`、`leader_boards` 整列 NULL；`stocks.parquet::is_delisted` 全 `'0'`；quantdb `instrument_list.Name` GBK 乱码仅 22 只由 `stock_name_fallback.json` 兜底；`lhb.parquet::code` 为 6 位无后缀 | 关联 `symbol` 时补 `.SH/.SZ`；名称以 `stocks.parquet` 为准；刷新状态指纹后再判增量 |
| D18 | 涨停阈值与策略成本/时序口径并存 | 涨停 1.098（`build_data.py:158-163`）/ 1.095（`app.py:79-108` 第81轮分类）/ 0.098 与 1.095 场景区分（`backtest_strategy_txt.py:293`）；`backtest_r12_2020_2026.json` 往返 0.3% / k=0 涨停价必成交 / 起始 5 万 / 2020-01-02；`strategy_txt_result*.json` 往返 0.02% / k=1 开盘判定 / 起始 10 万 / 2022-08-26；`results_error_fix.json`、`results_gaps_1_3_5_8.json` 往返 0.3% / 不复利 / 2016-01-07~2026-11-20 / `anchors=33234` | **禁止跨文件直接比较收益**；引用任何结果必须附时序/成本/起始资金/区间 |
| D19 | `docs/FILTER.md` 版本与小节标题冲突 | 标题「v1.9」vs §8 末尾「v1.7」；`:214,216,221` 标题「字段缺失」但正文已「已支持」；`:179` 25 条 vs `results.json::pool` 58 条 | 修订版本号与小节标题，说明 25/33/58 条的关系 |
| D20 | 后端提供但前端未用 / 前端取不到的接口与字段 | 整接口未调用：`GET /api/stocks`、`/api/limitups`、`/api/ai/config`、`/health`；未用字段：`/api/meta.rows_bw|caliber|ma_list|sources`、`/api/stock.anchor|period|adj|ma_list|common_conditions|indicator`、`/api/pool/metrics.score_top3`、`/api/mainline/day.leader_*`、`/api/lhb/stock.code|span` 等（完整清单见 api_interfaces.md §3.1） | 供后续分析研究定位可直接调用的字段，无需视为 bug |

## 3. 假设 / 待确认清单（不作既定口径）

| # | 项目 | 原因 | 核实方式 |
|---|---|---|---|
| U1 | 外部源目录（quantdb / lhb / mainline / eltdx）最新内容与文件指纹 | 本次未启动服务、未调用外部源，仅读本地 `source_paths.json` 与构建产物状态 | 运行对应 `/api/*/refresh` 或只读比对源目录文件数 |
| U2 | `eltdx_source.ES.apply` 实际写库耗时/并发表现 | 静态核对，未执行增量写入 | 在受控环境执行一次增量并计时 |
| U3 | `filter_engine` 外部 AI 网关返回结构与模型列表 | `POST /api/ai/models`、`/api/sim/filter/plan` 响应取决于外部网关；未配置时 `503 AI_NOT_CONFIGURED` | 启动网关并在设置中选定模型后实测 |
| U4 | `temperature` 温标（0~100 或其他）与 `emotion` 枚举全集 | `mainline.parquet` 仅数值/文本，代码未定义温标换算；前端 `TEMP_LEVELS`/`EMOTION_COLORS` 仅展示映射 | 向数据源提供方确认定义 |
| U5 | `c70/c90` 精确百分比定义、`profit_pct` 单位 | 来自 `build_data.py` 600 档筹码计算，接口仅透传；`profit_pct` 未由 HTTP 接口直接返回 | 核对 `build_data.py` 筹码实现与增量补算代码 |
| U6 | `lhb.parquet.net/buy/sell`、`mainline.parquet::temperature`、`sim_trade.diamonds` 单位 | 源码无显式单位注释，文档中标为 [推断] | 与源站字段定义核对 |
| U7 | `web/simulator.html:940` 对 `/api/sim/daily/{pid}` 中 `buys/sells/holdings/first_buy` 的间接消费 | 仅核对直接属性引用 | 全文追踪图表变量赋值链 |
| U8 | `data/eltdx/daily_counts.parquet`、`limitup_days.parquet` 精确日期覆盖与行数 | 只核对核心 parquet 与 `integrity_check` 汇总 | 逐文件 pyarrow 探测 |
| U9 | `web/detail.html` 内联 JS 中 `fetch(...)` 的动态模板拼接变体 | 已逐行正则枚举 65 处，动态变量取值按上下文判定 | 浏览器实际交互抓包复核 |

## 4. 本次核对的边界声明

- 本次**未**修改任何数据文件、构建脚本、回测引擎、策略逻辑、前端功能或原有文档；仅在 `docs/data_interfaces/` 下新增接口文档与 JSON 清单。
- 所有「收益」「胜率」「分箱」「行数」「日期」均记录核对时实测值，随时间增量会变化；后续分析应以当次实况探测为准。
