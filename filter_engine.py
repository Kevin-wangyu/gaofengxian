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
    },
    "limitup_view": {
        "symbol": ("u.symbol", "str"), "name": ("s.name", "str"),
        "fhsl": ("b.fhsl", "num"), "close": ("b.close", "num"),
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
MAX_LIMIT = 200
DEFAULT_LIMIT = 50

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
    if not isinstance(raw_filters, list) or not (1 <= len(raw_filters) <= MAX_FILTERS):
        raise FilterError(f"filters 需为 1–{MAX_FILTERS} 条条件")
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
            "value": value, "code6": code6,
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
    where.append("(" + (" "+p["logic"]+" ").join(conds) + ")")
    order_sql = ", ".join(f"{expr} {direction}" for expr, direction in p["order"])
    sql = (f"SELECT DISTINCT {symbol_expr} AS symbol, {name_expr} AS name, b.fhsl AS fhsl "
           f"{base} WHERE {' AND '.join(where)} ORDER BY {order_sql}, symbol ASC LIMIT ?")
    params.append(p["limit"])
    return sql, params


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
              "输出结构：{source,logic,filters:[{field,op,value}],order_by:[{field,direction}],limit,explain}。")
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
