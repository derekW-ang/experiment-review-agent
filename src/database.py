"""SQLite 查询访问层。"""
from pathlib import Path
from typing import Any
import sqlite3

import pandas as pd

from .sql_validator import validate_sql


def execute_query(db_path: Path, sql: str, params: dict[str, Any]) -> pd.DataFrame:
    """安全校验后执行只读参数化查询。"""
    validate_sql(sql, params)
    if not db_path.exists():
        raise RuntimeError("数据库文件不存在，请先运行 python -m src.main --reset-db 初始化模拟业务数据。")
    uri = f"file:{db_path.resolve()}?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True) as conn:
            return pd.read_sql_query(sql, conn, params=params)
    except (sqlite3.Error, pd.errors.DatabaseError) as exc:
        raise RuntimeError("数据库查询失败，请检查模拟业务数据库是否完整且可读。") from exc


def mask_uid(uid: object) -> object:
    """对页面展示的用户标识脱敏。"""
    if not isinstance(uid, str):
        return uid
    return f"user_****{uid[-4:]}"


def preview_data(frame: pd.DataFrame, limit: int = 20) -> pd.DataFrame:
    """输出最多20行脱敏预览。"""
    result = frame.head(limit).copy()
    result["uid"] = result["uid"].map(mask_uid)
    return result
