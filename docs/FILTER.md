# filter — 条件选股规范（v1.9）

## 1. 目的与边界

把自然语言条件翻译成**结构化筛选计划**，再由后端白名单重建为**参数化只读 SELECT**，结果接入模拟交易股票池。

- AI 只输出 JSON 计划，**不得输出 SQL**；字段名、运算符、排序字段全部由 `filter_engine.py` 白名单重建。
- 仅查询项目已有 Parquet 视图；禁止 `INSERT/UPDATE/DELETE/DROP/CREATE/ALTER/COPY/ATTACH/PRAGMA/SET` 及多语句。
- 查询强制带锚点交易日；默认 `limit=5000` 覆盖全市场全部匹配股票，不再把条件选股股池截断在 50/200 只；值一律参数绑定，不允许字符串拼接到 SQL。
- 未配置 AI 时返回明确阻塞，不生成默认条件、不返回空池伪装成功。

## 2. 数据源与字段

视图与口径沿用 `app.py::con()` 和 `sim_trade.py::filter_pool()`，不改动任何数据构建逻辑。

| source | 数据视图 | 锚点条件 | 可用字段（节选） |
|---|---|---|---|
| `daily_bw_view` | `data/daily_bw.parquet` | `dt=模拟交易日` | `symbol`, `name`, `list_date`, `is_st`, `is_delisted`, `open/high/low/close/volume/amount`, `fhsl`, `fhsl_ma5`, `rank_n`, `rank_total`, `ma5…ma250`, `max20_gt50`, `cover`, `zone`, `pos`, **`limup_m1/m3/m6/y1/y2/y3`, `lhb_m1/m3/m6/y1/y2/y3`, `free_float_mv`, `fhsl_pct`, `c70`, `c90`, `profit_pct`, `ret3`** |
| `lhb_view` | `data/lhb.parquet` | `day=模拟交易日` | `symbol`, `code`, `name`, `chg`, `net`, `buy`, `sell`, `turn`, `reason`, `span`, `fhsl`, `limup_m1/m3/m6/y1/y2/y3`, `lhb_m1/m3/m6/y1/y2/y3`, `free_float_mv`, `fhsl_pct`, `c70`, `c90`, `profit_pct`, `ret3` |
| `limitup_view` | `data/limitup_days.parquet` | `dt=模拟交易日 AND is_limitup IS TRUE` | `symbol`, `name`, `fhsl`, `close`, `amount`, `zone`, `pos`, `ma5…ma250`, `limup_m1/m3/m6/y1/y2/y3`, `lhb_m1/m3/m6/y1/y2/y3`, `free_float_mv`, `fhsl_pct`, `c70`, `c90`, `profit_pct`, `ret3` |

口径提醒：
- `fhsl` 为自由换手率（`volume/free_shares*100`，单位 `%`），不是普通换手率，也不是换手率分位数。
- `rank_n` / `rank_total` 是**当日全市场按 `fhsl_ma5`（5 日均自由换手率）降序**的 `rank()` 名次与有效样本数（上市满 5 日且有 5 日均换手率），不是单日 `fhsl` 的排名；名次越小越高。
- `close` 与 `ma5…ma250` 均来自 `data/daily_bw.parquet`（**后复权价**），`maN` 为含当日的最近 N 个交易日简单均值；字段间比较必须同日、同复权。
- `limup_m1/m3/m6/y1/y2/y3`、`lhb_m1/m3/m6/y1/y2/y3`、`free_float_mv`、`fhsl_pct`、`c70`、`c90` 共 16 列已全市场全日物化至 `daily_bw.parquet`（`filter_fields.py` / `build_data.py`），通过 `daily_bw_view` 提供，与 `gene_analysis/bases.parquet` 及右侧栏「涨停基因 / 龙虎基因」逐值一致；`c70`/`c90` 在三张视图白名单中均可用。
- `c70` / `c90` 为同一 600 档筹码三角分布衰减（`computeChips` 复刻）的 P85-P15 / P95-P5 相对集中度，单位 `%`（0–100，越小越集中）；`c90` 与 `gene_analysis_1.py::computeChips` 的 c90 逐日等价。
- `profit_pct`（获利盘比例）为**同一 600 档筹码分布中价格 ≤ 当日后复权 `close` 的筹码占比 ×100**，单位 `%`（0–100），与 `gene_analysis_1.py::computeChips` 的 `profit`（0–1 小数）逐日等价（×100）；「获利盘大于20%」→ `profit_pct > 20`，不得用 `c70`/`c90`/`fhsl_pct` 替代，也不得写 `profit > 0.2`。
- `ret3`（前3日涨幅，v1.9）：**基准价** = `daily_bw_view.close[t-3]`（后复权，同一 `symbol` 分区内严格早于锚点日的第 3 个交易日收盘价，即 `lag(close,3)`）；**窗口** = 最近 3 个已完成交易日（`t-2`、`t-1`、`t`，不含基准日之前行情）；**公式** = `(close[t] / close[t-3] - 1) * 100`（百分点，0–100 尺度，不做 0–1 小数）；历史不足 3 个交易日时 `ret3` 为 `NULL`，该条件不满足、不得填 0。SQL 由白名单常量 `RET3_EXPR`（只读相关子查询）生成，不物化、不改动任何 Parquet 基线；三个数据源均可作筛选字段与 `order_by` 排序字段。「前三日涨幅大于25%」→ `ret3 > 25`，股票池排序指标「前3日涨幅」同口径。
- 「今日涨停 / 当日涨停」→ `source='limitup_view'`、`filters=[]`（已内置 `u.dt=锚点 AND u.is_limitup IS TRUE`，`limit=5000`）；「今日龙虎榜 / 当日龙虎榜」→ `source='lhb_view'`、`filters=[]`（已内置 `l.day=锚点` 上榜，`limit=5000`）。`filters` 允许空数组表示仅按数据源与锚点日筛选；若附带其它条件（如 `c90 < 20`）则写入 `filters`。
- 6 个窗口为**自然日含当日**：`m1=30`、`m3=90`、`m6=180`、`y1=365`、`y2=730`、`y3=1095`，即 `[dt-(n-1), dt]`；`limup_<k>` 按 `symbol` 匹配 `limitup_days.is_limitup IS TRUE` 的交易日数（涨停 = 未复权价 `c >= round(prev_c*1.098,2)-0.01` 且 `vol>0`）；`lhb_<k>` 按 **6 位 `code`** 匹配 `lhb.parquet` 去重上榜日数（同日多原因计 1 次），龙虎榜源数据仅 **2020-01 至今**，此前日期计数恒为 0，不外推、不伪造历史。
- `max20_gt50` 是未来 20 交易日最高价相对当日收盘价 >50% 的**前视标记**，仅作研究/训练展示。
- 当日强势原按钮使用 `max20_gt50`，不是 `limitup_days.is_limitup`。
- 龙虎榜游资席位字段（`yz/g/yz_name`）尚未纳入结构化条件白名单，属已知规则缺口。
- 引擎白名单同时支持「字段 vs 常量」（`{field, op, value}`）与「字段 vs 字段」（`{field, op, field2}`；两侧须为同一数据源的同类型字段，`op` 限 `= != > >= < <=`，不得再带 `value`），如 `close > ma10`、`ma5 > ma10`。
- 这六类高频条件的精确语义与规范条件见第 4.2 节，与「主升浪共性池」（`gene_analysis/report.html` 第四节）的逐条对照见第 7 节。

## 3. 运算符与类型

| 类型 | 允许运算符 |
|---|---|
| 数值 `num` | `=`, `!=`, `>`, `>=`, `<`, `<=`, `BETWEEN`, `IN` |
| 日期 `date` | `=`, `!=`, `>`, `>=`, `<`, `<=`, `BETWEEN`, `IN` |
| 字符串 `str` | `=`, `!=`, `LIKE`, `IN` |
| 布尔 `bool` | `IS TRUE`, `IS FALSE` |

- `LIKE` 只允许**后缀通配**（如 `贵州%`），禁止前导或中间 `%` / `_`。
- 每条条件支持两类比较：字段 vs 常量（`{field, op, value}`，`value` 为标量）与字段 vs 字段（`{field, op, field2}`，`field2` 为同 source 同类型白名单字段，运算符限 `= != > >= < <=`，**不得同时给 `value`**）；如 `close > ma10`、`ma5 > ma10`。
- 股票代码（`symbol` / `code` 字段）统一按**六位数字**规范化检索：输入 `000001` 或 `000001.SZ` / `.SH` / `.BJ` 均命中同一只股票，带后缀与不带后缀不得漏搜；查询时用 `SUBSTR(字段,1,6)` 比对。
- 逻辑只支持扁平 `AND` / `OR`（0–20 条条件；`filters=[]` 表示仅按数据源与锚点日筛选；不支持混合括号嵌套）。
- 排序最多 2 项，之后固定追加 `symbol ASC` 保证稳定。
- `limit` 默认 5000、上限 5000，覆盖单日全市场（约 3400 只）匹配结果，**不把条件选股股池截断在 50/200 只**；仅当用户明确要求「前 N 只」时才写 `limit=N`（1–5000）。

### 3.1 比较关系分类与防误写规则（AI 必读）

自然语言里的条件按**关系结构**分三类，AI 必须先判类别再选字段，不得把「数据间关系」降维成随便一个白名单字段配常数：

| 类别 | 结构 | 本规范涉及条件 | 禁止的误写 |
|---|---|---|---|
| ① 字段 vs 常量 | `{field, op, 标量}` | `近1年有涨停`、`70%筹码集中度<20%`、`90%筹码集中度<20%`、`获利盘>20%`、`自由流通市值<200亿`、`换手率分位数>50%`（均为已物化的派生/窗口字段与常数比较） | 用同名近似白名单字段顶替：`limitup_view` 当日快照顶替「近1年」、`fhsl<20` 顶替 `c70/c90<20%`、`amount<200` 顶替市值、`fhsl>50` 顶替分位 |
| ② 字段 vs 字段 | `{field, op, field2}`（同日同复权） | `C>MA10`、`MA5>MA10` | 把右侧均线名当成常数：`close>10`、`ma5>10`；或跨复权/跨日比较 |
| ③ 单日快照 vs 滚动窗口 | 窗口聚合后再与常量比 | `近1年有涨停`（365 自然日 `is_limitup` 计数 >0），不是「当日涨停」 | `source='limitup_view'`（仅锚点日有涨停的股票） |

- 单位不混用：`c70`、`c90`、`fhsl_pct`、`profit_pct` 为 `%`（0–100，不是 0–1 小数）；`free_float_mv` 为**亿元**（不是元）；`limup_<k>` / `lhb_<k>` 为**次数**（整数，非布尔）；`close`/`ma5`/`ma10` 为**后复权价**。
- 窗口次数查询用 `limup_<k>` / `lhb_<k>`（`k` 取 `m1/m3/m6/y1/y2/y3`），例如「近3月涨停≥2次」→ `limup_m3 >= 2`，「近2年上过龙虎榜」→ `lhb_y2 > 0`；不得用 `limitup_view` 当日快照或 `lhb_view` 单日记录替代滚动窗口。
- 当日榜单查询用 `source='limitup_view'` / `source='lhb_view'` 配 `filters=[]`：两类视图已内置锚点日与榜单条件（涨停 `is_limitup IS TRUE`、龙虎 `day=锚点`），不得凭空生成 `is_limitup` 或自造涨跌幅阈值；与滚动窗口查询严格区分。
- 派生字段为 `NULL` 时该条件视为不满足，不得用 0 填充或臆造数值。

## 4. AI 输出 JSON schema

只输出下列对象，不要输出 `sql` 或 Markdown 代码块外的文字：

```json
{
  "source": "daily_bw_view",
  "logic": "AND",
  "filters": [
    {"field": "fhsl", "op": ">=", "value": 5.0},
    {"field": "max20_gt50", "op": "IS TRUE"}
  ],
  "order_by": [{"field": "fhsl", "direction": "DESC"}],
  "limit": 5000,
  "explain": "当日自由换手率≥5% 且命中20日强势信号"
}
```

自然语言映射示例：
- “换手率大于 10” → `fhsl > 10`
- “强势股” → `max20_gt50 IS TRUE`
- “贵州开头的股票” → `name LIKE '贵州%'`
- “今天上了龙虎榜且涨幅超 5%” → `source='lhb_view'`, `chg > 5`
- “今日涨停” / “当日涨停” → `{"source":"limitup_view","filters":[],"limit":5000}`
- “今日龙虎榜” / “当日龙虎榜” → `{"source":"lhb_view","filters":[],"limit":5000}`
- “90%筹码集中度<20%” / “筹码集中c90<20%” → `{"source":"daily_bw_view","filters":[{"field":"c90","op":"<","value":20}]}`
- “获利盘大于20%” / “获利盘>20%” → `{"source":"daily_bw_view","filters":[{"field":"profit_pct","op":">","value":20}]}`
- “前三日涨幅大于25%” / “前3日涨幅>25%” → `{"source":"daily_bw_view","filters":[{"field":"ret3","op":">","value":25}]}`（按后复权 `close[t]/close[t-3]-1` ×100，百分点，不是近3日每日涨幅之和）
- “自由换手率分位数大于60%，自由换手率大于2%，C大于ma5” → `fhsl_pct > 60`、`fhsl > 2`、`close > ma5`（字段间比较）
- “今日涨停且90%筹码集中度<20%” → `{"source":"limitup_view","filters":[{"field":"c90","op":"<","value":20}]}`
- “昨日涨停” → `source='limitup_view'`（锚点仍由模拟交易日决定）

### 4.2 六条核心条件的逐项规范（AI 编译基准）

以下六条来自 `gene_analysis_2.py` 的候选条件定义（与 `gene_analysis/report.html` 第四节、`gene_analysis/bases.parquet` 同名同口径），
是「股票池条件选股」自然语言识别的**唯一权威映射**。AI 遇到任一条或六条组合时，必须逐项对应，不得改写字段、单位、阈值或时间窗口。

| # | 自然语言表述（含常见变体） | 指标含义与口径 | 比较关系与阈值 | 时间窗口 | 规范筛选条件 | 当前引擎状态 |
|---|---|---|---|---|---|---|
| 1 | `近1年有涨停`（近一年有过涨停 / 一年内有涨停 / 过去365天出现过涨停） | `limup_y1`：锚点日及之前 365 个自然日内 `limitup_days.is_limitup IS TRUE` 的**交易日数**（次，整数）；涨停 = 未复权收盘价 `c >= round(prev_c*1.098,2)-0.01` 且 `vol>0`（主板统一 10%，ST 历史状态不可得亦按 10%） | 滚动窗口计数（字段）vs 常量 `0`，`>`（等价 `>= 1`）；不是「当日涨停」 | **365 自然日含锚点日** `[dt-364, dt]`，对应 `app._LIMITUP_WINDOWS` 的 `1y=365`；不是 250 交易日 | `{"field":"limup_y1","op":">","value":0}` | 已支持（v1.3，`limup_y1` 已物化） |
| 2 | `70%筹码集中度<20%`（筹码集中c70<20% / 70%筹码集中度小于20%） | `c70`：当日筹码分布 70% 筹码价格区间 `[q70lo, q70hi]` 的相对集中度 `c70=(q70hi-q70lo)/((q70hi+q70lo) or 1)*100`（单位 `%`，越小越集中；`computeChips` 600 档三角分布衰减逐日递推至锚点日）；**不是获利盘比例、不是自由换手率、不是 0–1 小数** | 派生指标（字段）vs 常量 `20.0`（`%`），`<`（严格小于，不含 20） | 锚点日 `dt` 当日筹码快照（递推历史只用于算当日分布） | `{"field":"c70","op":"<","value":20.0}` | 已支持（v1.3，`c70` 已物化） |
| 3 | `自由流通市值<200亿`（自由流通市值小于200亿元 / 自由流通市值低于200亿） | `free_float_mv=round(free_shares * ua.c / 1e8, 2)`（单位**亿元**）；`free_shares`=`stocks.free_shares` 自由流通股本，`ua.c`=锚点日**未复权**收盘价；与 `app.py::api_stock` 同源；**不是总市值、不是流通市值、不是成交额 `amount`** | 派生指标（字段）vs 常量 `200.0`（亿元），`<`（严格小于，不含 200 亿） | 锚点日 `dt` 当日截面（未复权收盘价） | `{"field":"free_float_mv","op":"<","value":200.0}` | 已支持（v1.3，`free_float_mv` 已物化） |
| 4 | `换手率分位数>50%`（换手率分位>50% / 自由换手率处于全市场前50%） | `fhsl_pct=round(100*(1-(rank_n-1)/rank_total), 2)`（单位 `%`，0–100，越大换手越高）；`rank_n`/`rank_total` 基于**5 日均自由换手率 `fhsl_ma5`** 的当日全市场降序 `rank()` 名次与有效样本数，与 `web/detail.html::rankVal` 同口径；**不是单日 `fhsl` 绝对值，也不是名次本身** | 派生指标（字段）vs 常量 `50.0`（`%`），`>`（严格大于，不含 50；等价 `rank_n <= ceil(rank_total/2)`，即前 50%） | 锚点日 `dt` 截面；排名基于最近 **5 个交易日**的均值 `fhsl_ma5` | `{"field":"fhsl_pct","op":">","value":50.0}` | 已支持（v1.3，`fhsl_pct` 已物化） |
| 5 | `C>MA10`（收盘价大于10日均线 / 股价站上MA10） | `C`=`daily_bw_view.close`（锚点日后复权收盘价）；`MA10`=`ma10`（同复权收盘价含当日最近 10 个交易日简单均值） | **字段 vs 字段**：`close > ma10`（左值字段、右值字段，同日同复权）；**不是 `close>10`** | 锚点日 `dt` 收盘价 vs 含当日的最近 10 个交易日均线 | `{"field":"close","op":">","field2":"ma10"}` | 已支持（v1.3，`field2` 字段间比较） |
| 6 | `MA5>MA10`（5日均线大于10日均线 / 5日线在10日线上方） | `ma5`=后复权收盘价含当日最近 5 个交易日简单均值；`ma10`=同复权最近 10 个交易日简单均值 | **字段 vs 字段**：`ma5 > ma10`（同日同复权）；**不是 `ma5>10`，也不是倍数关系** | 锚点日 `dt` 当日两条均线（5 日 / 10 日） | `{"field":"ma5","op":">","field2":"ma10"}` | 已支持（v1.3，`field2` 字段间比较） |
| 7 | `90%筹码集中度<20%`（筹码集中c90<20% / 90%筹码集中度小于20%） | `c90`：与 `c70` 同一 600 档筹码分布（`computeChips` 复刻）的 90% 筹码价格区间 `[q5, q95]` 相对集中度 `c90=(q90hi-q90lo)/((q90hi+q90lo) or 1)*100`（单位 `%`，越小越集中）；与 `gene_analysis_1.py::computeChips` 的 c90 逐日等价（55,733 行 oracle 最大误差 0.0）；**不是 `c70`、不是获利盘、不是 0–1 小数** | 派生指标（字段）vs 常量 `20.0`（`%`），`<`（严格小于，不含 20） | 锚点日 `dt` 当日筹码快照 | `{"field":"c90","op":"<","value":20.0}` | 已支持（v1.5，`c90` 已物化并纳入三视图白名单） |
| 8（v1.6 扩展） | `获利盘>20%`（获利盘大于20% / 获利比例>20% / 获利筹码占比大于20%） | `profit_pct`：与 `c70`/`c90` 同一 600 档筹码分布中价格 ≤ 锚点日后复权 `close` 的筹码占比 ×100（单位 `%`，0–100）；与 `gene_analysis_1.py::computeChips` 的 `profit`（0–1 小数）×100 逐日等价（55,733 行 oracle 最大误差 0.0）；**不是 `c70`/`c90`/`fhsl_pct`，不是 0–1 小数** | 派生指标（字段）vs 常量 `20.0`（`%`），`>`（严格大于，不含 20） | 锚点日 `dt` 当日筹码快照 | `{"field":"profit_pct","op":">","value":20.0}` | 已支持（v1.6，`profit_pct` 已物化并纳入三视图白名单） |
| 9（v1.9 扩展） | `前三日涨幅>25%`（前3日涨幅大于25% / 近3日涨幅>25%） | `ret3`：基准价 = `daily_bw_view.close[t-3]`（后复权，同 `symbol` 分区内严格早于锚点日的第 3 个交易日收盘价）；公式 `(close[t]/close[t-3]-1)*100`（百分点，非 0–1 小数、非三日涨幅简单相加）；不足 3 个历史交易日为 `NULL` | 派生指标（只读相关子查询白名单字段）vs 常量 `25.0`（百分点），`>`（严格大于，不含 25） | 窗口 = 最近 3 个已完成交易日（`t-2`、`t-1`、`t`），以 `t-3` 收盘价为基准价 | `{"field":"ret3","op":">","value":25}` | 已支持（v1.9，`RET3_EXPR` 纳入三视图白名单，不物化、不改基线） |

**组合规则（六条同时出现时）**：
1. 六条均为**同一锚点交易日 `dt` 的横截面条件**，按 `symbol` 对齐，统一以 `source="daily_bw_view"` 为语义基表；`limup_y1`/`c70`/`free_float_mv`/`fhsl_pct` 是挂在同一 `(symbol, dt)` 上的滚动/派生指标，不得切换到 `limitup_view` 单日快照表达「近1年」。
2. 逻辑关系为 `logic="AND"`，六条**全部同时满足**，不做 `OR`、不做跨日错位、不做嵌套括号；每条条件都以 `dt` 为终点。
3. 运算符严格沿用原文：`<20%`、`<200亿`、`>50%` 均不含边界；`>0` 为至少 1 次涨停。
4. `field2` 表示「字段 vs 字段」的右侧同视图字段，`filter_engine.py` v1.3 已实现该语法；v1.4 进一步将 12 个窗口计数字段（`limup_*` / `lhb_*`）全部物化入白名单；AI 仍须输出忠实于语义的规范条件，**不得替换成近似字段或把右侧均线改成常数**；后端校验不通过时按 `FilterError` 明确报错，而不是静默执行错误条件。
5. 任一字段为 `NULL` 时该条件不满足；`AND` 下该股票不进池，不得填 0 兜底。

**按六条生成的筛选条件示例（规范 JSON，六条一一对应）**：

```json
{
  "source": "daily_bw_view",
  "logic": "AND",
  "filters": [
    {"field": "limup_y1", "op": ">", "value": 0},
    {"field": "c70", "op": "<", "value": 20.0},
    {"field": "free_float_mv", "op": "<", "value": 200.0},
    {"field": "fhsl_pct", "op": ">", "value": 50.0},
    {"field": "close", "op": ">", "field2": "ma10"},
    {"field": "ma5", "op": ">", "field2": "ma10"}
  ],
  "order_by": [{"field": "fhsl", "direction": "DESC"}],
  "limit": 5000,
  "explain": "近1年至少1次涨停且当日70%筹码集中度<20%、自由流通市值<200亿、5日均自由换手率分位>50%、收盘价>MA10、MA5>MA10（锚点日同日 AND）"
}
```

对应的等价语义表达式（仅用于人工核对，**AI 不得输出 SQL**）：

```
limup_y1 > 0 AND c70 < 20.0 AND free_float_mv < 200.0
AND fhsl_pct > 50.0 AND close > ma10 AND ma5 > ma10   -- 全部按同一锚点日 dt
```

**多条条件组合示例（v1.6，12 条同日 AND，全部在 `daily_bw_view` 白名单内）**：
“70%筹码集中度小于20%，90%筹码集中度小于30%，自由流通市值小于150亿，获利盘大于20%，自由换手率分位数大于60%，自由换手率大于2%，C大于ma5，C大于ma10，ma5大于ma10，ma5大于ma20，近两年涨停次数大于等于3次。近三年龙虎榜次数>0”
→ `c70 < 20`、`c90 < 30`、`free_float_mv < 150`、`profit_pct > 20`、`fhsl_pct > 60`、`fhsl > 2`、`close > ma5`、`close > ma10`、`ma5 > ma10`、`ma5 > ma20`、`limup_y2 >= 3`、`lhb_y3 > 0`；不得漏条、不得替换近似字段。

## 5. 接口与结果接入

- `POST /api/sim/filter/plan`：`{query, dt}` → `{ok, plan, explain}`，AI 未配置返回 `503 AI_NOT_CONFIGURED` 并列出缺失配置键名。
- `POST /api/sim/filter/run`：`{plan, dt}` → `{ok, list, count, explain}`；服务端二次校验后执行只读查询。
- `GET /api/watchlist/pool?dt=&symbols=`：只读自选股池，不改 `/api/sim/pool` 与档案状态。
- 结果字段 `{symbol, name, fhsl}`，直接复用 `detail.html::renderPool` 注入路径；下一交易日会按保存的计划重新执行查询。
- 保存条件（第62轮）：点击「保存条件」**必须输入名称**（为空则提示「请输入条件名称后再保存」且不写入），沿用 `GSavedFilters` 的 `gfx_saved_filters_v1` localStorage 持久化；「已保存条件」与「股票池」统一只展示名称，不展示原始条件表达式、`explain` 或编号；「已保存条件」内联改名后两处及池标题同步更新并持久化。

## 6. AI 接入待填阻塞项（必须填写真实值）

项目内**没有已有 AI 接入**。以下环境变量为唯一配置入口，代码不提供默认地址、模型或密钥：

| 配置键 | 含义 |
|---|---|
| `GFX_AI_ENDPOINT` | OpenAI 兼容 `chat/completions` 完整 URL |
| `GFX_AI_MODEL` | 实际使用的模型名 |
| `GFX_AI_API_KEY` | Bearer 鉴权密钥 |

任一缺失时条件选股按钮仍可点开搜索框，但确定后会显示明确阻塞提示，不会伪造筛选结果。
配置完成后需复核模型是否稳定输出第 4 节 JSON；若模型输出越界字段，后端按第 3 节规则拒绝。

## 7. 主升浪共性池条件 → 条件选股映射

来源：`gene_analysis/results.json` 的「最大共性池」（阈值 ≥60%，共 25 条，见 `gene_analysis/report.html` 第四节）。
对照对象：本文件第 2 节视图字段 + 第 3 节运算符白名单（`filter_engine.py::SOURCE_FIELDS` / `OP_TYPES`）。
其中第 4.2 节六条核心条件的逐项语义以第 4.2 节为准，本节给出其归入的缺口类别与补齐路径。

**结论（v1.6）：25 条共性池条件全部已可直接生成可执行筛选条件（25/25，含第 4.2 节全部核心条件）**；另新增 90% 筹码集中度 `c90`、获利盘比例 `profit_pct` 与「今日涨停 / 今日龙虎榜」直达查询。
补齐路径：① 引擎支持 `{field, op, field2}` 字段间比较；② `limup_m1/m3/m6/y1/y2/y3`、`lhb_m1/m3/m6/y1/y2/y3`、`c70`/`c90`/`free_float_mv`/`fhsl_pct` 共 16 列全市场全日物化入 `daily_bw_view`；③ `limit` 默认 5000，不再截断股票池；④ `filters=[]` 支持仅按数据源与锚点日筛选。
AI 仍须严格使用白名单字段与运算符，不得臆造字段、外推 2020-01 之前的龙虎榜历史或以近似字段替代。

### 7.1 已支持（可直接执行）

- §7.2 的 7 条 `C>MA5…MA250`、§7.3 的 4 条 `MA5>MA10/MA20/MA60`、`MA10>MA20`、§7.4 的 3 条 `c70<15%/20%/25%`、§7.5 的 3 条 `自由流通市值<50/100/200亿`、§7.6 的 1 条 `换手率分位>50%`、§7.7 的 5 条 `近3月/6月/1年/2年/3年有涨停`、§7.8 的 2 条 `近2年/3年有龙虎榜`；共 25 条。

### 7.2 K线价格与均线关系（7 条 · 字段 vs 字段）

条件：`C>MA5`、`C>MA10`、`C>MA20`、`C>MA30`、`C>MA60`、`C>MA120`、`C>MA250`

- 底层表达：`close > maN`（后复权价，两个字段比较）。
- 已支持（v1.3）：`{"field":"close","op":">","field2":"maN"}`；`filter_engine.py::validate_plan` 校验 `field2` 同 source 同类型，`build_query` 重建为 `b.close > b.maN`，不拼接常量。

### 7.3 均线与均线关系（4 条 · 字段 vs 字段）

条件：`MA5>MA10`、`MA5>MA20`、`MA5>MA60`、`MA10>MA20`

- 底层表达：`maX > maY`（后复权价，字段间比较）。
- 已支持（v1.3）：同 7.2，`{"field":"maX","op":">","field2":"maY"}`。

### 7.4 当日筹码集中度（3 条 · 已支持 v1.3 / c90 已支持 v1.5）

条件：`筹码集中c70<15%`、`筹码集中c70<20%`、`筹码集中c70<25%`；扩展：`90%筹码集中度<20%`（`c90`）。

- 底层表达：`c70 < 15` / `< 20` / `< 25`（`c70` 单位 `%`，表达式本身是「字段 vs 常量」）；`c90 < 20` 同理（90% 筹码区间 `[q5, q95]` 相对集中度）。
- 已支持（v1.3）：`filter_fields.py::compute_c70` 将 `computeChips` 600 档三角分布衰减逐日递推至全市场全日截面并落盘 `c70`（与 `gene_analysis/bases.parquet` 验证最大误差 0.0）。
- 已支持（v1.5）：`filter_fields.py::compute_concentrations` 在同一筹码递推中同时输出 `c90`（P95-P5 / P95+P5），与 `gene_analysis_1.py::computeChips` 的 c90 逐日等价（55,733 行 oracle 最大误差 0.0）；`filter_engine.py` 三张视图白名单均纳入 `c90`。
- 已支持（v1.6）：`filter_fields.py::compute_chip_metrics` 在同一 600 档筹码递推中同时输出 `profit_pct`（当日 `close` 以下筹码占比 ×100），与 `gene_analysis_1.py::computeChips` 的 `profit` ×100 逐日等价（55,733 行 oracle 最大误差 0.0）；三张视图白名单均纳入 `profit_pct`。

### 7.5 自由流通市值（3 条 · 字段缺失）

条件：`自由流通市值<50亿`、`自由流通市值<100亿`、`自由流通市值<200亿`

- 底层表达：`free_float_mv < 50` / `< 100` / `< 200`（字段 vs 常量，常数单位**亿元**）。
- 已支持（v1.3）：`filter_fields.py` 预计算 `free_float_mv = round(stocks.free_shares × ua.c / 1e8, 2)` 落盘，与 `app.py::api_stock` 同口径。

### 7.6 自由换手率分位数（1 条 · 字段缺失 / 比值）

条件：`换手率分位>50%`

- 底层表达：`fhsl_pct > 50`（`fhsl_pct` 单位 `%`），其中 `fhsl_pct = round(100*(1-(rank_n-1)/rank_total), 2)`，`rank_n`/`rank_total` 基于 **5 日均自由换手率 `fhsl_ma5`** 的全市场排名。
- 已支持（v1.3）：`filter_fields.py` 预计算 `fhsl_pct = round(100*(1-(rank_n-1)/rank_total), 2)` 落盘。
  注意：`fhsl`（自由换手率绝对值 `%`）语义不同（绝对量 vs 5 日均换手率全市场分位），不能互相替代。

### 7.7 涨停滚动窗口（5 条 · 已支持 v1.4）

条件：`近3月有涨停`、`近6月有涨停`、`近1年有涨停`、`近2年有涨停`、`近3年有涨停`

- 底层表达：`limup_{m3|m6|y1|y2|y3} > 0`（`近1年有涨停` 即 `limup_y1 > 0`）；如需「近N月/年涨停≥K次」直接改常数为 `K`。
- 已支持（v1.4）：`filter_fields.py` 将 6 个窗口的涨停交易日数全部物化为 `limup_m1/m3/m6/y1/y2/y3`（自然日含当日 `[dt-(n-1), dt]`，天数 30/90/180/365/730/1095，涨停 = 未复权价 `c >= round(prev_c*1.098,2)-0.01` 且 `vol>0`），与右侧栏「涨停基因」`app._limitup_counts` 逐值一致。

### 7.8 龙虎滚动窗口（2 条 · 已支持 v1.4）

条件：`近2年有龙虎榜`、`近3年有龙虎榜`

- 底层表达：`lhb_{y2|y3} > 0`；如需「近N月/年上榜≥K次」直接改常数为 `K`。
- 已支持（v1.4）：`filter_fields.py` 将 6 个窗口的上榜日数全部物化为 `lhb_m1/m3/m6/y1/y2/y3`（6 位 `code` 匹配 `lhb.parquet` 去重上榜日，同日多原因计 1 次；自然日含当日，天数 30/90/180/365/730/1095），与右侧栏「龙虎基因」`web/detail.html::countByWindows` 逐值一致。龙虎榜数据仅 **2020-01 至今**，更早日期计数恒为 0，不外推、不伪造历史。

> 说明：以上 12 个窗口计数字段在 `daily_bw.parquet` 与 `build_data.py` 全量构建中同源生成，且与 `gene_analysis/bases.parquet` 逐行对照最大误差 0.0。

## 8. 版本

v1 对应 `filter_engine.py`、`app.py` 第 40+ 轮；规则缺口见第 2 节口径提醒与第 3 节扁平逻辑限制。
v1.1 新增第 7 节「主升浪共性池条件映射」，逐条对照 `gene_analysis/results.json` 共性池（阈值 60%）。
v1.2 新增第 3.1 节「比较关系分类与防误写规则」与第 4.2 节「六条核心条件的逐项规范」，逐项明确 `近1年有涨停`、`70%筹码集中度<20%`、`自由流通市值<200亿`、`换手率分位数>50%`、`C>MA10`、`MA5>MA10` 的自然语言表述、指标含义、比较关系、阈值、时间窗口与 AND 组合规则；同步校准第 2/7 节中 `fhsl_ma5` 排名、亿元/% 单位、365 自然日与 1.098 涨停口径。
v1.3 按用户拍板方案 A 落地后端：`filter_fields.py` 将 `limup_y1`/`free_float_mv`/`fhsl_pct`/`c70` 全市场全日物化进 `daily_bw.parquet`（`build_data.py` 全量构建同步调用），`filter_engine.py` 白名单纳入四列并实现 `{field, op, field2}` 字段间比较；第 4.2 节六条组合筛选条件已可由 AI 准确生成并由 `/api/sim/filter/run` 直接执行；同步更新第 2/3/7 节支持状态。
v1.4 §5 补充「保存条件名称必填、两处统一仅展示名称、改名同步持久化」的前端展示约定（筛选口径与数据不变）。
v1.4 补齐右侧栏「涨停基因 / 龙虎基因」全部 6 窗口 × 2 类次数：`filter_fields.py` 物化 `limup_m1/m3/m6/y1/y2/y3` 与 `lhb_m1/m3/m6/y1/y2/y3`（`daily_bw.parquet` 27→38 列，行数 7,769,843 不变），`filter_engine.py` 三张视图白名单同步扩展；25/25 共性池条件全部支持。同步解除条件选股股票池 50/200 只截断：`MAX_LIMIT`/`DEFAULT_LIMIT` 提升至 5000，默认返回全部匹配股票（仅用户明确要求前 N 只时才写较小 `limit`）。
v1.6 物化获利盘比例 `profit_pct`（`compute_chip_metrics` 与 `c70`/`c90` 同一 600 档筹码递推，55,733 行 oracle 对照 `bases.profit*100` 最大误差 0.0；`daily_bw.parquet` 39→40 列、行数 7,769,843 不变），`filter_engine.py` 三视图白名单加入 `profit_pct`；`ai_plan` 系统提示词明确「获利盘 / C / 自由换手率 / 换手率分位数 / 自由流通市值 / 近两年涨停次数 / 近三年龙虎榜次数」等别名与 12 条并列 AND 映射，修复含「获利盘大于20%」的多条件自然语言选股失败。
v1.5 物化 90% 筹码集中度 `c90`（`compute_concentrations` 与 `c70` 同一筹码递推，55,733 行 oracle 最大误差 0.0；`daily_bw.parquet` 38→39 列、行数 7,769,843 不变），`filter_engine.py` 三视图白名单加入 `c90`；`validate_plan` 允许 `filters=[]`、`build_query` 跳过空条件，支持「今日涨停」→ `limitup_view`、「今日龙虎榜」→ `lhb_view` 直达查询及与 `c90` 等条件的组合；`ai_plan` 系统提示词明确上述自然语言映射。前端五页 `/settings.js?v=62` 破缓存 + `app.py` 对 HTML/JS 设 `Cache-Control: no-store`，修复旧脚本缓存导致的「已保存条件：undefined」。
v1.7 已保存条件增加「AI 分析后的具体数据库查询公式」的持久化与编辑回填（不改变任何筛选口径）：`filter_engine.py::render_formula` 由 `build_query` 白名单参数化只读 SELECT 内联字面量生成实际执行的查询公式；`/api/sim/filter/plan`、`/api/sim/filter/run` 同步返回 `formula`，新增 `/api/sim/filter/formula` 从已保存计划渲染（不调 AI）；`GSavedFilters` 在 `gfx_saved_filters_v1` 新增 `formula` 字段与 `ensureFormula()`（未持久化时按原锚点日渲染，计划缺失才复用 `/api/sim/filter/plan` AI 链路，绝不替换近似字段）。展台与模拟器两页四处 `.sf-chip` 的 ✎ 打开条件选股框，公式只读回填到条件选股文本框、名称回填到保存名称框并可编辑，保存改名走 `GSavedFilters.rename()` 更新原条目，不新增重复项、原公式不变；非编辑态仍只显示保存名称。
v1.8 公式可编辑并随保存更新 + 双入口执行：四处 ✎ 回填的公式取消只读；保存时先 `POST /api/sim/filter/formula/run` `{formula, dryRun:true}` 反解析校验，再由 `GSavedFilters.patch()` 同步写入 `formula` 与规范化 `plan`，`GSavedFilters.rename()` 更新名称（不新增重复项，两处 chip 仍只显示名称）。`filter_engine.py::parse_formula()` 仅接受三数据源白名单可读 SELECT，按 `_split_sql_logic()`/`_parse_sql_cond()` 反解析 AND/OR、比较/IN/LIKE/BETWEEN/IS TRUE、字段2、SUBSTR/CAST、ORDER BY、LIMIT(1–5000)，并逐字符比对 `_norm_sql(render_formula(plan, ""))` 保证与执行口径完全一致；任何注入、越界字段或篡改结构返回 422。新增 `POST /api/sim/filter/formula/run`（`dryRun` 仅解析，否则直达 `build_query`+`rows()`，全程不调用 AI 语义分析）。两页「确定」改名「AI选股」，其右侧新增「公式选股」按钮直接按公式筛选。
