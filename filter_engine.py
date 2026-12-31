# -*- coding: utf-8 -*-
"""条件选股：自然语言 → 结构化筛选计划 → 只读 DuckDB 查询。

安全边界：AI 只能输出结构化 JSON 计划；字段、运算符、排序字段全部由本模块
白名单重建为参数化 SELECT。禁止 AI 直接输出 SQL，禁止任何写操作。
AI 接口地址 / 模型 / 鉴权均为待填项，未配置时不生成默认条件、不伪装成功。
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

PROJ = Path(__file__).resolve().parent
FILTER_DOC = PROJ / "docs" / "FILTER.md"

# 待填阻塞项：只定义配置键，不提供任何默认地址、模型名或密钥。
AI_ENV_ENDPOINT = "GFX_AI_ENDPOINT"   # 完整 OpenAI 兼容 chat/completions URL
AI_ENV_MODEL = "GFX_AI_MODEL"         # 实际模型名
AI_ENV_KEY = "GFX_AI_API_KEY"         # Bearer 鉴权 Key
AI_ENV_KEYS = (AI_ENV_ENDPOINT, AI_ENV_MODEL, AI_ENV_KEY)
CONFIG_FIELDS = ("baseUrl", "apiKey", "model")
_RUNTIME_AI_CONFIG: dict[str, str] = {}
MAX_AI_RESPONSE_BYTES = 1_000_000


class FilterError(ValueError):
    """筛选计划非法（字段/运算符/类型/值越界）。"""


class FilterBlocked(Exception):
    """AI 未配置或不可用；前端必须显式提示，不得降级为假结果。"""

    def __init__(self, code: str, message: str, missing: list[str] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.missing = missing or []


# 涨停/龙虎 6 窗口滚动次数（自然日含当日 30/90/180/365/730/1095，与右侧栏同源）
GENE_WINDOWS = ("m1", "m3", "m6", "y1", "y2", "y3")
# 第75轮：前3日涨幅（非物化，按锚点日与同系列三个交易日前收盘价的只读相关子查询计算）。
# 基准价 = daily_bw_view.close[t-3]（后复权，symbol 分区内严格早于锚点日的第 3 个交易日），
# 窗口 = 最近 3 个已完成交易日（不含 t-3 之前的行情），公式 = (close[t] / close[t-3] - 1) * 100（百分点）。
# 不足 3 个历史交易日时子查询返回 NULL，该条件不满足；不臆造 0、不改写任何 Parquet 基线。
RET3_EXPR = ("(SELECT (b.close / c3.c - 1) * 100 FROM "
             "(SELECT close AS c FROM daily_bw_view WHERE symbol = b.symbol AND dt < b.dt "
             "ORDER BY dt DESC LIMIT 1 OFFSET 2) c3)")

# 第82轮：近 10 个交易日内最长连续涨停天数（连板次数，含锚点日；涨停口径=limitup_view 封板口径）。
# 只读相关子查询，不改写任何 Parquet；取截至锚点日最近 10 个交易日，按连续 hit 段求最大长度。
LU_STREAK10_EXPR = (
    "(SELECT COALESCE(MAX(streak), 0) FROM ("
    "SELECT COUNT(*) AS streak FROM ("
    "SELECT hit, SUM(CASE WHEN hit = 0 THEN 1 ELSE 0 END) OVER (ORDER BY dt) AS grp FROM ("
    "SELECT d2.dt, EXISTS(SELECT 1 FROM limitup_view u2 "
    "WHERE u2.symbol = b.symbol AND u2.dt = d2.dt AND u2.is_limitup IS TRUE) AS hit FROM ("
    "SELECT dt FROM daily_bw_view WHERE symbol = b.symbol AND dt <= b.dt "
    "ORDER BY dt DESC LIMIT 10"
    ") d2"
    ") s2"
    ") g2 WHERE hit GROUP BY grp"
    "))"
)

GENE_FIELDS = {
    f"{prefix}_{k}": (f"b.{prefix}_{k}", "num")
    for prefix in ("limup", "lhb") for k in GENE_WINDOWS
}

# field -> (SQL 表达式, 类型)。表达式由代码写死，不接受计划中的任意文本。
SOURCE_FIELDS = {
    "daily_bw_view": {
        "symbol": ("b.symbol", "str"),
        "name": ("s.name", "str"),
        "list_date": ("s.list_date", "date"),
        "is_st": ("s.is_st", "bool"),
        "is_delisted": ("s.is_delisted", "bool"),
        "open": ("b.open", "num"), "high": ("b.high", "num"),
        "low": ("b.low", "num"), "close": ("b.close", "num"),
        "volume": ("b.volume", "num"), "amount": ("b.amount", "num"),
        "fhsl": ("b.fhsl", "num"), "fhsl_ma5": ("b.fhsl_ma5", "num"),
        "rank_n": ("b.rank_n", "num"), "rank_total": ("b.rank_total", "num"),
        **GENE_FIELDS, "free_float_mv": ("b.free_float_mv", "num"),
        "fhsl_pct": ("b.fhsl_pct", "num"), "c70": ("b.c70", "num"), "c90": ("b.c90", "num"),
        "profit_pct": ("b.profit_pct", "num"), "ret3": (RET3_EXPR, "num"),
        "lu_streak10": (LU_STREAK10_EXPR, "num"),
        "max20_gt50": ("b.max20_gt50", "bool"), "cover": ("b.cover", "bool"),
        "zone": ("b.zone", "num"), "pos": ("b.pos", "num"),
        **{f"ma{n}": (f"b.ma{n}", "num") for n in (5, 10, 20, 30, 60, 120, 250)},
    },
    "lhb_view": {
        "symbol": ("s.symbol", "str"), "code": ("l.code", "str"),
        "name": ("COALESCE(s.name,l.name,'')", "str"),
        "chg": ("l.chg", "num"), "net": ("l.net", "num"),
        "buy": ("l.buy", "num"), "sell": ("l.sell", "num"),
        "turn": ("l.turn", "num"), "reason": ("l.reason", "str"),
        "span": ("l.span", "num"), "fhsl": ("b.fhsl", "num"),
        **GENE_FIELDS, "free_float_mv": ("b.free_float_mv", "num"),
        "fhsl_pct": ("b.fhsl_pct", "num"), "c70": ("b.c70", "num"), "c90": ("b.c90", "num"),
        "profit_pct": ("b.profit_pct", "num"), "ret3": (RET3_EXPR, "num"),
        "lu_streak10": (LU_STREAK10_EXPR, "num"),
    },
    "limitup_view": {
        "symbol": ("u.symbol", "str"), "name": ("s.name", "str"),
        "fhsl": ("b.fhsl", "num"), "close": ("b.close", "num"),
        **GENE_FIELDS, "free_float_mv": ("b.free_float_mv", "num"),
        "fhsl_pct": ("b.fhsl_pct", "num"), "c70": ("b.c70", "num"), "c90": ("b.c90", "num"),
        "profit_pct": ("b.profit_pct", "num"), "ret3": (RET3_EXPR, "num"),
        "lu_streak10": (LU_STREAK10_EXPR, "num"),
        "amount": ("b.amount", "num"), "zone": ("b.zone", "num"),
        "pos": ("b.pos", "num"),
        **{f"ma{n}": (f"b.ma{n}", "num") for n in (5, 10, 20, 30, 60, 120, 250)},
    },
}

OP_TYPES = {
    "=": {"str", "num", "bool", "date"},
    "!=": {"str", "num", "bool", "date"},
    ">": {"num", "date"}, ">=": {"num", "date"},
    "<": {"num", "date"}, "<=": {"num", "date"},
    "BETWEEN": {"num", "date"},
    "IN": {"str", "num", "date"},
    "LIKE": {"str"},
    "IS TRUE": {"bool"}, "IS FALSE": {"bool"},
}

MAX_FILTERS = 20
# 全市场单日约 3400 只：默认上限 5000 覆盖全部匹配结果，不再把条件选股股池截断在 50/200 只。
# 仅当用户明确要求「前 N 只」时，计划才应显式给出更小的 limit。
MAX_LIMIT = 5000
DEFAULT_LIMIT = MAX_LIMIT

# 股票代码六位规范化：带 .SZ/.SH/.BJ 后缀与不带后缀统一成六位数字。
_CODE6_RE = re.compile(r"^(\d{6})(?:\.(?:SZ|SH|BJ))?$", re.I)
_CODE6_LIKE_RE = re.compile(r"^(\d{6})(?:\.(?:SZ|SH|BJ))?(%*)$", re.I)


def _norm_code6(value):
    """把股票代码规范成六位数字；非纯代码（名称/模糊串）返回 None。"""
    m = _CODE6_RE.match(str(value or "").strip().upper())
    return m.group(1) if m else None


def _valid_date(v) -> str:
    s = str(v or "").strip()
    try:
        datetime.strptime(s, "%Y-%m-%d")
    except ValueError as e:
        raise FilterError(f"日期格式非法：{s}（需 YYYY-MM-DD）") from e
    return s


def _check_value(field: str, op: str, typ: str, value):
    if op in ("IS TRUE", "IS FALSE"):
        return None
    if op in ("IN", "BETWEEN"):
        if not isinstance(value, list) or not value:
            raise FilterError(f"{field} 的 {op} 需要非空数组")
        limit = 50 if op == "IN" else 2
        if len(value) > limit or (op == "BETWEEN" and len(value) != 2):
            raise FilterError(f"{field} 的 {op} 数组长度非法")
        return [_scalar(field, typ, v, op) for v in value]
    return _scalar(field, typ, value, op)


def _scalar(field: str, typ: str, value, op: str):
    if typ == "num":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise FilterError(f"{field} 需要数值")
        return float(value)
    if typ == "bool":
        if not isinstance(value, bool):
            raise FilterError(f"{field} 需要布尔值")
        return value
    if typ == "date":
        return _valid_date(value)
    if typ == "str":
        s = str(value)
        if len(s) > 128:
            raise FilterError(f"{field} 字符串过长")
        if op == "LIKE":
            if s.startswith("%") or s.startswith("_") or ("%" in s[:-1]) or ("_" in s[:-1]):
                raise FilterError("LIKE 仅允许后缀通配符（如 贵州%），禁止前导或中间通配符")
        return s
    raise FilterError(f"未知字段类型：{typ}")


def validate_plan(plan, dt: str) -> dict:
    """把 AI 输出或前端结构化计划校验为安全、可复现的规范化计划。"""
    if not isinstance(plan, dict):
        raise FilterError("筛选计划必须是 JSON 对象")
    anchor = _valid_date(dt or plan.get("anchor_date"))
    source = str(plan.get("source") or "daily_bw_view")
    if source not in SOURCE_FIELDS:
        raise FilterError("未知数据源：" + source)
    fields = SOURCE_FIELDS[source]
    logic = str(plan.get("logic") or "AND").upper()
    if logic not in ("AND", "OR"):
        raise FilterError("logic 仅支持 AND / OR")
    raw_filters = plan.get("filters")
    if not isinstance(raw_filters, list) or not (0 <= len(raw_filters) <= MAX_FILTERS):
        raise FilterError(f"filters 需为 0–{MAX_FILTERS} 条条件（0 条表示仅按数据源与锚点日筛选）")
    normalized = []
    for item in raw_filters:
        if not isinstance(item, dict):
            raise FilterError("每条筛选条件必须是对象")
        field = str(item.get("field") or "")
        op = str(item.get("op") or "").upper()
        if field not in fields:
            raise FilterError("不允许的筛选字段：" + field)
        expr, typ = fields[field]
        if op not in OP_TYPES or typ not in OP_TYPES[op]:
            raise FilterError(f"字段 {field} 不支持运算符 {op}")
        # 字段间比较：{field, op, field2}，两侧字段须同类型，且不得再带 value。
        field2 = item.get("field2")
        if field2 is not None:
            field2 = str(field2).strip()
            if field2 not in fields:
                raise FilterError("不允许的比较字段：" + field2)
            expr2, typ2 = fields[field2]
            if op not in ("=", "!=", ">", ">=", "<", "<="):
                raise FilterError(f"字段间比较不支持运算符 {op}")
            if typ2 != typ:
                raise FilterError(f"字段 {field} 与 {field2} 类型不一致，无法比较")
            if item.get("value") is not None:
                raise FilterError(f"字段间比较 {field} {op} {field2} 不得同时提供 value")
            normalized.append({
                "field": field, "expr": expr, "op": op, "type": typ,
                "field2": field2, "expr2": expr2, "value": None, "code6": False,
            })
            continue
        value = _check_value(field, op, typ, item.get("value"))
        # 股票代码字段按六位规范化：带后缀与不带后缀统一检索，不得漏搜。
        code6 = False
        if field in ("symbol", "code") and op in ("=", "!=", "IN", "LIKE"):
            if op == "IN":
                codes = [_norm_code6(v) for v in value]
                if all(c is not None for c in codes):
                    value = codes
                    code6 = True
            elif op == "LIKE":
                m = _CODE6_LIKE_RE.match(str(value).strip().upper())
                if m:
                    value = m.group(1) + m.group(2)
                    code6 = True
            else:
                code = _norm_code6(value)
                if code is not None:
                    value = code
                    code6 = True
        normalized.append({
            "field": field, "expr": expr, "op": op, "type": typ,
            "field2": None, "expr2": None, "value": value, "code6": code6,
        })
    raw_order = plan.get("order_by") or [{"field": "fhsl", "direction": "DESC"}]
    if not isinstance(raw_order, list) or len(raw_order) > 2:
        raise FilterError("order_by 最多 2 项")
    order = []
    for item in raw_order:
        if not isinstance(item, dict):
            raise FilterError("排序项必须是对象")
        field = str(item.get("field") or "")
        direction = str(item.get("direction") or "ASC").upper()
        if field not in fields or direction not in ("ASC", "DESC"):
            raise FilterError("排序字段或方向非法：" + field)
        order.append((fields[field][0], direction))
    limit = plan.get("limit", DEFAULT_LIMIT)
    if isinstance(limit, bool) or not isinstance(limit, int) or not (1 <= limit <= MAX_LIMIT):
        raise FilterError(f"limit 需为 1–{MAX_LIMIT} 的整数")
    explain = str(plan.get("explain") or "")[:300]
    if "sql" in plan:
        raise FilterError("计划不得包含原生 sql 字段；只能提交结构化条件")
    return {"anchor": anchor, "source": source, "logic": logic, "filters": normalized,
            "order": order, "limit": limit, "explain": explain}


def build_query(plan: dict, dt: str = ""):
    """按白名单重建只读 SELECT；返回 (sql, params)。值全部参数绑定。"""
    p = validate_plan(plan, dt)
    anchor = p["anchor"]
    if p["source"] == "daily_bw_view":
        base = "FROM daily_bw_view b LEFT JOIN stocks_view s ON s.symbol=b.symbol"
        symbol_expr, name_expr = "b.symbol", "s.name"
        where, params = ["b.dt=CAST(? AS DATE)"], [anchor]
    elif p["source"] == "lhb_view":
        base = ("FROM lhb_view l LEFT JOIN stocks_view s ON s.symbol LIKE l.code||'.%' "
                "LEFT JOIN daily_bw_view b ON b.symbol=s.symbol AND b.dt=CAST(? AS DATE)")
        symbol_expr, name_expr = "s.symbol", "COALESCE(s.name,l.name,'')"
        where, params = ["l.day=CAST(? AS DATE)", "s.symbol IS NOT NULL"], [anchor, anchor]
    else:
        base = ("FROM limitup_view u LEFT JOIN stocks_view s ON s.symbol=u.symbol "
                "LEFT JOIN daily_bw_view b ON b.symbol=u.symbol AND b.dt=CAST(? AS DATE)")
        symbol_expr, name_expr = "u.symbol", "s.name"
        where, params = ["u.dt=CAST(? AS DATE)", "u.is_limitup IS TRUE"], [anchor, anchor]

    conds = []
    for f in p["filters"]:
        expr, op, val = f["expr"], f["op"], f["value"]
        if f.get("code6"):
            expr = f"SUBSTR({expr},1,6)"
        if f.get("field2"):
            rhs = f["expr2"]
            conds.append(f"{expr} {op} {rhs}")
            continue
        if op in ("IS TRUE", "IS FALSE"):
            conds.append(f"{expr} {op}")
        elif op == "IN":
            conds.append(f"{expr} IN ({','.join('?' * len(val))})")
            params.extend(val)
        elif op == "BETWEEN":
            conds.append(f"{expr} BETWEEN ? AND ?")
            params.extend(val)
        elif op == "LIKE":
            conds.append(f"{expr} LIKE ?")
            params.append(val)
        elif f["type"] == "date":
            conds.append(f"{expr} {op} CAST(? AS DATE)")
            params.append(val)
        else:
            conds.append(f"{expr} {op} ?")
            params.append(val)
    if conds:
        where.append("(" + (" "+p["logic"]+" ").join(conds) + ")")
    order_sql = ", ".join(f"{expr} {direction}" for expr, direction in p["order"])
    sql = (f"SELECT DISTINCT {symbol_expr} AS symbol, {name_expr} AS name, b.fhsl AS fhsl "
           f"{base} WHERE {' AND '.join(where)} ORDER BY {order_sql}, symbol ASC LIMIT ?")
    params.append(p["limit"])
    return sql, params


def _sql_literal(val) -> str:
    """把参数化查询的绑定值渲染为只读 SQL 字面量，仅供展示具体数据库查询公式。"""
    if val is None:
        return "NULL"
    if isinstance(val, bool):
        return "TRUE" if val else "FALSE"
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, (list, tuple)):
        return "(" + ", ".join(_sql_literal(v) for v in val) + ")"
    return "'" + str(val).replace("'", "''") + "'"


def render_formula(plan: dict, dt: str = "") -> str:
    """把已校验的结构化计划渲染为具体的只读数据库查询公式（字面量内联，字段零近似替换）。"""
    sql, params = build_query(plan, dt)
    out, buf, in_str, pi = [], [], False, 0
    for ch in sql:
        if ch == "'":
            in_str = not in_str
            buf.append(ch)
            continue
        if ch == "?" and not in_str:
            if pi >= len(params):
                raise FilterError("查询公式参数数量不匹配")
            out.append("".join(buf))
            out.append(_sql_literal(params[pi]))
            buf, pi = [], pi + 1
            continue
        buf.append(ch)
    out.append("".join(buf))
    return "".join(out)


def _norm_sql(text: str) -> str:
    return " ".join(str(text or "").strip().rstrip(";").split())


_SOURCE_HEADERS = {
    "daily_bw_view": "SELECT DISTINCT b.symbol AS symbol, s.name AS name, b.fhsl AS fhsl",
    "lhb_view": "SELECT DISTINCT s.symbol AS symbol, COALESCE(s.name,l.name,'') AS name, b.fhsl AS fhsl",
    "limitup_view": "SELECT DISTINCT u.symbol AS symbol, s.name AS name, b.fhsl AS fhsl",
}
_SOURCE_BASES = {
    "daily_bw_view": "FROM daily_bw_view b LEFT JOIN stocks_view s ON s.symbol=b.symbol",
    "lhb_view": ("FROM lhb_view l LEFT JOIN stocks_view s ON s.symbol LIKE l.code||'.%' "
                 "LEFT JOIN daily_bw_view b ON b.symbol=s.symbol AND b.dt=CAST(? AS DATE)"),
    "limitup_view": ("FROM limitup_view u LEFT JOIN stocks_view s ON s.symbol=u.symbol "
                     "LEFT JOIN daily_bw_view b ON b.symbol=u.symbol AND b.dt=CAST(? AS DATE)"),
}
_STR_LIT_RE = re.compile(r"^'((?:[^']|'')*)'$")
_NUM_LIT_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
_DATE_LIT_RE = re.compile(r"^CAST\('(\d{4}-\d{2}-\d{2})' AS DATE\)$")


def _split_sql_logic(text: str, sep: str) -> list[str]:
    """仅在括号深度 0 且引号外按 AND / OR 切分；BETWEEN 自带的 AND 保留。"""
    parts, buf = [], []
    depth, in_str, between_wait, i, n = 0, False, False, 0, len(text)
    upper = text.upper()
    seplen = len(sep)
    while i < n:
        ch = text[i]
        if ch == "'":
            in_str = not in_str
            buf.append(ch)
            i += 1
            continue
        if not in_str:
            if ch == "(":
                depth += 1
                buf.append(ch)
                i += 1
                continue
            if ch == ")":
                depth -= 1
                buf.append(ch)
                i += 1
                continue
            if depth == 0:
                left_ok = i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")
                right = i + seplen
                right_ok = right >= n or not (text[right].isalnum() or text[right] == "_")
                if sep == ",":
                    left_ok = right_ok = True
                if left_ok and upper.startswith(sep, i) and right_ok:
                    if sep == "AND" and between_wait:
                        between_wait = False
                        buf.append(ch)
                        i += 1
                        continue
                    parts.append("".join(buf).strip())
                    buf, between_wait = [], False
                    i += seplen
                    continue
                if sep == "AND" and i + 7 <= n and upper.startswith("BETWEEN", i) and left_ok \
                        and (i + 7 >= n or not (text[i + 7].isalnum() or text[i + 7] == "_")):
                    between_wait = True
        buf.append(ch)
        i += 1
    parts.append("".join(buf).strip())
    return parts


def _parse_sql_literal(token: str, typ: str):
    token = token.strip()
    if typ == "date":
        m = _DATE_LIT_RE.match(token)
        if not m:
            raise FilterError("日期条件须为 CAST('YYYY-MM-DD' AS DATE)")
        return m.group(1)
    if typ == "num":
        if not _NUM_LIT_RE.match(token):
            raise FilterError("数值条件须为数字字面量：" + token)
        return float(token)
    if typ == "bool":
        if token not in ("TRUE", "FALSE"):
            raise FilterError("布尔条件须为 TRUE / FALSE：" + token)
        return token == "TRUE"
    if typ == "str":
        m = _STR_LIT_RE.match(token)
        if not m:
            raise FilterError("字符串条件须为单引号字面量：" + token)
        return m.group(1).replace("''", "'")
    raise FilterError("未知字段类型：" + typ)


def _parse_sql_cond(cond: str, exprs: list[tuple[str, str, str]]) -> dict:
    """把白名单生成的单条 WHERE 条件解析回结构化 filter。"""
    lhs = None
    for expr, field, typ in exprs:
        if cond.startswith(expr + " "):
            lhs = (expr, field, typ, cond[len(expr) + 1:].strip())
            break
    if lhs is None:
        raise FilterError("公式含不允许的筛选字段或语法：" + cond[:80])
    _, field, typ, rest = lhs
    if rest in ("IS TRUE", "IS FALSE"):
        if typ != "bool":
            raise FilterError(f"字段 {field} 不支持运算符 {rest}")
        return {"field": field, "op": rest}
    if rest.upper().startswith("IN ("):
        inner = rest[4:-1].strip() if rest.endswith(")") else ""
        vals = [v.strip() for v in _split_sql_logic(inner, ",")] if inner else []
        if not vals:
            raise FilterError(f"字段 {field} 的 IN 需要非空列表")
        return {"field": field, "op": "IN", "value": [_parse_sql_literal(v, typ) for v in vals]}
    if rest.upper().startswith("BETWEEN "):
        parts = _split_sql_logic(rest[8:].strip(), "AND")
        if len(parts) != 2:
            raise FilterError(f"字段 {field} 的 BETWEEN 需要两个边界")
        return {"field": field, "op": "BETWEEN",
                "value": [_parse_sql_literal(parts[0], typ), _parse_sql_literal(parts[1], typ)]}
    m = re.match(r"^(=|!=|>=|<=|>|<|LIKE)\s+(.+)$", rest)
    if not m:
        raise FilterError("公式条件运算符不支持：" + cond[:80])
    op, rhs = m.group(1), m.group(2).strip()
    for expr2, field2, _ in exprs:
        if rhs == expr2:
            return {"field": field, "op": op, "field2": field2}
    return {"field": field, "op": op, "value": _parse_sql_literal(rhs, typ)}


def _split_top_kw(text: str, sep: str) -> tuple[str, str]:
    """在括号深度 0 且引号外定位首个顶层关键字（如 WHERE / ORDER BY），避免子查询内同名关键字被误切。"""
    depth, in_str, i, n = 0, False, 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "'":
            in_str = not in_str
            i += 1
            continue
        if not in_str:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif depth == 0 and text.startswith(sep, i):
                return text[:i], text[i + len(sep):]
        i += 1
    raise FilterError("公式的数据源/连接部分不允许修改")


def parse_formula(formula: str, dt: str = "") -> dict:
    """把可编辑的只读数据库查询公式严格反解析回白名单结构化计划（不调用 AI）。

    只接受 render_formula/build_query 生成的语法口径，最后以重新渲染逐字符比对保证
    零注入、零字段替换；公式中的锚点日优先，用户可直接编辑日期/条件/排序/上限。
    """
    text = _norm_sql(formula)
    if not text:
        raise FilterError("请输入数据库查询公式")
    source = None
    for src, header in _SOURCE_HEADERS.items():
        if text.startswith(header + " "):
            source = src
            break
    if source is None:
        raise FilterError("公式必须以白名单只读 SELECT 开头（SELECT DISTINCT ... AS symbol, ... AS name, b.fhsl AS fhsl）")
    head, tail = _split_top_kw(text, " WHERE ")
    base_re = re.escape(_SOURCE_BASES[source]).replace(
        re.escape("CAST(? AS DATE)"), r"CAST\('(\d{4}-\d{2}-\d{2})' AS DATE\)")
    hm = re.fullmatch(re.escape(_SOURCE_HEADERS[source] + " ") + base_re, head)
    if not hm:
        raise FilterError("公式的字段或数据源不允许修改")
    base_anchor = hm.group(1) if hm.groups() else ""
    where, order_tail = _split_top_kw(tail, " ORDER BY ")
    m = re.match(r"^(.+) LIMIT (\d+)$", order_tail)
    if not m:
        raise FilterError("公式须以 ORDER BY ... LIMIT <1–5000> 结尾")
    order_sql, limit_s = m.group(1), m.group(2)
    limit = int(limit_s)
    if not (1 <= limit <= MAX_LIMIT):
        raise FilterError(f"limit 需为 1–{MAX_LIMIT} 的整数")
    chunks = _split_sql_logic(where, "AND")
    if source == "daily_bw_view":
        need = 1
    else:
        need = 2
    if len(chunks) not in (need, need + 1):
        raise FilterError("公式的 WHERE 基础条件不允许修改")
    dm = re.match(r"^[blu]\.(?:dt|day)=CAST\('(\d{4}-\d{2}-\d{2})' AS DATE\)$", chunks[0])
    if not dm:
        raise FilterError("公式的锚点日格式非法（须为 CAST('YYYY-MM-DD' AS DATE)）")
    anchor = dm.group(1)
    if base_anchor and base_anchor != anchor:
        raise FilterError("公式连接部分与 WHERE 的锚点日不一致")
    if source == "daily_bw_view":
        if chunks[0] != f"b.dt=CAST('{anchor}' AS DATE)":
            raise FilterError("公式的锚点日条件不允许修改")
    elif source == "lhb_view":
        if chunks[0] != f"l.day=CAST('{anchor}' AS DATE)" or chunks[1] != "s.symbol IS NOT NULL":
            raise FilterError("公式的龙虎榜基础条件不允许修改")
    else:
        if chunks[0] != f"u.dt=CAST('{anchor}' AS DATE)" or chunks[1] != "u.is_limitup IS TRUE":
            raise FilterError("公式的涨停基础条件不允许修改")
    fields = SOURCE_FIELDS[source]
    exprs = sorted(
        [(expr, field, typ) for field, (expr, typ) in fields.items()]
        + [(f"SUBSTR({fields[field][0]},1,6)", field, fields[field][1])
           for field in ("symbol", "code") if field in fields],
        key=lambda x: len(x[0]), reverse=True,
    )
    filters = []
    logic = "AND"
    if len(chunks) == need + 1:
        group = chunks[-1]
        if not (group.startswith("(") and group.endswith(")")):
            raise FilterError("公式的条件组须整体置于括号内")
        inner = group[1:-1].strip()
        and_parts = _split_sql_logic(inner, "AND")
        or_parts = _split_sql_logic(inner, "OR")
        if len(and_parts) > 1 and len(or_parts) > 1:
            raise FilterError("公式条件不支持 AND / OR 混排")
        if len(or_parts) > 1:
            logic, conds = "OR", or_parts
        else:
            conds = and_parts
        if len(conds) > MAX_FILTERS:
            raise FilterError(f"filters 需为 0–{MAX_FILTERS} 条条件")
        filters = [_parse_sql_cond(c, exprs) for c in conds]
    order = []
    rest = order_sql.strip()
    while rest:
        hit = None
        for expr, field, _ in exprs:
            if rest.startswith(expr + " "):
                om = re.match(r"^(ASC|DESC)(?:, |$)", rest[len(expr) + 1:])
                if om:
                    consumed = len(expr) + 1 + om.end()
                    hit = ({"field": field, "direction": om.group(1)}, rest[consumed:])
                    break
        if hit is None:
            break
        order.append(hit[0])
        rest = hit[1]
        if len(order) > 2:
            raise FilterError("order_by 最多 2 项")
    if rest != f"{fields['symbol'][0]} ASC" and rest != "symbol ASC":
        raise FilterError("公式排序尾部须固定为 symbol ASC")
    candidate = {"anchor_date": anchor, "source": source, "logic": logic,
                 "filters": filters, "order_by": order, "limit": limit}
    plan = validate_plan(candidate, "")
    plan["anchor_date"] = anchor
    plan["order_by"] = order
    if _norm_sql(render_formula(plan, "")) != text:
        raise FilterError("公式与白名单查询口径不一致，请按原公式格式修改条件/排序/日期/上限")
    return plan


def normalize_ai_config(config, require_model: bool = True) -> dict[str, str] | None:
    """规范化前端配置；不完整时返回 None。绝不修改或记录密钥以外的字段。"""
    if not isinstance(config, dict):
        return None
    base = str(config.get("baseUrl") or "").strip()
    key = str(config.get("apiKey") or "").strip()
    model = str(config.get("model") or "").strip()
    if not base or not key or (require_model and not model):
        return None
    provider = str(config.get("provider") or "custom").strip() or "custom"
    out = {"provider": provider, "baseUrl": base, "apiKey": key}
    if model:
        out["model"] = model
    return out


def set_runtime_ai_config(config) -> dict[str, str]:
    """保存本次进程内的 AI 配置；模型未选时允许暂存，条件选股会继续阻塞。"""
    cfg = normalize_ai_config(config, require_model=False)
    if cfg is None:
        raise FilterBlocked("AI_BAD_CONFIG", "配置缺少基础 URL 或 API 密钥，未保存。")
    _RUNTIME_AI_CONFIG.clear()
    _RUNTIME_AI_CONFIG.update(cfg)
    return public_runtime_config()


def get_runtime_ai_config() -> dict[str, str] | None:
    return dict(_RUNTIME_AI_CONFIG) if _RUNTIME_AI_CONFIG else None


def public_runtime_config() -> dict:
    """只返回可公开字段；API 密钥永不出站到浏览器。"""
    cfg = dict(_RUNTIME_AI_CONFIG)
    return {
        "provider": cfg.get("provider", ""),
        "baseUrl": cfg.get("baseUrl", ""),
        "model": cfg.get("model", ""),
        "configured": all(cfg.get(k) for k in CONFIG_FIELDS),
        "apiKeySet": bool(cfg.get("apiKey")),
    }


def _env_config() -> dict[str, str]:
    return {
        "provider": "env",
        "baseUrl": os.environ.get(AI_ENV_ENDPOINT, "").strip(),
        "apiKey": os.environ.get(AI_ENV_KEY, "").strip(),
        "model": os.environ.get(AI_ENV_MODEL, "").strip(),
    }


def _effective_config(config=None, require_model: bool = True) -> dict[str, str]:
    if config is not None:
        cfg = normalize_ai_config(config, require_model=require_model)
        if cfg is None:
            cfg = normalize_ai_config(config, require_model=False) or {}
            return cfg
        return cfg
    if _RUNTIME_AI_CONFIG:
        return dict(_RUNTIME_AI_CONFIG)
    return _env_config()


def _missing_fields(cfg: dict[str, str] | None) -> list[str]:
    if not cfg:
        return list(CONFIG_FIELDS)
    return [k for k in CONFIG_FIELDS if not cfg.get(k)]


def ai_config_missing(config=None) -> list[str]:
    """只报告缺失的配置键名；无显式配置且无运行时配置时保留环境变量键名。"""
    if config is None and not _RUNTIME_AI_CONFIG:
        return [k for k in AI_ENV_KEYS if not (os.environ.get(k) or "").strip()]
    return _missing_fields(_effective_config(config, require_model=False))


def _validate_base_url(base: str) -> str:
    parsed = urllib.parse.urlparse(base.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise FilterBlocked("AI_BAD_URL", "基础 URL 必须是 http(s) 地址，且不能包含查询参数或用户信息。")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise FilterBlocked("AI_BAD_URL", "基础 URL 不能包含查询参数或用户信息。")
    host = parsed.hostname.lower()
    if parsed.scheme == "http":
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = host in ("localhost", "::1")
        if not loopback:
            raise FilterBlocked("AI_INSECURE_URL", "非本地地址必须使用 https；本地回环地址允许 http。")
    return base.strip().rstrip("/")


def _chat_endpoint(base: str) -> str:
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def _request_json(url: str, api_key: str, payload: dict | None = None, timeout: int = 30) -> dict:
    headers = {"Authorization": "Bearer " + api_key, "Accept": "application/json"}
    data = None
    method = "GET"
    if payload is not None:
        method = "POST"
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(MAX_AI_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as e:
        raise FilterBlocked("AI_HTTP_ERROR", f"AI 网关返回 HTTP {e.code}，请检查配置。") from e
    except Exception as e:
        raise FilterBlocked("AI_CALL_FAILED", "AI 调用失败，请检查接口配置与服务状态") from e
    if len(raw) > MAX_AI_RESPONSE_BYTES:
        raise FilterBlocked("AI_RESPONSE_TOO_LARGE", "AI 网关响应过大，已终止解析。")
    try:
        result = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise FilterBlocked("AI_BAD_RESPONSE", "AI 网关未返回合法 JSON。") from e
    if not isinstance(result, dict):
        raise FilterBlocked("AI_BAD_RESPONSE", "AI 网关响应不是 JSON 对象。")
    return result


def fetch_models(config=None) -> list[str]:
    """从 OpenAI 兼容 /models 实时获取模型 ID；不提供任何默认模型。"""
    cfg = _effective_config(config, require_model=False)
    if not cfg or not cfg.get("baseUrl") or not cfg.get("apiKey"):
        missing = ai_config_missing(config)
        raise FilterBlocked("AI_NOT_CONFIGURED", "请先填写基础 URL 与 API 密钥，再获取模型。", missing)
    base = _validate_base_url(cfg["baseUrl"])
    if base.endswith("/chat/completions"):
        base = base[: -len("/chat/completions")].rstrip("/")
    result = _request_json(base + "/models", cfg["apiKey"], timeout=20)
    items = result.get("data")
    if not isinstance(items, list):
        raise FilterBlocked("AI_BAD_RESPONSE", "AI 网关 /models 未返回 data 列表。")
    models: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        mid = str(item.get("id") or "").strip()
        if mid and mid not in models:
            models.append(mid)
    if not models:
        raise FilterBlocked("AI_NO_MODELS", "AI 网关未返回可用模型，未使用任何默认模型。")
    return models


def _ai_plan_from_text(content: str, dt: str) -> dict:
    s = content.strip()
    s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.I)
    s = re.sub(r"\s*```$", "", s)
    try:
        plan = json.loads(s)
    except json.JSONDecodeError as e:
        raise FilterError("AI 返回的筛选计划不是合法 JSON") from e
    if not isinstance(plan, dict):
        raise FilterError("AI 返回的筛选计划必须是对象")
    plan["anchor_date"] = dt
    return validate_plan(plan, dt)


def ai_plan(query: str, dt: str, config=None) -> dict:
    """调用已配置的 AI，把自然语言翻译成结构化筛选计划（未配置则阻塞）。"""
    query = (query or "").strip()
    if not query:
        raise FilterError("自然语言条件不能为空")
    cfg = _effective_config(config)
    missing = ai_config_missing(config)
    if missing:
        raise FilterBlocked(
            "AI_NOT_CONFIGURED",
            "条件选股不可用：尚未配置 AI 基础 URL / 模型 / 鉴权，未生成默认条件或假结果。",
            missing,
        )
    doc = FILTER_DOC.read_text(encoding="utf-8") if FILTER_DOC.exists() else "（filter 文档缺失）"
    system = ("你是选股条件编译器。只输出一个 JSON 对象，不输出解释文字或 SQL。"
              "字段/运算符必须来自 filter 文档白名单；禁止生成任何写操作。"
              "股票代码统一写六位数字，不带 .SZ/.SH/.BJ 后缀（如 000001）。"
              "字段与常量比较写 {field,op,value}；字段与字段比较写 {field,op,field2}，"
              "此时不要写 value，且两侧字段必须同属同一数据源、类型一致（如 close > ma10）。"
              "涨停/龙虎滚动次数固定字段名为 limup_m1/m3/m6/y1/y2/y3 与 lhb_m1/m3/m6/y1/y2/y3"
              "（对应近1/3/6月、1/2/3年，自然日含当日；龙虎榜仅 2020-01 至今）。"
              "筹码集中度：90%筹码集中度 / 筹码集中c90 / c90 映射为字段 c90（百分数，越小越集中，"
              "如「90%筹码集中度小于20%」→ {field:'c90',op:'<',value:20}）；"
              "70%筹码集中度 / c70 映射为 c70；两字段均可用于三个数据源。"
              "获利盘 / 获利盘比例 / 获利比例 / 获利筹码占比 映射为字段 profit_pct（百分数 0-100，"
              "如「获利盘大于20%」→ {field:'profit_pct',op:'>',value:20}；不是 c70/c90，不是 0-1 小数，"
              "三个数据源均可用）。"
              "其它常用别名：C / 收盘价 → close；自由换手率 → fhsl（%）；"
              "自由换手率分位数 / 换手率分位数 → fhsl_pct（%，基于5日均自由换手率全市场分位）；"
              "自由流通市值 → free_float_mv（亿元，如「小于150亿」→ {field:'free_float_mv',op:'<',value:150}）；"
              "前3日涨幅 / 前三日涨幅 / 3日涨幅 / 近3日涨幅 → ret3（百分数 0-100，"
              "按后复权 daily_bw_view.close 计算 (锚点日close / 锚点日之前第3个交易日的close - 1)*100，"
              "不含基准日之前行情、不足3个历史交易日为 NULL；如「前三日涨幅大于25%」→ "
              "{field:'ret3',op:'>',value:25}，三数据源均可用，也可作 order_by 排序字段）；"
              "近两年涨停次数 → limup_y2、近三年龙虎榜次数 → lhb_y3（自然日含当日滚动次数，"
              "如「近两年涨停次数大于等于3次」→ {field:'limup_y2',op:'>=',value:3}，"
              "「近三年龙虎榜次数>0」→ {field:'lhb_y3',op:'>',value:0}）。"
              "十日内连板次数 / 10日内连板次数 / 近10日连板次数 / 十日内连续涨停天数 / "
              "十日内最大连板数 / 10日内最大连板数 / 近10日最大连板数 / 十日内最大连扳数 / 最大连板数 / 最大连扳数 → lu_streak10"
              "（近 10 个交易日内最长连续涨停天数，含锚点日，涨停口径=收盘≥round(前收×1.098,2)-0.01 且收盘=最高；"
              "「最大连板数/最大连扳数」即该最长连续封板天数，三数据源均可用，也可作 order_by；"
              "如「十日内连板次数大于4」或「十日内最大连扳数大于4」→ {field:'lu_streak10',op:'>',value:4}）。"
              "多条条件用中文逗号/句号并列时逐条全部映射为 logic='AND' 的同源 filters（最多20条），"
              "不得漏条、合并或替换近似字段；C>MA5/MA10 等写成 {field:'close',op:'>',field2:'ma5'} 等字段间比较。"
              "今日/当日涨停（无附加条件）映射为 source='limitup_view'、filters=[]、limit=5000；"
              "该数据源已内置「锚点日 is_limitup IS TRUE」，不要再生成 is_limitup、涨跌幅或连板条件。"
              "今日/当日龙虎榜（无附加条件）映射为 source='lhb_view'、filters=[]、limit=5000；"
              "该数据源已内置「锚点日上榜」，不要再生成其它条件。"
              "若用户同时要求今日涨停/龙虎榜与筹码集中度等附加条件，仍选对应 source，"
              "把附加条件写入 filters（如「今日涨停且90%筹码集中度<20%」→ limitup_view + c90<20）。"
              "limit 不写或写 5000 表示返回全部匹配股票；只有用户明确要求「前 N 只」时才写 limit=N。"
              "输出结构：{source,logic,filters:[{field,op,value} 或 {field,op,field2}],"
              "order_by:[{field,direction}],limit,explain}。")
    user = f"filter 文档：\n{doc[:16000]}\n\n模拟交易日：{dt}\n自然语言条件：{query}"
    payload = {
        "model": cfg["model"],
        "temperature": 0,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    endpoint = _chat_endpoint(_validate_base_url(cfg["baseUrl"]))
    result = _request_json(endpoint, cfg["apiKey"], payload, timeout=30)
    try:
        content = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as e:
        raise FilterBlocked("AI_BAD_RESPONSE", "AI 网关响应缺少 choices[0].message.content。") from e
    return _ai_plan_from_text(content, dt)
