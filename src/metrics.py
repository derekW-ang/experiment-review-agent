"""基于 pandas 的实验指标计算。"""
from typing import Any
import math

import pandas as pd

SCOPES = {"小金库支付": {"xjk"}, "京东支付汇总": {"bt", "kj", "xjk", "xxhf"}, "商城整体": None}
METRICS = [
    ("曝光用户数", "实验分组去重曝光用户数"), ("成交订单数", "SUCCESS订单数"),
    ("成交GMV", "SUCCESS订单金额之和"), ("用户支付转化率", "成交用户数 / 曝光用户数"),
    ("客单价", "成交GMV / 成交订单数"), ("人均GMV", "成交GMV / 曝光用户数"),
]


def _group_values(frame: pd.DataFrame, group: str, tools: set[str] | None) -> dict[str, float]:
    group_df = frame[frame["group_name"] == group]
    exposure = float(group_df["uid"].nunique())
    scoped = group_df if tools is None else group_df[group_df["pay_tool"].isin(tools)]
    success = scoped[scoped["pay_status"] == "SUCCESS"]
    orders = float(success["order_id"].nunique())
    gmv = float(success["order_amount"].sum())
    buyers = float(success["uid"].nunique())
    return {"曝光用户数": exposure, "成交订单数": orders, "成交GMV": gmv,
            "用户支付转化率": buyers / exposure if exposure else math.nan,
            "客单价": gmv / orders if orders else math.nan,
            "人均GMV": gmv / exposure if exposure else math.nan}


def calculate_metrics(frame: pd.DataFrame) -> pd.DataFrame:
    """计算三个范围、六项指标及组间差异。"""
    rows: list[dict[str, Any]] = []
    for scope, tools in SCOPES.items():
        treatment = _group_values(frame, "treatment", tools)
        control = _group_values(frame, "control", tools)
        for name, formula in METRICS:
            t, c = treatment[name], control[name]
            diff = t - c
            lift = t / c - 1 if c != 0 and not math.isnan(c) else math.nan
            rows.append({"scope": scope, "metric_name": name, "treatment_value": t,
                         "control_value": c, "absolute_difference": diff, "relative_lift": lift,
                         "treatment_formula": formula, "control_formula": formula,
                         "difference_formula": "treatment - control",
                         "lift_formula": "treatment / control - 1（分母为0时NA）", "remark": ""})
    return pd.DataFrame(rows)


def metric_value(metrics: pd.DataFrame, scope: str, name: str, column: str) -> float:
    """按范围和指标名读取单一指标。"""
    return float(metrics.loc[(metrics.scope == scope) & (metrics.metric_name == name), column].iloc[0])

