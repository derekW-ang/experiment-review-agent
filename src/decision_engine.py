"""规则化实验结论。"""
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from .metrics import metric_value
from .models import ExperimentRequest


def load_rules(path: Path) -> dict[str, float | str]:
    """读取决策规则配置。"""
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def make_decision(raw: pd.DataFrame, metrics: pd.DataFrame, request: ExperimentRequest,
                  rules: dict[str, Any]) -> dict[str, Any]:
    """检查数据异常后输出三类正式建议之一。"""
    membership = raw[["uid", "group_name"]].drop_duplicates()
    counts = membership.groupby("group_name")["uid"].nunique().to_dict()
    t_count, c_count = counts.get("treatment", 0), counts.get("control", 0)
    multi = membership.groupby("uid")["group_name"].nunique().gt(1).any()
    actual = t_count / (t_count + c_count) if t_count + c_count else 0
    allocation_bad = abs(actual - request.treatment_allocation) > float(rules["allocation_warning_tolerance"])
    anomalies = []
    if not t_count: anomalies.append("实验组为空")
    if not c_count: anomalies.append("对照组为空")
    if multi: anomalies.append("同一用户同时进入两组")
    if allocation_bad: anomalies.append("实际分流比例严重偏离预期")
    if anomalies:
        return {"decision": "数据异常，请先检查实验分流或数据源。", "is_formal": False,
                "reasons": anomalies, "treatment_users": t_count, "control_users": c_count,
                "actual_treatment_allocation": actual}
    jd_lift = metric_value(metrics, "京东支付汇总", "人均GMV", "relative_lift")
    mall_lift = metric_value(metrics, "商城整体", "人均GMV", "relative_lift")
    if jd_lift <= float(rules["stop_threshold"]) or mall_lift < float(rules["mall_guardrail_minimum_lift"]):
        decision = "建议停止实验"
    elif jd_lift >= float(rules["launch_minimum_lift"]) and mall_lift >= float(rules["mall_guardrail_minimum_lift"]):
        decision = "建议放量"
    else:
        decision = "建议继续观察"
    return {"decision": decision, "is_formal": True,
            "reasons": [f"京东支付人均GMV相对提升率：{jd_lift:.2%}", f"商城整体人均GMV相对提升率：{mall_lift:.2%}"],
            "treatment_users": t_count, "control_users": c_count, "actual_treatment_allocation": actual}

