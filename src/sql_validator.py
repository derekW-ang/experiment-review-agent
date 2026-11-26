"""SQL 基础安全校验。"""
import re
from typing import Any

ALLOWED_TABLES = {"user_info", "experiment_population", "trade_order"}


def validate_sql(sql: str, params: dict[str, Any]) -> None:
    """仅允许单条参数化只读查询和白名单数据表。"""
    normalized = re.sub(r"--.*?$|/\*.*?\*/", "", sql, flags=re.M | re.S).strip()
    if not re.match(r"^(SELECT|WITH)\b", normalized, re.I):
        raise ValueError("SQL只允许SELECT或WITH查询")
    if re.search(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|PRAGMA)\b", normalized, re.I):
        raise ValueError("SQL包含禁止的写入或结构变更语句")
    if ";" in normalized.rstrip(";"):
        raise ValueError("不允许执行多条SQL")
    tables = set(re.findall(r"\b(?:FROM|JOIN)\s+([a-zA-Z_]\w*)", normalized, re.I))
    ctes = set(re.findall(r"(?:WITH|,)\s*([a-zA-Z_]\w*)\s+AS\s*\(", normalized, re.I))
    if tables - ALLOWED_TABLES - ctes:
        raise ValueError(f"SQL访问了非白名单表：{', '.join(sorted(tables - ALLOWED_TABLES - ctes))}")
    required = {"experiment_start", "experiment_end_exclusive", "pre_start", "treatment_threshold"}
    if not required.issubset(params) or not all(f":{key}" in normalized for key in required):
        raise ValueError("SQL必须包含参数化的实验日期、历史窗口和分组阈值")
    placeholders = set(re.findall(r":([a-zA-Z_]\w*)", normalized))
    if not placeholders or not placeholders.issubset(params):
        raise ValueError("SQL参数不完整")
