# 投研可视化系统（主板 · max20_gt50）

高科技蓝黑深海风格交互式投研看板。新首页为简洁搜索页（`/`）：六位代码或股票名称直达个股详情；功能盒首项进入「高收益分析」（`/analysis`，按两年一段展示 2016–2026 全市场 `max20_gt50` 股票数量曲线）；左下角设置提供主题风格、亮暗模式、数据更新、关于四模块。点击分析图某交易日进入详情（`/detail?dt=...`），查看当日股票池、TradingView 风格 K 线、可勾选的 5/10/20/30/60/120/250 日均线、左下角设置中的前后复权切换、日/周/月切换、红涨绿跌三档亮暗覆盖，以及自由换手率与当日 5 日均换手率市场排名。搜索直达走单股态（`/detail?symbol=...&single=1`）：股池仅含该股，隐藏两股对比，其余展示/交互/数据口径与 D 日模式一致。

> 项目检索索引：`docs/PROJECT_INDEX.md`（按 ID、路径、符号、关键词定位）；每次会话加载条例：`docs/SESSION_RULES.md`。

## 目录结构

```text
projects/gaofengxian/
├── build_data.py             # DuckDB → Parquet 数据整理脚本
├── build_shapes.py           # 形态相似股特征 + 相似股对预计算（numpy 向量化）
├── app.py                    # FastAPI 后端、搜索接口与静态页面路由
├── verify_round2.py          # 第二轮口径/接口回归脚本
├── web/
│   ├── home.html             # 新首页：简洁搜索 + 功能盒 + 左下设置
│   ├── index.html            # 高收益分析：全景折线图（5行 × 2年）
│   ├── detail.html           # 个股详情：股票池 + K线 + 三副图（含 common 共性基因与 single=1 单股态）
│   └── vendor/               # 本地前端库（离线可用）
│       ├── echarts.min.js
│       └── lightweight-charts.min.js
├── data/                     # Parquet 后端数据库（运行 build_data.py 生成）
│   ├── daily_bw.parquet      # 后复权日线 + 指标（主表）
│   ├── daily_fw.parquet      # 前复权日线 + 均线
│   ├── stocks.parquet        # 主板股票清单
│   ├── daily_counts.parquet
│   ├── day_hits.parquet
│   ├── limitup_days.parquet   # 未复权逐日涨停标记（涨停基因）
│   ├── shape_feats.parquet    # 形态特征（第五/六轮：两股对比）
│   ├── shape_pairs.parquet    # 形态相似股对（sim≥0.8，每来源每日 top50）
│   ├── shape_meta.json        # 形态阈值/scale/定义
│   ├── meta.json
│   └── build.duckdb
├── docs/CALIBER.md             # 数据口径与交互规则说明
├── artifacts/                # 浏览器验收截图（含第三轮亮暗/筹码回归）
└── README.md
```

## 数据与口径（已按用户拍板实现）

| 项 | 口径 |
| --- | --- |
| 股票范围 | 仅主板（代码前缀 000/001/002/003/600/601/603/605），保留 ST 和退市股；退市股退市前参与排名，退市后自然无行情不参与 |
| 研究/展示价格 | 后复权（`1_kline_data/daily_backward`）；前复权（`daily_forward`）仅用于 K 线复权切换展示 |
| 均线 | 5/10/20/30/60/120/250 日均线；前后复权各自按各自收盘价计算。日线默认 5/10/20/60/120/250，周线默认 5/10/20/30/60，月线默认 5/10/20/30；三周期勾选配置独立，写入 localStorage 键 `gfx_ma_cfg_v1`，刷新后保留 |
| 日/周/月 pct | 由后复权数据计算（相邻周期最后交易日收盘价环比）；即使切换到前复权 K 线，pct 仍取后复权口径 |
| max20_gt50 | `max(high[t+1..t+20]) / close[t] - 1 > 50%`，窗口不含当日，且必须有满 20 个未来交易日 |
| 自由换手率（逐日重算） | `volume / 自由流通股本(FreeLtgb) × 100`；快照中缺失的退市股用 `capital.free_float_shares` 最新值补齐 |
| 5日均自由换手率 | 含当日过去 5 个交易日均值 |
| 排名 Total | 当日主板有效样本数（上市满 5 日且 5 日均自由换手率有效），按上市日期提前计算保存 |
| 亮色覆盖 | 满足 max20_gt50 的日期按交易日间隔 ≤10 合并成段；段内 `zone=2` 为亮区。段首到该段最高 high 首次出现日为 `zone=1` 中亮（主升），其余为 `zone=0` 暗区；亮区优先级高于中亮。D 日前后均按此规则显示，不再只显示 D 日之后 |
| K线颜色 | 红涨绿跌，覆盖一字/T字涨跌停；按 pct 判方向。三档（第三轮已拉开对比）：亮区 `#ff1f2d/#00ff9d`，中亮 `#7d3630/#2b6b52`，暗区 `#381d1e/#102a22`；亮区优先于中亮 |
| 周/月线 | 由后复权日线按自然周/自然月聚合；zone 取组内最高级（2 > 1 > 0），亮暗与日线覆盖日期一致 |
| 右侧读数 | 主图均线和两个副图的数值跟随鼠标十字光标所在日期；初次加载定位到默认窗口最右侧有效日期，鼠标离开回退到最后有效日期，不空白 |
| 筹码分布 | 界面2右侧通达信近似筹码：200 bin 微分三角形成本分布 + 自由换手率衰减，蓝底轨道、当日 close 以下红色获利筹码、黄色 50% 线、青/紫 70%/90% 区间线，随鼠标日期刷新；**筹码图为独立列，不覆盖 K 线右侧价格坐标**。独立侧栏显示 70%/90% 集中度（(高-低)/(高+低)），可展开/收起 |
| 涨停基因 | 未复权日线自算涨停：主板统一 10%，`close >= round(前收×1.098,2)−0.01` 且成交量>0；ST 历史状态不可得按 10% 统一处理。侧栏显示以鼠标日期为截止日的近 1/3/6 月、1/2/3 年涨停次数（自然日含当日，分别 30/90/180/365/730/1095 天）；数据与口径公开在 UI 和 `docs/CALIBER.md` |
| 排名分位 | 副图2与读数中的 `N/Total`：N 为该股当日 5 日均自由换手率在当日全部有效主板样本中的降序名次，Total 为当日有效样本数；前端分位 `100×(1−(N−1)/Total)`（越靠前越高）只是可视化的同一口径表达，不改排名数据 |
| 鼠标位置十字线 | 两条十字线均以鼠标位置为中心：竖线取鼠标 x 对应交易日，横线取 `coordinateToPrice(鼠标y)` 价格；样式为虚线，不再钉在当日收盘价 |
| 详情窗口 | 日线严格显示 D 日前 800、后 200 个 K 线；周/月线显示前后 120/40 个。切股、切周期、切复权均重新定位，不沿用拖动窗口 |
| 十字光标 | 竖线由鼠标 x 对应的 K 线日期决定；横线价格 `coordinateToPrice(鼠标y)` 以鼠标位置为中心，不再强制当日收盘价 |

## 运行方式（conda stock 环境）

```powershell
cd D:\Users\KFish\Documents\deepseek-harness\default-workspace\projects\gaofengxian
conda activate stock

# 1) 生成 Parquet 后端数据库（首次运行；约数分钟）
python build_data.py

# 2) 生成形态相似股数据（两股对比功能；约 5 分钟）
python build_shapes.py

# 3) 启动 Web 服务
python app.py
```

> 若某个 shell 的 `conda activate` 不生效，可直接用 conda stock 解释器绝对路径：
> ```powershell
> & "D:\Softwares\miniconda3\envs\stock\python.exe" build_data.py
> & "D:\Softwares\miniconda3\envs\stock\python.exe" app.py
> ```

浏览器打开 `http://127.0.0.1:8765/`（新首页）；高收益分析在 `http://127.0.0.1:8765/analysis`；搜索直达示例 `http://127.0.0.1:8765/detail?symbol=000001.SZ&single=1`。

新首页：搜索框接受六位代码或股票名称，匹配时对输入与股票名称同步做 NFKC 全角转半角、去空格与特殊符号、大写归一（如「万 科Ａ」与「万科A」等价）；回车/点「查询」直达单股详情（股池仅该股、隐藏两股对比，锚点取该股最新交易日），其余展示与交互完全复用原个股页。功能盒首项「高收益分析」进入折线图页。左下角 ⚙ 设置含四模块：主题风格（蓝黑深海/黑金/赛博/纯净）、亮暗模式、数据更新、关于；主题与亮暗偏好写入 localStorage。

数据更新：新首页左下设置 →「数据更新」→「增量更新至最新」调用后端 `/api/build/refresh` 执行 `build_data.py`，扫描源库最新分区并重建 Parquet（默认 `D:\Softwares\miniconda3\envs\stock\python.exe`，可用 `STOCK_PYTHON` 覆盖），完成后刷新页面即可看到新数据。高收益分析页右上角仍保留旧版设置弹窗。

依赖：`duckdb`、`pandas`、`pyarrow`、`fastapi`、`uvicorn`（conda stock 环境已具备）。前端库已本地化在 `web/vendor/`，无需外网。

## 数据整理方式

`build_data.py` 用 DuckDB 一次建库、多步 SQL 完成：

1. 从 `instrument_list.parquet` 与历史行情取主板股票清单，缺失自由股本的退市股从 `capital/*.parquet` 补 `free_float_shares`。
2. 交易日历去重并解析 `TradingDate`（`%Y%m%d`），赋予全局交易日序号 `pos`。
3. 分别读取前后复权日线（仅主板），各自计算 5/10/20/30/60/120/250 日均线。
4. 未复权日线 `lag(close)` 后逐日判定涨停：`close >= round(前收×1.098,2)−0.01` 且成交量>0，输出 `limitup_days.parquet`（涨停基因数据源）。
5. 用 `lead(high,1..20)` 计算未来 20 日最高价，得到 `max20_gt50` 布尔信号。
6. 逐日自由换手率 = 成交量 / 自由流通股本 × 100；5 日均；当日按 5 日均降序 `rank()`，Total = 当日有效样本数。
7. 命中日按交易日序号间隔 ≤10 合并区间 `seg_range`；段内按最高 high 首次出现日计算 `peak_pos`，生成 `zone`：覆盖命中日 = 2，段首至 peak_pos = 1，其余 = 0。
8. `COPY ... TO` 输出 6 个 Parquet 表（含 `limitup_days.parquet`）+ `meta.json`，`meta.json` 记录 `ma_list` 与最新口径描述。

后端 `app.py` 在只读 DuckDB 连接上创建 TEMP VIEW 指向这些 Parquet；`/api/stock` 按请求做日/周/月聚合，返回全部均线、`zone`、后复权 pct 和副图排名数据，前端本地渲染。

## 交互说明

- 界面1：5 行时间轴（2016–2017 / 2018–2019 / 2020–2021 / 2022–2023 / 2024–2026）；鼠标悬停显示日期与数量；点击折线所在网格区域的任意日期位置即可跳转详情，跳转使用原始日期字符串，避免 UTC 偏移。
- 界面2：左侧当日股票池（代码 + 简称）；右侧上方 K 线 + 可勾选均线，下方副图1自由换手率（含 5 日均线）、副图2排名分位（前 5% 高亮）；右侧读数随鼠标日期变化，最右侧筹码栏随日期重绘。
- 可切换日/周/月与后复权/前复权；K 线可拖动/缩放查看股票全部历史；切股/切周期会重置到 D 日前 800 后 200（周/月 120/40）窗口。
- 当日股票池按自由换手率（`instrument_detail.fHSL`）降序排列；鼠标悬停防抖 200ms。
- 顶部「两股对比」按钮展开第二分析栏：右栏结构与左栏完全一致（K 线、两副图、筹码、侧栏均可独立交互），股票池为「形态相似股池」。左栏点选任一股票即以它为基准，右栏展示当日全市场中与它形态最相近的股票（sim≥0.8，最多 50 只，按相似度降序）；点右栏股票独立切换右栏 K 线。形态特征：short=mean(pct5/10/20/30/60)、ATR14/close、pct120、pct250，各维以全样本标准差标准化，sim=exp(−0.5×Σ((a−b)/scale)²)。阈值/scale 见 `data/shape_meta.json`，改动阈值重跑 `build_shapes.py` 即生效（前端阈值文案自动读取）。
- 右侧筹码栏拖拽调宽（200–720px）后，收起再展开一次点击即恢复原宽；三张图表右边界与栏位同步（ResizeObserver 观察 chart-stack + 收展时即时重算）。
- 后端 `/api/stock` 对共享 DuckDB 连接加锁串行化，前端 `loadStock` 有请求序号竞态保护，快速连续切换周期/复权不会报错或展示过期数据。
- 第七轮（股池简洁展示 + 两栏视窗联动）：左栏与右栏股池标题旁各有「股池展示方式」下拉，四个选项——简称+代码 / 仅简称 / 仅代码 / 完全收起；完全收起时列表不展开（`.pool.collapsed` 宽度收窄、`.pool-list` 不显示），仅显示当前股票简称或代码（记住上一档粒度：上次选仅代码则收起显示代码，否则显示简称）。该选项纯前端展示，不改 `/api/day_hits`、`/api/similar` 返回的数据、排序与相似度结果。
- 两栏 K 线缩放/拖动按**日期**联动（不是逻辑索引，两股交易日数不同）：任一栏主图 `subscribeVisibleLogicalRangeChange` 触发时，把当前可视区 `[fromDate,toDate]` 通过 `currentViewDates()` 广播给对方 `applyViewDates()`，映射到对方时间轴后同步设置主图+两副图的可视 logical range；用全局 `viewSync.on` + 实例 `viewEmitter` 双重守卫防止 A→B→A 回环。切股/切周期的程序化窗口重置不广播（各自回到 D±默认窗口），避免覆盖另一栏。验证脚本见 `verify_round7.py`。
- 第九轮（展示打磨 + 拖动/对比窗口修复）：①「股池展示方式」下拉移到标题下一行；仅简称/仅代码/完全收起三档按文本实际宽度自适应收窄（canvas measureText，文本无省略），收起态沿用上一档粒度。②移除跟随鼠标的 tooltip，仅保留左上角读数；鼠标离开清空。③修复拖动 K 线被自动放大的问题：`syncChartWidths()` 在 `applyOptions({width})` 前后保存并写回可视 logical range，ResizeObserver 引起的宽度变化不再压缩窗口。④开两股对比时，右栏装载数据的默认可视范围通过 `suppressViewEmitUntil` 抑制广播，左栏窗口不再被反写压缩。⑤鼠标所在栏的主图与两副图同步显示虚线十字线和当日读数，对栏按同日期联动。第六/七轮的缩放、拖动、跨栏日期联动与数据口径全部保持通过。验证脚本见 `verify_round9.py`，浏览器实弹验收（agent-browser 会话 gfx-r9-verify）逐项已通过。
## 第十二轮（主题统一 / 分析页精简 / 详情页接入）

- 三页共用 `web/theme.css` + `web/theme.js`：蓝黑深海、黑金、赛博、纯净、银灰五套主题 + 亮暗模式，偏好 localStorage 持久化；切主题派发 `gfx-themechange`，各页实时重绘。
- 分析页 `/analysis`（web/index.html）去掉设置按钮与数据更新弹窗，图表配色跟随主题重绘，tooltip 日期只取纯日期（去掉时分秒）。
- 详情页 `/detail` 接入全局主题：LightweightCharts 三图（主图/换手/排名）与筹码画布配色全部读取主题变量，切主题时保视窗重绘；返回链接改为 `/analysis`；股池列表支持纵向滚动。
- 数据口径、前后复权、日/周/月、亮暗分区、拖动 span 恒定、跨栏按日期联动、tooltip 移除等既有验收保持不变。
## 第十三轮（三层次透明度 / 筹码对齐与伸缩 / analysis 返回）

- 三档亮暗层次（zone2/1/0）统一改用 rgba 透明色表达（alpha 1/0.55/0.32），不再写死深色 hex；切主题/亮暗时 `applyBarColors()` 重设 K 线与成交量数据色，亮模式（#ffffff）下暗区通过透明度变暗、不发黑。
- analysis 页（`/analysis`）左上角标题「投研可视化系统」可点击返回首页 `/`；详情页返回链接 `/analysis` 不变。
- 筹码分布图：日期条固定在 y=30~46 且分布条从 y=48 起绘制，日期不再被遮挡；标题/日期条/分布条/集中度统一 PAD=6 左起点，与涨停基因框内容左边缘一致（`chip-canvas` / `chip-col` / `limitup-box` 实测 x 完全相同）。
- 筹码框右侧列新增拖动把手（`#chip-resize`）支持伸缩 180~420px，拖动时同步图表宽度并重绘筹码、日期保持可见。
- 数据口径、前后复权、日/周/月、亮暗分区、拖动 span 恒定、跨栏按日期联动、tooltip 移除、`verify_round9.py` 全部保持通过。

## 第十四轮（全局设置 / 涨跌幅 / 龙虎榜接入）

- 左下角设置改为三页（`/`、`/analysis`、`/detail`）全局可用，抽取为共用 `web/settings.css` + `web/settings.js`（app.py 增加静态路由）。六个模块：主题风格、亮暗模式、股票池默认展示、龙虎榜显示开关、双数据增量更新、关于。
- 新增「股票池默认展示」选项：完全收起 / 简称+代码 / 仅简称 / 仅代码（`gfx_pool_default_v1` 持久化）；新建详情页按该选项默认展示，对比右栏在无自定义时也遵循。
- K 线左上角读数新增「当日涨跌幅」（红涨绿跌）。
- 新增龙虎榜数据源 `../lhb-scraper/lhb_data`（2020-01-02 ~ 2026-11-20，1660 个按日 JSON、116584 行）。判断需要写入 Parquet：数据量大且前端按「日期+六位代码」精确点查，与 quantdb 同构，故新增 `build_lhb.py` 构建 `data/lhb.parquet` + `data/lhb_state.json`，app.py 建 `lhb_view` 并提供 `/api/lhb/meta|day|days|stock|refresh|status`。设置弹窗新增「更新龙虎榜」按钮，与 quantdb 并列；**增量更新只扫描 lhb_data 目录的新/变文件指纹，不调用过时爬虫**，无增量时直接秒回「已是最新」。
- 股票池：当日上榜个股名称右侧显示带圈「龙」标（按日期+6位代码精确匹配）；K 线：上榜交易日 K 线上方显示⭕龙 marker（`series.setMarkers`，随缩放跟随）；鼠标悬停交易日（0.2s 防抖）在左上角读数框右侧弹出龙虎榜当日信息框（涨跌幅/净买入/买卖额/换手振幅/上榜原因/买席Top3），移出清空。设置中「显示龙虎榜」勾选框（`gfx_show_lhb_v1`）一键联动上述三类展示。
- 数据口径零改动：`app.py` 仅新增龙虎榜接口/静态路由与增量短路，`build_data.py`/`build_shapes.py`/原有 parquet 不动；quantdb 数据功能保持。浏览器实测（agent-browser 会话 gfx-r14）六项验收 + `verify_round9.py` 回归全部通过。

## 第十五轮（龙虎榜信息框表格化 + 买卖对抗图）

- 悬浮点按「日期 + 6 位代码」匹配的龙虎榜信息框改为结构化展示：汇总表（买入额/卖出额/净买入/换手率/涨跌幅）+ 席位表（买方 Top5 / 卖方 Top5，逐席位展示名称、买入额、卖出额、净额）。
- 所有金额按实际展示单位格式化并显式标注「元 / 万元 / 亿元」（`money()`），涨跌幅/换手率带 `%`，杜绝无单位裸数值；席位名称 HTML 转义，防 parquet 文本注入。
- 新增「⚔ 买卖力量对抗」红绿图：红色买方 / 绿色卖方，按顶层 `buy`/`sell`（元）算宽度占比，数值与汇总表一致；席位求和 ≠ 顶层汇总（仅 Top5），故战斗图用顶层汇总口径。
- `parseSeats()` 兼容 `buy_seats`/`sell_seats` 为 JSON 字符串或数组两种形态，字符串/数组席位均不中断渲染。
- 只改 `web/detail.html` 的 CSS 与 `renderLhb()` 渲染；不改数据口径、不碰 `build_data.py`/`build_shapes.py`/原有 quantdb parquet/`data/lhb.parquet` 生成逻辑。0.2s 防抖、移出清空、勾选联动零回归（浏览器实测会话 gfx-r15 + `verify_round9.py` PASS）。
- 席位表买入额/卖出额加半透明柱底纹（买浅红 `rgba(255,82,82,.28)` / 卖浅绿 `rgba(38,166,154,.28)`），柱长按当前匹配数据范围内总数据（覆盖买额与卖额）的**统一最大金额** `maxAll` 归一化，买卖两列共用同一参照、长短可横向比较：`barW(v,maxAll)=v/maxAll*100` clamp 0–100，最大值满格、0 为 0；用 `linear-gradient(to left, ... var(--barw), transparent var(--barw))` 实现，`money()` 数值文本与单位一字未改，对抗 battle 图不受影响。字符串/数组席位均正常（浏览器实测会话 gfx-r16 同列基准 → gfx-r17 统一基准）。

## 第十八轮（按日期直达 + 总龙头数据接入）

- 高收益分析页顶部「D日 XXXX-XX-XX」改为原生日期选择器 `#dt-picker`；选日期后 `location.href='/detail?dt='+value` 直达，URL 日期与所选完全一致（single 模式不丢基准日）。
- 股票池滚动条改为半透明样式（`::-webkit-scrollbar-thumb` rgba(120,140,170,.35/.6)），只改视觉，不改变数据/选择/点击。
- 总龙头数据源 `../mainline-scraper/mainline_data`（按月聚合 JSON， emotion/temperature/总龙头简称，code 恒 null）。判断**需要建 Parquet**：数据按月聚合、需按日期精确点查并与 quantdb/lhb 共用缓存与增量状态机制。新增 `build_mainline.py` → `data/mainline.parquet`（83 月 / 1016 行）+ `data/mainline_state.json`，app.py 建 `mainline_view` 并提供 `/api/mainline/meta|day|refresh|status`。增量判断按「当前数据库最后一个月的源文件指纹（mtime/size）是否变化或出现更晚月份」决定，不在末月内逐日扫描；无增量秒回 skipped。
- 加载时按 `dt` 查总龙头，用 `normalize_search` 按简称匹配 stocks_view 得 `leader_symbol`（如 2025-11-05 合富中国→603122.SH）。当日有总龙头时：日期选择器右侧显示 emotion + temperature；股票池置顶总龙头（跟随简称/代码展示档），简称后标注「总龙」，若同时在龙虎榜则排在圈龙之后；K 线当日上方显示红色「龙」marker（总龙头优先于龙虎榜黄标）。点击置顶股票正常加载右侧 K 线/副图/信息，两股对比显示形态相似股。matrix 题材家数不接入。
- 设置弹窗新增「更新总龙头」按钮（与 quantdb/龙虎榜并列），末月字段读 `last_source_month`；`GSettings.open()` 同步刷新 meta。`gfx-settingschange` 联动总龙头标注与勾选框。
- 数据口径零改动：app.py 仅新增 mainline 接口/静态路由与增量短路，`build_data.py`/`build_shapes.py`/原有 parquet 不动。浏览器实测（agent-browser 会话 r18-main/r18-date）日期跳转、半透明滚动条、总龙头置顶与标注、红色龙标、点击置顶加载、两股对比相似股、0.2s 龙虎榜悬浮框、更新按钮短路、勾选联动全部通过；无总龙头日回退正常；`verify_round9.py` RESULT PASS。

## 第十九轮（红龙标升序修复 + 总龙属池标注）

- 修复红色「龙」标丢失：`refreshLhbMarkers()` 把当日红标 `push` 到数组末尾导致 markers 时间乱序，LightweightCharts 整组拒绝、异常被 `catch(e){}` 吞掉，页面只剩龙虎榜黄标。修复为 `markers.sort()` 按 time 升序后再 `setMarkers`，异常改为 `console.warn` 不再静默。同日红标优先、黄标让位（`yellowOnD=0`），非总龙头日的黄标保持原样。
- 置顶总龙追加「属/不属」标注：沿用当前查看日期的命中池判定（`this.pool` 中是否存在 `leader_symbol`），在「总龙」之后紧跟绿色「属」（在池内）或红色「不属」（不在池内），不改排序/置顶规则/既有 `max20>50%` 口径。新增 `.belong-badge.yes/.no` 样式。
- 只改 `web/detail.html`，后端/parquet/数据口径零改动。浏览器实测：`2025-11-05` 合富中国（属·绿）与 `2022-08-29` 三维化学（不属·红）两例均 `asc=true`、当日仅红色 `#ff5b52`「龙」、`yellowOnD=0`；`node --check` JS_SYNTAX_OK；`verify_round9.py` RESULT PASS。

## 游资（yz）信息闭环（数据→库→接口→前端）

- 数据实证：龙虎榜源 `lhb_data` 每条席位对象 `{n,b,s,yz,g}`，`g` 即游资名；`yz` 标志与游资名不完全对应（深股通专用/北向资金、拉萨天团 `yz=0` 但有 `g`），故游资名以 `g` 非空为准，不看 `yz` 标志。
- 构建层 `build_lhb.py`：新增 `_norm_seats()` 为每条席位补 `yz_name`（=g 归一化），席位 JSON 序列化进 `buy_seats`/`sell_seats`；全量重建 1680 JSON → 118130 行，席位 1175906 条全部含 `yz_name`，其中 365073 条游资名非空（上海超短帮/北向资金/小鳄鱼/拉萨天团等）。
- 接口层 `app.py` `/api/lhb/stock`：席位归一化兼容新旧库（旧数据仅 g / 新数据含 yz_name），保证每条席位返回 `yz_name`。
- 前端 `web/detail.html` 席位表在「席位」与「买入额」之间插入「游资」列（`yzName()` 读 yz_name，兼容 g；无游资为空字符串、不显示占位符），表头与 colspan 4→5 同步；`.yz-cell` 左对齐暖金色；其余列顺序/含义/金额单位/柱底纹/battle 图不变。
- 验证：py_compile OK、node --check JS_SYNTAX_OK；浏览器实测（会话 gfx-yz，2020-01-02 000998.SZ）表头「席位|游资|买入额|卖出额|净额」、游资列显示「上海超短帮」「北向资金」、无游资空白、截图确认；`verify_round9.py` RESULT PASS、rows_bw=7408844 未变。quantdb/build_shapes/数据口径零改动。

## 第29轮（增量更新修复 + 龙虎信息框两栏 + 相似池龙标 + 无相似股清空 + build.duckdb 只读分析）

- **① quantdb 增量误报修复**：根因是第28轮手写 `quantdb_state.json` 基线把当时源指纹认领为"已构建"，`quantdb_has_increment()` 纯比对指纹不校验产物最新交易日 → 产物停在 2026-12-11 却一直报"已最新"。修复：app.py 新增 `_src_latest_trade_day()`（扫 `dt=YYYYMMDD` 分区取最大）与 `_parquet_latest_trade_day()`（查 `daily_bw.parquet` 的 max(dt)），`quantdb_has_increment()` 优先判"源最新交易日 > 产物最新交易日"。重建后 `date_max=2026-12-18`、`rows_bw=7769843`，再点按钮 `skipped:true` 不再误报。
- **② 龙虎榜信息框改两栏 + 三个显隐开关**：长席位名曾与游资名重叠——席位列改 `table-layout:fixed`+colgroup 列宽 44/16/13.33%×3、`.nm` 用 ellipsis 截断，根治压列。整框拆为框1（标题+汇总表+上榜原因，180px）与框2（买卖对抗图+席位表，460px）左右并排；`position:fixed`+窗口右缘 clamp 自动向左翻转，修复右栏窄时框2溢出屏幕、flex table `width:100%` 循环膨胀（pane 宽到100万px）两个实测缺陷。settings.js 模块④从单勾选扩为四项：当日信息框 `showReadout`、龙虎总开关 `showLhb`、框1 `showLhb1`、框2 `showLhb2`，均 localStorage 持久化并经 `gfx-settingschange` 即时联动。
- **③ 相似股池龙标**：两股对比右栏 `形态相似股池` 中当日上榜个股简称后加圈「龙」，复用 `renderPool()` 现有 `lhb-badge`（按 `lhbDayCodes` 6位代码命中），similar 面板同样走 `loadLhbDay()`，不新增口径。浏览器实测基准 002277.SZ 右栏 50 只中 000669.SZ/000656.SZ 带标。
- **④ 无相似股清空**：原 similar 切换到无相似股基准时保留旧股 K线/readout/筹码/涨停基因造成残留。新增 `Panel.clearChart()`：`++loadSeq` 作废旧响应、清 current/chipData、清空 K线/MA/量/换手/排名 series、清 readout/lhb-box/筹码画布/涨停基因，info 显示"该基准股票当日无形态相似股"。切回有相似股基准正常恢复。
- **⑤ build.duckdb 只读分析**（32.46GB / 34.85GB bytes，只读连接、零写入）：28 张表，`bw.dt/fw.dt` 范围 2016-01-04~2026-12-18、`cal` 到 2026-12-31。11 张 7769843 行的宽表是体积主因：`bw_valid`(42列)≈1965MB、`bw_rank2`(47列)≈1941MB、`bw_rank`(46列)≈1936MB、`bw_turn2`≈1922MB、`bw_turn`≈1863MB、`bw_sig2`≈1794MB、`bw_sig`≈1790MB，`bw_final`/`bw_ma`/`fw_ma`/`bw`/`fw` 次之；活跃块合计≈16GB，文件 33GB 说明含约一倍历史 checkpoint 未回收空间（中间表 CREATE OR REPLACE 反复重建留下旧版本块，`has_updates=0`、全部 persistent）。未删除/未修改任何文件。
- 验证：`py_compile app.py` OK、`node --check` JS_SYNTAX_OK(52161字符)、`SETTINGS_JS_OK`；浏览器实测（会话 gfx-r30）逐项 DOM+截图：quantdb 3 接口 skipped、两框布局 180+460 无溢出、长名 ellipsis、三勾选联动（p1Hidden/p2Hidden/roDisplay）、相似池龙标 2 枚、无相似股清空→切回恢复；`verify_round9.py` RESULT PASS exit=0。quantdb 数据口径/build_shapes/原有 parquet 生成逻辑零改动。

## 第30轮（K线左侧画线工具栏 + 自动吸附 + 永久保存）

- 唯一业务文件 `web/detail.html`：在 `.kline` 内新增左侧悬停滑出的画线工具栏（`.draw-hotzone` 触发，`.draw-toolbar` 默认 `translateX(-100%)`，鼠标进入 `.open` 滑出、离开延时 160ms 收起），11 个工具（鼠标/直线/射线/水平线/线段/多段线/箭头/矩形/文字/删除/清空）与「自动吸附」勾选框。
- 新增 `class DrawLayer`：透明覆盖画布存**逻辑坐标**（`li` 逻辑索引 + `price` 价格），缩放/平移时经 `logicalToCoordinate` / `priceToCoordinate` 重算并重绘，图形随 K 线同步，`candle.setData` 数据口径零改动；`.draw-canvas` 平时 `pointer-events:none`（仅绘制态 armed 时接收鼠标），不影响原有十字光标/tooltip。
- 自动吸附：`resolvePoint()` 在吸附开启时取最近 bar 的 high/close/open/low 四价中与鼠标 y 最近者，返回 `{price,snapped:true}`；关闭时返回 `coordinateToPrice` 原始落点 `{snapped:false}`。删除用点到线段距离命中，清空带确认。
- 永久保存：`localStorage` 键 `gfx_draw_v1|<symbol>|<period>`，新增/删除/清空即时落盘，切股切换、刷新页面自动恢复。
- 实测缺陷修复两处：①`.draw-hotzone` 的 `mouseleave` 原用 `e.target` 判断恒真致工具栏永不隐藏 → 改延时 + `:hover` 检查；②两点类工具（直线/射线/线段/箭头/矩形）第二次点击原重置 draft 而非提交 → 改「第二次落点覆盖橡皮筋点后 `commitDraft()`」。
- 验证：`node --check` 内联 JS_SYNTAX_OK(65800字符)、结构断言 OK；浏览器实测（会话 gfx-draw）：11 工具 title 齐全、8 种绘制工具全部落形、删除 8→7 / 清空→0 且落盘同步、吸附四价 high/close/open/low 全命中、关闭吸附落点=原始价(diff=0 且不等于任何 OHLC)、刷新后图形恢复、缩放后 x 399.9→314.1 跟随而价格不变、像素采样渲染确认；`verify_round9.py` RESULT PASS exit=0，原有 bars=1173/candle/readout 不受影响。

## 第31轮（工具栏重排 + 删除模式 + 抓手 + 均线数值开关 + 筹码细化 + 副图指标选择）

- 唯一业务文件 `web/detail.html`，K线数据/口径零改动（app.py、parquet、`/api/*` 均未动）。
- **① 工具栏**：`.draw-toolbar` 由 translateX 滑出改为 `opacity 0→1` 渐显渐隐（transition .35s，配 pointer-events 切换），gap 8px、按钮 32×32 SVG 图标；去掉多段线/文字，新增抓手并置于最前，保留鼠标/直线/射线/水平线/线段/箭头/矩形/删除/清空与吸附勾选。
- **② 自动收手 + 删除模式**：水平线单击提交、两点工具第二次落点覆盖橡皮筋点后 `commitDraft()`，提交统一 `setTool('cursor')`；删除态 `.draw-canvas.deleting`（cursor:pointer），`DrawLayer.paint()` 用红色描边+发光，鼠标邻近 `hitTest()` 选中（阈值 10px，矩形内部 d=0），点击 `deleteShape()` 即时落盘。
- **③ 抓手**：`setTool('hand')` → `Panel.setHandMode(true)`；LWC 枚举无 `None`，实际用 `CrosshairMode.Hidden`（三图 mode=2）彻底隐藏十字虚线，`onCrosshair`/`onPointerLeave` 早退，清 lhb 悬浮框；读数、副图、筹码、涨停基因钉在**可视区最右 K 线**，主图可视范围变化自动 `activateRightEdge()` 跟随。抓手中 canvas `pointer-events:none`，仅拖动 K 线（`handleScale:false`、`handleScroll:true`）。
- **④ 均线数值总开关**：均线设置弹窗顶部「显示右侧均线数值」，关闭时全部 MA series `lastValueVisible:false`，价格轴右侧无任何 MA 标签；独立于曲线显隐，localStorage `gfx_ma_val_v1`。
- **⑤ 筹码细化**：`computeChips()` 价格档 N 200→600，条高 4px→2px，区间更细且不再糊成一片。
- **⑥ 副图指标**：两副图左上下拉可选 换手率/换手率分位数/MACD/ATR，`Panel.setSubIndicator(slot,key)` 重建 series，`getIndData()` 按 bars 缓存 EMA/RMA；齿轮弹窗改参数（MACD short/long/m=12/26/9，ATR n=14），localStorage `gfx_sub_ind_v1`、`gfx_ind_params_v1`。修复刷新后下拉显示与 series 不一致（bindEvents 回填 `sel.value=subInd[slot]`）。
- 验证：`node --check` 内联 JS_SYNTAX_OK；`verify_round9.py` RESULT PASS；浏览器实测（会话 gfx-r10-2d5f67d14d11）：渐显渐隐/10 按钮全 SVG、画线自动回 cursor、删除红色发光 21/21 像素采样+悬停选中+点击删除、抓手 mode=2 且读数随最右 K 线从 2019-11-06→2016-11-01、lhb 不弹、MA 数值关/开持久、筹码 600 档、MACD/ATR 切换与参数 5/10/5 落盘刷新一致；截图 `verify_r10_detail.png`/`verify_r10_toolbar.png`。

## 第32轮（画线删除整线命中 / 画线时滚轮缩放 / 副图可拖高度 / 固定最大纵坐标 / 情绪周期与温度计独立）

- 唯一业务文件 `web/detail.html`；`app.py`、parquet、`/api/*` 与 K 线口径零改动。Python 验证统一用 conda `stock` 环境 `D:\Softwares\miniconda3\envs\stock\python.exe`。
- **① 删除整线命中**：`DrawLayer.hitTest()` 按 kind 处理——hline 全宽命中；line/ray 用点到直线（射线限起点方向）距离判定，不再局限于两端点之间；矩形/多段线沿用原逻辑。浏览器实测：水平线在远离设立点处可删除、直线在过第二点的延长线上可删除。
- **② 画线时滚轮缩放**：`bindCanvas()` 在 `#draw-canvas` 上捕获 `wheel`，按 `WHEEL_SCALE` 倍率转译为主图 `timeScale().setVisibleLogicalRange()`，并 `preventDefault()` 阻止页面滚动；canvas 只在 armed 时 `pointer-events:auto`，滚轮转译不影响落点/吸附。实测滚轮 span 495→449.9 后仍可正常落形。
- **③ 副图拖动高度**：新增 `.sub-resize` 把手（左右两栏各有 turn/rank 两个），`Panel.bindSubResize()` 支持拖动与双击复位 110px，高度写入 `gfx_sub_height_v1`；CSS `max-height:min(260px,35vh)`（620px 视口下实测上限 217px）并把 `.turn/.rank` 设为 `flex:0 0 auto`，多余空间由主图吸收。`syncChartWidths()` 在 applyOptions 前后保存并写回 logical range，拖动不压缩可视窗口；实测 110→217 封顶、双击复位、窗口 from/to 完全不变。
- **④ 固定最大纵坐标**：每个指标（换手率/分位数/MACD/ATR）设置弹窗新增「固定最大坐标值」，存 `gfx_ind_max_v1`；`setSubIndicator()` 在 rebuild series 时挂 `autoscaleInfoProvider`，`priceScale()` 固定 `maxVisibleValue`/`minVisibleValue`。实测分位数设 100 后 `priceToCoordinate(100)=6.4`（顶部）、50→39.5，清空后恢复自适应。
- **⑤ 情绪/温度独立**：日期选择器旁拆成 `.anchor-pill`、`.emotion-pill`、`.temp-pill` 三个兄弟空间；情绪周期按描述取 `EMOTION_COLORS`（冰点蓝/修复绿/升温黄绿/降温橙/退潮橙红/高潮红/混沌灰）作边框与 18% 底色；温度为 `.thermo` 温度计（10×20px 管体 + 内部 `.thermo-bar` + 右侧数值），阈值 `TEMP_LEVELS`：<20 ❄️蓝、<40 🌤️青、<60 🌱绿、<80 ☀️黄、<100 🌡️橙、≥100 🔥红，条长 = clamp(温度,0,100)%。实测 2025-11-05：情绪升温期黄底、☀️温度 63、bar fill=63%；无总龙头数据的 2019-01-08 两个 pill 隐藏。
- 验证：`node --check` 内联 JS_SYNTAX_OK(84010 字符)；`verify_round9.py` RESULT PASS（conda stock / Python 3.12.16）；浏览器会话 gfx-r12c-2d5f67d14d11 逐项实测通过，截图 `verify_r12_detail.png`。

## 第33轮（模拟交易训练：首页入口 / 开始页 / 看板 / T+1 交易 / 存档 / 后台收益看板）

- 改动文件：`web/home.html`、`web/simulator.html`（新增）、`sim_trade.py`（新增）、`app.py`（新增路由与接口）；`web/detail.html` 与 parquet/日线口径零改动，K线看板通过 iframe 复用。
- 首页删「数据口径」，「个股查询」改「模拟交易训练」卡片并指向 `/simulator`。模拟训练为独立页面：开始页（开始档案 / 读取档案 / 设置占位）、初始弹窗（账户名、初始资金、印花税勾选与百分号换算、2020 年后随机起始日）、看板（iframe `/detail?dt=...`）、账户横条、可拖悬浮球与交易窗、后台看板。
- 看板复用原 K线/副图/筹码/涨停基因/龙虎标注，注入覆写仅做 UI 层：返回改「返回开始页面」、隐藏两股对比、日期选择器禁用、上一日隐藏、下一日触发 `Sim.nextDay()` 推进交易日；股池注入「当日龙虎榜 / 当日游资榜 / 当日强势」筛选按钮，复用 `lhb_view`、`daily_bw_view` 既有口径，不改 parquet。
- 数据结构：`data/sim_trade/profiles.json` 为档案索引（`id/name/initial_cash/stamp_rate/start_date/created_at/updated_at`）；每档 `data/sim_trade/{pid}.json` 存 `cash,position,trades,stock_stats,diamonds,last_date,today_buy`。`position` 含 `symbol/name/quantity/available/cost/last_price`；`trades` 每笔含 `id/date/side/symbol/name/quantity/price/amount/fee/stamp_tax/commission/cash_after/realized_pnl/diamonds_earned`。原子写、重启可恢复。
- 交易规则：撮合价强制取服务端当日收盘价（前端伪造无效）；成交量必须 100 整数倍；手续费 = 成交额 ×（印花税 + 万分之一固定佣金）；买入扣现金并增加 `today_buy`，卖出可用量 = 持仓量 − 当日买入量（T+1）；一次只持一只股票；钻石按单只股票累计已实现收益每满 50% 得 1 枚（`floor(realized/buy_cost/0.5)`），多只累加。
- 后台看板：`/api/sim/daily/{pid}` 逐交易日返回资产、收益、仓位、持仓、当日买卖与首日买入标记；ECharts 收益曲线 + 仓位柱，tooltip 显示日期/收益/资产/仓位/持仓与当日卖出；表格按股票与日期列持仓量、持仓金额、当日买入量、当日卖出量、卖出金额、盈亏、备注（首日「新买」/「当日卖出」）。看板左侧保留「收益展示 / 持仓明细 / 交易记录 / 数据统计」导航，后三项为「敬请期待」占位；「收益展示」内「← 返回看板」回到模拟交易看板，不影响存档。
- 验证（conda stock）：`py_compile app.py sim_trade.py` OK；`node --check` 内联 JS OK（home/simulator/detail）；`verify_round9.py` RESULT PASS exit=0。后端实测：2643 交易日，创建/读取/删除多档、000001.SZ 2020-01-02 买 100 股（fee 0.43）、同日卖被 T+1 拒绝、2020-01-03 卖 realized 38.47、逐日资产 99999.57→100038.46；钻石测试 603392.SH 2020-04-29 买 12.60、2020-08-03 卖 288.61 得 43 枚。浏览器会话 `gfx-sim` 实测：首页卡片跳转、随机起始日、税 0.01→0.0001、股池 lhb 77/yz 66、量额联动（100 手→111368.21 元、10000 元→8 手、1/2→44 手/49002.01 元）、买入 4400 股 fee 9.80、T+1 拒绝、次日解锁后可卖 2200 股 fee 5.39、后台看板资产 104907.26 元 +4.91% 仓位 25.70%、多档读档与删档确认弹窗均通过。
- 已知限制：语音语义筛选原未做；第41轮已补「条件选股」自然语言入口与只读选股后端，第42轮左下设置已支持 OpenAI 兼容配置并实时拉取模型，但 xdpool 网关实测时未启动、模型未选定，完整链路仍待用户启动网关并选模型（见文末）；一次只持一只股票（该限制已在第39轮解除，见文末）；后台看板其他入口为「敬请期待」占位。

## 第34轮（8项修复：ATR对齐 / 模拟首页与日期 / 名称与股池 / 设置拖动 / K线颜色 / K线截断）

- 改动文件：`web/detail.html`、`web/simulator.html`、`web/settings.js`、`web/settings.css`、`sim_trade.py`、`build_data.py`、`data/stocks.parquet`（名称回填）、`data/stock_name_fallback.json`（新增）；`app.py` 数据口径、parquet 日线字段零改动。
- **① ATR 对齐**：`indicatorData` 的 ATR 改为按前 n 日（含当日）简单平均真实波幅，前 n-1 日为空白；`setSubIndicator` 为每个副图增加隐藏锚点 series，使副图时间轴起点与主图一致；参数弹窗内 n 即时生效。实测 2021-05-12 主/副图可见逻辑区间一致、logical 0 对齐，n=5 时副图标题与参数同步。
- **② 模拟页首页按钮**：`simulator.html` 左上角新增 `#sim-home`「首页」按钮跳转 `/`。
- **③ 名称回填**：`build_data.py` 构建 stocks 时用 LHB 名称 + `data/stock_name_fallback.json` 回填 208 只仅代码股票（如 002336.SZ→人乐退、600225.SH→退市卓朗）；缺流通股本的退市股（002336/600225 等）无换手率，前端按空值显示为「-」，不再误显示 0。
- **④ 设置悬浮按钮拖动**：`settings.js` 增加 pointer 拖动、视口边界 clamp 与 localStorage `gfx_gset_fab_pos_v1` 持久化，5px 阈值区分点击；实测从 (22,558) 拖到 (102,574)，刷新后位置保持。
- **⑤ 模拟日期/看板**：移除账户横条日期（`#board-date`）与 iframe 标题「个股详情」后的日期（`dt-title`），仅保留日期选择器；同时修正 `#dashboard` 被 fixed `#board` 遮挡的问题（fixed + z-index）。
- **⑥ 股池修复**：`sim_trade.filter_pool` 龙虎/游资按代码去重（修复 2021-05-12 000625.SZ 重复），仅保留主板 `stocks_view` 内股票并补全名称/换手率（688050 等非主板不再出现），池子点击不再「数据加载异常」。
- **⑦ 模拟 K 线截断**：`detail.html` 在 `_sim` 参数下按 D 截断 bars/secondary，后续 K 线为空；下一日推进后重载才显示下一日。
- **⑧ K 线颜色设置**：`settings.js` 新增「K线颜色」模块（三层次 / 单层次），localStorage `gfx_kline_color_v1`，`gfx-settingschange` 广播；`detail.html` 的 `zoneColors` 在单层次时 alpha=1（仅亮），K线与成交量柱同步。
- 验证：`node --check` 内联 JS 全部 OK；`py_compile app.py sim_trade.py build_data.py` OK；`verify_round9.py` RESULT PASS；浏览器会话 gfx-r35 逐项实测（ATR 参数 n=5 生效、拖动/保存、颜色 alpha 1 vs 0.32、002336 名称与空换手、sim 池无重复无 688050、首页跳转、日期移除、K线止于 2021-05-12 且次日推进为 05-13、看板正常显示）。

## 第39轮（多股模拟交易 / 持仓面板 / 看板四 tab）

- 改动文件：`sim_trade.py`、`web/simulator.html`、`verify_round39.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`；`app.py` 仅透传接口零改动，`web/detail.html` 零改动。
- **多股持仓**：档案状态由单 `position` 升级为 `positions` 字典（按 symbol 独立成本/数量/浮盈），T+1 锁定 `today_buys[symbol]` 按股独立；旧档案缺字段自动迁移并保留 `position/today_buy` 兼容字段；资产、钻石、逐日序列 `holdings` 明细与持仓股池按多股计算。
- **界面补全**：`simulator.html` 新增独立「持仓管理」悬浮球与面板（逐股统计、可卖/浮盈/收益率、一键「交易/卖出」指定股票并锁定交易窗），看板「持仓明细/交易记录/数据统计」三个 tab 全部实装，收益展示逐日表格按多股拆行展示。
- 验证：`py_compile`/`node --check`/`verify_round39.py`/`verify_round9.py`/`verify_round35.py`/`verify_round36.py` 全 PASS；浏览器会话 gfx-r39-2d5f67d14d11 实测两只股票同时持仓、分股 T+1 解锁、独立卖出、看板四 tab 与逐日表展开；截图 `gfx_r39_positions.png`、`gfx_r39_dashboard.png`。

## 第40轮（后台数据入口 / 统一返回看板）

- 改动文件：`web/simulator.html`、`README.md`、`docs/PROJECT_INDEX.md`；后端与数据零改动。
- **入口**：账户横条「后台看板」改为右上角「后台数据」（`margin-left:auto`），后台页标题同步为「后台数据 · 收益展示」。
- **返回**：进入后台数据后左上角「首页」动态切换为「返回看板」（`Sim.setHomeMode`），点击调用 `Sim.closeDashboard()` 返回看板；删除后台四个卡片右上角的 `#dash-close`/`.dash-back` 共 4 个按钮，收益/持仓/交易/统计任意 tab 均可通过左上角返回看板；看板态左上角仍为「首页」并跳 `/`。
- 验证：`node --check`/`py_compile`、`verify_round39/9/35/36` 全 PASS；浏览器会话 gfx-r40-2d5f67d14d11 实测按钮右上角定位、四个 tab 返回、看板态首页跳转，详见 `GFX-VERIFY-r40`。

## 第41轮（曲线自适应粒度 / 条件选股 / 自选股）

- 改动文件：`web/simulator.html`、`web/detail.html`、`app.py`、`filter_engine.py`（新增）、`docs/FILTER.md`（新增）、`verify_round40.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`；`sim_trade.py` 与 parquet 数据口径零改动。
- **曲线粒度**：后台数据收益/资产/仓位三图共用局部聚合结果，按交易日点数 N 自适应：N≤120 按日、120<N≤500 按月、500<N≤1200 按半年、N>1200 按年；每组取组内最后交易日（期末快照），tooltip 标注快照粒度，`axisLabel.interval` 改 auto；逐日表、统计、汇总与 `/api/sim/daily` 仍保持全量口径。
- **条件选股**：原「当日强势」入口改为「条件选股」，点击弹出自然语言搜索框；`docs/FILTER.md` 定义字段/运算符/JSON schema/只读边界，`filter_engine.py` 用白名单重建参数化 SELECT，服务端二次校验，禁止 AI 输出原生 SQL 与写操作；接口 `POST /api/sim/filter/plan` + `/run`，下一交易日按已保存计划重跑。
- **AI 阻塞项**：项目内无已有 AI 接入，未虚构地址/模型/密钥；`GFX_AI_ENDPOINT`、`GFX_AI_MODEL`、`GFX_AI_API_KEY` 必须填写真实值。未配置时确定按钮返回 503 `AI_NOT_CONFIGURED` 并列出缺项，不返回默认条件或假结果；游资席位字段与混合 AND/OR 嵌套为已知筛选规则缺口，见 `docs/FILTER.md`。
- **自选股**：股池项右侧 `＋/－` 按钮（`<button>` 不干扰 `measurePoolWidth`），localStorage 键 `gfx_watchlist_v1`，同源 iframe 共享；「持仓股」右侧新增「自选股」按钮，新增只读接口 `GET /api/watchlist/pool` 按 D 日返回自选股 `{symbol,name,fhsl}`，不写档案、不改 day_hits/持仓口径。
- 验证：`py_compile app.py filter_engine.py sim_trade.py`、`node --check` simulator/detail 内联脚本、`verify_round40/39/9/35/36` 全 PASS；浏览器会话 gfx-r41-bbde1f8492a4 实测 27/247/1092/1703 点分别落日/月/半年/年档（x 轴点数 27/13/9/7），三图日期对齐；条件选股弹窗与 503 阻塞提示、结构化计划结果接入股池、自选股增删/四种展示方式/自选股池、右上角后台数据与左上角返回看板、多股持仓视图与资产均通过。

## 第42轮（设置接入 OpenAI 兼容 AI / 游资榜净买入降序 / A股主板展台）

- 改动文件：`app.py`、`filter_engine.py`、`sim_trade.py`、`web/settings.js`、`web/settings.css`、`web/home.html`、`web/showcase.html`（新增）、`verify_round42.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`；`web/detail.html`、`web/simulator.html` 零改动。
- **① 左下设置 AI 配置**：`web/settings.js` 新增⑦「AI 配置（OpenAI 兼容）」模块，含提供商（默认 custom，可填 xdpool）、基础 URL（如 `http://127.0.0.1:8383/v1`）、API 密钥（password 框）、「获取模型」与模型下拉；配置存 localStorage `gfx_ai_config_v1` 并同步到服务进程内存。`filter_engine.py` 运行时配置优先、环境变量兜底；`GET/POST /api/ai/config` 只返回公开投影（密钥绝不下发）；`POST /api/ai/models` 实时请求网关 `/models` 取 `data[].id`，无默认/虚构模型；SSRF 防护（仅 http(s)、http 仅回环、禁 userinfo/查询串、响应体上限）。未选定模型时 `configured=false`，条件选股仍 503 阻塞、不伪造结果。
- **② 游资榜排序**：`sim_trade.py::filter_pool` 的 `yz` 分支返回前按 `net`（净买入额，元）降序稳定排序，NULL 最后；其余池（lhb/limitup/holdings/watchlist）排序口径不变。
- **③ A股主板展台**：`web/home.html` 高收益分析左侧新增「A股主板展台」卡片（三卡布局，窄屏自适应）；`app.py` 新增 `GET /showcase`；新建 `web/showcase.html` 用 iframe 复用 `detail.html`（顶部布局/K线/筹码/涨停基因一致），注入只读股池按钮条（全部/自选股/当日龙虎榜/当日游资榜/条件选股），无模拟账户/持仓 UI；`sim_trade.py` 新增 `all` 模式（当日全部主板股票，fhsl 降序）。展台「全部」展示当日全部股票，游资榜按②排序。
- 验证：`py_compile`、`node --check`、`verify_round42/40/39/9/35/36` 全 PASS；浏览器会话 r42-2d5f67d14d11 实测：首页展台在最左、点击进入组合版面、`/showcase` 股票池 3193 只标题「展台股池（3193）· 全部」、游资榜 47 只严格降序（top 康强电子 258028874.45）、模拟训练游资榜 39 只降序、设置保存与密钥不回显、「获取模型」在网关未启动时友好报错且无伪造模型、条件选股弹窗与 503 阻塞、多股档案持仓 2 档/资产 1000518.74、后台数据导航与返回看板无回归。
- **待用户处理**：启动 xdpool 网关（`http://127.0.0.1:8383/v1`）后，在左下设置点「获取模型」并选定模型，即可启用自然语言条件选股；当前不写死模型或伪造结果。`docs/FILTER.md` 的游资席位字段与嵌套 AND/OR 仍为已知筛选规则缺口。

## 第43轮（展台三项修复：返回首页 / 自选股日期联动 / 相似股实现对齐）

- 改动文件：`web/detail.html`、`web/showcase.html`、`README.md`、`docs/PROJECT_INDEX.md`；`app.py`、`sim_trade.py`、`filter_engine.py`、`web/simulator.html`、`web/home.html`、`web/index.html` 零改动；模拟交易训练、首页卡片布局、其他股池口径均未改动。
- **① 返回首页**：`web/detail.html` 新增 `SHOWCASE_CTX = params.get('embed') === 'showcase'`；展台态（`embed=showcase`）将左上角链接文案改为「← 返回首页」、`href="/"`、`target="_top"`（跳出 iframe 整页回首页）。高收益分析路径 `/detail?dt=...`（无 embed 参数）保持原「← 返回高收益分析」→ `/analysis` 不变。实测点击展台返回链接后整页 URL 变为 `http://127.0.0.1:8765/`。
- **② 自选股日期联动**：根因是展台 iframe 内 detail 的默认 `loadMainlineDay().then(()=>leftPanel.loadPool())`（`/api/day_hits`）与展台外壳 `applyFilter('watchlist')` 异步竞态，前者后到覆盖为「当日全部股票」。修复：展台态跳过 detail 默认 `loadPool`（股池完全由展台外壳注入）；`gotoDate()` 在展台态保留 `embed=showcase` 参数，iframe 重新加载后外壳按 `currentMode` 重新 `applyFilter`。实测自选股（3 只）切日期到 2026-12-17 后标题仍为「展台股池（3）· 自选股」、按钮 active 为自选股、3 只股票，无二次刷新。
- **③ 两股对比相似股池对齐**：展台右栏相似股池复用 detail 的 `Panel('similar')` 实现（数据源 `/api/similar?dt=&symbol=`、sim≥0.8、标题「形态相似股池（N）· 基准 X · sim≥th」），不另起一套；`web/showcase.html` 的 `applyFilter` 在股池切换后调用 detail 既有的 `rightPanel.refreshSimilar()`，使右栏基准随展台股池联动（与高收益分析中左栏切股联动一致）。实测展台切「当日游资榜」后右栏基准由 002119.SZ 联动为 000678.SZ，格式与高收益分析路径一致。
- 验证：`py_compile`（app/filter_engine/sim_trade）=0、`node --check`（detail/showcase 内联脚本）=0、`verify_round42/40/39/9/35/36` 全 PASS；浏览器会话 gfx-r43-2d5f67d14d11 实测三项修复与高收益分析路径无回归，详见 `GFX-VERIFY-r43`。

## 第44轮（展台设置即时生效 / 纯净与银灰暗模式）

- 改动文件：`web/showcase.html`、`web/theme.js`、`web/theme.css`、`README.md`、`docs/PROJECT_INDEX.md`；`app.py`、`sim_trade.py`、`filter_engine.py`、`web/detail.html`、`web/settings.js`、`web/simulator.html`、`web/home.html`、`web/index.html` 零改动；模拟交易训练、首页卡片布局、其他股池口径均未改动。
- **① 展台设置 ①–⑤ 即时生效**：根因是设置弹窗由父页面 `showcase.html` 渲染（`settings.js` 在 iframe 内 early-return），`gfx-themechange` / `gfx-settingschange` 只派发在父 window，而实际图表/面板在 `#sc-frame` 的 `detail.html` 内、监听的是 iframe window，事件从未到达；`simulator.html` 早有 relay（854–869），展台缺失。修复：在 `web/showcase.html` 增加同型 relay——`relayThemeToFrame()` 先 `fw.GFXTheme.apply()` 再在 iframe 派发 `gfx-themechange`，`relaySettingsToFrame(detail)` 在 iframe 派发 `gfx-settingschange`；覆盖主题、亮暗、股池默认展示、K 线颜色、信息框显示①–⑤全部即时联动。
- **② 纯净/银灰暗模式**：根因是 `theme.css` 中 `pure` / `silver` 原生为浅色，且只有 `.light-mode` 亮色覆盖层、没有深色覆盖层；切暗只是移除 `.light-mode`、仍留浅色原生值，表现为「无暗模式」。修复：`theme.js::apply()`（及 DOMContentLoaded 回退）在暗态给 html/body 加 `dark-mode` 类；`theme.css` 新增 `:root[data-theme="pure"].dark-mode, :root[data-theme="silver"].dark-mode` 深色覆盖层（仅这两套浅色主题生效，不影响本就深色的 blue-black/black-gold/cyber），accent 保留原主题色。
- 验证：`py_compile`（app/filter_engine/sim_trade）=0、`node --check`（theme.js / showcase 内联脚本）=0、`verify_round42/40/39/9/35/36` 全 PASS；浏览器会话 `gfx-r44-2d5f67d14d11` 实测：切 pure 主题后父子页面 `data-theme` 同步为 pure、`dark-mode` 同步、背景 `--bg=#0b0e14`；亮暗切换同步；股池展示改「仅代码」后 iframe 下拉同步、股池 3193 只不变；K 线颜色改单层次、信息框/龙虎榜开关均派发到 iframe（探针捕获 3 次 `gfx-settingschange`、detail 含 `kline=single`/`pool=code`/`readout=true`）；银灰暗模式 `--bg=#0b0e14`、`--accent=#5a6b7b` 保留；无 console 错误。详见 `GFX-VERIFY-r44`。

## 第45轮（股池右边缘可拖动 / 展台龙虎榜龙字）

- 改动文件：`web/detail.html`、`web/showcase.html`、`README.md`、`docs/PROJECT_INDEX.md`；`app.py`、`sim_trade.py`、`filter_engine.py`、`web/theme.js`、`web/theme.css`、`web/settings.js`、`web/simulator.html`、`web/home.html`、`web/index.html` 零改动；股票池口径/筛选/排序/选择/跳转/模拟交易逻辑零改动。
- **① 所有界面股票池右边缘可拖动**：`web/detail.html` 的 `.pool` 加 `.pool-resize` 把手（`position:absolute;right:-4px;width:8px;cursor:col-resize;z-index:20`，镜像既有 chip-resize），Panel 内新增 `poolUserWidth` 覆盖值、`applyPoolMode()` 在有覆盖值时优先用它，`bindPoolResize()` 用 pointerdown/move/up 只改 pool 的 width/minWidth（clamp 84–600）并 `syncChartWidths()`，双击把手恢复按展示模式自动定宽。因所有股池（普通 detail 左池、两股对比右池、展台 `#sc-frame` iframe、模拟看板 `#board-frame` iframe）共用 detail 的 `.pool` 代码，一处覆盖全部界面；拖动只改显示宽度，不动股池口径/滚动/联动。
- **② 展台当日龙虎榜带圈龙字**：根因是展台态 detail 跳过默认 `loadPool()`（避免覆盖展台股池），`lhbDayCodes` 永远为空、`.lhb-badge` 不渲染。修复：`web/showcase.html` 的 `applyFilter` 在注入股池前 `await leftPanel.loadLhbDay()`，复用 detail 既有 `.lhb-badge`（判断 `showLhb && lhbDayCodes.has(code6)`），仅当日上榜股票简称右侧显示带圈龙字，未上榜/其他界面不显示，不影响简称点击与股池联动。
- 验证：`node --check`（detail/showcase 内联脚本）=0、`py_compile`=0、`verify_round42/40/39/9` 全 PASS；浏览器会话 `gfx-r45-2d5f67d14d11` 实测：detail 左池 250→330、右池 94→154、展台 iframe 池 250→320、模拟看板 iframe 池 250→300 均可拖动，main 相应收窄、body 无横向溢出、股池条目数不变、滚动/简称点击/联动未受影响，双击恢复 250；展台 2026-12-18「全部」池 3193 只中 49 只带龙字且与 `/api/lhb/day` 上榜代码交集完全一致（49/49 无漏无误），「当日龙虎榜」模式 49/49、「当日游资榜」47/47 全带龙字，非上榜股票无龙字、其他界面未新增龙字，带龙字简称点击可正常切换个股。详见 `GFX-VERIFY-r45`。

## 第46轮（条件选股六位代码 / 交易模拟前复权口径 / 交易窗代码输入 / 后台三图 tab+日期范围）

- 改动文件：`filter_engine.py`、`sim_trade.py`、`app.py`、`web/simulator.html`、`docs/FILTER.md`、`docs/PROJECT_INDEX.md`、`README.md`，新增 `verify_round46.py`；`web/detail.html`、`web/showcase.html`、`web/theme.js`、`web/theme.css`、`web/settings.js`、`web/home.html`、`web/index.html` 零改动；研究/展示价格口径、选股筛选条件本身、股票池口径/排序/选择/跳转零改动。
- **① 条件选股六位代码规范化**：`filter_engine.py` 新增 `_CODE6_RE/_CODE6_LIKE_RE/_norm_code6()`，`validate_plan()` 对 symbol/code 字段的 =/!=/IN/LIKE 值去 `.SZ/.SH/.BJ` 后缀取前 6 位并置 `code6=True`，`build_query()` 对 code6 字段用 `SUBSTR(expr,1,6)` 比较；`ai_plan()` 提示词要求模型只输出六位无后缀代码。带后缀与不带后缀均命中同一只，`docs/FILTER.md` §3 补规范化说明。
- **② 交易模拟前复权口径**：`sim_trade.py` 的 `close_price()/_close_map()` 由 `daily_bw_view`（后复权）改读 `daily_fw_view`（前复权）；`app.py` 新增 `GET /api/sim/price?symbol=&dt=` 返回前复权收盘价；`web/simulator.html` 的 `Sim.fwPrice()`（带缓存）+ `currentStock()` 改从该接口取价，不再读随 K线 adj 切换而变化的 iframe bars；下单价仍由后端 `place_order` 以 `close_price()` 覆盖，成交价/盈亏/后台估值统一前复权。K线显示模式（前/后复权）只影响图形，不改变任何交易与后台价格口径。
- **③ 交易窗代码输入框**：`.trade-head` 只留「模拟交易」，新增 `.trade-symbol-row`（`#trade-sym` 六位代码输入框，默认填当前股票六位无后缀 + 右侧 `#trade-name` 简称）+ `#trade-code-msg`；`Sim.queryCodeInput()` 正则 `^(\d{6})(?:\.(SZ|SH|BJ))?$` 校验→`/api/search?q=` 热查询→`j.exact.symbol6` 命中则 `pinnedSymbol`+`frameEval loadStock`+`fwPrice`+`renderTradePanel` 自动切换到该股（含简称与下方全部交易信息），失败仅显示「查询失败：…」红字 + 输入框红框、不做任何切换，成功不提示；正在输入时不覆盖输入框。
- **④ 后台三图 tab + 日期范围**：后台收益看板新增 `.dash-chart-toolbar`：三 tab（收益曲线/资产曲线/仓位曲线，data-chart=profit/asset/pos）+ 七档日期范围（全部/近一月/近三月/近半年/近一年/近二年/自定义）+ 自定义起止日期；`Sim.rangeStartFor(preset)` 以训练模式当前日期 `this.dt` 为基准倒推月数，`applyChartRange()` 按起止过滤 series，`renderDashChart()` 只渲染当前一幅（`dashCharts` 恒 1）、三块图表块按 tab 显隐；选择任一范围后三图日期范围同步接管，自定义区间校验起≤止。
- 验证：`verify_round46.py`（7 项 code6/IN/前复权源/接口/UI代码输入/UI图表tab/运行时前复权差异）全 PASS，`py_compile`（app/filter_engine/sim_trade）=0、`node --check`（simulator 内联脚本）=0，回归 `verify_round42/40/39/9/35/36` 全 PASS；浏览器会话 `gfx-r46-2d5f67d14d11` 实测：000001/000001.SZ/600519/600519.SH 四种输入均命中（count=1）；000650.SZ@2021-05-11 前复权 7.708/后复权 9.693，切 iframe adj 到 forward 后交易窗价格仍 7.708 不变；交易窗默认 000650/仁和药业、填 600519→贵州茅台、000001.SZ→平安银行切换成功，999999→「未查询到该股票」、abc123→格式提示均不切换且当前股票不变；三图 tab 切换 charts 恒 1、仅对应一块可见，基准日 2021-05-11 近一月/三月/半年/一年/二年起点 04-11/02-11/2020-11-11/2020-05-11/2019-05-11，自定义 05-10~05-11 后三图 x 轴均只剩两天。详见 `GFX-VERIFY-r46`。

## 第47轮（信息框均线颜色复用主图 / 按显示模式配置股池默认宽度）

- 改动文件：`web/detail.html`、`web/settings.js`、`docs/PROJECT_INDEX.md`、`README.md`；`app.py`、`sim_trade.py`、`filter_engine.py`、`web/simulator.html`、`web/showcase.html`、`web/theme.js`、`web/theme.css`、`web/home.html`、`web/index.html` 零改动；主图均线颜色、K线口径、股池口径/筛选/排序/选择/跳转零改动。
- **① 信息框均线颜色复用主图**：`web/detail.html::renderReadout` 原把 MA5/10/20… 名称与数值渲染为无色文本、数值被 `.readout b{color:var(--txt)}` 染成统一文字色。改为名称 span 与数值 b 都内联 `style="color:${MA_COLOR[n]}"`，`MA_COLOR`（line 412）是主图 `addLineSeries({color:MA_COLOR[n]})` 的唯一颜色配置源，信息框直接复用、不另写颜色值、不改主图。
- **② 按显示模式配置股池默认宽度**：`web/settings.js` 模块③在「股票池默认展示」下为四种模式（both/name/code/collapsed）各加一个默认宽度输入（84–600px、留空=自动测量），持久化 `gfx_pool_widths_v1`（`{both,name,code,collapsed}` 每模式独立、互不串扰），`emit()` 在 `gfx-settingschange` detail 带 `poolWidths`（展台/模拟看板 relay 进 iframe）；`web/detail.html::measurePoolWidth(mode)` 优先读 `GSettings.getPoolWidth(mode)`、未配置才按内容自动测量，设置变更时清 `poolUserWidth` 拖动覆盖让新默认宽立即生效并保持。
- 验证：`node --check`（settings.js + detail 内联脚本）=0，`py_compile`/`verify_round42/40/39/9/35/36/46` 全 PASS；浏览器会话 `gfx-r47-2d5f67d14d11` 实测：默认股池与单股态 600519.SH 两页 MA5/10/20/60/120/250 名称与数值颜色逐一等于主图 `maSeries[n].options().color`（#fff3a0/#f5c542/#ff9e64/#60a5fa/#34d399/#f472b6），主图颜色未变；四模式设 300/180/140/95 后切模式 pool 宽逐一对应、刷新后保持、展台 iframe 同源读到 both=320 且 pool 宽 320px；拖动覆盖 420 后改设置清覆盖并应用 320；清空 both 回退自动 250px 且其他模式不变。测试后 localStorage 已清空。详见 `GFX-VERIFY-r47`。

## 第58轮（当日信息框情绪周期与温度随日同步 / K线颜色新增红涨蓝跌主题）

- 改动文件：`app.py`、`web/detail.html`、`web/settings.js`、`README.md`、`docs/PROJECT_INDEX.md`；`build_data.py`、`sim_trade.py`、`filter_engine.py`、`verify_round54.py`、`web/showcase.html`、`web/simulator.html`、`web/theme.js`、`web/theme.css`、`data/*` 零改动；情绪周期/温度口径、`/api/mainline/day` 响应、K线 OHLC/均线/复权/副图/标注口径零改动。
- ① 当日信息框情绪周期与温度：`app.py` 新增只读接口 `GET /api/mainline/days`，直接复用 `_mainline_index()` 缓存的 `mainline_view`（与 `/api/mainline/day` 完全同源同字段），按日返回 `{emotion, temperature}`（1030 天，2022-08-26～2026-12-18，不新增后端口径与计算）。`web/detail.html` 新增 `mainlineByDay` + `loadMainlineDays()`（首屏加载并在到达后补刷已显示读数），`renderReadout` 按 `t` 精确命中渲染情绪周期（沿用 `EMOTION_COLORS`）与温度（沿用 `TEMP_LEVELS` 图标/色阶）；该日无数据则完全不输出该行、不占位、不臆造，仍与 `gfx_show_readout_v1` 双向同步。
- ② K线颜色两种主题 × 两档层次：左下角设置模块④新增「颜色主题」下拉 `#gset-kline-theme`（`原有主题（红涨绿跌）`=默认 `orig` / `红涨蓝跌`=`rb`），与既有「颜色层次」`#gset-kline-color`（`three` 三层次 / `single` 单层次）组合成 4 档；持久化 `gfx_kline_theme_v1`，`GSettings.getKlineTheme()` 与 `emit()` 带 `klineTheme`。`web/detail.html` 以 `KLINE_THEMES` 唯一配置源替换原 `ZONE_RGB/VOL_RGB`，`zoneColors()` 按当前 `klineTheme` 取色（orig 跌 `0,255,157`/量 `77,255,184`；rb 跌 `33,150,243`/量 `66,165,245`），`applySettingsFlags` 与 `gfx-themechange` 触发所有 Panel `applyTheme()` 重设 K线/成交量色并保留可视窗口；展台/模拟 iframe 经既有 `gfx-settingschange` relay 同步，顶部无新增入口。
- 验证：`py_compile`（app.py）=0、`node --check`（settings.js + detail 内联脚本）=0；`verify_round2/9/35/36/39/40/42/46/51/53/54` 全 PASS（round54 同连接偶发 HEAD 月线 rank 浮点并列尾差，独立进程重跑 diff=0；round4/5/7 为既有历史断言/agent-browser 专用会话脚本）。浏览器会话 `r58-2d5f67d14d11` 实测：`/api/mainline/days` 1030 天，`2025-11-05` 情绪升温期/温度 63、`2026-12-18` 情绪修复期/温度 24、`2019-01-08` 与 `2022-08-25` 无命中；悬停 `2025-11-04`→情绪升温期 44、`2025-11-06`→情绪退潮期 43、`2022-08-25`→无情绪/温度文本与占位；`#gset-readout-chk` 开关双向同步 localStorage 与 Panel 显隐；主题两档×层次两档共 4 组合的 `zoneColors` 与已渲染 candle/volume series 颜色逐值一致；刷新后 `rb/single` 持久化；`/showcase` iframe 首屏继承且父页改动即时同步（含展台当日信息开关）；`/`、`/analysis`、`/detail`、`/simulator`、`/showcase` console 零错误。测试后 localStorage 恢复默认。详见 `GFX-VERIFY-r58`。

## 第57轮（顶部精简 / 三开关收进左下设置 / 当日信息框补自由流通市值）

- 改动文件：`app.py`、`verify_round54.py`、`web/detail.html`、`web/settings.js`、`README.md`、`docs/PROJECT_INDEX.md`；`build_data.py`、`sim_trade.py`、`filter_engine.py`、`web/showcase.html`、`web/simulator.html`、`web/theme.js`、`data/*` 零改动；自由换手率口径 `vol/free_shares*100` 与原有 OHLC/聚合/标注口径零改动。
- ① 顶部精简：`web/detail.html` 删除 `#adj`「复权」标签及下拉、`#tool-toggle`「工具」、`#readout-toggle`「当日信息」、`#lhb-toggle`「龙虎榜」按钮与 `#lhb-toggle` CSS；`.controls` 仅留「两股对比」「K线 日/周/月」「还原」「右侧栏」「均线设置」。复权唯一来源为左下角设置 `gfx_kline_adj_v1`（`detail.html` 顶层 `klineAdj`，缺省 `backward`），变更后即时重载各 Panel 并持久化。
- ② 左下角设置模块⑤改「显示开关」，新增「工具」画线工具栏（悬停显示，`gfx_tool_toggle_v1`）、「当日信息框」（`gfx_show_readout_v1` 同源，所有 Panel 同步显隐）、「龙虎榜」独立信息窗口（`gfx_lhb_win_v1`，默认关闭）三个复选框；窗口内关闭按钮 `toggleLhbWin(false)` 双向回写设置；`GSettings` 新增 `getToolEnabled/setToolEnabled/getLhbWin/setLhbWin` 与 `storage` 跨 iframe 同步，`applySettingsFlags` 统一处理复权/工具栏/当日信息/龙虎榜窗口即时生效。
- ③ 信息描述：`web/detail.html::applyBarColors` 与 `loadStock` 两处 `.info` 文案仅删「· 拖动/滚轮查看其它日期」，其余不变。
- ④ 自由流通市值（亿）：复用现有股票数据同源字段，不新增后端口径——`stocks.free_shares` 与 `data/build.duckdb` 的未复权 `ua.c`（与 `build_data.py::fhsl = vol/free_shares*100` 同一分母）。`app.py` 新增 `_ua_close_map(symbol)`（只读短连接、finally 关闭），`_symbol_bundle` 取 `free_shares`，`api_stock` 为每根日/周/月 bar 追加 `free_float_mv = round(free_shares * ua.c / 1e8, 2)`；`web/detail.html::renderReadout` 显示「自由流通市值 <b>xx.xx 亿</b>」，随悬停日切换。
- 验证：`py_compile`（app.py + verify_round54.py）、`node --check`（settings.js + detail 内联脚本）全 0；`verify_round54.py` 在旧字段与 HEAD 逐例 diff=0 基础上新增 `[MV]` 段校验 4 股 × 日/周/月 × 前后复权共 26798 根 bar 逐值等于 `free_shares * ua.close / 1e8`；`verify_round2/9/35/36/39/40/42/46/51/53` 全 PASS。浏览器会话 `gfx-r57-2d5f67d14d11` 实测：顶部无复权/下拉及三按钮、三复选框仅在设置可见且开关/关闭按钮双向同步、复权改 forward 后刷新持久化且顶部不出现复权、描述后缀消失、600376.SH@2026-12-18 显示「自由流通市值 45.43 亿」与 bar 一致、`/simulator` iframe 内 600376.SH@2026-12-16 显示 38.71 亿；`/`、`/analysis`、`/detail`、`/simulator`、`/showcase` 及展台/模拟 iframe 全同步生效、console 零错误。测试后 localStorage 已恢复默认。详见 `GFX-VERIFY-r57`。
- 剩余风险：`verify_round54.py` 在同一持续 DuckDB 连接上偶发触发 HEAD 原有月线 `rank()` 浮点并列尾差，独立进程重跑 diff=0；`_ua_close_map` 若某日无未复权收盘记录则 `free_float_mv` 为 `None`，信息框不显示该行（不臆造）。

## 第56轮（工具栏与右侧栏交互优化 / 涨停基因两列 / 龙虎基因 / 当日信息开关）

- 改动文件：仅 `web/detail.html`（四界面共用）；`app.py`、`sim_trade.py`、`filter_engine.py`、`web/settings.js`、`web/showcase.html`、`web/simulator.html`、`data/*` 及日/周/月 K 线聚合/OHLC/均线/分位数/复权/副图/「今」等 marker/龙虎榜/游资标注零改动。
- 按钮顺序（`.controls`）：`#tool-toggle`「工具」→ `#kline-reset`「还原」→ `#right-col-toggle`「右侧栏」→ 均线设置 → `#readout-toggle`「当日信息」（应用户追加要求）。
- ① 「工具」开关（`gfx_tool_toggle_v1`）：打开时仅鼠标进入 `.draw-tool-anchor`（与 `.draw-toolbar` 框严格同尺寸，flex 列布局保证锚点=工具栏框）才悬停显示，移出工具栏框即隐藏；关闭时锚点 `pointer-events:none`、工具栏恒不显示。移除原 `.draw-hotzone` 80px 热区。
- ② 右侧栏开关（`gfx_right_col_v1`）：`#right-col` 整体显示/隐藏（筹码分布、涨停基因、龙虎基因），切换后 `syncChartWidths()` 即时更新图表宽度并保留可视逻辑范围，筹码恢复按最后悬停日绘制。
- ③ 涨停基因：删除原「未复权收盘价……1095天」描述，改 `.gene-grid` 两列（左 近1月/近3月/近6月，右 近1年/近2年/近3月），统计口径仍用 `/api/limitup` 原值；新增「龙虎基因」同布局两列表格，次数由 `/api/lhb/days` 的当日及之前上榜日期按同一自然日窗口（30/90/180/365/730/1095 天含当日）统计，每 Panel 缓存 `lhbDaysAllCache`。
- ④ 「当日信息」开关：与全局设置 `gfx_show_readout_v1` 同源，所有 Panel 同步显隐，按钮高亮与设置弹窗复选框双向联动。
- 验证（浏览器会话 `gfx-r56-bbde1f8492a4`）：锚点与工具栏框矩形完全一致 73×194；框内悬停 open=true、框外/下方 open=false；工具开关关→开实测；涨停基因与 `/api/limitup` 逐值一致、龙虎基因与 `/api/lhb/days` 独立窗口统计逐值一致（600376.SH @2025-10-09：涨停 7/13/13|18/23/25，龙虎 7/11/11|13/13/17）；右侧栏隐藏/恢复宽度 773↔1003 且可视范围保持；当日信息开关与设置复选框同步；两股对比双 Panel 继承开关且各自工具栏独立悬停；切 week/backward、month/forward、day/backward 后「今」marker 分别 12-18/12-18/12-16、龙标正常；刷新后三个开关均持久化；展台与模拟 iframe 全部生效、console 零错误。`py_compile`、`node --check`（settings.js + 五页内联脚本）、`verify_round2/9/35/36/39/40/42/46/51/53/54` 全 PASS。详见 `GFX-VERIFY-r56`。
- 剩余风险：`verify_round54.py` 在持续运行的同一 DuckDB 连接上偶发触发 HEAD 原有的月线 `rank()` 浮点并列尾差，独立进程重跑 diff=0；龙虎基因上榜日期取 `/api/lhb/days` 全量去重日期，与龙虎榜标注口径一致。

## 第55轮（展台日期记忆 / K线还原按钮 / 已保存自然语言选股条件）

- 改动文件：`web/settings.js`、`web/detail.html`、`web/showcase.html`、`web/simulator.html`；`app.py`、`sim_trade.py`、`filter_engine.py`、`data/*` 及 K 线聚合/OHLC/均线/分位数/复权/副图/「今」等 marker/龙虎榜/游资标注零改动。
- ① 展台日期记忆：`showcase.html` 以 `gfx_showcase_date_v1` 持久化最后查看日期（`?dt=` 优先，否则缓存日期，最后 `date_max`），`pagehide` 保存；`detail.html` 展台态首屏与 `gotoDate()` 同步写回。实测 `gotoDate('2026-11-18')` 后返回首页再进入、刷新 `/showcase` 均保持 2026-11-18。
- ② K 线还原按钮：`detail.html` header `.controls` 增 `#kline-reset`「还原」，`resetKlineView()` 把所有 Panel 的主图/双副图右价格轴恢复 `autoScale:true` + `scaleMargins{top:.08,bottom:.08}`、`timeScale` 恢复 `rightOffset:6,barSpacing:6` 并调 `reapplyKlineWindow()` 恢复默认可视窗口；不改数据口径与 marker。实测展台 iframe、普通 detail、两股对比双 Panel、模拟训练 iframe：鼠标拖纵轴造成 `autoScale:false` 后点击均恢复 `true` 与默认窗口，`今`/`龙` marker 与 23 黄龙标保持不变，console 零错误。
- ③ 已保存自然语言选股条件：`settings.js` 新增共享 `GSavedFilters`（`gfx_saved_filters_v1`，去重、上限 30，保存 `{id,query,plan,explain}`，供展台与模拟训练同源 iframe 共享）；展台条件选股弹窗与模拟训练条件选股弹窗在 AI 成功后显示「＋」，点击即保存并在弹窗与股池上方渲染条件 chip；点击 chip 或刷新恢复后只 `POST /api/sim/filter/run`（传当前日期）不调用 `/api/sim/filter/plan`，日期选择器/模拟下一交易日变动后按新日期重筛。已修复模拟 iframe 保存栏首载渲染时序（`frameReady` 先置位 + `applyFilter` 兜底）。
- 验证（浏览器会话 `gfx-r55-bbde1f8492a4`，临时 mock AI 网关 18383 模拟自然语言计划，测完已恢复并关闭）：展台保存/直接点击/日期 11-18→11-17 重筛（首股 002905.SZ 与直调 `/api/sim/filter/run` 一致）/刷新自动恢复/删除条件回退默认池；模拟训练保存/点击 chip/下一交易日 11-18→11-19 重筛（30 只列表与直调接口逐项一致）/刷新恢复 chip，全程除首次 AI 解析外零额外 `/plan` 调用；`py_compile`、`node --check`（settings.js + 五页内联脚本）、`verify_round2/9/35/36/39/40/42/46/51/53/54` 全 PASS。详见 `GFX-VERIFY-r55`。
- 剩余风险：已保存计划依赖后端 `daily_bw_view` 白名单字段，若自然语言解析产出的字段被后续版本移除需重新保存；模拟训练页刷新后需重新点 chip 才会切回条件选股模式（既有模式未持久化，非本次要求）。

## 第54轮（全站性能与交互流畅度优化，业务口径零改动）

- 修改文件：`app.py`、`sim_trade.py`、`web/detail.html`；新增 `bench_round54.py`、`verify_round54.py`、`artifacts/perf_before.json`、`artifacts/perf_after.json`。`build_data.py`、`filter_engine.py`、`web/settings.js`、`web/simulator.html`、`web/showcase.html`、`data/*` 零改动。
- 性能基线（`bench_round54.py before 3`，重启 8765 后 13 端点×3 重复中位数）：TOTAL 21.766s；慢请求 build_status 7.254s、stock_week_bw 5.036s、sim_pool 3.129s、stock_month_bw 1.451s、stock_day_bw 0.940s、stock_day_fw 0.857s、lhb_meta 0.483s、search 0.093s、limitup 0.085s。前端卡顿：detail 加载期即同步计算 2663 bar 筹码（200~330ms 长任务）、每次 setData/resize 全量重绘、切周期/复权重复拉取与序列化 ~1.5MB `/api/stock`。
- 关键改动（后端）：`app.py` 单股数据包缓存 `_symbol_bundle()` 与最终 JSON 响应缓存 `_STOCK_RESP_CACHE`（按连接身份失效，重建清空）；目录扫描 `_SCAN_CACHE`（3s TTL、refresh 强制）、`_LATEST_DAY_CACHE`、`_LHB_META_CACHE`；`_CATALOG_INDEX()` O(1) 代码/名称检索；`_LIMITUP_CACHE` 6窗口合并单 SQL；`_lhb_index()`/`_mainline_index()` 查找表。`sim_trade.py` `_DUCK_CACHE` 复用内存主连接与 5 个 VIEW，`_duck()` 改为 `cursor()` 兼容调用方 close（修 `verify_round39` 回归）；`_TRADING_DATES_CACHE`、`_STOCKS_BY6_CACHE`、`_DAY_FHSL_CACHE`、`_LHB_DAY_CACHE` 批量元数据替代逐条 LIKE+JOIN 与重复 lhb 扫描。
- 关键改动（前端）：`web/detail.html` `computeChips` 改懒计算（首屏 `chipData=null`，仅切到筹码 tab/实际绘制时算）、3 次遍历合为 2 次并复用 Float32Array；图表 resize 走 rAF 节流；未改动 `setMarkers`/OHLC/均线/复权/龙虎榜/游资/「今」逻辑。
- 优化前后（13 端点中位数总和 21.766s → 1.190s，18.3×）：build_status 7.254→0.099s、sim_pool 3.129→0.032s、stock_week_bw 5.036→0.033s、stock_day_bw 0.940→0.028s、stock_day_fw 0.857→0.013s、stock_month_bw 1.451→0.032s、lhb_meta 0.483→0.037s、lhb_day 0.030→0.025s、search 0.093→0.015s、limitup 0.085→0.008s、mainline_day 0.044→0.018s。冷启动首次聚合仍在（week 首算 9.02s、lhb 索引 3.84s），后续请求复用缓存。
- 浏览器实测（会话 `gfx-r54-after-2d5f67d14d11`）：detail DCL 308→207ms、`/api/stock` 894→61ms、筹码首次计算 75ms（加载期 0ms）、切 week/backward 与 month/forward 与 day/backward 后「今」marker 分别 2026-12-18/2026-12-18/2026-12-16、longtasks 峰值 330→132ms、reload DCL 72ms、home/analysis 与详情页内设置面板加载及 console 零错误。
- 验证：`py_compile`、`node --check`；`verify_round2/9/35/36/39/40/42/46/51/53` 全 PASS；`verify_round54.py` 以 git HEAD 基线逐端点对比 46 例 diff=0、filter_pool 4 个兼容模式一致、`computeChips` Node 逐值一致。详见 `GFX-VERIFY-r54`。
- 剩余风险：周/月 `rank()` 浮点并列偶发 DuckDB 并行之和尾差（HEAD 原有）；`filter_pool` limitup 模式两版均因 `daily_bw.parquet` 无 `name` 列报错（既有问题，未在本次范围）；大响应冷启动仍受 `JSONResponse` 序列化耗时约束。

## 第53轮（周/月副图 5日均换手率改5周期滚动均值）

- 改动文件：`app.py`（仅 `api_stock` 周/月分支 secondary 的 `fhsl_ma5`）；`sim_trade.py`、`filter_engine.py`、`web/*` 及数据/聚合/日线口径/OHLC/均线/分位数/复权设置/其他 marker 零改动。
- 关键改动：周/月单根 `fhsl` 仍为对应日换手率之和（`_period_sec_ranks` 缓存）；`fhsl_ma5` 由「组内日线5日均换手率的均值」改为按时间顺序取当前周/月及前4周/前4月的聚合 `fhsl` 求均值（5周/5月均线），不足5根沿用现有窗口均值处理（与日线 `avg() OVER (ROWS BETWEEN 4 PRECEDING AND CURRENT ROW)` 及周期均线同口径，NULL 忽略）。
- 验证：`verify_round53.py` 独立 SQL 逐 bar 核验 3 股×周/月×前后复权 `fhsl/fhsl_ma5/rank_n/rank_total` 与日线整条 secondary 共 4161 项 fail=0；样例 000001.SZ 周 2026-12-14 fhsl=8.43928 / ma5=9.482144、月 2026-12 fhsl=22.782077 / ma5=28.159119。浏览器会话 `gfx-r53-2d5f67d14d11` 切日/周/月、前后复权、刷新重载均稳定，600376.SH 周线副图「5日均 30.36」与 API 30.360922 一致，console/errors 无错误。`py_compile`、`node --check`（settings.js+detail 内联）、`verify_round2/9/35/36/39/40/42/46/51/53` 全 PASS。详见 `GFX-VERIFY-r53`。

## 第52轮（周/月 K 线补齐「今」标志）

- 改动文件：`web/detail.html`（仅 `Panel.refreshLhbMarkers()` 的 todayMarker 定位逻辑）；`app.py`、`sim_trade.py`、`filter_engine.py`、`web/settings.js`、`web/simulator.html`、`web/showcase.html` 及数据/聚合/副图/复权/其他 marker 零改动。
- 关键改动：日线仍按 `bar.time===D` 定位；周/月线按当前日期所在周期区间包含判断——周线用 ISO 周一 `localDate(new Date(y,m,d-((getDay()+6)%7)))`、月线用 `D.slice(0,7)`，与后端 `bar.group`（自然周周一 / `YYYY-MM`）对齐，取该唯一匹配 bar 的 `time` 作 marker 时间。文本、样式、位置、显示条件完全复用日线 `{position:'aboveBar', shape:'circle', color:'#00e5ff', size:1, text:'今'}`，仅当存在包含 D 的 bar 时标注；setMarkers 全量替换使旧「今」随刷新自动移除。
- 验证：浏览器会话 `gfx-r52-2d5f67d14d11` 通过只读 `setMarkers` 探针实测——D=2026-12-16 时 day=12-16 / week=12-18 / month=12-18 各恰 1 个「今」；D=2026-11-18 时 day=11-18 / week=11-20 / month=11-30 各恰 1 个「今」；切换前后复权、关闭龙虎榜开关（仅剩 1 个今 marker）、刷新重载均稳定，console 无错误。`node --check`（settings.js + detail 内联脚本）、`py_compile`、`verify_round2/9/35/36/39/40/42/46/51` 全 PASS。详见 `GFX-VERIFY-r52`。

## 第51轮（周/月副图换手率与分位数按周期聚合 / 设置默认 K 线复权）

- 改动文件：`app.py`、`web/settings.js`、`web/detail.html`、`docs/PROJECT_INDEX.md`、`README.md`；`sim_trade.py`、`filter_engine.py`、`web/simulator.html`、`web/showcase.html`、`web/theme.js`、`web/theme.css`、`web/home.html`、`web/index.html` 零改动；日线口径、OHLC 聚合、均线及其他指标、股池/模拟交易口径零改动。
- **① 周/月副图换手率与分位数改按周期聚合**：`app.py` 新增 `_period_sec_ranks(period)`，对 `daily_bw_view` 全市场按自然周（`date_trunc('week',dt)` 取周一）/月（`strftime(dt,'%Y-%m')`）分组，`SUM(fhsl)` 为组内日换手率之和，`rank() OVER (PARTITION BY grp ORDER BY sf DESC)` 为该聚合值横截面名次、`count(*) OVER (PARTITION BY grp)` 为样本数；结果按连接对象身份缓存（`_SEC_RANK_CACHE`，数据重建重连自动失效）。`api_stock` 周/月分支 secondary 的 `fhsl/rank_n/rank_total` 改由该缓存按 `(group,symbol)` 取，不再沿用日线末根或组内均值；`fhsl_ma5` 保留「组内日线5日均换手率均值」不变。fhsl 恒取 `daily_bw_view`（`daily_fw` 无 fhsl 列），故前/后复权下副图数值一致。日线分支、OHLC 聚合、均线（聚合收盘滚动均值）、其他指标零改动。
- **② 设置新增「默认 K 线复权」**：`web/settings.js` 模块④ K 线数量下方加 `#gset-kline-adj`（forward/backward 两档，持久化 `gfx_kline_adj_v1`，未设置 selectedIndex=-1 沿用页面默认后复权），`emit()` 的 `gfx-settingschange` detail 带 `klineAdj`（展台/模拟看板已 relay 进 iframe）；`web/detail.html` 首屏读 `defKlineAdj` 设 `#adj` value，settingschange 时更新下拉并重载各面板（只改主图 OHLC 显示，不动副图换手率/分位口径）。
- 验证：`py_compile`/`node --check`（settings.js + detail 内联脚本）=0；独立核验脚本 `verify_round51.py` 对 000001.SZ/600519.SH/002594.SZ × 周/月 × 前后复权 × 全部 bar 共 4161 项检查 fail=0——每根周/月 bar 的 fhsl 等于对应日换手率分组求和（000001.SZ 周 2026-12-14 fhsl=8.43928=5 日之和）、rank_n/rank_total 等于该聚合值在同期全市场序列的排名/样本数（周 2242/3193、月 2547/3194），前后复权 secondary 完全一致，日线末根等于 daily_bw_view 当日行，周/月 7 均线等于聚合收盘滚动均值；浏览器会话 `gfx-r51-2d5f67d14d11` 实测默认未设置 adj=backward、选 forward 后即时切换且刷新保持、clear 后回退 backward，切周线无 console 错误、副图正常渲染，K 线数量下拉仍严格 5 档无回归。详见 `GFX-VERIFY-r51`。

## 第50轮（周/月线均线周期聚合 / 交易日历完整交易日 / 龙虎榜独立小窗）

- 改动文件：`app.py`、`sim_trade.py`、`web/detail.html`、`docs/PROJECT_INDEX.md`、`README.md`；`filter_engine.py`、`web/settings.js`、`web/simulator.html`、`web/showcase.html`、`web/theme.js`、`web/theme.css`、`web/home.html`、`web/index.html` 零改动；K 线 OHLC 聚合口径、股池筛选/排序/选择、主图均线颜色、模拟交易价格口径零改动。
- **① 周/月线均线按周期聚合后计算**：`app.py::api_stock` 周/月分支原先把日线末根的 ma 值抄到每根周/月 K 线上（均线周期与 K 线周期错位）。改为在 bars 按自然周/月聚合完成后，对每个 ma 用聚合收盘序列滚动均值：`for n in MA_LIST: for i,b in enumerate(bars): win=[x.close for x in bars[max(0,i-n+1):i+1]]; b[f'ma{n}']=sum(win)/len(win)`，与日线 `build_data.py::avg(c) OVER ROWS BETWEEN n-1 PRECEDING` 同口径，起始不足 n 根取已有根均值、无 null；MA_LIST=5/10/20/30/60/120/250。前后复权两口径均按各自收盘序列计算，不改 K 线 OHLC/volume/zone 聚合与数据口径。
- **② 交易日历完整交易日修复 11-20 截断**：根因是翻页日历取 `/api/counts`（仅命中日、2643 条、末日 11-20），导致 11-20 之后无法下一日、任一天上一日跳回 11-20。新增 `GET /api/trade_dates` 从 `daily_bw_view` 返回全历史交易日字符串数组（2663 条、末日 2026-12-18），`sim_trade.py::trading_dates()` 同步由 `daily_counts_view` 改读 `daily_bw_view`（消除模拟推进同样截断）；`web/detail.html::updateDateNav` 日历源改 `/api/trade_dates`（兼容字符串/对象两种返回），上一日/下一日严格取早于/晚于 D 的最近交易日，与当前股池是否有票无关。
- **③ 龙虎榜改独立可拖动/缩放小窗**：`web/detail.html` 删去贴 K 线的 `.lhb-box` fixed 定位，改全局 `#lhb-win`（fixed left120/top72/700×360，标题栏 `#lhb-win-head` pointerdown/move/up 拖动、右下 `#lhb-win-resize` 把手缩放、min 240×140 且 clamp 到视口、标题栏关闭按钮）；controls 中「两股对比」按钮左侧新增 `#lhb-toggle` 开关，`toggleLhbWin()` 打开时按 `lastHoverT||lastHoverTime||D||rightEdgeTime()` 渲染、关闭清内容；hover 只更新浮窗内容不再自动弹窗、鼠标移出不再清空（持久窗口，字段 `lastHoverT` 由 `scheduleLimitup` 记录），窗口 1/2 两栏内容与显示开关不变，不影响简称点击与股池联动。
- 验证：`py_compile`（app/sim_trade/filter_engine）=0、`node --check`（detail 内联脚本）=0、`verify_round2/9/35/36/39/40/42/46` 全 PASS；浏览器会话 `gfx-r50-2d5f67d14d11` 实测：周线 560 根 / 月线 132 根 ×7 均线全等于各自聚合收盘滚动均值且与日线末根 ma5 明显不同（周 19.9474 / 月 19.3396 / 日 19.5382），前后复权均验证；11-20 下一日可点、11-23 上一日落到 11-20、12-18 下一日禁用；龙虎榜开关在两股对比左侧、点击开/关窗口 show 态与清空正确、标题栏拖动 +100/+60、把手缩放 +60/+50、鼠标移出内容保留 3898 字符/2 栏、命中日 603324.SH@11-20 显示真实龙虎榜数据（买入 7888.70 万 / 卖出 1.21 亿 / 净 -4164.32 万）、关闭再开重渲染，独立浮窗可拖至任意位置不遮挡 K 线。详见 `GFX-VERIFY-r50`。

## 第49轮（所有 K 线界面「今」字标注）

- 改动文件：`web/detail.html`（唯一业务文件）；`app.py`、`sim_trade.py`、`filter_engine.py`、`web/settings.js`、`web/simulator.html`、`web/showcase.html`、`web/theme.js`、`web/theme.css`、`web/home.html`、`web/index.html` 零改动；K线计算口径、股池口径/筛选/排序/选择/跳转、K线数量设置、主图均线颜色零改动。
- 关键点：所有 K 线界面（详情主页 / 两股对比右栏 / 展台 `#sc-frame` iframe / 模拟看板 `#board-frame` iframe）都复用 `web/detail.html` 的 `Panel`，主图蜡烛由 `Panel.refreshLhbMarkers()` 统一 `setMarkers`。在该函数内统一注入 `{time:D, position:'aboveBar', shape:'circle', color:'#00e5ff', size:1, text:'今'}`，仅当本面板 bars 含 D 时标注（停牌/无数据不错位），经 `withToday()` 同时覆盖早退分支与龙虎榜主分支；setMarkers 全量替换 → 旧「今」字随下次刷新自动移除，不残留/不重复。
- 「今」字随下一日同步：D 为全局当前日期，三条下一日路径（普通页 `gotoDate` 整页重载 / 模拟 `simAdvanceDate` 增量揭示 / 展台 iframe 重载）均先更新 D 再重刷标记（`simSetDate` 在 `simReveal`+`refreshLhbMarkers` 之前），切股/切日/重绘 K 线都经 `refreshLhbMarkers` 重标，故不丢失、不重复、不错位。
- 验证：`node --check`（detail 内联脚本）=0、`py_compile`/全量回归 PASS；浏览器会话 `gfx-r49-2d5f67d14d11` + 档案 `p-20261222-113717-4e567f` 逐界面实测：详情主页初始「今」=D=11-20 恰 1 个（bar 延至 12-18 仍落 D 非末根）、点下一日→11-19 且 jinCount=1、切股 605577.SH 仍 11-19、日期选择器跳 11-10 仍 jinCount=1、两股对比右栏 similar「今」=11-10、模拟看板 iframe「今」=11-10 且 `Sim.nextDay()`→11-11 同步、展台 iframe「今」=12-18 且 `gotoDate`→12-17 同步。全程 console 无错误。详见 `GFX-VERIFY-r49`。

## 第48轮（完全收起股池 / 当日信息框 OCHL / 模拟首页游戏化 / 交易记录表格 / 自选股下一日效率 / 默认K线数量）

- 改动文件：`web/detail.html`、`web/settings.js`、`web/simulator.html`、`docs/PROJECT_INDEX.md`、`README.md`；`app.py`、`sim_trade.py`、`filter_engine.py`、`web/showcase.html`、`web/theme.js`、`web/theme.css`、`web/home.html`、`web/index.html` 零改动；主图均线颜色、K线口径、股池口径/筛选/排序/选择/跳转零改动。
- **① 完全收起股池彻底不显示**：`web/detail.html` CSS `.pool.collapsed{display:none}` 整栏不渲染、不占位、无残影；`applyPoolMode()` 在 collapsed 时清空 `style.width/minWidth`（该模式宽度设置不再生效），其余模式宽度配置照旧。
- **② 当日信息框 OCHL**：`web/detail.html::renderReadout` 在读数框增加 `<br>O 开 C 收 H 高 L 低`（按 O→C→H→L，`f()` 两位小数），由 `activateAt`/`simShowTrade` 以当前 bar 调用，随切股/切日同步。
- **③ 模拟首页游戏化**：`web/simulator.html` 首页多层 radial/网格背景 + 光斑装饰 + hero 卡片；开始档案/读取档案/设置三按钮 flex-direction:column 纵向排列、默认同色无特殊底色、仅 hover 按钮显高亮；读取档案卡片显示「当前档案日期」(=`p.last_date`)。
- **④ 交易记录表格**：`web/simulator.html::renderTradePanel` 交易记录按 `t.symbol===c.symbol` 过滤当前股票，改表格展示（表头 操作/日期/股票简称/交易量/交易价格/交易费用），切股随 `renderTradePanel` 同步过滤、不出现他股记录。
- **⑤ 自选股下一日效率**：`web/simulator.html::nextDay` 自选股与持仓股同走 `simAdvanceDate` 增量快分支（名单不随日变、不整段重取当日股池），消除原有卡顿。
- **⑥ 默认K线数量**：`web/settings.js` 模块新增下拉严格 120/360/540/720/960 五档、持久化 `gfx_kline_count_v1`；未设置时沿用原口径（日线 before=800/after=200、其它 120/40），设置后 `web/detail.html::klineWindow`（total=档位、80%左20%右）与 `reapplyKlineWindow()` 即时重设可视窗口、不重取数据不改口径。
- 验证：`node --check`（settings.js + detail/simulator 内联脚本）全 0、`py_compile`/全量回归 PASS；浏览器会话 `gfx-r48-2d5f67d14d11` + 档案 `p-20261222-092248-23a39f` 逐项实测：① collapsed display=none/宽高0、配宽480也不占位；② OCHL 与 bar 四价逐一吻合、切股切日同步；③ 三按钮 y=215/279/343 纵向、默认同色 rgb(17,23,34) 仅 hover 变 rgb(38,198,218)、档案日期 2021-05-12；④ 表头正确、000625 仅 1 行长安汽车、切 000650 仅 2 行仁和药业；⑤ holdings/watchlist 均 applyFilter=0、端点一致、交替 6 轮 491–787ms 同量级；⑥ 选 360→localStorage/iframe klineCount=360、klineWindow={before:288,after:72}、未设置 selectedIndex=-1。console 无错误、测试 localStorage 已清空。详见 `GFX-VERIFY-r48`。

## 第60轮（条件选股六条核心条件落地：派生字段物化 + 字段间比较）

- 改动文件：`filter_fields.py`（新增）、`filter_engine.py`、`build_data.py`、`docs/FILTER.md`（v1.2→v1.3）、`README.md`；`app.py`、`sim_trade.py`、`web/*` 零改动；行情/K线/筹码/股池/交易口径零改动。
- 用户拍板方案 A：扩展 `filter_engine.py` 白名单，把 `limup_y1`/`c70`/`free_float_mv`/`fhsl_pct` 按 `docs/FILTER.md` §4.2 口径物化进 `daily_bw_view`，并支持 `field2` 字段间比较。
- **① `filter_fields.py`（全市场全日派生字段）**：`compute_c70(low,high,close,fhsl,n_bins=600)` 向量化复刻 `gene_analysis_1.py::computeChips` 的 600 档三角分布衰减逐日递推（与 `gene_analysis/bases.parquet` 132 个代表碱基对照 maxdiff=0.0）；每只股票一次算 4 列，`limup_y1` = `[dt-364, dt]` 自然日含当日 `limitup_days.is_limitup IS TRUE` 交易日计数，`free_float_mv=round(stocks.free_shares * ua.c / 1e8, 2)`（亿元，未复权收盘价，同 `app.py::api_stock`），`fhsl_pct=round(100*(1-(rank_n-1)/rank_total), 2)`（%，同 `web/detail.html::rankVal`）；`backfill()` 多进程回填 `daily_bw.parquet`（23→27 列，7,769,843 行，约 169s）并同步 `build.duckdb::bw_final`；`build_data.py` 全量构建后自动调用 `build_extras_table`+`merge_into_bw_final(write_parquet=False)`。关键坑：DuckDB Python `con.execute()` 返回同一连接，边 `fetchmany` 边在主连接写会覆盖流结果集，故 `_stream_tasks` 另开只读流式连接并分批 `islice(gen, 120)` 投喂 `mp.Pool`。
- **② `filter_engine.py`**：`daily_bw_view`/`lhb_view`/`limitup_view` 白名单均纳入四列；`validate_plan()` 支持 `{field, op, field2}`（同 source 同 num 类型、op 限 `= != > >= < <=`、不得同时给 `value`），`build_query()` 重建为 `b.<field> op b.<field2>`（无参数拼接），`ai_plan()` 提示词补字段间比较语法。
- **③ §4.2 六条核心条件全部可执行**：`limup_y1>0 AND c70<20.0 AND free_float_mv<200.0 AND fhsl_pct>50.0 AND close>ma10 AND ma5>ma10` 由 AI 直接生成并由 `POST /api/sim/filter/run` 执行。验证：`py_compile` 全 PASS；8 股 564 行与 `bases.parquet` 四列 maxdiff 全 0.0；2026-12-18 六条件 SQL 与 `filter_engine.build_query` 逐行一致；重启服务后 `/api/sim/filter/run` 200 count=50（top 000678.SZ）、`/api/sim/filter/plan` 503 AI_NOT_CONFIGURED（仍不伪造结果）、`/api/sim/pool` 正常。§7.8 两条龙虎榜滚动窗口与 §7.7 其余 4 个涨停窗口仍为已知不支持项（19/25 支持），详见 `docs/FILTER.md`。

## 第61轮（条件选股 6 窗口 × 2 类基因次数全可查 / 解除股票池 50 只上限）

- 改动文件：`filter_fields.py`、`filter_engine.py`、`build_data.py`（仅注释）、`docs/FILTER.md`（v1.3→v1.4）、`README.md`、`docs/PROJECT_INDEX.md`；`app.py`、`sim_trade.py`、`web/*` 零改动；右侧栏基因口径、行情/K线/筹码/股池/交易口径零改动。
- **① 12 个滚动窗口次数全量物化**：`filter_fields.py` 将 `limup_m1/m3/m6/y1/y2/y3` 与 `lhb_m1/m3/m6/y1/y2/y3` 并入 `bw_extras` → `bw_final` → `daily_bw.parquet`（27→38 列，7,769,843 行不变），`build_data.py` 全量构建同步调用。窗口与自然日含当日 `[dt-(n-1), dt]`（30/90/180/365/730/1095），涨停按 `symbol` 匹配 `limitup_days.is_limitup IS TRUE`（前收×1.098 口径），龙虎按 6 位 `code` 匹配 `lhb.parquet` 去重上榜日（同日多原因计 1 次；仅 2020-01 至今，此前为 0 不外推）。与右侧栏 `app._limitup_counts` / `web/detail.html::countByWindows` 及 `gene_analysis_1.py` 同源。
- **② 白名单与上限**：`filter_engine.py` 三张视图纳入 12 列，AI 提示词明确字段名与「不写 limit 即返回全部」；`MAX_LIMIT`/`DEFAULT_LIMIT` 由 200/50 提至 5000/5000，覆盖单日全市场约 3400 只，不再把条件选股股池截断在 50/200（仅用户明确要求前 N 只时写 `limit=N`）。
- 验证：`py_compile` 全 PASS；`daily_bw.parquet` 38 列 / 7,769,843 行；`gene_analysis/bases.parquet` 55,733 行 × 12 列逐行对照 `maxdiff=0`；4 组 (symbol, dt) 与 `/api/limitup` + `/api/lhb/days` 逐值一致（600376.SH@2025-10-09 涨停 7/13/13|18/23/25、龙虎 7/11/11|13/13/17）；12 列 × 3 数据源白名单均可执行；2026-12-18 全市场筛选返回 3193 只（无截断），显式 `limit=50` 仍返回 50 只。`docs/FILTER.md` 升 v1.4，25/25 共性池条件全部支持。

## 第62轮（条件选股保存名称：必填 / 统一展示 / 改名同步持久化）

- 改动文件：`web/settings.js`（`GSavedFilters`）、`web/showcase.html`、`web/simulator.html`、`docs/FILTER.md`（§5 补充）、`README.md`、`docs/PROJECT_INDEX.md`、`verify_round62.py`；后端与数据零改动，筛选口径、6 窗口 × 2 类基因次数查询、5000 上限与 7,769,843 行均不变。
- **① 保存必填名称**：展台与模拟器弹窗的「保存条件」处新增名称输入框（`#sc-filter-name` / `#filter-name`，`maxlength=40`，placeholder「请输入条件名称（必填）」），名称为空时提示「请输入条件名称后再保存」、聚焦输入框并不写入；沿用既有 `GSavedFilters` / `gfx_saved_filters_v1` localStorage 持久化（`addSavedFilter` 同时校验 `name`/`query`/`plan`）。
- **② 两处统一展示名称**：「已保存条件」列表与「股票池」标题/股池上方保存条均只展示 `entry.name`，不再展示原始条件表达式、AI `explain` 或编号；模拟器 `nextDay` 重筛标签同步改为按 `activeFilterId` 取已保存名称（否则「条件选股」）。
- **③ 改名同步与持久化**：`GSavedFilters.makeRenameEditor` 提供内联编辑器（输入框 + ✓/✕，Enter/Esc 支持，空白名拒绝），`GSavedFilters.rename` 写回 localStorage；改名回调同步刷新两处芯片、池标题与提示文案。
- 验证：`verify_round62.py` PASS；`node --check`（settings.js + 三页内联脚本）与 `py_compile` PASS；12 个既有回归脚本全 PASS。浏览器实测（会话 `gfx62-bbde1f8492a4`）：展台与模拟器空名保存均被拒；填名称后两处芯片+池标题均显示名称（2572 只，非表达式）；改名「涨停基因池A」/「涨停回踩策略」后两处+池标题同步，`reload` 后保持且点芯片重筛仍只显示名称。

## 第63轮（AI 条件选股支持 c90 / 今日涨停 / 今日龙虎榜 + 修复「已保存条件：undefined」）

- 改动文件：`filter_fields.py`、`filter_engine.py`、`app.py`、`web/{home,index,detail,showcase,simulator}.html`、`docs/FILTER.md`（升 v1.5）、`README.md`、`docs/PROJECT_INDEX.md`、`verify_round63.py`；`verify_round62.py` 列数断言同步更新为 39 列。
- **① 90% 筹码集中度物化 `c90`**：`filter_fields.py` 新增 `compute_concentrations(low, high, close, fhsl, n_bins=N_BINS) -> tuple[np.ndarray, np.ndarray]`，一次 600 档筹码递推同时输出 `c70`（P85−P15 / 中值）与 `c90`（P95−P5 / 中值），与 `gene_analysis_1.py` 同算法；`EXTRA_COLUMNS` / `_extra_table_ddl` / `build_data.py` 同步加列，`daily_bw.parquet` 38→39 列、7,769,843 行不变。55,733 行对照 `bases.parquet`，`c70`/`c90` 最大误差均 `0.0`。`filter_engine.py` 三视图白名单均加入 `c90`。
- **② 今日涨停 / 今日龙虎榜自然语言查询**：`validate_plan` 允许 `filters=[]`（0–20 条）、`build_query` 在无条件时跳过 WHERE，从而「今日涨停」直达 `limitup_view`（锚点日全量涨停股）、「今日龙虎榜」直达 `lhb_view`；`ai_plan` 系统提示词明确 c90（越小越集中）/ c70 / 今日涨停 / 今日龙虎榜映射，并禁止臆造 `is_limitup` 或涨停阈值；两视图也可与 c90 等条件组合。
- **③ 修复「已保存条件：undefined」**：五页统一 `/settings.js?v=62` 破缓存，`showcase.html` 与 `simulator.html` 保存失败分支补明确提示，`app.py` 新增 `no_cache_frontend` 中间件对 HTML/JS 设 `Cache-Control: no-store`，避免旧前端脚本缓存导致读取旧字段。
- 验证：`verify_round63.py` PASS（schema/oracle/白名单/映射/缓存头/真实查询：2025-10-09 今日涨停 79、今日龙虎榜 39、c90<20 2960、今日涨停&c90<20 63）；`verify_round61/62/54.py` 全 PASS；浏览器实测（会话 `gfx63-verify`，展台 + 模拟器）：空名保存被拒、填名后两处芯片与池标题均显示名称且无 `undefined`、改名后两处同步、`reload` 后保持。

## 第64轮（展台/模拟器条件按钮统一 + 全股票池 max20 档位与排序/开关）

- 改动文件：`app.py`、`web/detail.html`、`web/showcase.html`、`web/simulator.html`、`web/settings.js`、`web/theme.css`、`README.md`、`docs/PROJECT_INDEX.md`、`verify_round54.py`（浮点尾差容差 1e-9）；筛选口径、6 窗口 × 2 类基因次数查询、c90/今日涨停/今日龙虎榜、`MAX_LIMIT=DEFAULT_LIMIT=5000`、保存名称与改名同步持久化、`no-store` 修复均零改动。
- **① 保存条件按钮统一**：`showcase.html` 与 `simulator.html` 的弹窗列表、iframe 股池上方保存条四处 `.sf-chip` 使用完全相同的 CSS（10px/2px 6px/1px var(--line)/5px/var(--select-bg)/var(--dim)，`.txt` 截断 160px，✎/× 11px）；`simulator.html` 补齐父页 `.sf-chip` 样式定义，消除父页未设样式导致的按钮外观不一致。
- **② 全股票池 max20 档位数字**：`app.py` 新增 `GET /api/pool/metrics?dt=&symbols=`（按 symbol 分区 `lead(high,1..20)` 与 `build_data.py::max20_gt50` 同源，满 20 个未来交易日才有值；随 `(id(con()),dt,symbols)` 缓存重建失效）；`detail.html::renderPool` 通过 `ensurePoolMetrics()` 按日期选择器当前显示日期 `effPoolDt()` 请求指标，`tierHtml()` 在简称后紧跟唯一最高档 `<span class="m20-tier">`：>50 红「50」#ff5b52、>40 淡红「40」#ff8a8a、>30 橙「30」#ff9e64、>20 黄「20」#ffd54f、>10 淡黄「10」#fff3a0（主题变量 `--m20-*`）；左右池、展台/模拟器 iframe 池共用同一 Panel 模板。
- **③ 股票池排序与工具开关**：`.pool-head` 增 `#pool-sort-by`（max20涨幅/前复权收盘价/换手率/自由流通市值/c70筹码集中度/c90筹码集中度）与 `#pool-sort-order`（无序/降序/升序），`sortPoolView()` 对空值恒排末尾并保留置顶总龙，排序存 `gfx_pool_sort_v1` 跨日期保持；`settings.js` 模块⑤「显示开关」新增「显示 max20 档位数字」（`gfx_show_max20_num_v1`，默认开），关闭只隐藏数字，不改排序与筛选口径。
- 验证：`verify_round61/62/63/54.py` 全 PASS；`py_compile`、`node --check`（settings.js/theme.js + 三页内联脚本）全 PASS；浏览器实测（会话 `gfx64-verify`/`gfx64-chips`/`gfx64-date`）：四处条件按钮 computed style 完全一致且仅显示名称；五档文字/颜色、6 指标 × 降序/升序/无序、切日期重算标签与颜色、工具开关关闭仅隐藏数字且刷新保持均 11/11 + 18/18 + 5/5 通过；展台与模拟器 iframe 池均带档位与排序控件。

## 第65轮（修复含「获利盘大于20%」的 12 条并列自然语言选股失败）

- 根因：`daily_bw.parquet` 已物化 `c70`/`c90`/`free_float_mv`/`fhsl_pct`/`fhsl`/均线/12 个窗口计数字段，但**未物化「获利盘比例」**（`gene_analysis_1.py::computeChips` 的 `profit` 仅存在于 `gene_analysis/bases.parquet` 样本中，为 0–1 小数）；AI 按白名单生成 `profit` 或近似字段时被 `validate_plan` 以「不允许的筛选字段」拒绝，且 `ai_plan` 提示词未明确获利盘、C、自由换手率分位数、近两年涨停次数、近三年龙虎榜次数等别名与多条并列全量 AND 的要求。
- 改动文件：`filter_fields.py`、`filter_engine.py`、`docs/FILTER.md`（升 v1.6）、`verify_round62.py`、`verify_round63.py`、`verify_round65.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`。
- **① 获利盘比例物化 `profit_pct`**：`filter_fields.py` 新增 `compute_chip_metrics()` 在 `c70`/`c90` 同一 600 档筹码三角分布衰减递推中同时输出 `profit_pct = chips[prices <= close].sum() / total * 100`（0–100%，与 `gene_analysis_1.py::profit` ×100 同口径）；`EXTRA_COLUMNS`/`_extra_table_ddl`/`_symbol_worker` 同步加列，`build_data.py` 无需改动即自动带上；`backfill()` 重算 `build.duckdb::bw_final` 与 `daily_bw.parquet`（39→40 列、7,769,843 行不变，241.9s / 12 进程）。55,733 行 oracle 对照 `bases.profit*100` 最大误差 <1e-9，`c70`/`c90` 仍 0.0。
- **② 白名单与 AI 提示词**：`filter_engine.py` 三视图白名单均加入 `profit_pct`（`b.profit_pct`, num）；`ai_plan` 系统提示词明确「获利盘 / 获利盘比例 / 获利比例 / 获利筹码占比 → `profit_pct`（百分数 0–100，不是 c70/c90、不是 0–1 小数）」及 `C → close`、`自由换手率 → fhsl`、`自由换手率分位数 → fhsl_pct`、`自由流通市值 → free_float_mv（亿元）`、`近两年涨停次数 → limup_y2`、`近三年龙虎榜次数 → lhb_y3`，并要求并列多条件逐条全部映射为 `logic='AND'` 的同源 filters（最多 20 条，不漏条、不替换近似字段）。
- **③ 规范与验收**：`docs/FILTER.md` §2/§3.1/§4/§4.2/§7.4 补充 `profit_pct` 口径、第 8 条映射与用户原始 12 条组合示例；`verify_round62/63.py` 列数断言同步 40 列。`verify_round65.py` 端到端实测：本地 OpenAI 兼容桩网关返回 12 条规范计划 → `/api/sim/filter/plan` 逐条校验通过（系统提示词关键词 + 原始查询均捕获）→ `/api/sim/filter/run` 在 2025-10-09 命中 295 只，逐条叠加单调不增；非法字段 `profit`（0–1 小数）被 422 明确拒绝。`verify_round61/62/63/54.py`、`py_compile`、`node --check` 全 PASS。

## 第66轮（已保存条件 ✎ 编辑：条件选股框回填 AI 分析后的具体数据库查询公式 + 可编辑名称）

- 改动文件：`filter_engine.py`、`app.py`、`web/settings.js`、`web/showcase.html`、`web/simulator.html`、`verify_round66.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`、`docs/FILTER.md`（§7.4 补记）；数据口径、6 窗口 × 2 类基因次数查询、`c90`/今日涨停/今日龙虎榜、`MAX_LIMIT=DEFAULT_LIMIT=5000`、两处仅显示名称与 `no-store` 修复均零改动。
- **① 具体数据库查询公式**：`filter_engine.py` 新增 `_sql_literal()` 与 `render_formula(plan, dt)`，由 `build_query()` 的白名单参数化只读 SELECT 内联字面量渲染出实际执行的数据库查询公式（精确到 `b.<字段>`/运算符/数值/锚点日/排序/LIMIT，绝不替换近似字段）；`app.py` 新增 `POST /api/sim/filter/formula`（从已保存 plan 渲染，不调 AI），`/api/sim/filter/plan` 与 `/api/sim/filter/run` 同步返回 `formula`。
- **② 持久化与惰性回填**：`web/settings.js::GSavedFilters` 在 `gfx_saved_filters_v1` 条目中新增 `formula` 字段（保留 4 参 `addSavedFilter` 签名兼容），新增 `patch()` 与 `ensureFormula()`：优先读已持久化公式；未持久化时用已保存 plan 调 `/api/sim/filter/formula` 按原锚点日渲染并写回；plan 缺失才复用 `/api/sim/filter/plan` 现有 AI 链路生成后回填，不替换近似字段。
- **③ 四处 ✎ 统一编辑与改名**：`showcase.html` 与 `simulator.html` 的弹窗「已保存条件」与 iframe 股池上方保存条共四处 `.sf-chip` 的 ✎ 由内联改名升级为打开条件选股框：公式只读回填到条件选股文本框、保存名称框回填 `entry.name` 并可编辑；点「保存条件」时若处于编辑态（`editingFilterId`）走 `GSavedFilters.rename()` 更新原条目名称与持久化，不新增重复项、原公式/计划不变；非编辑态四处 `.sf-chip` 仍只显示保存名称。
- **验收**：浏览器会话 `gfx66` 实测四处 ✎（展台弹窗/展台 iframe 条/模拟器弹窗/模拟器 iframe 条）均正确回填 `SELECT DISTINCT ... b.c90 < 20 / b.profit_pct > 20 ... LIMIT 5000` 与可编辑名称，改名后两处 chip 同步、条目数仍为 1、`id`/`plan`/`formula` 不变且刷新保持；`verify_round61/62/63/54/65/66.py`、`py_compile`、`node --check`（settings.js + 三页内联脚本）全 PASS。

## 第67轮（公式可编辑并随保存更新 + 「AI选股」/「公式选股」双入口）

- 改动文件：`filter_engine.py`、`app.py`、`web/showcase.html`、`web/simulator.html`、`verify_round67.py`（新增）、`_browser67.py`（新增）、`verify_round66.py`、`_browser66.py`、`README.md`、`docs/FILTER.md`（升 v1.8）、`docs/PROJECT_INDEX.md`；筛选口径、6 窗口 × 2 类基因次数查询、`c90`/今日涨停/今日龙虎榜、`MAX_LIMIT=DEFAULT_LIMIT=5000`、保存名称与改名同步持久化及 `no-store` 修复零改动。
- **① 公式可编辑且随保存更新**：两页四处 ✎ 回填的公式由 `readOnly` 改为可编辑；点「保存条件」时先 `POST /api/sim/filter/formula/run` `{formula, dryRun:true}` 严格反解析校验，通过后用 `GSavedFilters.patch(editingFilterId, {formula, plan})` 同步更新原条目的公式与规范化计划，再 `GSavedFilters.rename()` 更新名称与持久化，不新增重复项；两处 chip 仍只显示名称。
- **② 公式解析与无 AI 直接执行**：`filter_engine.py` 新增 `_norm_sql()`、`_split_sql_logic()`、`_parse_sql_literal()`、`_parse_sql_cond()`、`parse_formula(formula, dt)`，把三数据源白名单只读 SELECT 反解析为结构化计划并逐字符比对 `_norm_sql(render_formula(plan, ""))`，AND/OR、运算符、字段2、SUBSTR/CAST、ORDER BY 与 LIMIT 全支持，任何注入/篡改/越界字段返回 422。`app.py` 新增 `POST /api/sim/filter/formula/run`（`dryRun` 仅解析校验，否则 `build_query` + `rows()` 直接执行），全程不调用 AI 语义分析。
- **③ 双入口按钮**：两页条件选股「确定」改名为「AI选股」（保留 `/api/sim/filter/plan` → `/api/sim/filter/run` 链路，编辑态保存名称仍走原位更新），其右侧新增「公式选股」按钮直接调用 `/api/sim/filter/formula/run`；编辑态点「公式选股」保留 `editingFilterId` 以便随后保存同步公式/名称；成功后清空消息提示。
- **验收**：`verify_round67.py` 用计数桩 AI 网关证明公式选股 `AI calls=0`，覆盖公式往返、非法公式 422、dryRun、两页静态断言；浏览器会话 `gfx67` 实测两页按钮文本、四处 ✎ 编辑公式+名称并保存（formula/plan 同步、条目数不增、两处 chip 仅名称）、两页「公式选股」无 AI 执行与刷新保持全 PASS；`verify_round61/62/63/54/65/66/67.py`、`py_compile`、`node --check`（settings.js + 三页内联脚本）全 PASS。

## 第68轮（新增「共性基因」副图：条件全满足=1，否则=0；第69轮改为 6 条条件）

- 改动文件：`app.py`、`web/detail.html`、`verify_round68.py`（新增）、`_browser68.py`（新增）、`verify_round54.py`（norm 排除新增 additive 字段）、`README.md`、`docs/PROJECT_INDEX.md`；既有筛选口径、6 窗口 × 2 类基因次数查询、条件选股与公式选股链路、`c90`/今日涨停/今日龙虎榜、`MAX_LIMIT=DEFAULT_LIMIT=5000`、保存名称与改名同步持久化及 `no-store` 修复零改动。
- **① 后端判定**：`app.py` 新增 `COMMON_GENE_CONDITIONS`（中文口径与 `(左值, 运算符, 右值/右值字段)`）、`_num()`、`common_gene_value(row, ind)`；`_symbol_bundle` 的 `ind` SQL 补选所需派生字段，bundle 增 `common_by_dt`；`/api/stock` 新增逐 bar 对齐的 `common: [{time,value:0|1}]` 与 `common_conditions`。全满足=1，任一字段 NULL 或比较失败即 0；口径统一取后复权 `daily_bw_view` 派生字段，周/月取组内最后交易日。
- **② 前端第三副图**：`web/detail.html` 在换手率/排名副图下方新增 `.common#common`（标题「共性基因」，默认 80px，可拖动/双击复位），`IND_CHOICES`/`IND_NAMES`/`loadSubHeights`/`setSubIndicator` 注册 `common`，`autoscaleInfoProvider` 固定 `[0,1]`，绿色 `#26a69a`=1 / 暗色 `#253244`=0 柱状显示；`loadSubData` 与 `bars` 逐根对齐，`renderReadout` 增「共性基因 1/0」；双股对比右栏模板克隆、模拟模式截断/推进、跨图联动与缩放同步全部纳入 common。
- **验收**：`verify_round68.py` 独立 DuckDB SQL oracle 与 `/api/stock` 逐根对照 0 mismatch；`_browser68.py` 浏览器实测第三副图标题/柱值/读数、双股对比右栏 `#common-r` 与周/月切换全 PASS；`verify_round54/61/62/63/65/66/67/68.py`、`py_compile`、`node --check` 全 PASS。

## 第69轮（共性基因条件调整为 6 条）

- 用户口径：`C>MA10 AND C>MA20 AND C>MA120 AND C>MA250 AND 自由流通市值<300亿 AND 近1月涨停≥3次`。
- 改动文件：`app.py`、`web/detail.html`、`verify_round68.py`、`_browser68.py`、`verify_round54.py`、`README.md`、`docs/PROJECT_INDEX.md`；副图面板结构、颜色、高度、读数与双股对比/模拟模式联动以及既有筛选口径、6 窗口 × 2 类基因次数查询、条件选股与公式选股链路、`MAX_LIMIT=DEFAULT_LIMIT=5000`、保存名称与改名同步持久化、`no-store` 修复零改动。
- **① 条件替换**：`app.py::COMMON_GENE_CONDITIONS` 由 16 条改为 6 条：`("C>MA10", "close", ">", "ma10")`、`("C>MA20", "close", ">", "ma20")`、`("C>MA120", "close", ">", "ma120")`、`("C>MA250", "close", ">", "ma250")`、`("自由流通市值<300亿", "free_float_mv", "<", 300)`、`("近1月涨停次数>=3次", "limup_m1", ">=", 3)`；`common_gene_value` 注释与 `_symbol_bundle` 的 `ind` SQL 补选字段同步精简为 `free_float_mv, limup_m1`（`close`/`ma*` 已在 `bw` 中），`/api/stock` 的 `common` 与 `common_conditions` 自动随新口径输出。
- **② 文案与验收同步**：`web/detail.html` 的「共性基因」副图 title 与注释由 16 条改 6 条；`verify_round68.py` 独立 SQL oracle 换为 6 条件（全历史 7,769,843 行命中 105,495 行，2026-12-18 命中 37 只），`_browser68.py` 样本换 000678.SZ@2026-12-18=1、000001.SZ=0 并断言 6 条中文口径。
- **验收**：`verify_round68.py` 3 股 × 日/周/月 × 前后复权共 20,030 bars 逐根 0 mismatch；`_browser68.py` 实测 6 条口径、柱值 1/0、读数、双股对比右栏与周/月切换全 PASS；`verify_round54/61/62/63/65/66/67/68.py`、`py_compile`、`node --check` 全 PASS。

## 第70轮（共性基因追加「AND 今日涨停」，今日＝每根K线当日）

- 用户口径：`C>MA10 AND C>MA20 AND C>MA120 AND C>MA250 AND 自由流通市值<300亿 AND 近1月涨停≥3次 AND 今日涨停`，其中「今日」明确指**K 线当日**（每根 bar 自己的日期，不是固定锚点日；周/月取该组最后交易日）。
- 改动文件：`app.py`、`web/detail.html`、`verify_round68.py`、`_browser68.py`、`verify_round54.py`、`README.md`、`docs/PROJECT_INDEX.md`；副图结构、颜色、高度、读数与双股对比/模拟模式联动以及既有筛选口径、6 窗口 × 2 类基因次数查询、条件选股与公式选股链路、`MAX_LIMIT=DEFAULT_LIMIT=5000`、保存名称与改名同步持久化、`no-store` 修复零改动。
- **① 后端判定**：`app.py::COMMON_GENE_CONDITIONS` 追加 `("今日涨停", "is_limitup", "IS TRUE", 1)`（共 7 条）；`common_gene_value(bw_row, ind_row, limitup_dates=())` 按 `merged.get("dt") in limitup_dates` 给每根日线打 `is_limitup` 标记并支持 `IS TRUE` 运算符；`_symbol_bundle` 从 `limitup_view` 取该股全部 `is_limitup IS TRUE` 的日期集合传入，逐日判定后与 `bars` 逐根对齐。
- **② 文案与验收同步**：`web/detail.html` 副图 title/注释改为 7 条并注明「按每根K线当日判定」；`verify_round68.py` 独立 SQL oracle 以 `daily_bw` LEFT JOIN `limitup_days` 按 `(symbol, dt)` 对齐（全历史 7,769,843 行命中 33,494 行，2026-12-18 命中 8 只）；`_browser68.py` 样本换 000721.SZ@2026-12-18=1、000001.SZ=0 并断言 7 条口径。
- **验收**：`verify_round68.py` 3 股 × 日/周/月 × 前后复权共 20,110 bars 逐根 0 mismatch（周/月同样按该 bar 当日涨停判定）；`_browser68.py` 实测 7 条口径、柱值 1/0、读数、双股对比右栏与周/月切换全 PASS；`verify_round54/61/62/63/65/66/67/68.py`、`py_compile`、`node --check` 全 PASS。

## 第71轮（eltdx 多源增量接入：K线/副图/筹码至最新日期 + 确认后更新 + 完整性检查）

- 改动文件：新增 `eltdx_source.py`、`verify_round71.py`、`_browser71.py`；改 `app.py`、`web/settings.js`、`verify_round54.py`、`README.md`、`docs/PROJECT_INDEX.md`；既有 quantdb 基线与筛选口径、6 窗口 × 2 类基因次数、条件选股/公式选股、保存名称与改名同步持久化、`MAX_LIMIT=DEFAULT_LIMIT=5000`、`no-store` 全部零改动。
- **① 口径映射与只读优先**：实证 eltdx `adjust='none'` OHLC 与 quantdb `daily_unadjusted` 完全一致，`volume = volume_lots*100`、`amount = eltdx.amount/1e4`（万元）；eltdx 自复权因子与 quantdb 不一致，故复权取最后共同交易日（2026-12-18）的 `hfq_factor = bw.close/ua.close`、`qfq_factor = fw.close/ua.close` 折算不复权 OHLC，保证与历史连续。quantdb 基线只读优先，eltdx 增量仅写 `data/eltdx/`，视图用 `read_parquet([基线, 增量])`，重复点击按 `(symbol, dt)` 与记录 `last_date` 跳过，不静默覆盖已有数据。派生字段逐字复用 `build_data.py` 第 3b~7 节 SQL 与 `filter_fields.py::build_extras_table()`/`merge_into_bw_final()`（600 档筹码 `c70/c90/profit_pct` 与 12 窗口基因次数同口径），并同步补齐股票池依赖的 `daily_counts`/`day_hits`（按 `max20_gt50` 口径）。本次增量 2026-12-21..25 共 5 日 × 3,193 只 = 15,939 行 × 3 表，合并后 7,785,782 行。
- **② 设置页两按钮**：模块⑥「更新 eltdx」先 `GET /api/eltdx/plan` 展示待补日期范围/涉及标的/6 项数据项/待补与跳过记录数，并提供「确认更新 / 取消」，确认后才 `POST /api/eltdx/apply {confirm:true}`（后台执行并轮询 `/api/eltdx/status`）；「检查数据的完整性」调 `/api/eltdx/integrity` 检查重复键、日期连续性、与基线重叠、覆盖度、派生字段一致性及在线源抽样。`plan()` 用 000001 快速探查在线最新日期，已追平时秒级返回空计划。
- **③ 验收**：`verify_round71.py` 契约 + plan + 完整性检查（`issues=0`，增量缺口 0、70 条在线源抽样 0 mismatch）PASS；`_browser71.py` 浏览器会话 `gfx71` 实测最新日 2026-12-25 K 线 2,668 根、三副图（换手/排名/共性基因）末值、右侧筹码快照 `c70=6.05/c90=8.86`、两按钮与「先展示再确认/取消」、完整性「问题 0 项」、最新日股票池选股 3,193 只全 PASS；`verify_round54/61/62/63/65/66/67/68.py`、`py_compile`、`node --check` 全 PASS（`verify_round54.py` 比较口径同步为「共同历史区间 + 旧字段」等价，新增日期与新增字段单独校验）。

## 第72轮（修复展台/模拟交易新日期股票池为空：sim_trade 视图同步多源）

- 根因：`sim_trade._master_duck()` 自建 4 个 DuckDB VIEW 仍只读 quantdb 基线 `data/*.parquet`，而 `/api/trade_dates` 与 K 线已切到 `app.con()` 的 `[基线, eltdx增量]` 两源视图；因此日期选择器能选到 12-21..25，但 `/api/sim/pool`、交易推进、成交价停在 2026-12-18，展台股票池显示 0 只。
- 改动：`sim_trade.py` 引入 `eltdx_source as ES`，`daily_bw_view`/`daily_fw_view`/`daily_counts_view`/`stocks_view` 统一改 `ES.parquet_list(...)`，缓存键纳入 eltdx 增量目录与文件 mtime；新增 `invalidate_views()` 并在 `ES.reset_connections()` 中联动调用，增量更新落地后同步重建 sim_trade 连接与交易日历。顺带修复 `filter_pool(mode="limitup")` 在 `daily_bw_view` 上直接引用不存在的 `name` 列（改为 LEFT JOIN `stocks_view`）。
- 验收：`verify_round72.py` PASS（交易日历一致至 2026-12-25，新日期 12-21..25 股池 3188/3188/3186/3184/3193 只，`close_price`/`next_trade_date`/`reset_connections` 全一致）；`_browser72.py` 会话 `gfx72` 实测展台日期切换 12-21~12-25 与 12-18 均正常显示 3,186~3,193 只；`verify_round54/61/62/63/65/66/67/68/71.py`、`py_compile`、5 个页面内联 `node --check` 全 PASS。

## 第73轮（修复已保存 7 条件选股为空与数据库公式选股结果不正确）

- 根因①（增量派生字段全 NULL）：`filter_fields.py::_stream_tasks()` 原硬编码 `duckdb.connect(str(DATA / "build.duckdb"))`，eltdx 增量构建在 `_work.duckdb` 算 `bw_extras` 时读的是旧基线库，导致 12-21~25 的 15,939 行 × 17 列派生字段（`free_float_mv`/`limup_m1`/`c70`/`c90`/`profit_pct` 等）全 NULL；`eltdx_source.integrity_check()` 的 `free_float_mv` 只数行数、`bad_chip_fields` 用 `NOT isfinite(NULL)` 漏检，误报 `issues=0`。因此 7 条件（含 `free_float_mv<300`、`limup_m1>=3`）在新增日期恒选不出股票。
- 根因②（公式锚点冻结在保存日）：`web/settings.js::ensureSavedFormula()` 直接返回持久化的 `entry.formula`（锚点 2026-12-18），且无公式时按 `entry.plan.anchor` 渲染；点击 chip 按当前日重筛，而「✎ → 公式选股」一直查保存当天的 8 只，两链路结果不一致。
- 改动文件：`filter_fields.py`、`eltdx_source.py`、`web/settings.js`、`repair_eltdx_extras.py`（新增）、`verify_round73.py`（新增）、`_browser73.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`。字段映射与计算口径、6 窗口 × 2 类基因次数、`c90`/今日涨停/今日龙虎榜、`MAX_LIMIT=DEFAULT_LIMIT=5000`、保存名称与改名同步持久化、`no-store` 修复全部零改动；quantdb 基线 `data/*.parquet` 只读未改（7,769,843 行，最大 2026-12-18）。
- ① `_stream_tasks(con)` 经 `PRAGMA database_list` 解析 `con` 所属 DuckDB 文件，增量构建与基线构建均从各自工作库取数，新增日期 17 列一次算齐；`integrity_check()` 新增 `null_extra_fields`、`null_free_float_mv` 且 `bad_chip_fields` 补 NULL 判定，仅校验增量日期（基线历史停牌/新股的 c70 NULL 为既有口径）。
- ② `repair_eltdx_extras.py`：用两源 Parquet 重建最小工作库（ua 增量由 `bw.close / hfq` 逆推），调用同一 `build_extras_table()` 重算 7,785,782 行、只替换 `data/eltdx/daily_bw.parquet` 增量 15,939 行 × 17 列，不写基线。
- ③ `ensureSavedFormula(entry, dt)` 将公式中 `CAST('YYYY-MM-DD' AS DATE)` 锚点重绑为当前查看日后再回填编辑框，不改写 localStorage 原保存记录；用户手动编辑公式日期后仍以手写日期为准。
- 验收：`verify_round73.py` PASS（静态契约、`integrity_check` issues=0、基线未改、增量 17 列无 NULL，12-18/21/22/23/24/25 的 7 条件 oracle/plan/formula 逐只一致 = 8/18/6/11/21/7）；`_browser73.py` 会话 `gfx73` 实测 chip 与「✎ → 公式选股」在 12-25/12-22/12-18 逐只一致（7/6/8）、锚点重绑正确、持久化原公式未改、切回「全部」3193 只；`verify_round54/61/62/63/65/66/67/68/71/72/73.py`、`py_compile`、`node --check` 全 PASS。

## 第74轮（股票池简称后红色涨停类别标注 + 设置显示开关）

- 需求与口径：在股票池股票简称后以红色标注涨停类别，仅对当日 `limitup_view.is_limitup IS TRUE` 的股票显示（避免「大阳板」按 `open_pct<7` 误标全部非涨停股）；一字板 = 开盘涨幅 >9% 且最低价相对上日收盘涨幅 ≥9%，T字板 = 非一字板且开盘涨幅 ≥7%，大阳板 = 开盘涨幅 <7%。后复权同除同一因子，`daily_bw_view` 的 `open/low` 相对同系列 `lag(close)` 的涨幅与不复权一致。
- 改动文件：`app.py`、`web/detail.html`、`web/settings.js`、`verify_round74.py`（新增）、`_browser74.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`。既有筛选口径、6 窗口 × 2 类基因次数查询、`c90`/今日涨停/今日龙虎榜、`MAX_LIMIT=DEFAULT_LIMIT=5000`、保存名称与改名同步持久化、`no-store` 修复、`max20` 档位与排序全部零改动。
- ① 后端 `/api/pool/metrics`：在 `w` CTE 中补 `lag(close) OVER (PARTITION BY symbol ORDER BY dt) AS prev_c` 与 `open/low`，LEFT JOIN `limitup_view`（`l.is_limitup IS TRUE`），新增 `limitup_type`、`open_pct`、`low_pct` 三个展示字段；缓存键仍为 `(id(con()), eff_dt, tuple(syms))`。
- ② 前端：`detail.html` 新增 `.lu-type` 红色样式（沿用 `--m20-50` #ff5b52）与 `limitupTypeHtml(sym)`，在 `renderPool` 中紧跟股票简称（代码模式紧跟代码）输出，置于 `max20` 档位数字与置顶龙标之间，title 含开盘/最低涨幅；`applySettingsFlags` 用 `luChanged` 触发重绘。设置模块⑤新增「显示涨停类别标注（一字板/T字板/大阳板）」（`gfx_show_limitup_type_v1`，默认开，沿用 `bindFlag` 与跨 iframe storage 同步）。
- 验收：`verify_round74.py` PASS（静态契约 + 独立 Parquet oracle 逐日逐只一致：12-18=52、12-21=79、12-22=37、12-23=34、12-24=61、12-25=27，非涨停 300 只零误标）；`_browser74.py` 会话 `gfx74` 实测红色标签与三类文本、开关关闭仅隐藏标签（池与档位不变）、刷新保持、重开恢复、切 12-25/12-22 标签数 27/37 与 oracle 一致；`verify_round54/61/62/63/65/66/67/68/71/72/73/74.py`、`py_compile`、`node --check` 全 PASS。

## 第75轮（连板数红色标注 + 前3日涨幅 ret3 自然语言与排序）

- 需求与口径：① 股票池股票简称后涨停类别后标注红色连板数（二板/三板/四板/五板/六板/七板…），按当前查看日截至当日的连续 `limitup_view.is_limitup IS TRUE` 交易日数算，≥2 显示，紧随 `.lu-type`，沿用 `gfx_show_limitup_type_v1` 开关（关闭只隐藏标签）；② AI 条件选股语义分析加入前3日涨幅数值选股（如「前三日涨幅大于25%」），按明确口径接入既有条件/数据库公式链路，并在排序方式增加「前3日涨幅」。
- 口径定稿：`ret3 = (close[t]/close[t-3]-1)*100`，后复权 `daily_bw_view.close`，基准价 = 同 symbol 分区内严格早于锚点日第 3 个交易日收盘价（`lag(close,3)`），窗口 = 最近 3 个已完成交易日，百分点，不足 3 日 NULL；白名单常量 `RET3_EXPR` 为标量子查询。`limitup_streak` 用 gaps-and-islands 在 `limitup_view` 上按 `is_limitup IS TRUE` 统计截至锚点日的连续交易日数。
- 改动文件：`app.py`、`filter_engine.py`、`docs/FILTER.md`（v1.9）、`web/detail.html`、`verify_round75.py`（新增）、`_browser75.py`（新增）、`verify_round74.py`（静态契约同步 `${streak}`）、`README.md`、`docs/PROJECT_INDEX.md`。quantdb 基线 `data/*.parquet` 只读未改（7,769,843 行），合并 eltdx 增量 15,939 行 = 7,785,782 行 × 40 列；既有筛选口径、6 窗口 × 2 类基因次数、`c90`/今日涨停/今日龙虎榜、`MAX_LIMIT=DEFAULT_LIMIT=5000`、保存名称与改名同步持久化、`no-store` 全部零改动。
- ① `/api/pool/metrics`：新增 `limitup_streak` 与 `ret3` 展示字段，缓存键仍 `(id(con()), eff_dt, tuple(syms))`。
- ② `filter_engine.py`：三数据源白名单加 `ret3`；`ai_plan` 系统提示词补「前3日涨幅/前三日涨幅/3日涨幅/近3日涨幅 → ret3」口径；`_split_top_kw` 替代原 `split(" WHERE ",1)` / `ORDER BY` 贪婪正则——根因是 ret3 子查询内含 `WHERE`/`ORDER BY`/`LIMIT`/`AND`，原公式反解析误切子查询内部导致 `FilterError("公式的条件组须整体置于括号内")`。
- ③ 前端：`detail.html` 新增 `.lu-streak` 红色样式与 `cnBoardNum(n)` / `limitupStreakHtml(sym)`，在 `renderPool` 输出 `${s.name||''}${lu}${streak}${tier}${marks}`；排序指标新增 `<option value="ret3">前3日涨幅</option>`；`applySettingsFlags` 的 `luChanged` 同步触发连板标签重绘。
- 验收：`verify_round75.py` PASS（静态契约、基线未改、独立 Parquet oracle 逐日逐只核对连板数与 `ret3`、三源白名单与 `render_formula/parse_formula` round-trip + 注入拒绝、`/api/sim/filter/plan` 核对 `ret3 > 25` 与提示词、`/api/pool/metrics` 6 日期逐只一致、`/api/sim/filter/run` 与 `/formula/run` 6 日期逐只一致；连板 ≥2 计数 12-18=11、12-21=11、12-22=13、12-23=7、12-24=9、12-25=9；`ret3>25` = 5/7/8/6/5/5）；`_browser75.py` 会话 `gfx75` 实测默认 12-25 连板 9 只（三板/二板/四板）红色紧随 `.lu-type`、开关关闭两标签同时隐藏且池/档位不变、刷新保持、重开恢复、ret3 降序/升序逐只按指标排列、切 12-22 连板 13 与涨停类别 37 且 K线/副图/筹码完好；`verify_round54/61/62/63/65/66/67/68/71/72/73/74/75.py`、`py_compile`、`node --check`（settings.js + 五页内联脚本）全 PASS。

## 第76轮（股票池 score 排序、当日 score 前三红色①②③标记、副图 score 指标）

- 需求与口径：按 `backtest_r12_overnight.py` 完整口径落地 score：R12 7 条共性基因全满足 + 大阳板（非一字板：开盘涨幅 >9% 且最低价相对上日涨幅 ≥9%；非 T字板：开盘涨幅 ≥7% 非一字）+ 振幅 5~12% + 特征有限；`score = 20日涨幅×100 + (close/MA5−1)×100 + 10×连板数`（连板数按后复权 `close >= 上日 close×1.095` 连续递推）；低热优先 = 按 score 升序取前三，分别显示红色 ①/②/③。用户额外验收要求：当日按 score 选择的买入股票代码与 score 与 `gene_analysis/backtest_r12_2020_2026.html` 交易明细一致。
- 改动文件：`app.py`、`web/detail.html`、`web/settings.js`、`verify_round76.py`（新增）、`_browser76.py`（新增）、`verify_round54.py`（additive 字段 `score_daily` 纳入旧字段等价性排除）、`verify_round74.py`（静态契约同步 `${sr}` 与 `|| luChanged || scoreChanged)`）、`README.md`、`docs/PROJECT_INDEX.md`。既有筛选口径、6 窗口 × 2 类基因次数、`c90`/今日涨停/今日龙虎榜、`MAX_LIMIT=DEFAULT_LIMIT=5000`、保存名称与改名同步持久化、`no-store` 均零改动。
- ① `app.py`：新增 `symbol_score_by_dt(bw, common_by_dt)` 逐日计算与 `r12_score_rank(eff_dt)` 按日缓存全市场候选升序排名；`_symbol_bundle` 增 `score_by_dt`；`/api/pool/metrics` 每只股票增 `score`/`score_rank` 并附 `score_top3`；`/api/stock` 增与 `bars` 逐根对齐的 `score_daily`（日/周/月、前后复权均取后复权日线同源计算），保证数据更新后最新日期即时生效。
- ② 前端：`detail.html` 新增 `.score-rank` 红色样式与 `scoreRankHtml(sym)`，在 `renderPool` 紧跟股票简称输出 ①/②/③；排序指标新增 `<option value="score">score</option>`（空值恒排末尾）；副图下拉 `sub-ind-turn`/`sub-ind-rank` 与 `IND_CHOICES` 新增 `score`，`setSubIndicator`/`loadSubData`/`subValue` 支持红色柱状 score 指标；`settings.js` 模块⑤新增「显示当日 score 前三标记（①②③）」（`gfx_show_score_top3_v1`，默认开，含跨 iframe storage 同步），`applySettingsFlags` 用 `appliedShowScoreTop3` 触发重绘。
- 验收：`verify_round76.py` PASS（静态契约 20 项、44 个交易日 score_top3 与回测 HTML 交易明细代码+score 完全一致、最新日期 2026-12-25 为 `002439.SZ` score 57.39、`score_daily` 逐根对齐）；`_browser76.py` 会话 `gfx76` 实测 12-25 红色 ① 紧跟简称、开关关闭/刷新保持/重开恢复、12-17 ①②③ 分别 `000573.SZ(50.09)`/`600381.SH(66.41)`/`002045.SZ(72.95)` 且 score 升降序单调、两个副图下拉均可选 score 并渲染 17 个合格值；`verify_round54/61/62/63/65/66/67/68/71/72/73/74/75/76.py`、`py_compile`、`node --check`（settings.js + 五页内联脚本）全 PASS。

## 第77轮（K线/成交量红涨绿跌、红涨蓝跌按开盘价/收盘价判色）

- 需求与口径：修复原 `b.pct >= 0` 优先判色误判假阳线/假阴线的问题；改为 `barIsUp(b)`：`open < close` 红；`open > close` 绿或蓝；`open === close` 时 `pct > 0` 红、`pct < 0` 绿或蓝（零涨幅/无 pct 沿用红；缺 open/close 时回退 pct）。红涨绿跌（orig）与红涨蓝跌（rb）两套主题、三档明暗与成交量柱共用同一 `isUp` 判定。
- 改动文件：`web/detail.html`（新增 `barIsUp()`，替换 `applyBarColors()` 与 `renderVolume()` 内 `isUp`；`KLINE_THEMES` 口径不变）、`verify_round77.py`（新增）、`_browser77.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`。筛选口径、6 窗口 × 2 类基因次数、`c90`/今日涨停/今日龙虎榜、`MAX_LIMIT=DEFAULT_LIMIT=5000`、保存名称与改名同步持久化、score 排序与前三标记、副图指标、`no-store` 均零改动。
- 验收：`verify_round77.py` PASS（静态契约、从 `detail.html` 抽取真实 `barIsUp`/`zoneColors` 经 node 逐例核对 10 组 open/close/pct 与两套主题 × 三档明暗 × K线/成交量颜色、`py_compile`、`node --check` 含五页内联脚本）；`_browser77.py` 会话 `gfx77` 实测 12-25 假阴线 `600862.SH`（open 19.612 > close 19.452、pct +0.055%）在 orig 为 `rgba(0,255,157,0.32)`、rb 为 `rgba(33,150,243,0.32)`，假阳线 `601928.SH`（open 15.919 < close 15.967、pct −0.297%）两套主题均为 `rgba(255,31,45,0.32)`，成交量同步、实体/边框/影线一致，平开平收按涨跌幅分支正确；按用户要求只跑必要验证（`verify_round77.py`、`_browser77.py`、`py_compile`、`node --check`），跳过与涨跌颜色无关的历史回归（含第76轮回测回归）。

## 第78轮（切换日期后股票池简称后续信息秒出）

- 根因：切换日期时前端 `ensurePoolMetrics()` 等待 `/api/pool/metrics` 冷查询（17~27s），三处全历史扫描：① `r12_score_rank` 对每个候选股调用 `_symbol_bundle` 加载全历史 4 类数据只为取单日 score（15.4s）；② 连板数 `streak_sql` 对 3184 只 × 全历史 `limitup_view` 做双窗口函数（7.4s）；③ `bw main` 的 20 个 `lead(high,1..20)` 扫全历史 7.7M 行（2.7s）。
- 改动：`app.py` 三处等价提速，**口径零改动**：① 抽出 `_r12_score_at()` 单一公式核心，`r12_score_rank` 改为候选股近 90 交易日轻量窗口一次算单日 score（与 `symbol_score_by_dt` 共用公式）；② `api_pool_metrics` 的 `lead` 窗口加 `[eff_dt-20天, eff_dt+45天]` 日历界，`lag(close)/lag(close,3)` 走近 180 天 3 列 `hist`，停牌 >180 天个股用全历史 rn 回补并重算 `ret3`/`open_pct`/`low_pct`/`limitup_type`；③ 连板数只对当日涨停股按 `daily_bw_view` 交易日历向前回溯（≤40 日一档，全涨停则继续扩展），替代全历史双窗口函数。
- 验收：`verify_round78.py` PASS（静态契约、6 日期 × 19,113 只 × 11 字段与原全历史 SQL oracle 逐只全一致、4 日期 score 排名与全历史 `_symbol_bundle` 逐只一致、冷查询 1.5~1.9s、热 0.3s、`py_compile`）；`_browser78.py` 会话 `gfx78` 展台切换 12-24/12-22/12-25 实测 1.6~3.3s 内简称后续标签全部显示且涨停类别/连板/score 数量逐日一致；必要回归 `verify_round74/75/76/78.py` 全 PASS。

## 第79轮（score 与序号重算：一字/T字板低热优先 + 续排，公式不变）

- 需求与口径：序号优先只选一字板、T字板（排除大阳板），且 20日涨幅<40%、close/MA5−1<8%、振幅<12%，按 score 升序给序号；优先组不足 3 个时，其余一字/T字板按 score 升序继续给序号。计算公式不变：`score = 20日涨幅×100 + (close/MA5−1)×100 + 10×连板数`（连板数仍按后复权 `close >= 上日 close×1.095` 连续递推）。第76轮「大阳板 + 振幅 5~12% + 7 条共性基因」score 口径由本轮替代；既有筛选口径、6 窗口 × 2 类基因次数、`c90`/今日涨停/今日龙虎榜、`MAX_LIMIT=DEFAULT_LIMIT=5000`、保存名称与改名同步持久化、`no-store` 及设置/副图功能均零改动。
- 改动文件：`app.py`（`_r12_score_at` 返回 `(score, low_heat)`、`symbol_score_by_dt` 去掉 7 基因前置、`r12_score_rank` 由全部当日涨停股候选按低热优先组在前/组内 score 升序排名并输出 `score_priority`、数据更新时清空 `_SCORE_RANK_CACHE`/`_POOL_METRICS_CACHE`）、`web/detail.html`（注释同步）、`verify_round79.py`（新增）、`_browser79.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`。
- 验收：`verify_round79.py` PASS（16 项静态契约；独立 oracle 从 `daily_bw_view`/`limitup_view` 原始行情重算，6 个交易日含最新 12-25 的 `score_top3`/`score`/`score_rank`/`score_daily` 全一致；低热优先组恒在前、大阳板无 score、组内 score 升序；`py_compile`、`node --check`）；`_browser79.py` 会话 `gfx79` 实测 12-25（600265.SH ①9.65 / 600868.SH ②23.33 / 002193.SZ ③10.62）、12-22（002547.SZ ①34.8 / 002501.SZ ②36.51 / 002482.SZ ③39.49）、12-21（002501.SZ ①8.96 / 002482.SZ ②11.39 / 002547.SZ ③12.27）红色 ①②③ 与后端一致，设置开关关闭/刷新保持/重开恢复、score 升降序单调、副图下拉 score 可选且渲染 17 值。按用户要求不跑 round75 以后回归（除本轮自身）。

## 第80轮（股票池排序下拉新增「涨停类型」）

- 需求与口径：`web/detail.html` 的 `#pool-sort-by` 新增 `<option value="limitup_type">涨停类型</option>`，`POOL_SORT_KEYS` 增 `limitup_type`；`sortPoolView()` 用 `LU_TYPE_ORDER = {'一字板':0,'T字板':1,'大阳板':2}` 排序，升序按 一字板 → T字板 → 大阳板、降序反向、无序保留原序；非当日涨停股（`limitup_type` 为空）恒排末尾，同类内保持原顺序（稳定排序）。排序持久化沿用 `gfx_pool_sort_v1`，跨日期保持；既有筛选口径、标签、score/序号、设置与副图功能零改动。
- 改动文件：`web/detail.html`、`verify_round80.py`（新增）、`_browser80.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`。
- 验收：`verify_round80.py` PASS（6 项静态契约、从 `detail.html` 抽取真实 `getPoolSort`/`sortPoolView` 在 node 下逐例核对 asc/desc/none 与空值末尾、`py_compile`、`node --check`）；`_browser80.py` 会话 `gfx80` 实测下拉含「涨停类型」，默认 12-25 升序 27 只涨停股按 3 只一字板 → 5 只 T字板 → 19 只大阳板排列、非涨停股恒末尾，降序反向且标签数不变，刷新后排序与下拉选项保持。按用户要求不跑 round75 以后回归（除本轮自身）。

## 第82轮（自定成交价、封板涨停口径、连板数独立显示与排序、十日内连板次数）

- 需求与口径：① 模拟交易训练在「确认买入」左侧新增成交价框，填当日最低~最高价（前复权，与交易口径一致）之间的自定成交价，金额/成本/盈亏均按成交价计算，越界无效并提示；② 涨停公式明确为 `c >= round(prev_c*1.098,2)-0.01 且 收盘价=最高价`（封板），`limitup_days.parquet` 保留原始 1.098 标记，`app.py::limitup_view` 在 VIEW 层与后复权同尺度 `close>=high*(1-1e-7)` 求交（复权因子为正等比缩放，等价不复权 c=high；全历史 120,275 → 118,123 条，剔除 2,152 条炸板），数据更新后最新日期自动生效；③ 股票池简称后「涨停类别」与「连板数」分属两个独立 span（连板数加左侧分隔线），排序下拉新增「连板数」（升/降/无序，空值恒末尾）；④ 条件选股新增 `lu_streak10`（近 10 个交易日内最长连续封板涨停天数，含锚点日，如「十日内连板次数大于4」→ `lu_streak10 > 4`），三数据源均可用，亦可作 order_by。
- 改动文件：`app.py`（`limitup_view` 封板口径、`/api/sim/price` 返回 `low`/`high`）、`sim_trade.py`（`day_prices()`、`place_order()` 区间校验与自定成交价）、`filter_engine.py`（`LU_STREAK10_EXPR`、三源字段、AI 提示词）、`web/simulator.html`（`#t-deal-price` 成交价框与联动）、`web/detail.html`（`.lu-streak` 分隔线、`POOL_SORT_KEYS` 与「连板数」下拉）、`verify_round82.py`、`_browser82.py`、`README.md`、`docs/PROJECT_INDEX.md`。
- 验收：`verify_round82.py` PASS（13 项静态契约与前端排序 node 实测、封板口径 118,123 条逐条核对、`lu_streak10` 条件/公式往返与 oracle、/api/pool/metrics 57 只、自定成交价区间合法/越界 400/金额按成交价、py_compile + node --check）；`_browser82.py` 会话 `gfx82` 实测 12-25/12-21 类别与连板数独立显示、连板数升降序、成交价框位于买入按钮左侧、区间载入与金额联动、越界 toast 拒绝、按最低价下单成功并按成交价记账。按用户要求不跑 round75 以后回归（除自身外）。


## 第83轮（模拟交易框可拖动）

- 需求与口径：`web/simulator.html` 的模拟交易窗（`#trade-panel`）改为可拖动，拖动标题栏（`.trade-head`，`cursor:grab;touch-action:none`）移动窗口；位置以 `gfx_trade_panel_pos_v1` 持久化到 localStorage，刷新后保持；超视口边界夹在 `[4, innerWidth-width-4] × [4, innerHeight-height-4]`；双击标题栏复位到右下角默认位置（`right:96px;bottom:32px`）并清除持久化。拖动不干扰标题栏内的按钮/输入框操作。
- 改动文件：`web/simulator.html`、`verify_round83.py`（新增）、`_browser83.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`。
- 验收：`verify_round83.py` PASS（9 项静态契约 + 2 段内联脚本 node --check）；`_browser83.py` 会话 `gfx83` 实测拖动后新位置写入 localStorage、刷新位置保持、超边界四向夹取、双击复位并清除持久化、成交价框仍在买入按钮左侧。按用户要求不跑 round75 以后回归（除自身外）。

## 第84轮（AI 选股识别「十日内最大连扳数大于4」）

- 需求与口径：条件选股 AI 自然语言提示词补充「十日内最大连板数 / 10日内最大连板数 / 近10日最大连板数 / 十日内最大连扳数 / 最大连板数 / 最大连扳数」别名（含「连扳」错别字），统一映射到 `lu_streak10`（近 10 个交易日内最长连续封板涨停天数，含锚点日，涨停口径 `c >= round(prev_c*1.098,2)-0.01 且 收盘价=最高价`）；如「十日内最大连扳数大于4」→ `{field:'lu_streak10',op:'>',value:4}`，筛选口径与数据零改动。
- 改动文件：`filter_engine.py`（AI 系统提示词别名）、`verify_round84.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`。
- 验收：`verify_round84.py` PASS（别名与第83轮拖动静态契约；独立 oracle 2026-12-24 `lu_streak10>4` 命中 2 只 `000573.SZ, 002547.SZ`；本地 OpenAI 兼容桩网关端到端 `/api/sim/filter/plan` → `lu_streak10 > 4` → `/api/sim/filter/run` 与 oracle 逐只一致；`py_compile`、`node --check`）。按用户要求不跑 round75 以后回归（除自身外）。


## 第85轮（共性基因副图 20 条条件公式落地）

- 需求与口径：共性基因副图公式明确为 20 条并列条件全满足=1、否则=0：`c70<18.0 AND c90<25.0 AND free_float_mv<100.0 AND profit_pct>70.0 AND fhsl_pct>88.0 AND fhsl>5.0 AND close>ma5/ma10/ma20/ma30/ma60/ma120 AND ma5>ma10/ma20/ma30/ma60 AND ma10>ma20 AND limup_y2>=3.0 AND limup_m6>1.0 AND lhb_y2>0.0`（`app.py::COMMON_GENE_CONDITIONS` 已与用户公式逐项一致）。
- 根因：后端 `_symbol_bundle` 的 `ind` 查询只取 `free_float_mv,limup_m1`，缺失 `c70/c90/profit_pct/fhsl_pct/fhsl/limup_y2/limup_m6/lhb_y2` 共 9 个字段，导致 `common_gene_value()` 逐行因字段缺失恒返回 0（如 000026.SZ@2026-12-25 独立 SQL 为 1、改动前接口为 0）；前端 tooltip/注释仍写「7 条条件」。
- 改动：`app.py`（`ind` 查询补齐 9 个字段到返回 bundle 的 `indicator_by_dt`，不扩 bw 载荷；注释与 docstring 同步 20 条）、`web/detail.html`（tooltip 与注释同步 20 条）、`verify_round68.py`（同步 20 条件 oracle 与静态契约）、`verify_round85.py`（新增）、`README.md`、`docs/PROJECT_INDEX.md`。
- 验收：`verify_round85.py` PASS（20 条条件逐项校验、bundle 字段齐全、独立 SQL oracle 全历史 7,785,782 行命中 74,706 行、/api/stock 3股×3周期×2复权共 20,166 根逐根 0 mismatch、`py_compile`）；`node --check` 内联脚本通过。按用户要求不跑 round75 以后回归（除自身外）。


## 第86轮（共性基因副图改为 3 行圆标志）

- 需求与口径：单柱 0/1 改为 3 行每日圆标志。①周期（红）：7日涨停持仓期，涨停日及其后 6 日红圈，期间新涨停重新延续 6 日，7日内无涨停空白（涨停口径沿用 limitup_view 封板口径）；②状态：满足条件A（原 20 条共性基因条件，红）／延续条件（C>MA10/20/30/60、MA5>MA20、MA10>MA20、fhsl_pct>85、fhsl>5、profit_pct>30、free_float_mv<300，绿）／离场条件（C<MA20 或 C<MA30 或 profit_pct<30 或 MA5<MA20 或 MA10<MA20，灰），重叠优先级 灰>红>绿；③上升（红）：当日龙虎榜 OR 当日涨停 OR c90>12% OR c70>8%。
- 改动：`app.py`（`COMMON_CONTINUE_CONDITIONS`/`COMMON_EXIT_CONDITIONS`/`COMMON_RISE_CHIP_CONDITIONS`/`COMMON_CYCLE_DAYS=7`、`common_row_flags`、`_symbol_bundle` 增 `common_rows_by_dt` 并接入 `lhb_view` 上榜日、`/api/stock` 新增 additive `common_rows`；保留 `common`/`common_conditions` 兼容）、`web/detail.html`（3 条 `lineVisible:false` 的 line series + `setMarkers` 圆点分层 3.5/2.5/1.5、读数与 tooltip 同步 3 行）、`verify_round86.py`、`_browser86.py`、`README.md`、`docs/PROJECT_INDEX.md`。
- 验收：`verify_round86.py` PASS（静态契约、独立 oracle 3 股逐日 3 行、/api/stock 3股×3周期×2复权共 20,146 根逐根 0 mismatch，`py_compile`、`node --check`）；`_browser86.py` 会话 `gfx86` PASS（3 行 marker 数 [234,2030,1301] 与 `common_rows` 一致，红/绿/灰三色齐全，读数/tooltip 3 行正确）。按用户要求不跑 round75 以后回归（除自身外）。

## 第87轮（共性基因圆点随 K 线缩放调节、去右侧标签）

- 需求与口径：① 副图圆点大小随当前 K 线缩放等比调节，默认明显缩小；② 副图最右侧的三行标题标签不显示，避免遮挡最新日期。
- 根因：LWC v4.2 的 `series.setMarkers()` 直径按 `odd(even(clamp(barSpacing,12,30))*size*0.8)-1` 计算，最小 8px、size:2 时段达 19–47px；且 3 条隐藏折线的 `title` 在副图右侧各占一行价格轴标签。
- 改动：`web/detail.html` 新增 canvas 覆盖层 `.common-markers`（`position:absolute;left:0;top:0;pointer-events:none;z-index:4`）与 `drawCommonMarkers()`——canvas 宽取 `chartCommon.timeScale().width()`（排除右侧价格轴），按可视范围 bar 间距算 `radius=Math.max(0.8,Math.min(6,barSpacing*0.42))`，逐日用 `timeToCoordinate`/`priceToCoordinate` 在 3.5/2.5/1.5 行画圆（红/绿/灰沿用原色）；3 条 series 的 `title:''`、`lastValueVisible:false`，不再调用 `setMarkers`；`loadSubData('common')`、`subscribeVisibleLogicalRangeChange`、ResizeObserver 均重绘覆盖层。`verify_round86.py` 静态契约同步 `setMarkers`→`drawCommonMarkers`；新增 `verify_round87.py`、`_browser87.py`。
- 验收：`verify_round87.py` PASS（静态契约 + `py_compile` + `node --check` + `_browser87.py` 会话 `gfx87`）；浏览器实测默认 800 根半径 0.8px、放大至 40 根半径 6px、缩小至 1200 根回到 0.8px，3 行 right-axis title 全空、DOM 无三行标签、canvas 宽=时间轴宽 724px。数据口径、筛选口径、其它副图与设置零改动；按用户要求不跑 round75 以后回归（除自身外）。


## 第88轮（共性基因副图涨停紫圆、红后绿黄延续链与 C<MA5 黄圆）

- 需求与口径：①第1行圆当日涨停用紫色（`#ba68c8`）；②第2行绿色除满足延续条件外必须紧跟红色之后，直至出现灰色或空白；③第2行满足绿色条件且 `C<MA5` 用黄色（`#ffd54f`）。另同步修复第3行上升口径为 OR（当日龙虎榜 OR 当日涨停 OR c90>12% OR c70>8%，恢复第86轮用户口径）。
- 改动：`app.py`（`common_row_flags(..., after_red=False)` 返回 4 元组，`r1` 编码 0/1/2，`r2` 编码 0/空、1/绿、2/红、3/灰、4/黄，`_symbol_bundle` 逐日递推 `after_red`）；`web/detail.html`（`drawCommonMarkers` 四色映射、读数文案 `● 涨停(紫)`/`● 延续C&lt;MA5(黄)`、tooltip 同步）；`verify_round86.py` oracle 同步；新增 `verify_round88.py`、`_browser88.py`。
- 验收：`verify_round88.py` PASS（静态契约、`py_compile`、`node --check`、独立 oracle 3 股 × 3 周期 × 2 复权共 20,146 根 0 mismatch、`_browser88.py` 会话 `gfx88` 画布 1,717 圆点逐日颜色一致且红后链条违例=0、读数文案齐全）。按用户要求不跑 round75 以后其它回归。

## 第89轮（eltdx 待补探查 203s → 1.8s）

- 需求与口径：用户反馈点击「更新 eltdx」后长时间停在「正在探查 eltdx 待补信息…」，而待补不足 5 日数据。
- 根因：`eltdx_source.py::plan()` 在探查阶段全市场拉取 3,402 标的 × 25 根日线（34 个 100 只批次串行，实测 148.5s；整次 `plan()` 203.3s），仅为了得到待补日期与记录数；实际待补只有 3 个交易日。
- 改动：`eltdx_source.py::plan()` 改用 3 只高流动性不停牌标的（000001/600519/000858，`count=10`，约 1.5s）取得在线交易日历，再与 `daily_bw/daily_fw/limitup_days.parquet` 增量已有键比对得出精确 `dates`、`symbol_count`、`pending_cells`、`skipped_cells`；全市场拉取仅在用户确认后的 `apply()` 执行；`fetch_bars(..., log_fn=...)` 增每 100 只进度日志，`apply()` 传入，设置页轮询可见「拉取 eltdx 行情 N/3402」；`web/settings.js` 文案改「预计待补记录」；新增 `verify_round89.py`。
- 验收：`verify_round89.py` PASS：`GET /api/eltdx/plan` **1.78s**（原 203.29s，约 114×），日期 `['2026-12-28','2026-12-29','2026-12-30']`、标的 3402、预计待补 10206、跳过 0，`/api/eltdx/meta` 仍 2026-12-25（未执行写入）；`py_compile`/`node --check` 通过。按用户要求不跑 round75 以后其它回归。


## 第90轮（副图指标弹窗 + 「添加指标」自定义公式）

- 需求与口径：副图下拉改为点击弹窗展示可选指标，末项「＋ 添加指标」；自定义指标支持基于 c70/c90/ma5 等参数的大小比较与公式运算（加减乘除、括号、and/or），画图公式仅需线/柱/颜色；画图公式与参数指标清单放在「添加指标」窗口详细说明里。
- 改动：`app.py` `/api/stock` 新增 additive `params` 数组（与 `bars` 逐根对齐，含 OHLC/ma5~ma250/ind 全部派生字段与 `rank_pct`）；`web/detail.html` `#sub-ind-turn`/`#sub-ind-rank` 改按钮 + `openSubPopup` 弹窗，`openAddIndModal` 详细说明（画图公式语法、条件公式语法、CUSTOM_PARAM_META 参数表），`compileFormula` 纯 AST 递归下降编译器（无 eval/Function；条件支持比较/and/or/not，画图仅四则运算+括号），自定义指标存 `gfx_custom_inds_v1`、选择存 `gfx_sub_ind_v1`；新增 `verify_round90.py`、`_browser90.py`。
- 验收：`verify_round90.py` PASS（静态契约、`py_compile`、`node --check`、日/周/月 params 逐根对齐；`_browser90.py` 会话 `gfx90` 6 项：弹窗末项、详细说明、柱+颜色自定义公式 2583 点 0 mismatch、刷新持久化与切换、公式语法校验、线型+ma5 2668 点 0 mismatch）。不破坏现有股票池、设置与副图功能；按用户要求不跑 round75 以后其它回归。


## 第91轮（副图自定义指标编辑/删除按钮与二次确认）

- 需求与口径：副图窗口名称后添加编辑/删除按钮；删除需二次确认；只有后续添加的自定义公式指标（如「共性基因-宽松」「短期」）可编辑/删除，内置指标不可；点击编辑弹出指标公式窗口，可修改后就地保存。
- 改动：`web/detail.html` 两个副图 `.sub-ctl` 在 `#sub-ind-turn`/`#sub-ind-rank` 后新增 `#sub-edit-*`(✎)/`#sub-del-*`(✕) 按钮与 `.sub-act` 样式；`isCustomKey`/`refreshSubActs` 仅当当前指标为 `custom_*` 且存在于 `gfx_custom_inds_v1` 时显示按钮（含首屏初始化与两副图克隆）；`openAddIndModal(slot, editKey)` 支持编辑模式预填名称/条件/画图/图形/颜色并就地更新同一 key（不产生重复项、同步刷新已使用该指标的两副图标题与图形）；`openDelIndModal` 自定义二次确认弹窗（「确定删除自定义指标「X」？删除后不可恢复。」取消/确定删除），确认后删除持久化并回退默认指标。新增 `verify_round91.py`、`_browser91.py`。
- 验收：`verify_round91.py` PASS（静态契约 + `node --check` + `_browser91.py` 会话 `gfx91` 5 项：内置指标按钮隐藏、两个自定义指标按钮显示且顺序正确、编辑预填+改公式改后立即重绘 2,668 点 0 mismatch 且 key 不变、刷新持久化、取消不删/确定删除并回退默认）。按用户要求不跑 round75 以后其它回归。


## 第92轮（eltdx 更新 BinderException 修复 + 当日全市场快照 + 只刷新最新日期）

- 用户反馈：今日 eltdx 更新报 `BinderException('Binder Error: Table "u" does not have a column named "c" ... LINE 3: b.rank_n, b.rank_total, u.c, s.free_shares ^')`；要求按日期一次取回当日全部代码所需数据（而非按 code 逐只查询），且只按日期刷新当前最新日期（收盘后更新会覆盖当日数据，历史日期不回写）。
- 根因：`filter_fields.py::_stream_tasks()` 在 `ua` 列名上硬编码 `u.c`，而 eltdx 增量工作库 `ua` 列名为 `(close, volume)`，导致 17 列派生字段计算失败。
- 改动：
  - `filter_fields.py`：`ua_c = "c" if "c" in ua_cols else "close"`（quantdb 基线列结构不变）。
  - `eltdx_source.py`：`plan()` 增 `refresh_date`（当 eltdx 最新日期 > 增量库最新日期时，把它加入待更新日期并计入 `pending_cells`）；`fetch_realtime_day()` 用 `realtime_rank(category="沪深A股", count=10000)` 按当日一次返回全市场 OHLC（10s，3402 标的覆盖 3187 只，其余停牌/退市），当日仅更新时无需按 code 拉历史；否则 `fetch_bars(..., workers=4)` 并发拉历史 + 当日快照补齐；`_write_inc*`/`backfill_pool_views` 增 `replace_dates`，写前先删旧行再写，实现只刷新最新日期；`web/settings.js` 探查文案提示「刷新当前最新日期」。
- 验收：
  - 端到端 `_apply92.py` 实测成功（无 BinderException）：plan 1.17s、39.2s 并发拉历史、61.0s 当日快照 3187 只、100.3s 载入合并历史+新增 15,936 行、914.8s 派生字段 7,798,525 行、1012.1s 写出 bw/fw/limitup 各 28,682 行、最新日期 2026-12-31；`integrity_check` issues=0；12-25 刷新 3,186 行中有 3,035 行的 close/ma5/c70/c90/free_float_mv 按收盘数据更新。
  - `verify_round92.py` PASS：静态契约、`py_compile`、`node --check`、eltdx `ua(close)` 流的 `_stream_tasks`+`_symbol_worker` 派生正确（free_float_mv=105.0、limup_m1=1）、`plan()` refresh_date 契约、增量 28,682 行 17 列无 NULL、视图 12-31 全市场 3,193 只无 NULL、`meta.json` 一致。按用户要求不跑 round75 以后其它回归。
- 说明：全市场 7.8M 行派生字段重算约 14 分钟是既有计算口径（非拉取慢）；后续仅刷新当日时仍需重算全历史滚动窗口。
