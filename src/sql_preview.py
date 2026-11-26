"""参数化 SQL 的只读预览渲染与确认签名。"""
from datetime import date, datetime
from decimal import Decimal
import hashlib
import json
import math
import re
from typing import Any


_PARAM_NAME = re.compile(r"[A-Za-z_]\w*")


def _sql_literal(value: Any) -> str:
    """将受控参数编码成 SQLite 字面值，仅供展示，不用于数据库执行。"""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, (float, Decimal)):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("SQL预览不支持非有限数值")
        return str(value)
    if isinstance(value, (date, datetime)):
        value = value.isoformat(sep=" ") if isinstance(value, datetime) else value.isoformat()
    if isinstance(value, str):
        return "'" + "''".join(value.split("'")) + "'"
    raise TypeError(f"SQL预览不支持参数类型：{type(value).__name__}")


def render_sql_preview(executable_sql: str, params: dict[str, Any]) -> str:
    """在非注释、非字符串区域解析命名占位符并安全渲染完整 SQL。"""
    output: list[str] = []
    used: set[str] = set()
    index = 0
    state = "code"
    while index < len(executable_sql):
        char = executable_sql[index]
        following = executable_sql[index + 1] if index + 1 < len(executable_sql) else ""
        if state == "code":
            if char == "'":
                state = "single"
            elif char == '"':
                state = "double"
            elif char == "-" and following == "-":
                state = "line_comment"
            elif char == "/" and following == "*":
                state = "block_comment"
            elif char == ":":
                match = _PARAM_NAME.match(executable_sql, index + 1)
                if match:
                    name = match.group(0)
                    if name not in params:
                        raise ValueError(f"SQL预览缺少参数：{name}")
                    output.append(_sql_literal(params[name]))
                    used.add(name)
                    index = match.end()
                    continue
        elif state == "single" and char == "'":
            if following == "'":
                output.extend([char, following])
                index += 2
                continue
            state = "code"
        elif state == "double" and char == '"':
            if following == '"':
                output.extend([char, following])
                index += 2
                continue
            state = "code"
        elif state == "line_comment" and char in "\r\n":
            state = "code"
        elif state == "block_comment" and char == "*" and following == "/":
            output.extend([char, following])
            index += 2
            state = "code"
            continue
        output.append(char)
        index += 1
    unused = set(params) - used
    if unused:
        raise ValueError(f"SQL预览包含未使用参数：{', '.join(sorted(unused))}")
    return "".join(output)


def sql_confirmation_token(executable_sql: str, params: dict[str, Any]) -> str:
    """为 SQL 模板和参数整体生成确认指纹，任一变化都会导致指纹变化。"""
    canonical_params = json.dumps(params, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(f"{executable_sql}\0{canonical_params}".encode("utf-8")).hexdigest()
