"""简单推全收益预测。"""
from typing import Any
import math
import pandas as pd

from .metrics import metric_value
from .models import ExperimentRequest


def forecast_rollout(metrics: pd.DataFrame, request: ExperimentRequest) -> dict[str, Any]:
    """按商城整体人均差异预测剩余用户增量。"""
    remaining = request.total_eligible_users * (1 - request.current_rollout_rate)
    t_gmv = metric_value(metrics, "商城整体", "人均GMV", "treatment_value")
    c_gmv = metric_value(metrics, "商城整体", "人均GMV", "control_value")
    t_users = metric_value(metrics, "商城整体", "曝光用户数", "treatment_value")
    c_users = metric_value(metrics, "商城整体", "曝光用户数", "control_value")
    # 空实验组或对照组无法支持人均外推；明确提示并停止生成不可靠预测。
    if t_users <= 0 or c_users <= 0:
        raise ValueError("实验组或对照组没有曝光用户，无法计算推全预测。")
    t_orders = metric_value(metrics, "商城整体", "成交订单数", "treatment_value") / t_users
    c_orders = metric_value(metrics, "商城整体", "成交订单数", "control_value") / c_users
    inc_gmv, inc_orders = t_gmv - c_gmv, t_orders - c_orders
    return {"total_eligible_users": request.total_eligible_users, "current_rollout_rate": request.current_rollout_rate,
            "remaining_users": remaining, "treatment_gmv_per_user": t_gmv, "control_gmv_per_user": c_gmv,
            "incremental_gmv_per_user": inc_gmv, "estimated_incremental_gmv": inc_gmv * remaining,
            "treatment_orders_per_user": t_orders, "control_orders_per_user": c_orders,
            "incremental_orders_per_user": inc_orders, "estimated_incremental_orders": inc_orders * remaining,
            "预测限制": "线性外推，未考虑季节性、用户结构变化、统计显著性与策略边际衰减。"}

