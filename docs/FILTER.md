# filter — 条件选股规范（v1）

## 1. 目的与边界

把自然语言条件翻译成**结构化筛选计划**，再由后端白名单重建为**参数化只读 SELECT**，结果接入模拟交易股票池。

- AI 只输出 JSON 计划，**不得输出 SQL**；字段名、运算符、排序字段全部由 `filter_engine.py` 白名单重建。
- 仅查询项目已有 Parquet 视图；禁止 `INSERT/UPDATE/DELETE/DROP/CREATE/ALTER/COPY/ATTACH/PRAGMA/SET` 及多语句。
- 查询强制带锚点交易日与 `LIMIT`；值一律参数绑定，不允许字符串拼接到 SQL。
- 未配置 AI 时返回明确阻塞，不生成默认条件、不返回空池伪装成功。

## 2. 数据源与字段

视图与口径沿用 `app.py::con()` 和 `sim_trade.py::filter_pool()`，不改动任何数据构建逻辑。

| source | 数据视图 | 锚点条件 | 可用字段（节选） |
|---|---|---|---|
| `daily_bw_view` | `data/daily_bw.parquet` | `dt=模拟交易日` | `symbol`, `name`, `list_date`, `is_st`, `is_delisted`, `open/high/low/close/volume/amount`, `fhsl`, `fhsl_ma5`, `rank_n`, `rank_total`, `ma5…ma250`, `max20_gt50`, `cover`, `zone`, `pos` |
| `lhb_view` | `data/lhb.parquet` | `day=模拟交易日` | `symbol`, `code`, `name`, `chg`, `net`, `buy`, `sell`, `turn`, `reason`, `span`, `fhsl` |
| `limitup_view` | `data/limitup_days.parquet` | `dt=模拟交易日 AND is_limitup IS TRUE` | `symbol`, `name`, `fhsl`, `close`, `amount`, `zone`, `pos`, `ma5…ma250` |

口径提醒：
- `fhsl` 为自由换手率（`volume/free_shares*100`），不是普通换手率。
- `max20_gt50` 是未来 20 交易日最高价相对当日收盘价 >50% 的**前视标记**，仅作研究/训练展示。
- 当日强势原按钮使用 `max20_gt50`，不是 `limitup_days.is_limitup`。
- 龙虎榜游资席位字段（`yz/g/yz_name`）尚未纳入结构化条件白名单，属已知规则缺口。

## 3. 运算符与类型

| 类型 | 允许运算符 |
|---|---|
| 数值 `num` | `=`, `!=`, `>`, `>=`, `<`, `<=`, `BETWEEN`, `IN` |
| 日期 `date` | `=`, `!=`, `>`, `>=`, `<`, `<=`, `BETWEEN`, `IN` |
| 字符串 `str` | `=`, `!=`, `LIKE`, `IN` |
| 布尔 `bool` | `IS TRUE`, `IS FALSE` |

- `LIKE` 只允许**后缀通配**（如 `贵州%`），禁止前导或中间 `%` / `_`。
- 股票代码（`symbol` / `code` 字段）统一按**六位数字**规范化检索：输入 `000001` 或 `000001.SZ` / `.SH` / `.BJ` 均命中同一只股票，带后缀与不带后缀不得漏搜；查询时用 `SUBSTR(字段,1,6)` 比对。
- 逻辑只支持扁平 `AND` / `OR`（最多 20 条条件；不支持混合括号嵌套）。
- 排序最多 2 项，之后固定追加 `symbol ASC` 保证稳定。
- `limit` 默认 50，上限 200。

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
  "limit": 50,
  "explain": "当日自由换手率≥5% 且命中20日强势信号"
}
```

自然语言映射示例：
- “换手率大于 10” → `fhsl > 10`
- “强势股” → `max20_gt50 IS TRUE`
- “贵州开头的股票” → `name LIKE '贵州%'`
- “今天上了龙虎榜且涨幅超 5%” → `source='lhb_view'`, `chg > 5`
- “昨日涨停” → `source='limitup_view'`（锚点仍由模拟交易日决定）

## 5. 接口与结果接入

- `POST /api/sim/filter/plan`：`{query, dt}` → `{ok, plan, explain}`，AI 未配置返回 `503 AI_NOT_CONFIGURED` 并列出缺失配置键名。
- `POST /api/sim/filter/run`：`{plan, dt}` → `{ok, list, count, explain}`；服务端二次校验后执行只读查询。
- `GET /api/watchlist/pool?dt=&symbols=`：只读自选股池，不改 `/api/sim/pool` 与档案状态。
- 结果字段 `{symbol, name, fhsl}`，直接复用 `detail.html::renderPool` 注入路径；下一交易日会按保存的计划重新执行查询。

## 6. AI 接入待填阻塞项（必须填写真实值）

项目内**没有已有 AI 接入**。以下环境变量为唯一配置入口，代码不提供默认地址、模型或密钥：

| 配置键 | 含义 |
|---|---|
| `GFX_AI_ENDPOINT` | OpenAI 兼容 `chat/completions` 完整 URL |
| `GFX_AI_MODEL` | 实际使用的模型名 |
| `GFX_AI_API_KEY` | Bearer 鉴权密钥 |

任一缺失时条件选股按钮仍可点开搜索框，但确定后会显示明确阻塞提示，不会伪造筛选结果。
配置完成后需复核模型是否稳定输出第 4 节 JSON；若模型输出越界字段，后端按第 3 节规则拒绝。

## 7. 版本

v1 对应 `filter_engine.py`、`app.py` 第 40+ 轮；规则缺口见第 2 节口径提醒与第 3 节扁平逻辑限制。
